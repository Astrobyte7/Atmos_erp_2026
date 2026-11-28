from datetime import date

from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, jsonify)

from models import (db, Project, Milestone, Task, Document, User, Site,
                    CivilWork, Equipment, TimelineActivity,
                    Consignment, StockMove, Meeting, log_activity, Client)
from utils import (login_required, admin_required, current_user, parse_date,
                   parse_float, parse_int, csv_response, val)

bp = Blueprint("projects", __name__, url_prefix="/projects")
tasks_bp = Blueprint("tasks", __name__, url_prefix="/tasks")
documents_bp = Blueprint("documents", __name__, url_prefix="/documents")

STATUSES = ["Planning", "In Progress", "On Hold", "Completed", "Cancelled"]
STAGES = ["Engineering", "Procurement", "Manufacturing", "Dispatch",
          "Erection", "Commissioning", "Handover"]
CATEGORIES = ["CBG", "BGU", "N2", "O2"]


def _filtered_projects():
    q = Project.query
    cat = request.args.get("category", "")
    status = request.args.get("status", "")
    health = request.args.get("health", "")
    search = (request.args.get("q") or "").strip()
    if cat:
        q = q.filter(Project.category == cat)
    if status:
        q = q.filter(Project.status == status)
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(Project.client_name.ilike(like),
                            Project.job_no.ilike(like),
                            Project.scope.ilike(like),
                            Project.site_location.ilike(like)))
    rows = q.order_by(Project.job_no).all()
    if health:
        rows = [p for p in rows if p.health == health]
    return rows


@bp.route("/")
@login_required
def index():
    rows = _filtered_projects()
    managers = User.query.filter(User.is_active.is_(True)).order_by(User.full_name).all()
    summary = {
        "count": len(rows),
        "active": len([p for p in rows if p.status == "In Progress"]),
        "completed": len([p for p in rows if p.status == "Completed"]),
        "avg_progress": round(sum(p.progress or 0 for p in rows) / len(rows), 1) if rows else 0,
        "critical": len([p for p in rows if p.health == "Critical"]),
        "due_soon": len([p for p in rows if p.days_left is not None
                         and 0 <= p.days_left <= 60 and p.status != "Completed"]),
    }
    return render_template("projects.html", projects=rows, summary=summary,
                           managers=managers, statuses=STATUSES,
                           categories=CATEGORIES, stages=STAGES,
                           f=request.args)


@bp.route("/<int:pid>")
@login_required
def detail(pid):
    p = Project.query.get_or_404(pid)
    milestones = (Milestone.query.filter_by(project_id=pid)
                  .order_by(Milestone.planned_date).all())
    tasks = Task.query.filter_by(project_id=pid).order_by(Task.due_date).all()
    docs = Document.query.filter_by(project_id=pid).order_by(Document.issued_on.desc()).all()
    site = Site.query.filter_by(project_id=pid).first()
    shipments = (Consignment.query.filter_by(project_id=pid)
                 .order_by(Consignment.dispatch_date.desc()).all())
    issues = (StockMove.query.filter_by(project_id=pid)
              .order_by(StockMove.move_date.desc()).limit(15).all())
    meetings = (Meeting.query.filter_by(project_id=pid)
                .order_by(Meeting.meeting_date.desc()).limit(8).all())
    material_qty = round(sum((m.quantity or 0)
                             for m in StockMove.query.filter_by(project_id=pid).all()
                             if m.move_type == "OUT" and m.item), 2)
    managers = User.query.filter(User.is_active.is_(True)).order_by(User.full_name).all()

    civil = (CivilWork.query.filter_by(project_id=pid)
             .order_by(CivilWork.structure, CivilWork.sn).all())
    equipment = Equipment.query.filter_by(project_id=pid).order_by(Equipment.sn).all()
    timeline = (TimelineActivity.query.filter_by(project_id=pid)
                .order_by(TimelineActivity.sn).all())
    build = {
        "civil_pct": round(sum(c.progress or 0 for c in civil) / len(civil)) if civil else 0,
        "civil_done": len([c for c in civil if c.status == "Completed"]),
        "equip_installed": len([e for e in equipment if e.status == "Installed"]),
        "tl_pct": round(sum(t.progress or 0 for t in timeline) / len(timeline)) if timeline else 0,
        "tl_delayed": len([t for t in timeline if t.is_delayed]),
    }
    return render_template("project_detail.html", p=p, milestones=milestones,
                           tasks=tasks, docs=docs, site=site, shipments=shipments,
                           issues=issues, meetings=meetings, managers=managers,
                           statuses=STATUSES, stages=STAGES, categories=CATEGORIES,
                           material_qty=material_qty, civil=civil,
                           equipment=equipment, timeline=timeline, build=build)


@bp.route("/save", methods=["POST"])
@login_required
def save():
    pid = parse_int(request.form.get("id"), 0)
    p = Project.query.get(pid) if pid else Project()

    job_no = (request.form.get("job_no") or "").strip()
    if not job_no:
        flash("Job number is required.", "danger")
        return redirect(request.referrer or url_for("projects.index"))
    clash = Project.query.filter(Project.job_no == job_no, Project.id != pid).first()
    if clash:
        flash(f"Job number {job_no} already belongs to {clash.client_name}.", "danger")
        return redirect(request.referrer or url_for("projects.index"))

    p.job_no = job_no
    p.category = request.form.get("category") or "CBG"
    p.client_name = (request.form.get("client_name") or "").strip()
    p.scope = request.form.get("scope")
    p.capacity = request.form.get("capacity")
    p.status = request.form.get("status") or "In Progress"
    p.stage = request.form.get("stage") or "Engineering"
    p.progress = max(0, min(100, parse_int(request.form.get("progress"))))
    p.priority = request.form.get("priority") or "Medium"
    p.po_date = parse_date(request.form.get("po_date"))
    p.start_date = parse_date(request.form.get("start_date"))
    p.target_date = parse_date(request.form.get("target_date"))
    p.site_location = request.form.get("site_location")
    p.state = request.form.get("state")
    p.manager_id = parse_int(request.form.get("manager_id")) or None
    p.remarks = request.form.get("remarks")

    if not pid:
        if not Client.query.filter_by(name=p.client_name).first():
            db.session.add(Client(name=p.client_name, city=p.site_location,
                                  state=p.state, segment=p.category))
        db.session.add(p)
    log_activity(current_user(), "Projects",
                 f"{'Updated' if pid else 'Created'} job {p.job_no} - {p.client_name}",
                 request.remote_addr)
    db.session.commit()
    flash(f"Job {p.job_no} saved.", "success")
    return redirect(url_for("projects.detail", pid=p.id))


@bp.route("/<int:pid>/delete", methods=["POST"])
@admin_required
def delete(pid):
    p = Project.query.get_or_404(pid)
    log_activity(current_user(), "Projects", f"Deleted job {p.job_no}", request.remote_addr)
    db.session.delete(p)
    db.session.commit()
    flash(f"Job {p.job_no} deleted.", "success")
    return redirect(url_for("projects.index"))


# ---------------- Milestones ----------------
def _recalc_progress(pid):
    """Weighted progress: completed milestones full, in-progress at half."""
    p = Project.query.get(pid)
    ms = Milestone.query.filter_by(project_id=pid).all()
    total_w = sum(x.weightage or 0 for x in ms)
    if p and total_w:
        done = sum((x.weightage or 0) for x in ms if x.status == "Completed")
        running = sum((x.weightage or 0) * 0.5 for x in ms if x.status == "In Progress")
        p.progress = int(round((done + running) / total_w * 100))
    return p


@bp.route("/<int:pid>/milestone", methods=["POST"])
@login_required
def save_milestone(pid):
    mid = parse_int(request.form.get("milestone_id"), 0)
    m = Milestone.query.get(mid) if mid else Milestone(project_id=pid)
    m.name = request.form.get("name")
    m.weightage = parse_int(request.form.get("weightage"), 10)
    m.planned_date = parse_date(request.form.get("planned_date"))
    m.actual_date = parse_date(request.form.get("actual_date"))
    m.status = request.form.get("status") or "Pending"
    m.remarks = request.form.get("remarks")
    if not mid:
        db.session.add(m)
    db.session.commit()

    _recalc_progress(pid)
    db.session.commit()
    flash("Milestone saved and job progress recalculated.", "success")
    return redirect(url_for("projects.detail", pid=pid) + "#milestones")


@bp.route("/milestone/<int:mid>/delete", methods=["POST"])
@login_required
def delete_milestone(mid):
    m = Milestone.query.get_or_404(mid)
    pid = m.project_id
    db.session.delete(m)
    db.session.commit()
    flash("Milestone removed.", "success")
    return redirect(url_for("projects.detail", pid=pid) + "#milestones")


# ---------------- Exports ----------------
@bp.route("/export.csv")
@login_required
def export_csv():
    rows = _filtered_projects()
    headers = ["Job No", "Category", "Client", "Scope", "Capacity",
               "Status", "Stage", "Progress %", "Health", "Priority",
               "PO Date", "Start Date", "Target Date", "Site", "State",
               "Project Manager", "Days Left"]
    data = [[p.job_no, p.category, p.client_name, p.scope, p.capacity,
             p.status, p.stage,
             p.progress, p.health, p.priority, val(p, "po_date", ""),
             val(p, "start_date", ""), val(p, "target_date", ""),
             p.site_location, p.state,
             p.manager.full_name if p.manager else "", p.days_left]
            for p in rows]
    return csv_response("atmos_projects.csv", headers, data)


@bp.route("/<int:pid>/milestones.csv")
@login_required
def export_milestones(pid):
    p = Project.query.get_or_404(pid)
    ms = Milestone.query.filter_by(project_id=pid).order_by(Milestone.planned_date).all()
    headers = ["Job No", "Milestone", "Weightage %", "Planned", "Actual", "Status", "Remarks"]
    data = [[p.job_no, m.name, m.weightage, val(m, "planned_date", ""),
             val(m, "actual_date", ""), m.status, m.remarks] for m in ms]
    return csv_response(f"milestones_{p.job_no}.csv", headers, data)



# --------------------------------------------------------------------------
# Board view + inline quick updates
# --------------------------------------------------------------------------
@bp.route("/board")
@login_required
def board():
    """Jobs grouped by execution stage, so the whole order book reads at a glance."""
    rows = _filtered_projects()
    columns = []
    for stage in STAGES:
        jobs = [p for p in rows if p.stage == stage and p.status != "Completed"]
        columns.append({
            "stage": stage,
            "jobs": sorted(jobs, key=lambda x: (x.days_left if x.days_left is not None
                                                else 9999)),
            "at_risk": len([p for p in jobs if p.health in ("At Risk", "Critical")]),
        })
    done = [p for p in rows if p.status == "Completed"]
    return render_template("project_board.html", columns=columns, done=done,
                           stages=STAGES, categories=CATEGORIES,
                           statuses=STATUSES, total=len(rows), f=request.args)


@bp.route("/<int:pid>/quick", methods=["POST"])
@login_required
def quick_update(pid):
    """Inline edits from the board and the register - one field at a time."""
    p = Project.query.get_or_404(pid)
    field = request.form.get("field")
    value = request.form.get("value")
    label = None

    if field == "stage" and value in STAGES:
        p.stage = value
        label = f"stage set to {value}"
    elif field == "status" and value in STATUSES:
        p.status = value
        if value == "Completed":
            p.progress = 100
        label = f"status set to {value}"
    elif field == "progress":
        p.progress = max(0, min(100, parse_int(value, p.progress or 0)))
        label = f"progress set to {p.progress}%"
    elif field == "priority" and value in ("High", "Medium", "Low"):
        p.priority = value
        label = f"priority set to {value}"
    else:
        return jsonify({"ok": False, "error": "Unknown field"}), 400

    log_activity(current_user(), "Projects", f"{p.job_no}: {label}",
                 request.remote_addr)
    db.session.commit()
    return jsonify({"ok": True, "message": f"{p.job_no} — {label}",
                    "progress": p.progress, "health": p.health,
                    "stage": p.stage, "status": p.status})


@bp.route("/milestone/<int:mid>/toggle", methods=["POST"])
@login_required
def toggle_milestone(mid):
    """Tick a milestone off (or back on) and re-weight the job's progress."""
    ms = Milestone.query.get_or_404(mid)
    if ms.status == "Completed":
        ms.status, ms.actual_date = "In Progress", None
    else:
        ms.status, ms.actual_date = "Completed", date.today()
    _recalc_progress(ms.project_id)
    p = Project.query.get(ms.project_id)
    log_activity(current_user(), "Projects",
                 f"{p.job_no}: milestone '{ms.name}' marked {ms.status}",
                 request.remote_addr)
    db.session.commit()
    return jsonify({"ok": True, "status": ms.status, "progress": p.progress,
                    "health": p.health,
                    "message": f"{ms.name} — {ms.status.lower()}"})


# ==========================================================================
# Tasks
# ==========================================================================
@tasks_bp.route("/")
@login_required
def index():
    u = current_user()
    scope = request.args.get("scope", "all" if u.is_admin else "mine")
    status = request.args.get("status", "")
    q = Task.query
    if scope == "mine":
        q = q.filter(Task.assigned_to == u.id)
    if status:
        q = q.filter(Task.status == status)
    rows = q.order_by(Task.status, Task.due_date).all()
    board = {s: [t for t in rows if t.status == s]
             for s in ["Open", "In Progress", "On Hold", "Completed"]}
    return render_template("tasks.html", tasks=rows, board=board,
                           users=User.query.order_by(User.full_name).all(),
                           projects=Project.query.order_by(Project.job_no).all(),
                           scope=scope, f=request.args)


@tasks_bp.route("/save", methods=["POST"])
@login_required
def save():
    tid = parse_int(request.form.get("id"), 0)
    t = Task.query.get(tid) if tid else Task(created_by=current_user().id)
    t.title = request.form.get("title")
    t.description = request.form.get("description")
    t.project_id = parse_int(request.form.get("project_id")) or None
    t.assigned_to = parse_int(request.form.get("assigned_to")) or None
    t.due_date = parse_date(request.form.get("due_date"))
    t.priority = request.form.get("priority") or "Medium"
    t.status = request.form.get("status") or "Open"
    if not tid:
        db.session.add(t)
    db.session.commit()
    flash("Task saved.", "success")
    return redirect(request.referrer or url_for("tasks.index"))


@tasks_bp.route("/<int:tid>/status/<string:new_status>", methods=["POST"])
@login_required
def set_status(tid, new_status):
    t = Task.query.get_or_404(tid)
    t.status = new_status
    db.session.commit()
    return jsonify({"ok": True, "status": new_status})


@tasks_bp.route("/<int:tid>/delete", methods=["POST"])
@login_required
def delete(tid):
    t = Task.query.get_or_404(tid)
    db.session.delete(t)
    db.session.commit()
    flash("Task deleted.", "success")
    return redirect(request.referrer or url_for("tasks.index"))


@tasks_bp.route("/export.csv")
@login_required
def export_csv():
    rows = Task.query.order_by(Task.due_date).all()
    headers = ["Title", "Job No", "Client", "Assigned To", "Due Date",
               "Priority", "Status", "Overdue"]
    data = [[t.title, t.project.job_no if t.project else "",
             t.project.client_name if t.project else "",
             t.owner.full_name if t.owner else "", val(t, "due_date", ""),
             t.priority, t.status, "Yes" if t.is_overdue else "No"] for t in rows]
    return csv_response("atmos_tasks.csv", headers, data)


# ==========================================================================
# Documents
# ==========================================================================
@documents_bp.route("/")
@login_required
def index():
    q = Document.query
    cat = request.args.get("category", "")
    pid = parse_int(request.args.get("project_id"), 0)
    search = (request.args.get("q") or "").strip()
    if cat:
        q = q.filter(Document.category == cat)
    if pid:
        q = q.filter(Document.project_id == pid)
    if search:
        q = q.filter(db.or_(Document.title.ilike(f"%{search}%"),
                            Document.doc_no.ilike(f"%{search}%")))
    rows = q.order_by(Document.issued_on.desc()).all()
    cats = sorted({d.category for d in Document.query.all() if d.category})
    return render_template("documents.html", docs=rows, cats=cats,
                           projects=Project.query.order_by(Project.job_no).all(),
                           f=request.args)


@documents_bp.route("/save", methods=["POST"])
@login_required
def save():
    did = parse_int(request.form.get("id"), 0)
    d_ = Document.query.get(did) if did else Document(uploaded_by=current_user().id)
    d_.doc_no = request.form.get("doc_no")
    d_.title = request.form.get("title")
    d_.category = request.form.get("category")
    d_.project_id = parse_int(request.form.get("project_id")) or None
    d_.revision = request.form.get("revision") or "R0"
    d_.status = request.form.get("status") or "For Approval"
    d_.issued_on = parse_date(request.form.get("issued_on")) or date.today()
    d_.file_name = request.form.get("file_name")
    if not did:
        db.session.add(d_)
    db.session.commit()
    flash("Document record saved.", "success")
    return redirect(request.referrer or url_for("documents.index"))


@documents_bp.route("/<int:did>/delete", methods=["POST"])
@login_required
def delete(did):
    d_ = Document.query.get_or_404(did)
    db.session.delete(d_)
    db.session.commit()
    flash("Document record deleted.", "success")
    return redirect(request.referrer or url_for("documents.index"))


@documents_bp.route("/export.csv")
@login_required
def export_csv():
    rows = Document.query.order_by(Document.issued_on.desc()).all()
    headers = ["Doc No", "Title", "Category", "Job No", "Client",
               "Revision", "Status", "Issued On", "File"]
    data = [[d_.doc_no, d_.title, d_.category,
             d_.project.job_no if d_.project else "",
             d_.project.client_name if d_.project else "",
             d_.revision, d_.status, val(d_, "issued_on", ""), d_.file_name]
            for d_ in rows]
    return csv_response("atmos_documents.csv", headers, data)
