from collections import defaultdict
from datetime import date, timedelta

from flask import Blueprint, render_template, request, redirect, url_for, flash

from models import db, Asset, AssetLog, User, Project, log_activity
from utils import (login_required, admin_required, current_user, parse_date,
                   parse_float, parse_int, csv_response, val)

bp = Blueprint("assets", __name__, url_prefix="/assets")

STATUSES = ["In Use", "Idle", "Under Maintenance", "Scrapped", "Sold"]
CONDITIONS = ["Excellent", "Good", "Fair", "Poor"]
LOG_TYPES = ["Preventive Maintenance", "Breakdown Repair", "Calibration",
             "Inspection", "Overhaul"]


def _filtered():
    q = Asset.query
    cat = request.args.get("category", "")
    status = request.args.get("status", "")
    search = (request.args.get("q") or "").strip()
    if cat:
        q = q.filter(Asset.category == cat)
    if status:
        q = q.filter(Asset.status == status)
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(Asset.name.ilike(like), Asset.asset_code.ilike(like),
                            Asset.make_model.ilike(like), Asset.location.ilike(like),
                            Asset.serial_no.ilike(like)))
    return q.order_by(Asset.asset_code).all()


@bp.route("/")
@login_required
def index():
    rows = _filtered()
    all_a = Asset.query.all()
    cats = sorted({a.category for a in all_a if a.category})
    today = date.today()

    summary = {
        "count": len(rows),
        "in_use": len([a for a in all_a if a.status == "In Use"]),
        "maintenance": len([a for a in all_a if a.status == "Under Maintenance"]),
        "service_due": len([a for a in all_a if a.next_service
                            and a.next_service <= today + timedelta(days=15)]),
        "warranty_live": len([a for a in all_a if a.warranty_upto and a.warranty_upto >= today]),
    }
    by_cat = defaultdict(int)
    for a in all_a:
        by_cat[a.category] += 1
    cat_chart = [{"label": k, "value": v}
                 for k, v in sorted(by_cat.items(), key=lambda x: -x[1])]

    by_status = defaultdict(int)
    for a in all_a:
        by_status[a.status] += 1
    status_chart = [{"label": k, "value": v} for k, v in by_status.items()]

    return render_template("assets.html", assets=rows, summary=summary,
                           cats=cats, cat_chart=cat_chart, status_chart=status_chart,
                           statuses=STATUSES, conditions=CONDITIONS,
                           users=User.query.order_by(User.full_name).all(),
                           projects=Project.query.order_by(Project.job_no).all(),
                           f=request.args)


@bp.route("/<int:aid>")
@login_required
def detail(aid):
    a = Asset.query.get_or_404(aid)
    logs = AssetLog.query.filter_by(asset_id=aid).order_by(AssetLog.log_date.desc()).all()
    # maintenance frequency by type, which is what matters without cost
    by_type = defaultdict(int)
    for l in logs:
        by_type[l.log_type or "Other"] += 1
    spend_chart = [{"label": k, "value": v}
                   for k, v in sorted(by_type.items(), key=lambda x: -x[1])]
    return render_template("asset_detail.html", a=a, logs=logs,
                           spend_chart=spend_chart, log_types=LOG_TYPES,
                           statuses=STATUSES, conditions=CONDITIONS,
                           users=User.query.order_by(User.full_name).all(),
                           projects=Project.query.order_by(Project.job_no).all())


@bp.route("/save", methods=["POST"])
@login_required
def save():
    aid = parse_int(request.form.get("id"), 0)
    a = Asset.query.get(aid) if aid else Asset()
    code = (request.form.get("asset_code") or "").strip()
    clash = Asset.query.filter(Asset.asset_code == code, Asset.id != aid).first()
    if clash:
        flash(f"Asset code {code} already belongs to '{clash.name}'.", "danger")
        return redirect(url_for("assets.index"))
    a.asset_code = code
    a.name = request.form.get("name")
    a.category = request.form.get("category")
    a.make_model = request.form.get("make_model")
    a.serial_no = request.form.get("serial_no")
    a.purchase_date = parse_date(request.form.get("purchase_date"))
    a.useful_life = parse_int(request.form.get("useful_life"), 10)
    a.location = request.form.get("location")
    a.assigned_to = parse_int(request.form.get("assigned_to")) or None
    a.project_id = parse_int(request.form.get("project_id")) or None
    a.status = request.form.get("status") or "In Use"
    a.condition = request.form.get("condition") or "Good"
    a.warranty_upto = parse_date(request.form.get("warranty_upto"))
    a.next_service = parse_date(request.form.get("next_service"))
    a.remarks = request.form.get("remarks")
    if not aid:
        db.session.add(a)
    log_activity(current_user(), "Assets",
                 f"{'Updated' if aid else 'Added'} asset {a.asset_code}", request.remote_addr)
    db.session.commit()
    flash(f"Asset {a.asset_code} saved.", "success")
    return redirect(url_for("assets.detail", aid=a.id))


@bp.route("/<int:aid>/log", methods=["POST"])
@login_required
def save_log(aid):
    l = AssetLog(asset_id=aid)
    l.log_date = parse_date(request.form.get("log_date")) or date.today()
    l.log_type = request.form.get("log_type")
    l.description = request.form.get("description")
    l.done_by = request.form.get("done_by")
    l.next_due = parse_date(request.form.get("next_due"))
    db.session.add(l)
    a = Asset.query.get(aid)
    if l.next_due:
        a.next_service = l.next_due
    db.session.commit()
    flash("Maintenance entry recorded.", "success")
    return redirect(url_for("assets.detail", aid=aid) + "#logs")


@bp.route("/<int:aid>/delete", methods=["POST"])
@admin_required
def delete(aid):
    a = Asset.query.get_or_404(aid)
    db.session.delete(a)
    db.session.commit()
    flash("Asset removed from the register.", "success")
    return redirect(url_for("assets.index"))


@bp.route("/export.csv")
@login_required
def export_csv():
    rows = _filtered()
    headers = ["Asset Code", "Description", "Category", "Make / Model", "Serial No",
               "Purchase Date", "Useful Life (Yrs)", "Location", "Custodian", "Job No",
               "Status", "Condition", "Warranty Upto", "Next Service"]
    data = [[a.asset_code, a.name, a.category, a.make_model, a.serial_no,
             val(a, "purchase_date", ""), a.useful_life, a.location, a.holder.full_name if a.holder else "",
             a.project.job_no if a.project else "", a.status, a.condition,
             val(a, "warranty_upto", ""), val(a, "next_service", "")] for a in rows]
    return csv_response("atmos_asset_register.csv", headers, data)


@bp.route("/maintenance.csv")
@login_required
def export_logs():
    rows = AssetLog.query.order_by(AssetLog.log_date.desc()).all()
    headers = ["Date", "Asset Code", "Asset", "Type", "Description",
               "Done By", "Next Due"]
    data = [[val(l, "log_date", ""), l.asset.asset_code if l.asset else "",
             l.asset.name if l.asset else "", l.log_type, l.description,
             l.done_by, val(l, "next_due", "")] for l in rows]
    return csv_response("atmos_asset_maintenance.csv", headers, data)
