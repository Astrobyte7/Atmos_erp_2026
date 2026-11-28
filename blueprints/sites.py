from datetime import date, timedelta

from flask import Blueprint, render_template, request, redirect, url_for, flash

from models import (db, Site, SiteReport, HSEIncident, Project, User,
                    log_activity)
from utils import (login_required, admin_required, current_user, parse_date,
                   parse_int, csv_response, val)

bp = Blueprint("sites", __name__, url_prefix="/sites")

SITE_STATUS = ["Mobilising", "Active", "Commissioning", "Closed", "On Hold"]
INCIDENT_TYPES = ["Near Miss", "Unsafe Act", "Unsafe Condition", "First Aid",
                  "Property Damage", "Lost Time Injury"]


@bp.route("/")
@login_required
def index():
    q = Site.query
    status = request.args.get("status", "")
    search = (request.args.get("q") or "").strip()
    if status:
        q = q.filter(Site.status == status)
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(Site.name.ilike(like), Site.location.ilike(like),
                            Site.state.ilike(like)))
    rows = q.order_by(Site.status, Site.name).all()

    summary = {
        "total": len(rows),
        "active": len([s for s in rows if s.status == "Active"]),
        "commissioning": len([s for s in rows if s.status == "Commissioning"]),
        "manpower": sum(s.manpower or 0 for s in rows),
        "avg_progress": round(sum(s.progress or 0 for s in rows) / len(rows), 1) if rows else 0,
    }
    latest = {}
    for r in SiteReport.query.order_by(SiteReport.report_date.desc()).all():
        latest.setdefault(r.site_id, r)
    return render_template("sites.html", sites=rows, summary=summary, latest=latest,
                           statuses=SITE_STATUS, users=User.query.order_by(User.full_name).all(),
                           projects=Project.query.order_by(Project.job_no).all(),
                           f=request.args)


@bp.route("/<int:sid>")
@login_required
def detail(sid):
    s = Site.query.get_or_404(sid)
    reports = (SiteReport.query.filter_by(site_id=sid)
               .order_by(SiteReport.report_date.desc()).all())
    incidents = (HSEIncident.query.filter_by(site_id=sid)
                 .order_by(HSEIncident.incident_date.desc()).all())
    trend = [{"label": r.report_date.strftime("%d %b"), "value": r.progress or 0}
             for r in reversed(reports[:14])]
    manpower_trend = [{"label": r.report_date.strftime("%d %b"), "value": r.manpower or 0}
                      for r in reversed(reports[:14])]
    return render_template("site_detail.html", s=s, reports=reports,
                           incidents=incidents, trend=trend,
                           manpower_trend=manpower_trend,
                           users=User.query.order_by(User.full_name).all(),
                           projects=Project.query.order_by(Project.job_no).all(),
                           statuses=SITE_STATUS, incident_types=INCIDENT_TYPES)


@bp.route("/save", methods=["POST"])
@login_required
def save():
    sid = parse_int(request.form.get("id"), 0)
    s = Site.query.get(sid) if sid else Site()
    s.name = request.form.get("name")
    s.project_id = parse_int(request.form.get("project_id")) or None
    s.location = request.form.get("location")
    s.state = request.form.get("state")
    s.incharge_id = parse_int(request.form.get("incharge_id")) or None
    s.mobilised_on = parse_date(request.form.get("mobilised_on"))
    s.target_completion = parse_date(request.form.get("target_completion"))
    s.manpower = parse_int(request.form.get("manpower"))
    s.progress = max(0, min(100, parse_int(request.form.get("progress"))))
    s.status = request.form.get("status") or "Active"
    s.current_activity = request.form.get("current_activity")
    if not sid:
        db.session.add(s)
    log_activity(current_user(), "Sites",
                 f"{'Updated' if sid else 'Created'} site {s.name}", request.remote_addr)
    db.session.commit()
    flash("Site saved.", "success")
    return redirect(url_for("sites.detail", sid=s.id))


@bp.route("/<int:sid>/delete", methods=["POST"])
@admin_required
def delete(sid):
    s = Site.query.get_or_404(sid)
    db.session.delete(s)
    db.session.commit()
    flash("Site removed.", "success")
    return redirect(url_for("sites.index"))


# ---------------- Daily progress report ----------------
@bp.route("/<int:sid>/dpr", methods=["POST"])
@login_required
def save_dpr(sid):
    rid = parse_int(request.form.get("report_id"), 0)
    r = SiteReport.query.get(rid) if rid else SiteReport(site_id=sid)
    r.report_date = parse_date(request.form.get("report_date")) or date.today()
    r.manpower = parse_int(request.form.get("manpower"))
    r.weather = request.form.get("weather")
    r.work_done = request.form.get("work_done")
    r.planned_next = request.form.get("planned_next")
    r.issues = request.form.get("issues")
    r.safety_note = request.form.get("safety_note")
    r.progress = max(0, min(100, parse_int(request.form.get("progress"))))
    r.reported_by = current_user().id
    if not rid:
        db.session.add(r)
    site = Site.query.get(sid)
    if r.progress:
        site.progress = r.progress
    if r.manpower:
        site.manpower = r.manpower
    db.session.commit()
    flash("Daily progress report filed.", "success")
    return redirect(url_for("sites.detail", sid=sid) + "#dpr")


@bp.route("/dpr/<int:rid>/delete", methods=["POST"])
@login_required
def delete_dpr(rid):
    r = SiteReport.query.get_or_404(rid)
    sid = r.site_id
    db.session.delete(r)
    db.session.commit()
    flash("Report deleted.", "success")
    return redirect(url_for("sites.detail", sid=sid) + "#dpr")


# ---------------- HSE ----------------
@bp.route("/hse")
@login_required
def hse():
    q = HSEIncident.query
    status = request.args.get("status", "")
    severity = request.args.get("severity", "")
    if status:
        q = q.filter(HSEIncident.status == status)
    if severity:
        q = q.filter(HSEIncident.severity == severity)
    rows = q.order_by(HSEIncident.incident_date.desc()).all()

    all_inc = HSEIncident.query.all()
    last_lti = [i for i in all_inc if i.incident_type == "Lost Time Injury"]
    since = ((date.today() - max(i.incident_date for i in last_lti)).days
             if last_lti else None)
    summary = {
        "total": len(all_inc),
        "open": len([i for i in all_inc if i.status != "Closed"]),
        "high": len([i for i in all_inc if i.severity == "High"]),
        "this_month": len([i for i in all_inc
                           if i.incident_date and i.incident_date >= date.today().replace(day=1)]),
        "safe_days": since if since is not None else 365,
    }
    by_type = {}
    for i in all_inc:
        by_type[i.incident_type] = by_type.get(i.incident_type, 0) + 1
    type_chart = [{"label": k, "value": v} for k, v in
                  sorted(by_type.items(), key=lambda x: -x[1])]
    return render_template("hse.html", incidents=rows, summary=summary,
                           type_chart=type_chart, sites=Site.query.all(),
                           incident_types=INCIDENT_TYPES, f=request.args)


@bp.route("/hse/save", methods=["POST"])
@login_required
def save_hse():
    hid = parse_int(request.form.get("id"), 0)
    i = HSEIncident.query.get(hid) if hid else HSEIncident(reported_by=current_user().id)
    i.ref_no = request.form.get("ref_no") or f"HSE-{date.today().year}-{HSEIncident.query.count() + 101}"
    i.site_id = parse_int(request.form.get("site_id")) or None
    i.incident_date = parse_date(request.form.get("incident_date")) or date.today()
    i.incident_type = request.form.get("incident_type")
    i.severity = request.form.get("severity") or "Low"
    i.description = request.form.get("description")
    i.corrective_action = request.form.get("corrective_action")
    i.status = request.form.get("status") or "Open"
    if not hid:
        db.session.add(i)
    db.session.commit()
    flash("Safety observation recorded.", "success")
    return redirect(request.referrer or url_for("sites.hse"))


@bp.route("/hse/<int:hid>/delete", methods=["POST"])
@login_required
def delete_hse(hid):
    i = HSEIncident.query.get_or_404(hid)
    db.session.delete(i)
    db.session.commit()
    flash("Record deleted.", "success")
    return redirect(url_for("sites.hse"))


# ---------------- Exports ----------------
@bp.route("/export.csv")
@login_required
def export_csv():
    rows = Site.query.order_by(Site.name).all()
    headers = ["Site", "Job No", "Client", "Location", "State", "Site In-charge",
               "Mobilised On", "Target Completion", "Manpower", "Progress %",
               "Status", "Current Activity"]
    data = [[s.name, s.project.job_no if s.project else "",
             s.project.client_name if s.project else "", s.location, s.state,
             s.incharge.full_name if s.incharge else "",
             val(s, "mobilised_on", ""), val(s, "target_completion", ""),
             s.manpower, s.progress, s.status, s.current_activity] for s in rows]
    return csv_response("atmos_sites.csv", headers, data)


@bp.route("/<int:sid>/dpr.csv")
@login_required
def export_dpr(sid):
    s = Site.query.get_or_404(sid)
    rows = SiteReport.query.filter_by(site_id=sid).order_by(SiteReport.report_date.desc()).all()
    headers = ["Date", "Manpower", "Weather", "Progress %", "Work Done",
               "Planned Next", "Issues", "Safety Note", "Reported By"]
    data = [[val(r, "report_date", ""), r.manpower, r.weather, r.progress,
             r.work_done, r.planned_next, r.issues, r.safety_note,
             r.reporter.full_name if r.reporter else ""] for r in rows]
    return csv_response(f"dpr_{s.name.replace(' ', '_')}.csv", headers, data)


@bp.route("/hse/export.csv")
@login_required
def export_hse():
    rows = HSEIncident.query.order_by(HSEIncident.incident_date.desc()).all()
    headers = ["Ref No", "Date", "Site", "Type", "Severity", "Description",
               "Corrective Action", "Status"]
    data = [[i.ref_no, val(i, "incident_date", ""),
             i.site.name if i.site else "", i.incident_type, i.severity,
             i.description, i.corrective_action, i.status] for i in rows]
    return csv_response("atmos_hse_register.csv", headers, data)
