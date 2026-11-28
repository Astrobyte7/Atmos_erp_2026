from collections import defaultdict
from datetime import date, datetime

from flask import Blueprint, render_template, request, redirect, url_for, flash

from models import (db, StoreItem, StockMove, Project, Vendor, User, log_activity)
from utils import (login_required, admin_required, current_user, parse_date,
                   parse_float, parse_int, csv_response, val)

bp = Blueprint("store", __name__, url_prefix="/store")

UOMS = ["Nos", "Kg", "Mtr", "Ltr", "Sqm", "Set", "Roll", "Box"]
ITEM_TYPES = ["Raw Material", "Bought Out", "Consumable", "Capital Item",
              "Spare", "Tool & Tackle", "Safety Item"]
CATEGORIES = ["Membrane & Media", "Mechanical", "Valves", "Instrumentation",
              "Electrical & Panel", "Piping", "Civil", "Consumables", "Safety"]


def _filtered_items():
    q = StoreItem.query
    cat = request.args.get("category", "")
    state = request.args.get("state", "")
    itype = request.args.get("item_type", "")
    search = (request.args.get("q") or "").strip()
    if cat:
        q = q.filter(StoreItem.category == cat)
    if itype:
        q = q.filter(StoreItem.item_type == itype)
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(StoreItem.name.ilike(like),
                            StoreItem.item_code.ilike(like),
                            StoreItem.rack_location.ilike(like)))
    rows = q.order_by(StoreItem.category, StoreItem.name).all()
    if state:
        rows = [i for i in rows if i.stock_state == state]
    return rows


@bp.route("/")
@login_required
def index():
    rows = _filtered_items()
    all_items = StoreItem.query.all()
    cats = sorted({i.category for i in all_items if i.category})

    by_cat = defaultdict(float)
    for i in all_items:
        by_cat[i.category] += 1
    cat_chart = [{"label": k, "value": v}
                 for k, v in sorted(by_cat.items(), key=lambda x: -x[1])]

    summary = {
        "item_count": len(rows),
        "low": len([i for i in all_items if i.stock_state == "Low Stock"]),
        "out": len([i for i in all_items if i.stock_state == "Out of Stock"]),
        "categories": len(cats),
        "heavy_use": len([i for i in rows if i.consumed_pct >= 70]),
    }

    # most consumed items, by quantity issued out to jobs
    top = sorted(rows, key=lambda i: i.consumed_qty, reverse=True)[:8]
    consumption_chart = [{"label": i.name[:26], "value": i.consumed_qty,
                          "extra": i.uom, "colour": "#C4762F"}
                         for i in top if i.consumed_qty > 0]
    recent = (StockMove.query.order_by(StockMove.move_date.desc(),
                                       StockMove.id.desc()).limit(12).all())
    return render_template("store.html", items=rows, summary=summary, cats=cats,
                           cat_chart=cat_chart, recent=recent, uoms=UOMS,
                           item_types=ITEM_TYPES, categories=CATEGORIES,
                           consumption_chart=consumption_chart,
                           vendors=Vendor.query.order_by(Vendor.name).all(),
                           projects=Project.query.order_by(Project.job_no).all(),
                           f=request.args)


@bp.route("/item/save", methods=["POST"])
@login_required
def save_item():
    iid = parse_int(request.form.get("id"), 0)
    it = StoreItem.query.get(iid) if iid else StoreItem()
    code = (request.form.get("item_code") or "").strip()
    clash = StoreItem.query.filter(StoreItem.item_code == code,
                                   StoreItem.id != iid).first()
    if clash:
        flash(f"Item code {code} is already used by '{clash.name}'.", "danger")
        return redirect(url_for("store.index"))
    it.item_code = code
    it.name = request.form.get("name")
    it.category = request.form.get("category")
    it.uom = request.form.get("uom") or "Nos"
    it.item_type = request.form.get("item_type") or "Consumable"
    if not iid:
        it.quantity = parse_float(request.form.get("quantity"))
        it.opening_qty = it.quantity
    it.min_level = parse_float(request.form.get("min_level"))
    it.rack_location = request.form.get("rack_location")
    it.hsn_code = request.form.get("hsn_code")
    it.vendor_id = parse_int(request.form.get("vendor_id")) or None
    it.updated_at = datetime.utcnow()
    if not iid:
        db.session.add(it)
    log_activity(current_user(), "Store",
                 f"{'Updated' if iid else 'Added'} item {it.item_code}", request.remote_addr)
    db.session.commit()
    flash(f"Item {it.item_code} saved.", "success")
    return redirect(url_for("store.index"))


@bp.route("/item/<int:iid>/delete", methods=["POST"])
@admin_required
def delete_item(iid):
    it = StoreItem.query.get_or_404(iid)
    StockMove.query.filter_by(item_id=iid).delete()
    db.session.delete(it)
    db.session.commit()
    flash("Item removed from the inventory master.", "success")
    return redirect(url_for("store.index"))


@bp.route("/move", methods=["POST"])
@login_required
def move():
    item = StoreItem.query.get_or_404(parse_int(request.form.get("item_id")))
    mtype = request.form.get("move_type") or "IN"
    qty = parse_float(request.form.get("quantity"))
    if qty <= 0:
        flash("Enter a quantity greater than zero.", "danger")
        return redirect(request.referrer or url_for("store.index"))
    if mtype == "OUT" and qty > (item.quantity or 0):
        flash(f"Only {item.quantity} {item.uom} of {item.name} in stock. "
              f"Reduce the issue quantity or receive stock first.", "danger")
        return redirect(request.referrer or url_for("store.index"))

    mv = StockMove(item_id=item.id, move_type=mtype, quantity=qty,
                   ref_no=request.form.get("ref_no"),
                   project_id=parse_int(request.form.get("project_id")) or None,
                   move_date=parse_date(request.form.get("move_date")) or date.today(),
                   handled_by=current_user().id,
                   remarks=request.form.get("remarks"))
    item.quantity = (item.quantity or 0) + (qty if mtype == "IN" else -qty)
    item.updated_at = datetime.utcnow()
    db.session.add(mv)
    log_activity(current_user(), "Store",
                 f"Stock {mtype} {qty} {item.uom} of {item.item_code}", request.remote_addr)
    db.session.commit()
    flash(f"Stock {'received' if mtype == 'IN' else 'issued'}. "
          f"{item.item_code} now at {item.quantity} {item.uom}.", "success")
    return redirect(request.referrer or url_for("store.index"))


@bp.route("/transactions")
@login_required
def transactions():
    q = StockMove.query
    mtype = request.args.get("move_type", "")
    pid = parse_int(request.args.get("project_id"), 0)
    frm = parse_date(request.args.get("from"))
    to = parse_date(request.args.get("to"))
    if mtype:
        q = q.filter(StockMove.move_type == mtype)
    if pid:
        q = q.filter(StockMove.project_id == pid)
    if frm:
        q = q.filter(StockMove.move_date >= frm)
    if to:
        q = q.filter(StockMove.move_date <= to)
    rows = q.order_by(StockMove.move_date.desc(), StockMove.id.desc()).all()

    in_qty = sum((m.quantity or 0) for m in rows
                 if m.move_type == "IN" and m.item)
    out_qty = sum((m.quantity or 0) for m in rows
                  if m.move_type == "OUT" and m.item)
    return render_template("store_transactions.html", moves=rows,
                           in_qty=round(in_qty, 2), out_qty=round(out_qty, 2),
                           projects=Project.query.order_by(Project.job_no).all(),
                           f=request.args)


@bp.route("/export.csv")
@login_required
def export_csv():
    rows = _filtered_items()
    headers = ["Item Code", "Description", "Category", "Type", "UOM",
               "Opening Qty", "Received", "Consumed", "Balance in Stock",
               "Consumed %", "Min Level", "Rack", "Stock State", "HSN", "Vendor"]
    data = [[i.item_code, i.name, i.category, i.item_type, i.uom,
             i.opening_qty, i.received_qty, i.consumed_qty, i.quantity,
             i.consumed_pct, i.min_level, i.rack_location, i.stock_state, i.hsn_code,
             i.vendor.name if i.vendor else ""] for i in rows]
    return csv_response("atmos_inventory.csv", headers, data)


@bp.route("/transactions/export.csv")
@login_required
def export_moves():
    rows = StockMove.query.order_by(StockMove.move_date.desc()).all()
    headers = ["Date", "Type", "Item Code", "Description", "Quantity", "UOM",
               "Reference", "Job No", "Handled By", "Remarks"]
    data = [[val(m, "move_date", ""), m.move_type,
             m.item.item_code if m.item else "", m.item.name if m.item else "",
             m.quantity, m.item.uom if m.item else "",
             m.ref_no, m.project.job_no if m.project else "",
             m.user.full_name if m.user else "", m.remarks] for m in rows]
    return csv_response("atmos_stock_ledger.csv", headers, data)
