from collections import defaultdict
from datetime import date, timedelta

from flask import Blueprint, render_template
from sqlalchemy import func

from models import (db, Project, Milestone, Task, Site, SiteReport, StoreItem,
                    StockMove, Consignment, Asset, Meeting, HSEIncident,
                    Enquiry, PurchaseOrder, Attendance)
from blueprints.announcements import live_for
from utils import login_required, current_user

bp = Blueprint("dashboard", __name__)

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
CATEGORY_COLOURS = {"CBG": "#4E9A2F", "BGU": "#1B4F8F",
                    "N2": "#7A5CC4", "O2": "#C4762F"}


def month_buckets(n=6):
    """Return [(year, month, 'Mon YY')] for the last n months, oldest first."""
    today = date.today()
    out = []
    y, m = today.year, today.month
    for _ in range(n):
        out.append((y, m, f"{MONTHS[m - 1]} {str(y)[2:]}"))
        m -= 1
        if m == 0:
            m, y = 12, y - 1
    return list(reversed(out))


@bp.route("/dashboard")
@login_required
def home():
    user = current_user()
    today = date.today()
    projects = Project.query.all()
    active = [p for p in projects if p.status not in ("Completed", "Cancelled")]

    sites = Site.query.all()
    live_sites = [s for s in sites if s.status in ("Active", "Mobilising", "Commissioning")]
    manpower = sum(s.manpower or 0 for s in live_sites)

    items = StoreItem.query.all()
    heavy_use = [i for i in items if i.consumed_pct >= 70]
    low_stock = [i for i in items if i.stock_state in ("Low Stock", "Out of Stock")]

    tasks = Task.query.all()
    open_tasks = [t for t in tasks if t.status not in ("Completed",)]
    overdue_tasks = [t for t in open_tasks if t.is_overdue]

    consignments = Consignment.query.all()
    in_transit = [c for c in consignments if c.status == "In Transit"]
    delayed_shipments = [c for c in consignments if c.status == "Delayed"]

    assets = Asset.query.all()
    service_due = [a for a in assets
                   if a.next_service and a.next_service <= today + timedelta(days=15)]

    week_end = today + timedelta(days=7)
    upcoming_meetings = (Meeting.query
                         .filter(Meeting.meeting_date >= today,
                                 Meeting.meeting_date <= week_end)
                         .order_by(Meeting.meeting_date, Meeting.start_time)
                         .limit(6).all())

    open_hse = HSEIncident.query.filter(HSEIncident.status != "Closed").count()
    pipeline = Enquiry.query.filter(Enquiry.stage.notin_(["Won", "Lost"])).all()

    kpis = dict(
        active_projects=len(active),
        total_projects=len(projects),
        live_sites=len(live_sites),
        manpower=manpower,
        stock_items=len(items),
        heavy_use=len(heavy_use),
        low_stock=len(low_stock),
        open_tasks=len(open_tasks),
        overdue_tasks=len(overdue_tasks),
        in_transit=len(in_transit),
        delayed_shipments=len(delayed_shipments),
        assets=len(assets),
        service_due=len(service_due),
        open_hse=open_hse,
        pipeline_count=len(pipeline),
        avg_progress=round(sum(p.progress or 0 for p in active) / len(active), 1) if active else 0,
    )

    # ---- chart: jobs by product line ----
    cat_count, cat_prog = defaultdict(int), defaultdict(list)
    for p in projects:
        cat_count[p.category] += 1
        cat_prog[p.category].append(p.progress or 0)
    category_chart = [
        {"label": c, "value": cat_count[c],
         "extra": f"avg {round(sum(cat_prog[c]) / len(cat_prog[c]))}% done",
         "colour": CATEGORY_COLOURS.get(c, "#888")}
        for c in sorted(cat_count, key=lambda k: -cat_count[k])
    ]

    # ---- chart: schedule health ----
    health = defaultdict(int)
    for p in active:
        health[p.health] += 1
    health_chart = [
        {"label": "On Track", "value": health["On Track"], "colour": "#4E9A2F"},
        {"label": "At Risk", "value": health["At Risk"], "colour": "#D89A16"},
        {"label": "Critical", "value": health["Critical"], "colour": "#C0392B"},
    ]

    # ---- chart: execution progress (top jobs by value) ----
    top_jobs = sorted(active, key=lambda p: (p.days_left if p.days_left is not None else 9999))[:8]
    progress_chart = [
        {"label": f"{p.job_no} {p.client_name.split(' - ')[0][:22]}",
         "value": p.progress or 0,
         "colour": CATEGORY_COLOURS.get(p.category, "#1B4F8F"),
         "extra": p.category}
        for p in top_jobs
    ]

    # ---- chart: dispatches per month ----
    buckets = month_buckets(6)
    disp = {f"{y}-{m}": 0 for y, m, _ in buckets}
    for c in consignments:
        if c.dispatch_date:
            key = f"{c.dispatch_date.year}-{c.dispatch_date.month}"
            if key in disp:
                disp[key] += 1
    dispatch_chart = [{"label": lbl, "value": disp[f"{y}-{m}"]} for y, m, lbl in buckets]

    # ---- chart: stock movement ----
    moves_in = {f"{y}-{m}": 0.0 for y, m, _ in buckets}
    moves_out = {f"{y}-{m}": 0.0 for y, m, _ in buckets}
    for mv in StockMove.query.all():
        if not mv.move_date:
            continue
        key = f"{mv.move_date.year}-{mv.move_date.month}"
        if key in moves_in:
            (moves_in if mv.move_type == "IN" else moves_out)[key] += 1
    movement_chart = [
        {"label": lbl, "value": moves_in[f"{y}-{m}"], "value2": moves_out[f"{y}-{m}"]}
        for y, m, lbl in buckets
    ]

    # ---- chart: milestone status ----
    ms = defaultdict(int)
    for m_ in Milestone.query.all():
        ms[m_.status] += 1
    milestone_chart = [
        {"label": "Completed", "value": ms["Completed"], "colour": "#4E9A2F"},
        {"label": "In Progress", "value": ms["In Progress"], "colour": "#1B4F8F"},
        {"label": "Pending", "value": ms["Pending"], "colour": "#8494AA"},
        {"label": "Delayed", "value": ms["Delayed"], "colour": "#C0392B"},
    ]

    # ---- watch lists ----
    critical = sorted([p for p in active if p.health in ("Critical", "At Risk")],
                      key=lambda p: (p.days_left if p.days_left is not None else 9999))[:6]
    recent_dprs = (SiteReport.query.order_by(SiteReport.report_date.desc(),
                                             SiteReport.id.desc()).limit(5).all())
    due_soon = sorted([p for p in active if p.days_left is not None and p.days_left <= 60],
                      key=lambda p: p.days_left)[:6]

    attendance_today = (db.session.query(Attendance.status, func.count(Attendance.id))
                        .filter(Attendance.att_date == today)
                        .group_by(Attendance.status).all())
    attendance = {s: c for s, c in attendance_today}

    po_pending = PurchaseOrder.query.filter(
        PurchaseOrder.status.in_(["Released", "Partially Received"])).count()

    notices = live_for(user, limit=4)

    return render_template(
        "dashboard.html", kpis=kpis, notices=notices, category_chart=category_chart,
        health_chart=health_chart, progress_chart=progress_chart,
        dispatch_chart=dispatch_chart, movement_chart=movement_chart,
        milestone_chart=milestone_chart, critical=critical,
        upcoming_meetings=upcoming_meetings, low_stock=low_stock[:6],
        recent_dprs=recent_dprs, due_soon=due_soon,
        overdue_tasks=overdue_tasks[:6], attendance=attendance,
        po_pending=po_pending, user=user)
