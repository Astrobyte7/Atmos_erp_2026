from collections import defaultdict
from datetime import date

from flask import Blueprint, render_template, request, redirect, url_for, flash

from models import (db, Vendor, PurchaseOrder, Enquiry, Project, User, log_activity)
from utils import (login_required, admin_required, current_user, parse_date,
                   parse_float, parse_int, csv_response, val)

bp = Blueprint("procurement", __name__, url_prefix="/procurement")

PO_STATUS = ["Draft", "Released", "Partially Received", "Received", "Cancelled"]
STAGES = ["Enquiry", "Offer Submitted", "Negotiation", "Won", "Lost"]


@bp.route("/")
@login_required
def index():
    q = PurchaseOrder.query
    status = request.args.get("status", "")
    vid = parse_int(request.args.get("vendor_id"), 0)
    search = (request.args.get("q") or "").strip()
    if status:
        q = q.filter(PurchaseOrder.status == status)
    if vid:
        q = q.filter(PurchaseOrder.vendor_id == vid)
    if search:
        q = q.filter(db.or_(PurchaseOrder.po_no.ilike(f"%{search}%"),
                            PurchaseOrder.description.ilike(f"%{search}%")))
    pos = q.order_by(PurchaseOrder.po_date.desc()).all()

    all_pos = PurchaseOrder.query.all()
    summary = {
        "count": len(pos),
        "open": len([p for p in all_pos if p.status in ("Released", "Partially Received")]),
        "overdue": len([p for p in all_pos
                        if p.delivery_date and p.delivery_date < date.today()
                        and p.status not in ("Received", "Cancelled")]),
        "vendors": Vendor.query.count(),
    }
    by_status = defaultdict(float)
    for p in all_pos:
        by_status[p.status] += 1
    status_chart = [{"label": k, "value": v} for k, v in by_status.items()]

    return render_template("procurement.html", pos=pos, summary=summary,
                           status_chart=status_chart, po_status=PO_STATUS,
                           vendors=Vendor.query.order_by(Vendor.name).all(),
                           projects=Project.query.order_by(Project.job_no).all(),
                           f=request.args)


@bp.route("/po/save", methods=["POST"])
@login_required
def save_po():
    pid = parse_int(request.form.get("id"), 0)
    po = PurchaseOrder.query.get(pid) if pid else PurchaseOrder(raised_by=current_user().id)
    po_no = (request.form.get("po_no") or "").strip()
    clash = PurchaseOrder.query.filter(PurchaseOrder.po_no == po_no,
                                       PurchaseOrder.id != pid).first()
    if clash:
        flash(f"PO number {po_no} already exists.", "danger")
        return redirect(url_for("procurement.index"))
    po.po_no = po_no
    po.vendor_id = parse_int(request.form.get("vendor_id")) or None
    po.project_id = parse_int(request.form.get("project_id")) or None
    po.description = request.form.get("description")
    po.po_date = parse_date(request.form.get("po_date")) or date.today()
    po.delivery_date = parse_date(request.form.get("delivery_date"))
    po.status = request.form.get("status") or "Draft"
    if not pid:
        db.session.add(po)
    log_activity(current_user(), "Procurement",
                 f"{'Updated' if pid else 'Raised'} PO {po.po_no}", request.remote_addr)
    db.session.commit()
    flash(f"Purchase order {po.po_no} saved.", "success")
    return redirect(url_for("procurement.index"))


@bp.route("/po/<int:pid>/delete", methods=["POST"])
@admin_required
def delete_po(pid):
    po = PurchaseOrder.query.get_or_404(pid)
    db.session.delete(po)
    db.session.commit()
    flash("Purchase order deleted.", "success")
    return redirect(url_for("procurement.index"))


# ---------------- Vendors ----------------
@bp.route("/vendors")
@login_required
def vendors():
    search = (request.args.get("q") or "").strip()
    q = Vendor.query
    if search:
        q = q.filter(db.or_(Vendor.name.ilike(f"%{search}%"),
                            Vendor.category.ilike(f"%{search}%"),
                            Vendor.city.ilike(f"%{search}%")))
    rows = q.order_by(Vendor.name).all()
    spend = defaultdict(int)
    for po in PurchaseOrder.query.all():
        if po.vendor_id:
            spend[po.vendor_id] += 1
    return render_template("vendors.html", vendors=rows, spend=spend, f=request.args)


@bp.route("/vendors/save", methods=["POST"])
@login_required
def save_vendor():
    vid = parse_int(request.form.get("id"), 0)
    v = Vendor.query.get(vid) if vid else Vendor()
    v.name = request.form.get("name")
    v.category = request.form.get("category")
    v.contact_person = request.form.get("contact_person")
    v.email = request.form.get("email")
    v.phone = request.form.get("phone")
    v.city = request.form.get("city")
    v.gstin = request.form.get("gstin")
    v.rating = parse_int(request.form.get("rating"), 4)
    v.is_approved = request.form.get("is_approved") == "on"
    if not vid:
        db.session.add(v)
    db.session.commit()
    flash("Vendor saved.", "success")
    return redirect(url_for("procurement.vendors"))


@bp.route("/vendors/<int:vid>/delete", methods=["POST"])
@admin_required
def delete_vendor(vid):
    v = Vendor.query.get_or_404(vid)
    db.session.delete(v)
    db.session.commit()
    flash("Vendor removed.", "success")
    return redirect(url_for("procurement.vendors"))


# ---------------- Sales pipeline ----------------
@bp.route("/enquiries")
@login_required
def enquiries():
    stage = request.args.get("stage", "")
    q = Enquiry.query
    if stage:
        q = q.filter(Enquiry.stage == stage)
    rows = q.order_by(Enquiry.enquiry_date.desc()).all()
    all_e = Enquiry.query.all()

    funnel = [{"label": s,
               "value": len([e for e in all_e if e.stage == s]),
               "extra": "enquiries"}
              for s in STAGES]
    summary = {
        "open": len([e for e in all_e if e.stage not in ("Won", "Lost")]),
        "won": len([e for e in all_e if e.stage == "Won"]),
        "hit_rate": round(len([e for e in all_e if e.stage == "Won"]) /
                          max(len([e for e in all_e if e.stage in ("Won", "Lost")]), 1) * 100, 1),
        "followups": len([e for e in all_e if e.next_followup and
                          e.next_followup <= date.today()]),
    }
    return render_template("enquiries.html", enquiries=rows, funnel=funnel,
                           summary=summary, stages=STAGES,
                           users=User.query.order_by(User.full_name).all(),
                           f=request.args)


@bp.route("/enquiries/save", methods=["POST"])
@login_required
def save_enquiry():
    eid = parse_int(request.form.get("id"), 0)
    e = Enquiry.query.get(eid) if eid else Enquiry(owner_id=current_user().id)
    e.company = request.form.get("company")
    e.contact_person = request.form.get("contact_person")
    e.phone = request.form.get("phone")
    e.email = request.form.get("email")
    e.category = request.form.get("category") or "CBG"
    e.requirement = request.form.get("requirement")
    e.stage = request.form.get("stage") or "Enquiry"
    e.source = request.form.get("source")
    e.owner_id = parse_int(request.form.get("owner_id")) or e.owner_id
    e.enquiry_date = parse_date(request.form.get("enquiry_date")) or date.today()
    e.next_followup = parse_date(request.form.get("next_followup"))
    e.remarks = request.form.get("remarks")
    if not eid:
        db.session.add(e)
    db.session.commit()
    flash("Enquiry saved.", "success")
    return redirect(url_for("procurement.enquiries"))


@bp.route("/enquiries/<int:eid>/delete", methods=["POST"])
@login_required
def delete_enquiry(eid):
    e = Enquiry.query.get_or_404(eid)
    db.session.delete(e)
    db.session.commit()
    flash("Enquiry removed.", "success")
    return redirect(url_for("procurement.enquiries"))


# ---------------- Exports ----------------
@bp.route("/export.csv")
@login_required
def export_csv():
    rows = PurchaseOrder.query.order_by(PurchaseOrder.po_date.desc()).all()
    headers = ["PO No", "Date", "Vendor", "Job No", "Client", "Description",
               "Delivery Date", "Status"]
    data = [[p.po_no, val(p, "po_date", ""), p.vendor.name if p.vendor else "",
             p.project.job_no if p.project else "",
             p.project.client_name if p.project else "", p.description,
             val(p, "delivery_date", ""), p.status] for p in rows]
    return csv_response("atmos_purchase_orders.csv", headers, data)


@bp.route("/vendors/export.csv")
@login_required
def export_vendors():
    rows = Vendor.query.order_by(Vendor.name).all()
    headers = ["Vendor", "Category", "Contact Person", "Email", "Phone",
               "City", "GSTIN", "Rating", "Approved"]
    data = [[v.name, v.category, v.contact_person, v.email, v.phone, v.city,
             v.gstin, v.rating, "Yes" if v.is_approved else "No"] for v in rows]
    return csv_response("atmos_vendors.csv", headers, data)


@bp.route("/enquiries/export.csv")
@login_required
def export_enquiries():
    rows = Enquiry.query.order_by(Enquiry.enquiry_date.desc()).all()
    headers = ["Company", "Contact", "Phone", "Email", "Category", "Requirement",
               "Stage", "Source", "Owner",
               "Enquiry Date", "Next Follow-up"]
    data = [[e.company, e.contact_person, e.phone, e.email, e.category,
             e.requirement, e.stage, e.source,
             e.owner.full_name if e.owner else "", val(e, "enquiry_date", ""),
             val(e, "next_followup", "")] for e in rows]
    return csv_response("atmos_sales_pipeline.csv", headers, data)
