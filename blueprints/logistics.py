from collections import defaultdict
from datetime import date

from flask import Blueprint, render_template, request, redirect, url_for, flash

from models import db, Consignment, Project, log_activity
from utils import (login_required, admin_required, current_user, parse_date,
                   parse_float, parse_int, csv_response, val)

bp = Blueprint("logistics", __name__, url_prefix="/logistics")

STATUSES = ["Planned", "In Transit", "Delivered", "Delayed", "Cancelled"]


def _filtered():
    q = Consignment.query
    status = request.args.get("status", "")
    pid = parse_int(request.args.get("project_id"), 0)
    search = (request.args.get("q") or "").strip()
    if status:
        q = q.filter(Consignment.status == status)
    if pid:
        q = q.filter(Consignment.project_id == pid)
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(Consignment.lr_no.ilike(like),
                            Consignment.vehicle_no.ilike(like),
                            Consignment.transporter.ilike(like),
                            Consignment.to_location.ilike(like),
                            Consignment.description.ilike(like)))
    return q.order_by(Consignment.dispatch_date.desc()).all()


@bp.route("/")
@login_required
def index():
    rows = _filtered()
    all_c = Consignment.query.all()
    summary = {
        "count": len(rows),
        "in_transit": len([c for c in all_c if c.status == "In Transit"]),
        "delivered": len([c for c in all_c if c.status == "Delivered"]),
        "delayed": len([c for c in all_c if c.status == "Delayed"]),
        "tonnage": round(sum(c.gross_weight or 0 for c in all_c), 2),
    }
    by_status = defaultdict(int)
    for c in all_c:
        by_status[c.status] += 1
    status_chart = [{"label": k, "value": v} for k, v in by_status.items()]

    load_by_project = defaultdict(float)
    for c in all_c:
        if c.project:
            load_by_project[c.project.job_no] += c.gross_weight or 0
    load_chart = [{"label": k, "value": round(v, 2)} for k, v in
                     sorted(load_by_project.items(), key=lambda x: -x[1])[:8]]

    on_time = [c for c in all_c if c.status == "Delivered" and c.delivered_date
               and c.expected_date and c.delivered_date <= c.expected_date]
    delivered = [c for c in all_c if c.status == "Delivered"]
    summary["on_time_pct"] = round(len(on_time) / len(delivered) * 100, 1) if delivered else 0

    return render_template("logistics.html", consignments=rows, summary=summary,
                           status_chart=status_chart, load_chart=load_chart,
                           statuses=STATUSES,
                           projects=Project.query.order_by(Project.job_no).all(),
                           f=request.args)


@bp.route("/save", methods=["POST"])
@login_required
def save():
    cid = parse_int(request.form.get("id"), 0)
    c = Consignment.query.get(cid) if cid else Consignment()
    lr = (request.form.get("lr_no") or "").strip()
    clash = Consignment.query.filter(Consignment.lr_no == lr,
                                     Consignment.id != cid).first()
    if clash:
        flash(f"LR number {lr} is already recorded.", "danger")
        return redirect(url_for("logistics.index"))
    c.lr_no = lr
    c.project_id = parse_int(request.form.get("project_id")) or None
    c.description = request.form.get("description")
    c.transporter = request.form.get("transporter")
    c.vehicle_no = request.form.get("vehicle_no")
    c.driver_name = request.form.get("driver_name")
    c.driver_phone = request.form.get("driver_phone")
    c.from_location = request.form.get("from_location") or "Atmos Power Works, Ahmedabad"
    c.to_location = request.form.get("to_location")
    c.dispatch_date = parse_date(request.form.get("dispatch_date"))
    c.expected_date = parse_date(request.form.get("expected_date"))
    c.delivered_date = parse_date(request.form.get("delivered_date"))
    c.gross_weight = parse_float(request.form.get("gross_weight"))
    c.packages = parse_int(request.form.get("packages"), 1)
    c.eway_bill = request.form.get("eway_bill")
    c.status = request.form.get("status") or "Planned"
    c.remarks = request.form.get("remarks")
    if c.delivered_date and c.status not in ("Delivered", "Cancelled"):
        c.status = "Delivered"
    if not cid:
        db.session.add(c)
    log_activity(current_user(), "Logistics",
                 f"{'Updated' if cid else 'Created'} consignment {c.lr_no}",
                 request.remote_addr)
    db.session.commit()
    flash(f"Consignment {c.lr_no} saved.", "success")
    return redirect(url_for("logistics.index"))


@bp.route("/<int:cid>/deliver", methods=["POST"])
@login_required
def mark_delivered(cid):
    c = Consignment.query.get_or_404(cid)
    c.delivered_date = parse_date(request.form.get("delivered_date")) or date.today()
    c.status = "Delivered"
    db.session.commit()
    flash(f"{c.lr_no} marked delivered.", "success")
    return redirect(request.referrer or url_for("logistics.index"))


@bp.route("/<int:cid>/delete", methods=["POST"])
@admin_required
def delete(cid):
    c = Consignment.query.get_or_404(cid)
    db.session.delete(c)
    db.session.commit()
    flash("Consignment record deleted.", "success")
    return redirect(url_for("logistics.index"))


@bp.route("/export.csv")
@login_required
def export_csv():
    rows = _filtered()
    headers = ["LR No", "Job No", "Client", "Description", "Transporter",
               "Vehicle No", "Driver", "Driver Phone", "From", "To",
               "Dispatch Date", "Expected Date", "Delivered Date",
               "Gross Weight (MT)", "Packages",
               "E-Way Bill", "Status"]
    data = [[c.lr_no, c.project.job_no if c.project else "",
             c.project.client_name if c.project else "", c.description,
             c.transporter, c.vehicle_no, c.driver_name, c.driver_phone,
             c.from_location, c.to_location, val(c, "dispatch_date", ""),
             val(c, "expected_date", ""), val(c, "delivered_date", ""),
             c.gross_weight, c.packages, c.eway_bill, c.status]
            for c in rows]
    return csv_response("atmos_logistics.csv", headers, data)
