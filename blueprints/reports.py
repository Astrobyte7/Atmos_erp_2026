"""Report centre - on screen analytics and branded PDF / CSV downloads."""
import io
import os
from collections import defaultdict
from datetime import date, datetime, timedelta

from flask import Blueprint, render_template, request, Response, flash, redirect, url_for

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.graphics.shapes import Drawing, Rect, String, Line
from reportlab.graphics.charts.barcharts import VerticalBarChart, HorizontalBarChart
from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.charts.legends import Legend
from reportlab.platypus import (SimpleDocTemplate, Table, TableStyle, Paragraph,
                                Spacer, Image, KeepTogether, PageBreak)

from models import (db, Project, Milestone, Site, SiteReport, HSEIncident,
                    StoreItem, StockMove, Consignment, Asset, AssetLog,
                    PurchaseOrder, Vendor, Enquiry, Task, User, Attendance,
                    Meeting, Setting, CivilWork, Equipment,
                    TimelineActivity, log_activity)
from utils import login_required, current_user, parse_date, parse_int, inr

bp = Blueprint("reports", __name__, url_prefix="/reports")

NAVY = colors.HexColor("#13294B")
STEEL = colors.HexColor("#1B4F8F")
GREEN = colors.HexColor("#4E9A2F")
LIGHT = colors.HexColor("#EEF2F7")
GREY = colors.HexColor("#5B6B80")
LINE = colors.HexColor("#D3DBE6")
PALETTE = [colors.HexColor(c) for c in
           ["#1B4F8F", "#4E9A2F", "#7A5CC4", "#C4762F", "#2E8B92",
            "#C0392B", "#D89A16", "#5B6B80"]]

LOGO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "static", "img", "logo.jpeg")

REPORTS = [
    ("project_status", "Project Status Report",
     "Job-wise execution status, stage and schedule health across every live job."),
    ("milestones", "Milestone Tracking Report",
     "Planned versus actual milestone dates with delay analysis."),
    ("site_progress", "Site Progress Report",
     "Live site status, manpower deployment and latest daily progress entries."),
    ("inventory", "Inventory Report",
     "Category-wise stock holding, valuation and items below re-order level."),
    ("stock_ledger", "Stock Movement Ledger",
     "Receipts and issues for the selected period with consumption value."),
    ("logistics", "Dispatch & Logistics Report",
     "Consignment tracking, freight spend and on-time delivery performance."),
    ("assets", "Asset Register",
     "Fixed asset register with written down value and maintenance spend."),
    ("procurement", "Procurement Report",
     "Purchase orders raised, vendor-wise spend and pending deliveries."),
    ("pipeline", "Sales Pipeline Report",
     "Enquiry funnel, estimated value and conversion performance."),
    ("hse", "Safety (HSE) Report",
     "Incident register, severity distribution and closure status."),
    ("attendance", "Attendance Summary",
     "Employee-wise attendance summary for the selected period."),
    ("civil_work", "Civil Work Progress Report",
     "Digester and tank construction activity-wise progress across all jobs."),
    ("equipment", "Equipment Schedule Report",
     "Bill of equipment with make, capacity, scope split and procurement status."),
    ("timeline", "Project Execution Timeline",
     "Post-PO activities with Atmos Power and client scope, and delays flagged."),
    ("management", "Management Summary (All Modules)",
     "Single consolidated pack with KPIs and graphs from every module."),
]


# ==========================================================================
# On-screen report centre
# ==========================================================================
@bp.route("/")
@login_required
def index():
    projects = Project.query.all()
    active = [p for p in projects if p.status not in ("Completed", "Cancelled")]
    items = StoreItem.query.all()
    assets = Asset.query.all()
    cons = Consignment.query.all()

    cat_count = defaultdict(int)
    for p in projects:
        cat_count[p.category] += 1
    category_chart = [{"label": k, "value": v}
                      for k, v in sorted(cat_count.items(), key=lambda x: -x[1])]

    stage_count = defaultdict(int)
    for p in active:
        stage_count[p.stage] += 1
    stage_chart = [{"label": k, "value": v} for k, v in stage_count.items()]

    health_count = defaultdict(int)
    for p in active:
        health_count[p.health] += 1
    billing_chart = [
        {"label": "On Track", "value": health_count["On Track"], "colour": "#4E9A2F"},
        {"label": "At Risk", "value": health_count["At Risk"], "colour": "#D89A16"},
        {"label": "Critical", "value": health_count["Critical"], "colour": "#C0392B"},
    ]

    stats = {
        "active": len([p for p in projects if p.status not in ("Completed", "Cancelled")]),
        "completed": len([p for p in projects if p.status == "Completed"]),
        "projects": len(projects),
        "stock_items": len(items),
        "asset_count": len(assets),
        "tonnage": round(sum(c.gross_weight or 0 for c in cons), 1),
        "pipeline": len([e for e in Enquiry.query.all()
                         if e.stage not in ("Won", "Lost")]),
    }
    return render_template("reports.html", reports=REPORTS, stats=stats,
                           category_chart=category_chart, stage_chart=stage_chart,
                           billing_chart=billing_chart,
                           projects=Project.query.order_by(Project.job_no).all())


# ==========================================================================
# PDF plumbing
# ==========================================================================
def _styles():
    ss = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("t", parent=ss["Title"], fontName="Helvetica-Bold",
                                fontSize=16, textColor=NAVY, spaceAfter=2, alignment=TA_LEFT),
        "sub": ParagraphStyle("s", parent=ss["Normal"], fontName="Helvetica",
                              fontSize=8.5, textColor=GREY, spaceAfter=8),
        "h2": ParagraphStyle("h2", parent=ss["Heading2"], fontName="Helvetica-Bold",
                             fontSize=10.5, textColor=NAVY, spaceBefore=10, spaceAfter=5),
        "body": ParagraphStyle("b", parent=ss["Normal"], fontName="Helvetica",
                               fontSize=8, leading=10.5),
        "cell": ParagraphStyle("c", parent=ss["Normal"], fontName="Helvetica",
                               fontSize=7.2, leading=9),
        "note": ParagraphStyle("n", parent=ss["Normal"], fontName="Helvetica-Oblique",
                               fontSize=7.5, textColor=GREY),
    }


def _company():
    s = {x.key: x.value for x in Setting.query.all()}
    return (s.get("company_name", "Atmos Power Pvt Ltd"),
            s.get("company_tagline", "Committed to the Environment"),
            s.get("company_address", "GIDC Vatva, Ahmedabad, Gujarat"),
            s.get("company_website", "https://www.atmospower.in/"))


def _page_furniture(canv, doc):
    """Header band and footer drawn on every page."""
    name, tagline, address, website = doc._company
    w, h = doc.pagesize
    canv.saveState()

    canv.setFillColor(NAVY)
    canv.rect(0, h - 22 * mm, w, 22 * mm, stroke=0, fill=1)
    canv.setFillColor(GREEN)
    canv.rect(0, h - 23.2 * mm, w, 1.2 * mm, stroke=0, fill=1)

    try:
        canv.drawImage(LOGO, 12 * mm, h - 19.5 * mm, width=26 * mm, height=16 * mm,
                       preserveAspectRatio=True, anchor="sw", mask="auto")
        x0 = 43 * mm
    except Exception:
        x0 = 12 * mm

    canv.setFillColor(colors.white)
    canv.setFont("Helvetica-Bold", 12)
    canv.drawString(x0, h - 11 * mm, name.upper())
    canv.setFont("Helvetica", 7.5)
    canv.setFillColor(colors.HexColor("#A9C48F"))
    canv.drawString(x0, h - 15 * mm, tagline)
    canv.setFillColor(colors.HexColor("#B9C6D8"))
    canv.setFont("Helvetica", 6.5)
    canv.drawRightString(w - 12 * mm, h - 9.5 * mm, address)
    canv.drawRightString(w - 12 * mm, h - 13 * mm, website)
    canv.drawRightString(w - 12 * mm, h - 16.5 * mm, "ATMOS ERP  |  Generated report")

    canv.setStrokeColor(LINE)
    canv.setLineWidth(0.5)
    canv.line(12 * mm, 13 * mm, w - 12 * mm, 13 * mm)
    canv.setFillColor(GREY)
    canv.setFont("Helvetica", 6.8)
    canv.drawString(12 * mm, 9 * mm,
                    f"Generated {datetime.now().strftime('%d %b %Y, %H:%M')} by {doc._author} · ATMOS ERP")
    canv.drawCentredString(w / 2, 9 * mm, "Confidential - for internal circulation")
    canv.drawRightString(w - 12 * mm, 9 * mm, f"Page {canv.getPageNumber()}")
    canv.restoreState()


def _build_pdf(filename, title, subtitle, story_fn, landscape_mode=True):
    buf = io.BytesIO()
    pagesize = landscape(A4) if landscape_mode else A4
    doc = SimpleDocTemplate(buf, pagesize=pagesize,
                            leftMargin=12 * mm, rightMargin=12 * mm,
                            topMargin=28 * mm, bottomMargin=17 * mm,
                            title=title, author="Atmos Power Pvt Ltd")
    doc._company = _company()
    doc._author = getattr(current_user(), "full_name", "ATMOS ERP")
    st = _styles()

    story = [Paragraph(title, st["title"]), Paragraph(subtitle, st["sub"])]
    story += story_fn(st, doc.width)
    doc.build(story, onFirstPage=_page_furniture, onLaterPages=_page_furniture)

    pdf = buf.getvalue()
    buf.close()
    return Response(pdf, mimetype="application/pdf",
                    headers={"Content-Disposition": f"attachment; filename={filename}"})


def _kpi_strip(pairs, width):
    """Row of KPI tiles."""
    n = len(pairs)
    data = [[Paragraph(f"<font size=7 color='#5B6B80'>{k.upper()}</font><br/>"
                       f"<font size=12 color='#13294B'><b>{v}</b></font>",
                       ParagraphStyle("k", fontName="Helvetica", leading=15))
             for k, v in pairs]]
    t = Table(data, colWidths=[width / n] * n, rowHeights=[16 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), LIGHT),
        ("BOX", (0, 0), (-1, -1), 0.6, LINE),
        ("INNERGRID", (0, 0), (-1, -1), 0.6, colors.white),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def _table(headers, rows, width, col_ratios=None, align_right=(), zebra=True):
    st = _styles()
    head = [Paragraph(f"<b>{h}</b>", ParagraphStyle(
        "th", fontName="Helvetica-Bold", fontSize=7.2, textColor=colors.white, leading=9))
        for h in headers]
    body = [[Paragraph(str(c) if c not in (None, "") else "-", st["cell"]) for c in r]
            for r in rows]
    ratios = col_ratios or [1] * len(headers)
    total = sum(ratios)
    widths = [width * r / total for r in ratios]

    t = Table([head] + body, colWidths=widths, repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.4, LINE),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    for c in align_right:
        style.append(("ALIGN", (c, 1), (c, -1), "RIGHT"))
    if zebra:
        for i in range(1, len(body) + 1):
            if i % 2 == 0:
                style.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#F6F8FB")))
    t.setStyle(TableStyle(style))
    return t


def _bar_chart(data, width, height=48 * mm, title="", value_label="", horizontal=False):
    """data: [(label, value)]"""
    d = Drawing(width, height + 8 * mm)
    if title:
        d.add(String(0, height + 2 * mm, title, fontName="Helvetica-Bold",
                     fontSize=8.5, fillColor=NAVY))
    if not data:
        d.add(String(0, height / 2, "No data available", fontName="Helvetica",
                     fontSize=8, fillColor=GREY))
        return d

    labels = [str(x[0]) for x in data]
    values = [float(x[1] or 0) for x in data]
    chart = HorizontalBarChart() if horizontal else VerticalBarChart()
    chart.x, chart.y = (34 if horizontal else 26), 16
    chart.width = width - (46 if horizontal else 34)
    chart.height = height - 26
    chart.data = [values]
    chart.barWidth = 4
    chart.groupSpacing = 6
    chart.barSpacing = 1
    chart.valueAxis.valueMin = 0
    top = max(values) if max(values) > 0 else 1
    chart.valueAxis.valueMax = top * 1.15
    chart.valueAxis.valueStep = max(round(top * 1.15 / 4, 2), 0.01)
    chart.valueAxis.labels.fontName = "Helvetica"
    chart.valueAxis.labels.fontSize = 6
    chart.valueAxis.strokeColor = LINE
    chart.categoryAxis.labels.fontName = "Helvetica"
    chart.categoryAxis.labels.fontSize = 6
    chart.categoryAxis.labels.angle = 0 if horizontal else 25
    chart.categoryAxis.labels.dy = 0 if horizontal else -6
    chart.categoryAxis.labels.boxAnchor = "e" if horizontal else "ne"
    chart.categoryAxis.categoryNames = labels
    chart.categoryAxis.strokeColor = LINE
    chart.bars[0].fillColor = STEEL
    chart.bars[0].strokeColor = None
    chart.barLabels.fontName = "Helvetica"
    chart.barLabels.fontSize = 5.6
    chart.barLabelFormat = "%0.1f"
    chart.barLabels.dy = 3
    d.add(chart)
    if value_label:
        d.add(String(0, 2, value_label, fontName="Helvetica-Oblique",
                     fontSize=6, fillColor=GREY))
    return d


def _pie_chart(data, width, height=48 * mm, title=""):
    d = Drawing(width, height + 8 * mm)
    if title:
        d.add(String(0, height + 2 * mm, title, fontName="Helvetica-Bold",
                     fontSize=8.5, fillColor=NAVY))
    data = [(l, v) for l, v in data if (v or 0) > 0]
    if not data:
        d.add(String(0, height / 2, "No data available", fontName="Helvetica",
                     fontSize=8, fillColor=GREY))
        return d

    pie = Pie()
    pie.x, pie.y = 6, 6
    pie.width = pie.height = height - 14
    pie.data = [float(v) for _, v in data]
    pie.labels = None
    pie.slices.strokeWidth = 0.6
    pie.slices.strokeColor = colors.white
    for i in range(len(data)):
        pie.slices[i].fillColor = PALETTE[i % len(PALETTE)]
    d.add(pie)

    legend = Legend()
    legend.x = pie.width + 18
    legend.y = height - 16
    legend.fontName = "Helvetica"
    legend.fontSize = 6.5
    legend.dxTextSpace = 4
    legend.deltay = 8
    legend.columnMaximum = 8
    legend.colorNamePairs = [
        (PALETTE[i % len(PALETTE)], f"{l}  ({v:g})") for i, (l, v) in enumerate(data)]
    d.add(legend)
    return d


def _two_up(left, right, width):
    t = Table([[left, right]], colWidths=[width / 2, width / 2])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("LEFTPADDING", (0, 0), (-1, -1), 0),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 0)]))
    return t


# ==========================================================================
# Individual reports
# ==========================================================================
def _r_project_status(st, W):
    cat = request.args.get("category", "")
    q = Project.query
    if cat:
        q = q.filter(Project.category == cat)
    ps = q.order_by(Project.job_no).all()

    active_ps = [p for p in ps if p.status not in ("Completed", "Cancelled")]
    due_soon = [p for p in active_ps if p.days_left is not None and 0 <= p.days_left <= 60]
    story = [_kpi_strip([
        ("Jobs", len(ps)),
        ("Active", len(active_ps)),
        ("Completed", len([p for p in ps if p.status == "Completed"])),
        ("Avg Progress", f"{round(sum(p.progress or 0 for p in ps)/len(ps),1) if ps else 0}%"),
        ("Due in 60 Days", len(due_soon)),
        ("Critical Jobs", len([p for p in ps if p.health == 'Critical'])),
    ], W), Spacer(1, 6)]

    by_cat = defaultdict(int)
    for p in ps:
        by_cat[p.category] += 1
    health = defaultdict(int)
    for p in ps:
        health[p.health] += 1

    story.append(_two_up(
        _pie_chart([(k, v) for k, v in by_cat.items()], W / 2 - 6,
                   title="Jobs by product line"),
        _bar_chart([(f"{p.job_no}", p.progress or 0) for p in ps], W / 2 - 6,
                   title="Execution progress by job (%)"), W))
    story.append(Spacer(1, 8))

    rows = [[p.job_no, p.category, p.client_name[:46], p.capacity,
             f"{p.progress}%", p.stage, p.status, p.health,
             p.site_location or "-",
             p.target_date.strftime("%d-%m-%y") if p.target_date else "-",
             p.days_left if p.days_left is not None else "-"] for p in ps]
    story.append(Paragraph("Job-wise status", st["h2"]))
    story.append(_table(
        ["Job", "Cat", "Client", "Capacity", "Prog", "Stage", "Status",
         "Health", "Site", "Target", "Days"],
        rows, W, col_ratios=[.6, .5, 3.2, 1.4, .6, 1.1, 1, .8, 1.3, .8, .5],
        align_right=(4, 10)))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "Health is derived from elapsed schedule versus reported physical progress.",
        st["note"]))
    return story


def _r_milestones(st, W):
    ms = (db.session.query(Milestone, Project)
          .join(Project, Milestone.project_id == Project.id)
          .order_by(Project.job_no, Milestone.planned_date).all())
    counts = defaultdict(int)
    for m, _ in ms:
        counts[m.status] += 1
    delayed = [(m, p) for m, p in ms if m.status == "Delayed"]

    story = [_kpi_strip([
        ("Milestones", len(ms)),
        ("Completed", counts["Completed"]),
        ("In Progress", counts["In Progress"]),
        ("Pending", counts["Pending"]),
        ("Delayed", counts["Delayed"]),
        ("On-time %", f"{round(counts['Completed']/len(ms)*100,1) if ms else 0}%"),
    ], W), Spacer(1, 6)]

    story.append(_two_up(
        _pie_chart(list(counts.items()), W / 2 - 6, title="Milestone status mix"),
        _bar_chart(sorted(
            [(p.job_no, len([1 for m2, p2 in ms if p2.id == p.id and m2.status == "Delayed"]))
             for p in {p.id: p for _, p in ms}.values()], key=lambda x: -x[1])[:10],
            W / 2 - 6, title="Delayed milestones by job"), W))
    story.append(Spacer(1, 8))

    story.append(Paragraph("Delayed milestones requiring attention", st["h2"]))
    if delayed:
        rows = [[p.job_no, p.client_name[:32], m.name[:46],
                 m.planned_date.strftime("%d-%m-%y") if m.planned_date else "-",
                 f"{m.weightage}%",
                 (date.today() - m.planned_date).days if m.planned_date else "-"]
                for m, p in delayed]
        story.append(_table(["Job", "Client", "Milestone", "Planned", "Weightage",
                             "Days Overdue"], rows, W,
                            col_ratios=[.6, 2, 3, .9, .8, .9], align_right=(5,)))
    else:
        story.append(Paragraph("No delayed milestones. All jobs are tracking to plan.",
                               st["body"]))
    story.append(Spacer(1, 10))

    story.append(Paragraph("Full milestone schedule", st["h2"]))
    rows = [[p.job_no, m.name[:50], f"{m.weightage}%",
             m.planned_date.strftime("%d-%m-%y") if m.planned_date else "-",
             m.actual_date.strftime("%d-%m-%y") if m.actual_date else "-",
             m.status] for m, p in ms]
    story.append(_table(["Job", "Milestone", "Weight", "Planned", "Actual", "Status"],
                        rows, W, col_ratios=[.6, 3.6, .6, .9, .9, 1]))
    return story


def _r_site_progress(st, W):
    sites = Site.query.order_by(Site.status, Site.name).all()
    live = [s for s in sites if s.status in ("Active", "Mobilising", "Commissioning")]
    story = [_kpi_strip([
        ("Total Sites", len(sites)),
        ("Active", len([s for s in sites if s.status == "Active"])),
        ("Commissioning", len([s for s in sites if s.status == "Commissioning"])),
        ("Manpower Deployed", sum(s.manpower or 0 for s in live)),
        ("Avg Progress", f"{round(sum(s.progress or 0 for s in live)/len(live),1) if live else 0}%"),
    ], W), Spacer(1, 6)]

    story.append(_two_up(
        _bar_chart([(s.location or s.name[:12], s.progress or 0) for s in live],
                   W / 2 - 6, title="Site progress (%)"),
        _bar_chart([(s.location or s.name[:12], s.manpower or 0) for s in live],
                   W / 2 - 6, title="Manpower deployed"), W))
    story.append(Spacer(1, 8))

    rows = [[s.project.job_no if s.project else "-", s.name[:34], s.location, s.state,
             s.incharge.full_name if s.incharge else "-", s.manpower,
             f"{s.progress}%", s.status,
             s.target_completion.strftime("%d-%m-%y") if s.target_completion else "-",
             (s.current_activity or "")[:44]] for s in sites]
    story.append(Paragraph("Site register", st["h2"]))
    story.append(_table(["Job", "Site", "Location", "State", "In-charge", "Manpower",
                         "Progress", "Status", "Target", "Current Activity"], rows, W,
                        col_ratios=[.6, 2.2, 1.2, 1.1, 1.4, .7, .7, 1, .8, 2.8]))
    story.append(Spacer(1, 10))

    recent = (SiteReport.query.order_by(SiteReport.report_date.desc()).limit(18).all())
    story.append(Paragraph("Recent daily progress entries", st["h2"]))
    story.append(_table(["Date", "Site", "Manpower", "Progress", "Work Done", "Issues"],
                        [[r.report_date.strftime("%d-%m-%y") if r.report_date else "-",
                          r.site.name[:26] if r.site else "-", r.manpower,
                          f"{r.progress}%", (r.work_done or "")[:78],
                          (r.issues or "-")[:44]] for r in recent],
                        W, col_ratios=[.7, 1.8, .6, .6, 4, 2.2]))
    return story


def _r_inventory(st, W):
    items = StoreItem.query.order_by(StoreItem.category, StoreItem.name).all()
    by_cat = defaultdict(int)
    for i in items:
        by_cat[i.category] += 1
    low = [i for i in items if i.stock_state in ("Low Stock", "Out of Stock")]
    heavy = [i for i in items if i.consumed_pct >= 70]

    story = [_kpi_strip([
        ("Line Items", len(items)),
        ("Categories", len(by_cat)),
        ("Below Re-order", len(low)),
        ("Out of Stock", len([i for i in items if i.stock_state == "Out of Stock"])),
        ("Heavily Used", len(heavy)),
    ], W), Spacer(1, 6)]

    story.append(_two_up(
        _pie_chart([(k, v) for k, v in by_cat.items()], W / 2 - 6,
                   title="Line items by category"),
        _bar_chart([(i.item_code[-6:], i.consumed_qty) for i in
                    sorted(items, key=lambda x: -x.consumed_qty)[:10]], W / 2 - 6,
                   title="Top 10 items by quantity consumed"), W))
    story.append(Spacer(1, 8))

    if low:
        story.append(Paragraph("Items below re-order level - action required", st["h2"]))
        story.append(_table(["Item Code", "Description", "UOM", "In Stock",
                             "Min Level", "Shortfall", "Preferred Vendor"],
                            [[i.item_code, i.name[:52], i.uom, i.quantity, i.min_level,
                              round((i.min_level or 0) - (i.quantity or 0), 2),
                              i.vendor.name[:28] if i.vendor else "-"]
                             for i in low], W,
                            col_ratios=[1, 3.6, .5, .7, .7, .7, 2],
                            align_right=(3, 4, 5)))
        story.append(Spacer(1, 10))

    story.append(Paragraph("Stock position", st["h2"]))
    story.append(_table(["Item Code", "Description", "Category", "Type", "UOM",
                         "Opening", "Received", "Consumed", "Balance", "Rack", "State"],
                        [[i.item_code, i.name[:42], i.category, i.item_type or "-",
                          i.uom, i.opening_qty, i.received_qty, i.consumed_qty,
                          i.quantity, i.rack_location, i.stock_state] for i in items], W,
                        col_ratios=[1, 2.9, 1.2, 1.1, .5, .7, .7, .8, .7, .6, .9],
                        align_right=(5, 6, 7, 8)))
    return story

def _r_stock_ledger(st, W):
    frm = parse_date(request.args.get("from")) or (date.today() - timedelta(days=90))
    to = parse_date(request.args.get("to")) or date.today()
    moves = (StockMove.query.filter(StockMove.move_date >= frm, StockMove.move_date <= to)
             .order_by(StockMove.move_date.desc()).all())
    in_qty = sum((m.quantity or 0) for m in moves if m.move_type == "IN" and m.item)
    out_qty = sum((m.quantity or 0) for m in moves if m.move_type == "OUT" and m.item)

    story = [_kpi_strip([
        ("Period", f"{frm.strftime('%d %b %y')} - {to.strftime('%d %b %y')}"),
        ("Transactions", len(moves)),
        ("Receipts", len([m for m in moves if m.move_type == "IN"])),
        ("Issues", len([m for m in moves if m.move_type == "OUT"])),
        ("Qty Received", round(in_qty, 2)),
        ("Qty Issued", round(out_qty, 2)),
    ], W), Spacer(1, 6)]

    by_job = defaultdict(int)
    for m in moves:
        if m.move_type == "OUT" and m.item and m.project:
            by_job[m.project.job_no] += 1
    monthly = defaultdict(lambda: [0, 0])
    for m in moves:
        key = m.move_date.strftime("%b %y") if m.move_date else "-"
        monthly[key][0 if m.move_type == "IN" else 1] += 1

    story.append(_two_up(
        _bar_chart(sorted([(k, v) for k, v in by_job.items()],
                          key=lambda x: -x[1])[:10], W / 2 - 6,
                   title="Material issues booked to jobs"),
        _bar_chart([(k, v[1]) for k, v in list(monthly.items())[:8]], W / 2 - 6,
                   title="Issue transactions per month"), W))
    story.append(Spacer(1, 8))

    story.append(Paragraph("Transaction ledger", st["h2"]))
    story.append(_table(["Date", "Type", "Item Code", "Description", "Qty", "UOM",
                         "Reference", "Job", "Handled By"],
                        [[m.move_date.strftime("%d-%m-%y") if m.move_date else "-",
                          m.move_type, m.item.item_code if m.item else "-",
                          m.item.name[:40] if m.item else "-", m.quantity,
                          m.item.uom if m.item else "-", m.ref_no, m.project.job_no if m.project else "-",
                          m.user.full_name[:16] if m.user else "-"]
                         for m in moves[:120]], W,
                        col_ratios=[.7, .5, 1, 3.2, .6, .5, 1.3, .7, 1.3],
                        align_right=(4,)))
    return story


def _r_logistics(st, W):
    cons = Consignment.query.order_by(Consignment.dispatch_date.desc()).all()
    delivered = [c for c in cons if c.status == "Delivered"]
    on_time = [c for c in delivered if c.delivered_date and c.expected_date
               and c.delivered_date <= c.expected_date]
    story = [_kpi_strip([
        ("Consignments", len(cons)),
        ("In Transit", len([c for c in cons if c.status == "In Transit"])),
        ("Delivered", len(delivered)),
        ("Delayed", len([c for c in cons if c.status == "Delayed"])),
        ("Tonnage", f"{sum(c.gross_weight or 0 for c in cons):,.1f} MT"),
        ("Tonnage Moved", round(sum(c.gross_weight or 0 for c in cons), 1)),
        ("On-time", f"{round(len(on_time)/len(delivered)*100,1) if delivered else 0}%"),
    ], W), Spacer(1, 6)]

    status = defaultdict(int)
    for c in cons:
        status[c.status] += 1
    tonnage = defaultdict(float)
    for c in cons:
        if c.project:
            tonnage[c.project.job_no] += c.gross_weight or 0

    story.append(_two_up(
        _pie_chart(list(status.items()), W / 2 - 6, title="Consignment status mix"),
        _bar_chart(sorted([(k, round(v, 2)) for k, v in tonnage.items()],
                          key=lambda x: -x[1])[:10], W / 2 - 6,
                   title="Tonnage dispatched by job (MT)"), W))
    story.append(Spacer(1, 8))

    story.append(Paragraph("Consignment register", st["h2"]))
    story.append(_table(["LR No", "Job", "Description", "Transporter", "Vehicle",
                         "To", "Dispatch", "Expected", "Delivered", "Wt (MT)",
                         "Status"],
                        [[c.lr_no, c.project.job_no if c.project else "-",
                          (c.description or "")[:34], (c.transporter or "")[:20],
                          c.vehicle_no, (c.to_location or "")[:24],
                          c.dispatch_date.strftime("%d-%m-%y") if c.dispatch_date else "-",
                          c.expected_date.strftime("%d-%m-%y") if c.expected_date else "-",
                          c.delivered_date.strftime("%d-%m-%y") if c.delivered_date else "-",
                          c.gross_weight, c.status]
                         for c in cons], W,
                        col_ratios=[1, .5, 2.6, 1.5, 1.1, 1.7, .8, .8, .8, .6, .9],
                        align_right=(9,)))
    return story


def _r_assets(st, W):
    assets = Asset.query.order_by(Asset.category, Asset.asset_code).all()
    logs = AssetLog.query.all()
    today = date.today()
    by_cat = defaultdict(int)
    for a in assets:
        by_cat[a.category] += 1
    by_status = defaultdict(int)
    for a in assets:
        by_status[a.status] += 1
    due = [a for a in assets if a.next_service and a.next_service <= today + timedelta(days=15)]

    story = [_kpi_strip([
        ("Assets", len(assets)),
        ("Categories", len(by_cat)),
        ("In Use", by_status.get("In Use", 0)),
        ("Under Maintenance", by_status.get("Under Maintenance", 0)),
        ("Service Due", len(due)),
        ("Maintenance Logs", len(logs)),
    ], W), Spacer(1, 6)]

    story.append(_two_up(
        _pie_chart([(k, v) for k, v in by_cat.items()], W / 2 - 6,
                   title="Assets by category"),
        _bar_chart([(k, v) for k, v in by_status.items()], W / 2 - 6,
                   title="Assets by status"), W))
    story.append(Spacer(1, 8))

    if due:
        story.append(Paragraph("Service due within 15 days", st["h2"]))
        story.append(_table(["Code", "Asset", "Category", "Location",
                             "Custodian", "Next Service"],
                            [[a.asset_code, a.name[:40], a.category,
                              (a.location or "")[:24],
                              a.holder.full_name[:18] if a.holder else "-",
                              a.next_service.strftime("%d-%m-%y")] for a in due], W,
                            col_ratios=[.9, 3, 1.4, 1.8, 1.5, 1]))
        story.append(Spacer(1, 10))

    story.append(Paragraph("Asset register", st["h2"]))
    story.append(_table(["Code", "Asset", "Category", "Make / Model", "Serial",
                         "Purchased", "Location", "Custodian", "Status",
                         "Condition", "Next Service"],
                        [[a.asset_code, a.name[:34], a.category,
                          (a.make_model or "")[:22], (a.serial_no or "-")[:16],
                          a.purchase_date.strftime("%d-%m-%y") if a.purchase_date else "-",
                          (a.location or "")[:18],
                          a.holder.full_name[:16] if a.holder else "-", a.status,
                          a.condition or "-",
                          a.next_service.strftime("%d-%m-%y") if a.next_service else "-"]
                         for a in assets], W,
                        col_ratios=[.9, 2.5, 1.3, 1.6, 1.2, .8, 1.3, 1.2, 1, .8, .9]))
    story.append(Spacer(1, 8))
    story.append(Paragraph(
        "Service dates are driven by the latest maintenance entry logged against "
        "each asset.", st["note"]))
    return story

def _r_procurement(st, W):
    pos = PurchaseOrder.query.order_by(PurchaseOrder.po_date.desc()).all()
    by_vendor = defaultdict(int)
    for p in pos:
        if p.vendor:
            by_vendor[p.vendor.name] += 1
    by_status = defaultdict(int)
    for p in pos:
        by_status[p.status] += 1
    overdue = [p for p in pos if p.delivery_date and p.delivery_date < date.today()
               and p.status not in ("Received", "Cancelled")]

    story = [_kpi_strip([
        ("Purchase Orders", len(pos)),
        ("Received", len([p for p in pos if p.status == 'Received'])),
        ("Open POs", len([p for p in pos if p.status in ('Released', 'Partially Received')])),
        ("Overdue Deliveries", len(overdue)),
        ("Vendors", Vendor.query.count()),
    ], W), Spacer(1, 6)]

    story.append(_two_up(
        _bar_chart(sorted([(k[:18], v) for k, v in by_vendor.items()],
                          key=lambda x: -x[1])[:10], W / 2 - 6,
                   title="Orders placed by vendor"),
        _pie_chart(list(by_status.items()), W / 2 - 6, title="PO status mix"), W))
    story.append(Spacer(1, 8))

    if overdue:
        story.append(Paragraph("Overdue deliveries", st["h2"]))
        story.append(_table(["PO No", "Vendor", "Job", "Description", "Delivery Due",
                             "Days Late", "Status"],
                            [[p.po_no, p.vendor.name[:26] if p.vendor else "-",
                              p.project.job_no if p.project else "-",
                              (p.description or "")[:40],
                              p.delivery_date.strftime("%d-%m-%y"),
                              (date.today() - p.delivery_date).days,
                              p.status] for p in overdue], W,
                            col_ratios=[1.3, 2.1, .5, 3.2, .9, .7, 1.2],
                            align_right=(5,)))
        story.append(Spacer(1, 10))

    story.append(Paragraph("Purchase order register", st["h2"]))
    story.append(_table(["PO No", "Date", "Vendor", "Job", "Description",
                         "Delivery", "Status"],
                        [[p.po_no, p.po_date.strftime("%d-%m-%y") if p.po_date else "-",
                          p.vendor.name[:26] if p.vendor else "-",
                          p.project.job_no if p.project else "-",
                          (p.description or "")[:50],
                          p.delivery_date.strftime("%d-%m-%y") if p.delivery_date else "-",
                          p.status] for p in pos], W,
                        col_ratios=[1.3, .8, 2.1, .5, 3.6, .8, 1.1]))
    return story


def _r_pipeline(st, W):
    es = Enquiry.query.order_by(Enquiry.enquiry_date.desc()).all()
    stages = ["Enquiry", "Offer Submitted", "Negotiation", "Won", "Lost"]
    by_stage = {s: [e for e in es if e.stage == s] for s in stages}
    won = by_stage["Won"]
    lost = by_stage["Lost"]

    story = [_kpi_strip([
        ("Enquiries", len(es)),
        ("Open Enquiries", len([e for e in es if e.stage not in ("Won", "Lost")])),
        ("Won", len(won)),
        ("Hit Rate", f"{round(len(won)/max(len(won)+len(lost),1)*100,1)}%"),
        ("Follow-ups Due", len([e for e in es if e.next_followup
                                and e.next_followup <= date.today()])),
    ], W), Spacer(1, 6)]

    by_cat = defaultdict(int)
    for e in es:
        by_cat[e.category] += 1
    story.append(_two_up(
        _bar_chart([(s, len(by_stage[s])) for s in stages], W / 2 - 6,
                   title="Enquiry funnel (count)"),
        _pie_chart([(k, v) for k, v in by_cat.items()], W / 2 - 6,
                   title="Enquiries by product line"), W))
    story.append(Spacer(1, 8))

    story.append(Paragraph("Enquiry register", st["h2"]))
    story.append(_table(["Company", "Contact", "Category", "Requirement",
                         "Stage", "Source", "Owner",
                         "Enquiry Date", "Next Follow-up"],
                        [[e.company[:32], (e.contact_person or "")[:18], e.category,
                          (e.requirement or "")[:46], e.stage,
                          e.source, e.owner.full_name[:16] if e.owner else "-",
                          e.enquiry_date.strftime("%d-%m-%y") if e.enquiry_date else "-",
                          e.next_followup.strftime("%d-%m-%y") if e.next_followup else "-"]
                         for e in es], W,
                        col_ratios=[2.4, 1.4, .7, 3.3, 1.1, 1.2, 1.3, .9, .9]))
    return story


def _r_hse(st, W):
    inc = HSEIncident.query.order_by(HSEIncident.incident_date.desc()).all()
    by_type = defaultdict(int)
    by_sev = defaultdict(int)
    for i in inc:
        by_type[i.incident_type] += 1
        by_sev[i.severity] += 1

    story = [_kpi_strip([
        ("Total Observations", len(inc)),
        ("Open", len([i for i in inc if i.status != "Closed"])),
        ("High Severity", by_sev.get("High", 0)),
        ("Closed", len([i for i in inc if i.status == "Closed"])),
        ("Closure Rate", f"{round(len([i for i in inc if i.status=='Closed'])/max(len(inc),1)*100,1)}%"),
    ], W), Spacer(1, 6)]

    story.append(_two_up(
        _bar_chart(sorted(by_type.items(), key=lambda x: -x[1]), W / 2 - 6,
                   title="Observations by type"),
        _pie_chart(list(by_sev.items()), W / 2 - 6, title="Severity distribution"), W))
    story.append(Spacer(1, 8))

    story.append(Paragraph("Incident and observation register", st["h2"]))
    story.append(_table(["Ref No", "Date", "Site", "Type", "Severity",
                         "Description", "Corrective Action", "Status"],
                        [[i.ref_no, i.incident_date.strftime("%d-%m-%y") if i.incident_date else "-",
                          i.site.name[:24] if i.site else "-", i.incident_type,
                          i.severity, (i.description or "")[:60],
                          (i.corrective_action or "")[:60], i.status] for i in inc], W,
                        col_ratios=[1, .8, 1.8, 1.2, .8, 3.4, 3.4, .9]))
    story.append(Spacer(1, 6))
    story.append(Paragraph(
        "Every observation must be closed with documented corrective action. "
        "High severity items are reviewed in the weekly management meeting.", st["note"]))
    return story


def _r_attendance(st, W):
    frm = parse_date(request.args.get("from")) or (date.today() - timedelta(days=30))
    to = parse_date(request.args.get("to")) or date.today()
    recs = Attendance.query.filter(Attendance.att_date >= frm,
                                   Attendance.att_date <= to).all()
    users = User.query.filter_by(is_active=True).order_by(User.department,
                                                          User.full_name).all()
    per_user = defaultdict(lambda: defaultdict(int))
    for r in recs:
        per_user[r.user_id][r.status] += 1
    working_days = len({r.att_date for r in recs})

    total_status = defaultdict(int)
    for r in recs:
        total_status[r.status] += 1

    story = [_kpi_strip([
        ("Period", f"{frm.strftime('%d %b')} - {to.strftime('%d %b %y')}"),
        ("Head Count", len(users)),
        ("Working Days", working_days),
        ("Present Days", total_status["Present"]),
        ("Site Duty Days", total_status["Site Duty"]),
        ("Leave Days", total_status["Leave"]),
    ], W), Spacer(1, 6)]

    by_dept = defaultdict(int)
    for u in users:
        by_dept[u.department] += 1
    story.append(_two_up(
        _pie_chart(list(total_status.items()), W / 2 - 6, title="Attendance status mix"),
        _bar_chart(sorted(by_dept.items(), key=lambda x: -x[1]), W / 2 - 6,
                   title="Head count by department"), W))
    story.append(Spacer(1, 8))

    rows = []
    for u in users:
        d_ = per_user[u.id]
        worked = d_["Present"] + d_["Site Duty"] + d_["Half Day"] * 0.5
        rows.append([u.emp_code, u.full_name, u.department, u.designation[:26],
                     d_["Present"], d_["Site Duty"], d_["Half Day"], d_["Leave"],
                     d_["Absent"],
                     f"{worked/working_days*100:.1f}%" if working_days else "-"])
    story.append(Paragraph("Employee attendance summary", st["h2"]))
    story.append(_table(["Emp Code", "Name", "Department", "Designation", "Present",
                         "Site Duty", "Half Day", "Leave", "Absent", "Attendance %"],
                        rows, W, col_ratios=[.9, 2, 1.6, 2.2, .7, .8, .7, .6, .6, .9],
                        align_right=(4, 5, 6, 7, 8, 9)))
    return story


def _r_management(st, W):
    """Consolidated executive pack."""
    projects = Project.query.all()
    active = [p for p in projects if p.status not in ("Completed", "Cancelled")]
    items = StoreItem.query.all()
    assets = Asset.query.all()
    cons = Consignment.query.all()
    sites = Site.query.all()
    live = [s for s in sites if s.status in ("Active", "Mobilising", "Commissioning")]
    inc = HSEIncident.query.all()
    es = Enquiry.query.all()
    story = [Paragraph("Company scorecard", st["h2"]),
             _kpi_strip([
                 ("Total Jobs", len(projects)),
                 ("Active Jobs", len(active)),
                 ("Completed", len([p for p in projects if p.status == "Completed"])),
                 ("Live Sites", len(live)),
                 ("Manpower", sum(s.manpower or 0 for s in live)),
                 ("Avg Progress", f"{round(sum(p.progress or 0 for p in active)/len(active),1) if active else 0}%"),
             ], W), Spacer(1, 4),
             _kpi_strip([
                 ("Stock Items", len(items)),
                 ("Below Re-order", len([i for i in items
                                         if i.stock_state in ("Low Stock", "Out of Stock")])),
                 ("Assets", len(assets)),
                 ("Tonnage Moved", round(sum(c.gross_weight or 0 for c in cons), 1)),
                 ("Open Enquiries", len([e for e in es if e.stage not in ('Won', 'Lost')])),
                 ("Open HSE Items", len([i for i in inc if i.status != "Closed"])),
             ], W), Spacer(1, 10)]

    by_cat = defaultdict(int)
    for p in projects:
        by_cat[p.category] += 1
    health = defaultdict(int)
    for p in active:
        health[p.health] += 1

    story.append(_two_up(
        _pie_chart([(k, v) for k, v in by_cat.items()], W / 2 - 6,
                   title="Jobs by product line"),
        _pie_chart(list(health.items()), W / 2 - 6, title="Schedule health of active jobs"), W))
    story.append(Spacer(1, 8))
    story.append(_two_up(
        _bar_chart([(p.job_no, p.progress or 0) for p in
                    sorted(active, key=lambda x: (x.days_left if x.days_left is not None
                                                  else 9999))[:10]], W / 2 - 6,
                   title="Progress of the 10 most urgent jobs (%)"),
        _bar_chart([(s.location or s.name[:10], s.manpower or 0) for s in live],
                   W / 2 - 6, title="Manpower deployed by site"), W))
    story.append(PageBreak())

    story.append(Paragraph("Active job register", st["h2"]))
    story.append(_table(["Job", "Cat", "Client", "Capacity", "Progress", "Stage",
                         "Health", "Site", "Target"],
                        [[p.job_no, p.category, p.client_name[:42], p.capacity,
                          f"{p.progress}%", p.stage, p.health,
                          (p.site_location or "-")[:18],
                          p.target_date.strftime("%d-%m-%y") if p.target_date else "-"]
                         for p in sorted(active, key=lambda x: (
                             x.days_left if x.days_left is not None else 9999))], W,
                        col_ratios=[.6, .5, 3.2, 1.4, .7, 1.1, .8, 1.3, .8],
                        align_right=(4,)))
    story.append(Spacer(1, 10))

    story.append(Paragraph("Attention list", st["h2"]))
    watch = []
    for p in active:
        if p.health in ("Critical", "At Risk"):
            watch.append(["Project", f"{p.job_no} {p.client_name[:30]}",
                          f"{p.health} - progress {p.progress}% against schedule",
                          p.manager.full_name if p.manager else "-"])
    for i in items:
        if i.stock_state == "Out of Stock":
            watch.append(["Store", i.item_code, f"{i.name[:44]} - stock exhausted", "Stores"])
    for c in cons:
        if c.status == "Delayed":
            watch.append(["Logistics", c.lr_no,
                          f"Delayed to {(c.to_location or '')[:30]}", "Logistics"])
    for i in inc:
        if i.status != "Closed" and i.severity == "High":
            watch.append(["HSE", i.ref_no, (i.description or "")[:50], "QA/QC & HSE"])
    story.append(_table(["Module", "Reference", "Observation", "Owner"],
                        watch or [["-", "-", "No open exceptions", "-"]], W,
                        col_ratios=[1, 2.2, 5.5, 1.6]))
    return story



def _r_civil_work(st, W):
    rows = (CivilWork.query.order_by(CivilWork.project_id, CivilWork.structure,
                                     CivilWork.sn).all())
    done = [c for c in rows if c.status == "Completed"]
    late = [c for c in rows if c.status == "Delayed"]
    avg = round(sum(c.progress or 0 for c in rows) / len(rows)) if rows else 0

    story = [_kpi_strip([
        ("Activities", len(rows)),
        ("Completed", len(done)),
        ("In Progress", len([c for c in rows if c.status == "In Progress"])),
        ("Delayed", len(late)),
        ("Avg Progress", f"{avg}%"),
    ], W), Spacer(1, 6)]

    act_avg = defaultdict(list)
    for c in rows:
        act_avg[c.activity].append(c.progress or 0)
    status_count = defaultdict(int)
    for c in rows:
        status_count[c.status] += 1

    story.append(_two_up(
        _bar_chart([(k[:14], round(sum(v) / len(v))) for k, v in act_avg.items()],
                   W / 2 - 6, title="Average progress by activity (%)"),
        _pie_chart([(k, v) for k, v in status_count.items()], W / 2 - 6,
                   title="Activities by status"), W))
    story.append(Spacer(1, 8))

    story.append(Paragraph("Civil work register", st["h2"]))
    story.append(_table(["Job", "Structure", "SN", "Activity", "Contractor",
                         "Planned Finish", "Progress", "Status"],
                        [[c.project.job_no if c.project else "-", c.structure[:18],
                          c.sn, c.activity[:26], (c.contractor or "-")[:20],
                          c.planned_end.strftime("%d-%m-%y") if c.planned_end else "-",
                          f"{c.progress}%", c.status] for c in rows], W,
                        col_ratios=[.7, 1.5, .4, 2.1, 1.6, 1.1, .8, 1.0],
                        align_right=(2, 6)))
    return story


def _r_equipment(st, W):
    rows = Equipment.query.order_by(Equipment.project_id, Equipment.sn).all()
    atmos = [e for e in rows if e.scope == "Atmos Power"]


    story = [_kpi_strip([
        ("Line Items", len(rows)),
        ("Atmos Scope", len(atmos)),
        ("Client Scope", len(rows) - len(atmos)),
        ("Packages", len({e.package for e in rows})),
        ("Installed", len([e for e in rows if e.status == "Installed"])),
    ], W), Spacer(1, 6)]

    status_count = defaultdict(int)
    pkg_count = defaultdict(int)
    for e in rows:
        status_count[e.status] += 1
        pkg_count[e.package] += 1

    story.append(_two_up(
        _pie_chart([(k, v) for k, v in status_count.items()], W / 2 - 6,
                   title="Items by procurement status"),
        _bar_chart([(k[:12], round(v, 1)) for k, v in
                    sorted(pkg_count.items(), key=lambda x: -x[1])], W / 2 - 6,
                   title="Line items by package"), W))
    story.append(Spacer(1, 8))

    story.append(Paragraph("Equipment schedule", st["h2"]))
    story.append(_table(["Job", "SN", "Item Description", "Capacity", "Qty",
                         "Make", "Scope", "Package", "Status"],
                        [[e.project.job_no if e.project else "-", e.sn,
                          e.description[:34], (e.capacity or "-")[:14], e.qty,
                          (e.make or "-")[:18], e.scope, e.package,
                          e.status] for e in rows], W,
                        col_ratios=[.7, .4, 2.9, 1.1, .7, 1.4, 1.0, 1.1, 1.2],
                        align_right=(1,)))
    return story


def _r_timeline(st, W):
    rows = (TimelineActivity.query.order_by(TimelineActivity.project_id,
                                            TimelineActivity.sn).all())
    atmos = [t for t in rows if t.scope == "Atmos Power"]
    client = [t for t in rows if t.scope == "Client"]
    delayed = [t for t in rows if t.is_delayed]

    def pct(items):
        return round(sum(i.progress or 0 for i in items) / len(items)) if items else 0

    story = [_kpi_strip([
        ("Activities", len(rows)),
        ("Completed", len([t for t in rows if t.status == "Completed"])),
        ("Delayed", len(delayed)),
        ("Atmos Scope", f"{pct(atmos)}%"),
        ("Client Scope", f"{pct(client)}%"),
    ], W), Spacer(1, 6)]

    status_count = defaultdict(int)
    for t in rows:
        status_count[t.status] += 1
    story.append(_two_up(
        _pie_chart([(k, v) for k, v in status_count.items()], W / 2 - 6,
                   title="Activities by status"),
        _bar_chart([("Atmos Power", pct(atmos)), ("Client", pct(client))],
                   W / 2 - 6, title="Average completion by scope (%)"), W))
    story.append(Spacer(1, 8))

    if delayed:
        story.append(Paragraph("Activities running behind plan", st["h2"]))
        story.append(_table(["Job", "SN", "Activity", "Scope", "Planned Finish", "Progress"],
                            [[t.project.job_no if t.project else "-", t.sn,
                              t.activity[:52], t.scope,
                              t.planned_end.strftime("%d-%m-%y") if t.planned_end else "-",
                              f"{t.progress}%"] for t in delayed], W,
                            col_ratios=[.7, .4, 4.4, 1.1, 1.1, .8],
                            align_right=(1, 5)))
        story.append(Spacer(1, 10))

    story.append(Paragraph("Full execution timeline", st["h2"]))
    story.append(_table(["Job", "SN", "Activity", "Scope", "Planned Start",
                         "Planned Finish", "Progress", "Status"],
                        [[t.project.job_no if t.project else "-", t.sn,
                          t.activity[:44], t.scope,
                          t.planned_start.strftime("%d-%m-%y") if t.planned_start else "-",
                          t.planned_end.strftime("%d-%m-%y") if t.planned_end else "-",
                          f"{t.progress}%", t.status] for t in rows], W,
                        col_ratios=[.7, .4, 3.6, 1.0, 1.0, 1.0, .7, 1.0],
                        align_right=(1, 6)))
    return story


BUILDERS = {
    "project_status": _r_project_status,
    "milestones": _r_milestones,
    "site_progress": _r_site_progress,
    "inventory": _r_inventory,
    "stock_ledger": _r_stock_ledger,
    "logistics": _r_logistics,
    "assets": _r_assets,
    "procurement": _r_procurement,
    "pipeline": _r_pipeline,
    "hse": _r_hse,
    "attendance": _r_attendance,
    "civil_work": _r_civil_work,
    "equipment": _r_equipment,
    "timeline": _r_timeline,
    "management": _r_management,
}


@bp.route("/pdf/<string:key>")
@login_required
def pdf(key):
    if key not in BUILDERS:
        flash("That report is not available.", "danger")
        return redirect(url_for("reports.index"))
    title = dict((k, t) for k, t, _ in REPORTS)[key]
    subtitle = (f"{dict((k, d) for k, _, d in REPORTS)[key]}  |  "
                f"Financial year {Setting.query.filter_by(key='financial_year').first().value if Setting.query.filter_by(key='financial_year').first() else ''}")
    log_activity(current_user(), "Reports", f"Downloaded '{title}' as PDF",
                 request.remote_addr)
    db.session.commit()
    return _build_pdf(f"atmos_{key}_report.pdf", title, subtitle, BUILDERS[key])
