"""Plant build - digester civil work, equipment schedule and post-PO timeline."""
from collections import defaultdict
from datetime import date

from flask import (Blueprint, render_template, request, redirect, url_for, flash)

from models import (db, Project, CivilWork, Equipment, TimelineActivity, Vendor,
                    log_activity)
from utils import (login_required, admin_required, current_user, parse_date,
                   parse_float, parse_int, csv_response, val)

bp = Blueprint("build", __name__, url_prefix="/build")

CIVIL_STATUS = ["Pending", "In Progress", "Completed", "Delayed"]
CIVIL_STRUCTURES = ["Digester", "Slurry Preparation Tank", "Control Room",
                    "Equipment Foundations", "Purification Shed", "Boundary & Roads"]
DEFAULT_CIVIL = ["Excavation Work", "Sand Filling Work", "PCC Work",
                 "RCC Raft Casting", "RCC Wall Casting", "Internal Wall Plaster",
                 "External Painting Work", "Backfilling Work"]
EQUIP_STATUS = ["Not Started", "Ordered", "Under Manufacturing", "Inspected",
                "Dispatched", "Installed"]
PACKAGES = ["Digester", "Slurry Preparation", "Upgradation", "Compression",
            "Safety", "Utilities", "Feedstock"]
SCOPES = ["Atmos Power", "Client"]
TL_STATUS = ["Pending", "In Progress", "Completed", "Delayed", "On Hold"]


def _back(default_endpoint, **kw):
    """Return to the page the user came from, keeping the project filter."""
    return redirect(request.form.get("next") or request.referrer
                    or url_for(default_endpoint, **kw))


# ==========================================================================
# Civil work
# ==========================================================================
@bp.route("/civil")
@login_required
def civil():
    pid = parse_int(request.args.get("project_id"), 0)
    structure = request.args.get("structure", "")
    status = request.args.get("status", "")

    q = CivilWork.query
    if pid:
        q = q.filter(CivilWork.project_id == pid)
    if structure:
        q = q.filter(CivilWork.structure == structure)
    if status:
        q = q.filter(CivilWork.status == status)
    rows = q.order_by(CivilWork.project_id, CivilWork.structure, CivilWork.sn).all()

    # group for display: structure -> activities
    grouped = defaultdict(list)
    for r in rows:
        key = (r.project_id, r.structure)
        grouped[key].append(r)
    groups = []
    for (gpid, gstruct), items in grouped.items():
        done = len([i for i in items if i.status == "Completed"])
        avg = round(sum(i.progress or 0 for i in items) / len(items)) if items else 0
        groups.append({
            "project": items[0].project, "structure": gstruct, "activities": items,
            "done": done, "total": len(items), "progress": avg,
        })
    groups.sort(key=lambda g: (g["project"].job_no if g["project"] else "", g["structure"]))

    summary = {
        "activities": len(rows),
        "completed": len([r for r in rows if r.status == "Completed"]),
        "running": len([r for r in rows if r.status == "In Progress"]),
        "delayed": len([r for r in rows if r.status == "Delayed"]),
        "progress": round(sum(r.progress or 0 for r in rows) / len(rows)) if rows else 0,
    }
    chart = [{"label": a, "value": round(
        sum(r.progress or 0 for r in rows if r.activity == a)
        / max(1, len([r for r in rows if r.activity == a]))),
        "colour": "#4E9A2F"} for a in DEFAULT_CIVIL]

    return render_template("civil.html", groups=groups, rows=rows, summary=summary,
                           chart=chart, structures=CIVIL_STRUCTURES,
                           statuses=CIVIL_STATUS, default_civil=DEFAULT_CIVIL,
                           projects=Project.query.order_by(Project.job_no).all(),
                           f=request.args)


@bp.route("/civil/save", methods=["POST"])
@login_required
def save_civil():
    cid = parse_int(request.form.get("id"), 0)
    c = CivilWork.query.get(cid) if cid else CivilWork()
    c.project_id = parse_int(request.form.get("project_id"))
    if not c.project_id:
        flash("Pick the job this civil activity belongs to.", "danger")
        return _back("build.civil")
    c.structure = request.form.get("structure") or "Digester"
    c.sn = parse_int(request.form.get("sn"), 1)
    c.activity = request.form.get("activity")
    c.contractor = request.form.get("contractor")
    c.planned_start = parse_date(request.form.get("planned_start"))
    c.planned_end = parse_date(request.form.get("planned_end"))
    c.actual_start = parse_date(request.form.get("actual_start"))
    c.actual_end = parse_date(request.form.get("actual_end"))
    c.progress = max(0, min(100, parse_int(request.form.get("progress"), 0)))
    c.status = request.form.get("status") or "Pending"
    if c.progress >= 100:
        c.status, c.progress = "Completed", 100
        c.actual_end = c.actual_end or date.today()
    c.remarks = request.form.get("remarks")
    if not cid:
        db.session.add(c)
    db.session.commit()
    flash("Civil activity saved.", "success")
    return _back("build.civil", project_id=c.project_id)


@bp.route("/civil/seed/<int:pid>", methods=["POST"])
@login_required
def seed_civil(pid):
    """Drop the standard digester work sequence onto a job in one click."""
    p = Project.query.get_or_404(pid)
    structure = request.form.get("structure") or "Digester"
    existing = CivilWork.query.filter_by(project_id=pid, structure=structure).count()
    if existing:
        flash(f"{structure} already has {existing} activities on {p.job_no}.", "warning")
        return _back("build.civil", project_id=pid)
    for i, activity in enumerate(DEFAULT_CIVIL, start=1):
        db.session.add(CivilWork(project_id=pid, structure=structure, sn=i,
                                 activity=activity, status="Pending", progress=0))
    log_activity(current_user(), "Civil Work",
                 f"Added standard {structure} work sequence to {p.job_no}",
                 request.remote_addr)
    db.session.commit()
    flash(f"Standard {structure} sequence added to {p.job_no}.", "success")
    return _back("build.civil", project_id=pid)


@bp.route("/civil/<int:cid>/delete", methods=["POST"])
@login_required
def delete_civil(cid):
    c = CivilWork.query.get_or_404(cid)
    pid = c.project_id
    db.session.delete(c)
    db.session.commit()
    flash("Civil activity removed.", "success")
    return _back("build.civil", project_id=pid)


@bp.route("/civil/export.csv")
@login_required
def export_civil():
    pid = parse_int(request.args.get("project_id"), 0)
    q = CivilWork.query
    if pid:
        q = q.filter(CivilWork.project_id == pid)
    rows = q.order_by(CivilWork.project_id, CivilWork.structure, CivilWork.sn).all()
    headers = ["Job No", "Client", "Structure", "SN", "Activity", "Contractor",
               "Planned Start", "Planned End", "Actual Start", "Actual End",
               "Progress %", "Status", "Remarks"]
    data = [[r.project.job_no if r.project else "", r.project.client_name if r.project else "",
             r.structure, r.sn, r.activity, r.contractor,
             val(r, "planned_start", ""), val(r, "planned_end", ""),
             val(r, "actual_start", ""), val(r, "actual_end", ""),
             r.progress, r.status, r.remarks] for r in rows]
    return csv_response("atmos_civil_work.csv", headers, data)


# ==========================================================================
# Equipment schedule
# ==========================================================================
@bp.route("/equipment")
@login_required
def equipment():
    pid = parse_int(request.args.get("project_id"), 0)
    scope = request.args.get("scope", "")
    package = request.args.get("package", "")
    status = request.args.get("status", "")
    search = (request.args.get("q") or "").strip()

    q = Equipment.query
    if pid:
        q = q.filter(Equipment.project_id == pid)
    if scope:
        q = q.filter(Equipment.scope == scope)
    if package:
        q = q.filter(Equipment.package == package)
    if status:
        q = q.filter(Equipment.status == status)
    if search:
        q = q.filter(db.or_(Equipment.description.ilike(f"%{search}%"),
                            Equipment.make.ilike(f"%{search}%")))
    rows = q.order_by(Equipment.project_id, Equipment.sn).all()

    atmos = [r for r in rows if r.scope == "Atmos Power"]
    summary = {
        "count": len(rows),
        "atmos": len(atmos),
        "client": len(rows) - len(atmos),
        "installed": len([r for r in rows if r.status == "Installed"]),
        "pending": len([r for r in rows if r.status == "Not Started"]),
    }
    status_count = defaultdict(int)
    for r in rows:
        status_count[r.status] += 1
    status_chart = [{"label": s, "value": status_count[s]}
                    for s in EQUIP_STATUS if status_count[s]]
    pkg_count = defaultdict(int)
    for r in rows:
        pkg_count[r.package] += 1
    pkg_chart = [{"label": k, "value": v}
                 for k, v in sorted(pkg_count.items(), key=lambda x: -x[1]) if v]

    return render_template("equipment.html", rows=rows, summary=summary,
                           status_chart=status_chart, pkg_chart=pkg_chart,
                           statuses=EQUIP_STATUS, packages=PACKAGES, scopes=SCOPES,
                           vendors=Vendor.query.order_by(Vendor.name).all(),
                           projects=Project.query.order_by(Project.job_no).all(),
                           f=request.args)


@bp.route("/equipment/save", methods=["POST"])
@login_required
def save_equipment():
    eid = parse_int(request.form.get("id"), 0)
    e = Equipment.query.get(eid) if eid else Equipment()
    e.project_id = parse_int(request.form.get("project_id"))
    if not e.project_id:
        flash("Pick the job this equipment belongs to.", "danger")
        return _back("build.equipment")
    e.sn = parse_int(request.form.get("sn"), 1)
    e.description = request.form.get("description")
    e.capacity = request.form.get("capacity")
    e.qty = request.form.get("qty") or "1"
    e.make = request.form.get("make")
    e.scope = request.form.get("scope") or "Atmos Power"
    e.package = request.form.get("package") or "Digester"
    e.status = request.form.get("status") or "Not Started"
    e.vendor_id = parse_int(request.form.get("vendor_id")) or None
    e.remark = request.form.get("remark")
    if not eid:
        db.session.add(e)
    db.session.commit()
    flash("Equipment entry saved.", "success")
    return _back("build.equipment", project_id=e.project_id)


@bp.route("/equipment/<int:eid>/delete", methods=["POST"])
@login_required
def delete_equipment(eid):
    e = Equipment.query.get_or_404(eid)
    pid = e.project_id
    db.session.delete(e)
    db.session.commit()
    flash("Equipment entry removed.", "success")
    return _back("build.equipment", project_id=pid)


@bp.route("/equipment/export.csv")
@login_required
def export_equipment():
    pid = parse_int(request.args.get("project_id"), 0)
    q = Equipment.query
    if pid:
        q = q.filter(Equipment.project_id == pid)
    rows = q.order_by(Equipment.project_id, Equipment.sn).all()
    headers = ["Job No", "Client", "SN", "Item Description", "Capacity", "Qty",
               "Make", "Scope", "Package", "Status", "Vendor", "Remark"]
    data = [[r.project.job_no if r.project else "", r.project.client_name if r.project else "",
             r.sn, r.description, r.capacity, r.qty, r.make, r.scope,
             r.package, r.status, r.vendor.name if r.vendor else "", r.remark]
            for r in rows]
    return csv_response("atmos_equipment_schedule.csv", headers, data)


# ==========================================================================
# Project timeline
# ==========================================================================
@bp.route("/timeline")
@login_required
def timeline():
    pid = parse_int(request.args.get("project_id"), 0)
    if not pid:
        first = Project.query.filter(Project.category == "CBG").order_by(
            Project.job_no).first() or Project.query.first()
        pid = first.id if first else 0
    scope = request.args.get("scope", "")
    status = request.args.get("status", "")

    q = TimelineActivity.query.filter(TimelineActivity.project_id == pid)
    if scope:
        q = q.filter(TimelineActivity.scope == scope)
    if status:
        q = q.filter(TimelineActivity.status == status)
    rows = q.order_by(TimelineActivity.sn).all()

    project = Project.query.get(pid)
    atmos = [r for r in rows if r.scope == "Atmos Power"]
    client = [r for r in rows if r.scope == "Client"]

    def pct(items):
        return round(sum(i.progress or 0 for i in items) / len(items)) if items else 0

    summary = {
        "total": len(rows),
        "completed": len([r for r in rows if r.status == "Completed"]),
        "running": len([r for r in rows if r.status == "In Progress"]),
        "delayed": len([r for r in rows if r.is_delayed]),
        "atmos_pct": pct(atmos),
        "client_pct": pct(client),
        "overall": pct(rows),
    }
    scope_chart = [
        {"label": "Atmos Power", "value": pct(atmos), "colour": "#1B4F8F",
         "extra": f"{len(atmos)} activities"},
        {"label": "Client", "value": pct(client), "colour": "#D89A16",
         "extra": f"{len(client)} activities"},
    ]
    return render_template("timeline.html", rows=rows, project=project,
                           summary=summary, scope_chart=scope_chart,
                           statuses=TL_STATUS, scopes=SCOPES,
                           projects=Project.query.order_by(Project.job_no).all(),
                           pid=pid, today=date.today(), f=request.args)


@bp.route("/timeline/save", methods=["POST"])
@login_required
def save_timeline():
    tid = parse_int(request.form.get("id"), 0)
    t = TimelineActivity.query.get(tid) if tid else TimelineActivity()
    t.project_id = parse_int(request.form.get("project_id"))
    if not t.project_id:
        flash("Pick the job this activity belongs to.", "danger")
        return _back("build.timeline")
    t.sn = parse_int(request.form.get("sn"), 1)
    t.activity = request.form.get("activity")
    t.scope = request.form.get("scope") or "Atmos Power"
    t.planned_start = parse_date(request.form.get("planned_start"))
    t.planned_end = parse_date(request.form.get("planned_end"))
    t.actual_end = parse_date(request.form.get("actual_end"))
    t.progress = max(0, min(100, parse_int(request.form.get("progress"), 0)))
    t.status = request.form.get("status") or "Pending"
    if t.progress >= 100:
        t.status, t.progress = "Completed", 100
        t.actual_end = t.actual_end or date.today()
    t.remarks = request.form.get("remarks")
    if not tid:
        db.session.add(t)
    db.session.commit()
    flash("Timeline activity saved.", "success")
    return _back("build.timeline", project_id=t.project_id)


@bp.route("/timeline/<int:tid>/delete", methods=["POST"])
@login_required
def delete_timeline(tid):
    t = TimelineActivity.query.get_or_404(tid)
    pid = t.project_id
    db.session.delete(t)
    db.session.commit()
    flash("Timeline activity removed.", "success")
    return _back("build.timeline", project_id=pid)


@bp.route("/timeline/export.csv")
@login_required
def export_timeline():
    pid = parse_int(request.args.get("project_id"), 0)
    q = TimelineActivity.query
    if pid:
        q = q.filter(TimelineActivity.project_id == pid)
    rows = q.order_by(TimelineActivity.project_id, TimelineActivity.sn).all()
    headers = ["Job No", "Client", "SN", "Activity", "Scope", "Planned Start",
               "Planned End", "Actual End", "Progress %", "Status", "Remarks"]
    data = [[r.project.job_no if r.project else "", r.project.client_name if r.project else "",
             r.sn, r.activity, r.scope, val(r, "planned_start", ""),
             val(r, "planned_end", ""), val(r, "actual_end", ""),
             r.progress, r.status, r.remarks] for r in rows]
    return csv_response("atmos_project_timeline.csv", headers, data)
