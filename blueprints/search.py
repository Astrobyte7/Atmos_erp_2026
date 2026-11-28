"""Global search - one box across every register in the system."""
from flask import Blueprint, render_template, request, jsonify, url_for

from models import (db, Project, StoreItem, Site, Asset, Vendor, User,
                    Consignment, PurchaseOrder, Enquiry, Document, Task,
                    Equipment, Announcement)
from utils import login_required, current_user

bp = Blueprint("search", __name__, url_prefix="/search")

# label, icon, per-section cap
SECTIONS = [
    ("Jobs", "layers", 6),
    ("Stock", "package", 5),
    ("Sites", "map-pin", 4),
    ("Equipment", "tool", 4),
    ("People", "users", 4),
    ("Vendors", "shopping-cart", 3),
    ("Dispatches", "truck", 3),
    ("Documents", "file-text", 3),
    ("Tasks", "check-square", 3),
    ("Notices", "bell", 3),
]


def _like(term):
    return f"%{term}%"


def run_search(term, per_section=6):
    """Return grouped hits. Each hit is title / subtitle / url / code."""
    term = (term or "").strip()
    if len(term) < 2:
        return []
    q = _like(term)
    groups = []

    def add(label, icon, hits):
        if hits:
            groups.append({"label": label, "icon": icon, "hits": hits})

    add("Jobs", "layers", [
        {"title": f"{p.client_name}",
         "subtitle": f"{p.category} · {p.stage} · {p.progress}% · {p.site_location or 'site not set'}",
         "code": p.job_no,
         "url": url_for("projects.detail", pid=p.id)}
        for p in Project.query.filter(db.or_(
            Project.job_no.ilike(q), Project.client_name.ilike(q),
            Project.scope.ilike(q), Project.site_location.ilike(q),
            Project.capacity.ilike(q))).order_by(Project.job_no).limit(per_section).all()])

    add("Stock", "package", [
        {"title": i.name,
         "subtitle": f"{i.category} · balance {i.quantity} {i.uom} · {i.stock_state}",
         "code": i.item_code,
         "url": url_for("store.index", q=i.item_code)}
        for i in StoreItem.query.filter(db.or_(
            StoreItem.name.ilike(q), StoreItem.item_code.ilike(q),
            StoreItem.category.ilike(q), StoreItem.rack_location.ilike(q)
        )).order_by(StoreItem.name).limit(per_section).all()])

    add("Sites", "map-pin", [
        {"title": s.name,
         "subtitle": f"{s.location or '—'} · {s.status} · {s.progress}% · {s.manpower} men",
         "code": s.project.job_no if s.project else "",
         "url": url_for("sites.detail", sid=s.id)}
        for s in Site.query.filter(db.or_(
            Site.name.ilike(q), Site.location.ilike(q), Site.state.ilike(q),
            Site.current_activity.ilike(q))).limit(per_section).all()])

    add("Equipment", "tool", [
        {"title": e.description,
         "subtitle": f"{e.capacity or '—'} · {e.make or 'make not set'} · {e.status}",
         "code": e.project.job_no if e.project else "",
         "url": url_for("build.equipment", project_id=e.project_id, q=e.description[:24])}
        for e in Equipment.query.filter(db.or_(
            Equipment.description.ilike(q), Equipment.make.ilike(q),
            Equipment.capacity.ilike(q))).limit(per_section).all()])

    add("People", "users", [
        {"title": u.full_name,
         "subtitle": f"{u.designation or u.role} · {u.department or '—'}",
         "code": u.emp_code or u.username,
         "url": url_for("hr.index", department=u.department or "")}
        for u in User.query.filter(db.or_(
            User.full_name.ilike(q), User.username.ilike(q),
            User.emp_code.ilike(q), User.department.ilike(q),
            User.designation.ilike(q))).limit(per_section).all()])

    add("Vendors", "shopping-cart", [
        {"title": v.name,
         "subtitle": f"{v.category or '—'} · {v.city or '—'}"
                     f"{' · approved' if v.is_approved else ''}",
         "code": "",
         "url": url_for("procurement.vendors", q=v.name)}
        for v in Vendor.query.filter(db.or_(
            Vendor.name.ilike(q), Vendor.category.ilike(q),
            Vendor.city.ilike(q))).limit(per_section).all()])

    add("Dispatches", "truck", [
        {"title": c.description or c.lr_no,
         "subtitle": f"{c.transporter or '—'} · {c.vehicle_no or '—'} · {c.status}",
         "code": c.lr_no,
         "url": url_for("logistics.index", q=c.lr_no)}
        for c in Consignment.query.filter(db.or_(
            Consignment.lr_no.ilike(q), Consignment.vehicle_no.ilike(q),
            Consignment.transporter.ilike(q), Consignment.description.ilike(q),
            Consignment.to_location.ilike(q))).limit(per_section).all()])

    add("Documents", "file-text", [
        {"title": d.title,
         "subtitle": f"{d.category or '—'} · rev {d.revision} · {d.status}",
         "code": d.doc_no or "",
         "url": url_for("documents.index", q=d.doc_no or d.title[:20])}
        for d in Document.query.filter(db.or_(
            Document.title.ilike(q), Document.doc_no.ilike(q),
            Document.category.ilike(q))).limit(per_section).all()])

    add("Tasks", "check-square", [
        {"title": t.title,
         "subtitle": f"{t.status} · {t.priority}"
                     f"{' · ' + t.owner.full_name if t.owner else ''}",
         "code": t.project.job_no if t.project else "",
         "url": url_for("tasks.index", scope="all")}
        for t in Task.query.filter(db.or_(
            Task.title.ilike(q), Task.description.ilike(q))).limit(per_section).all()])

    add("Notices", "bell", [
        {"title": a.title,
         "subtitle": f"{a.category} · {a.audience} · {a.state}",
         "code": "",
         "url": url_for("announcements.index", q=a.title[:24])}
        for a in Announcement.query.filter(db.or_(
            Announcement.title.ilike(q),
            Announcement.body.ilike(q))).limit(per_section).all()])

    # purchase orders and enquiries round out the commercial side
    add("Purchase orders", "shopping-cart", [
        {"title": p.description or p.po_no,
         "subtitle": f"{p.vendor.name if p.vendor else '—'} · {p.status}",
         "code": p.po_no,
         "url": url_for("procurement.index", q=p.po_no)}
        for p in PurchaseOrder.query.filter(db.or_(
            PurchaseOrder.po_no.ilike(q),
            PurchaseOrder.description.ilike(q))).limit(per_section).all()])

    add("Enquiries", "trending-up", [
        {"title": e.company,
         "subtitle": f"{e.category} · {e.stage}",
         "code": "",
         "url": url_for("procurement.enquiries")}
        for e in Enquiry.query.filter(db.or_(
            Enquiry.company.ilike(q), Enquiry.requirement.ilike(q),
            Enquiry.contact_person.ilike(q))).limit(per_section).all()])

    return groups


@bp.route("/")
@login_required
def index():
    term = (request.args.get("q") or "").strip()
    groups = run_search(term, per_section=10)
    total = sum(len(g["hits"]) for g in groups)
    return render_template("search.html", term=term, groups=groups, total=total)


@bp.route("/api")
@login_required
def api():
    """Feeds the command palette."""
    term = (request.args.get("q") or "").strip()
    groups = run_search(term, per_section=4)
    return jsonify({"term": term, "groups": groups,
                    "total": sum(len(g["hits"]) for g in groups)})
