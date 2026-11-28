import calendar
from collections import defaultdict
from datetime import date, datetime, timedelta

from flask import Blueprint, render_template, request, redirect, url_for, flash

from models import db, User, Attendance, LeaveRequest, log_activity
from utils import (login_required, admin_required, current_user, parse_date,
                   parse_float, parse_int, csv_response, val)

bp = Blueprint("hr", __name__, url_prefix="/hr")

ATT_STATUS = ["Present", "Absent", "Leave", "Site Duty", "Half Day", "Week Off"]
LEAVE_TYPES = ["Casual Leave", "Sick Leave", "Privilege Leave", "Comp Off",
               "Leave Without Pay"]


@bp.route("/")
@login_required
def index():
    today = date.today()
    users = User.query.order_by(User.department, User.full_name).all()
    dept = request.args.get("department", "")
    if dept:
        users = [u for u in users if u.department == dept]

    depts = sorted({u.department for u in User.query.all() if u.department})
    todays = {a.user_id: a for a in Attendance.query.filter_by(att_date=today).all()}

    counts = defaultdict(int)
    for a in todays.values():
        counts[a.status] += 1
    present = counts["Present"] + counts["Site Duty"] + counts["Half Day"]

    dept_chart = []
    for dpt in depts:
        dept_chart.append({"label": dpt,
                           "value": len([u for u in User.query.all() if u.department == dpt])})

    # 14 day attendance trend
    trend = []
    for back in range(13, -1, -1):
        dd = today - timedelta(days=back)
        rows = Attendance.query.filter_by(att_date=dd).all()
        trend.append({"label": dd.strftime("%d %b"),
                      "value": len([r for r in rows if r.status in
                                    ("Present", "Site Duty", "Half Day")])})

    pending_leaves = (LeaveRequest.query.filter_by(status="Pending")
                      .order_by(LeaveRequest.from_date).all())
    summary = {
        "headcount": User.query.filter_by(is_active=True).count(),
        "present": present,
        "site_duty": counts["Site Duty"],
        "on_leave": counts["Leave"],
        "absent": counts["Absent"],
        "pending_leaves": len(pending_leaves),
        "departments": len(depts),
    }
    return render_template("hr.html", users=users, depts=depts, todays=todays,
                           summary=summary, dept_chart=dept_chart, trend=trend,
                           pending_leaves=pending_leaves, att_status=ATT_STATUS,
                           leave_types=LEAVE_TYPES, today=today, f=request.args)


@bp.route("/attendance", methods=["GET", "POST"])
@login_required
def attendance():
    """Mark or correct attendance for any past day, or today."""
    today = date.today()

    if request.method == "POST":
        day = parse_date(request.form.get("att_date")) or today
        if day > today:
            flash("Attendance cannot be marked for a future date.", "danger")
            return redirect(url_for("hr.attendance"))

        # collapse any accidental duplicates for this date into one row per person
        existing = {}
        for rec in Attendance.query.filter_by(att_date=day).all():
            if rec.user_id in existing:
                db.session.delete(rec)
            else:
                existing[rec.user_id] = rec

        saved = cleared = 0
        for u in User.query.filter_by(is_active=True).all():
            status = (request.form.get(f"status_{u.id}") or "").strip()
            note = (request.form.get(f"note_{u.id}") or "").strip() or None
            rec = existing.get(u.id)

            if not status:                       # blank clears an existing mark
                if rec:
                    db.session.delete(rec)
                    cleared += 1
                continue

            if not rec:
                rec = Attendance(user_id=u.id, att_date=day)
                db.session.add(rec)
            rec.status = status
            rec.remarks = note
            rec.in_time = (request.form.get(f"in_{u.id}") or "").strip() or None
            rec.out_time = (request.form.get(f"out_{u.id}") or "").strip() or None
            rec.work_location = ("Project Site" if status == "Site Duty"
                                 else "Head Office")
            rec.marked_by = current_user().id
            rec.marked_at = datetime.utcnow()
            saved += 1

        log_activity(current_user(), "HR",
                     f"Marked attendance for {day.strftime('%d-%m-%Y')} "
                     f"({saved} marked, {cleared} cleared)", request.remote_addr)
        db.session.commit()
        msg = f"Attendance saved for {day.strftime('%d %b %Y')} — {saved} marked"
        flash(msg + (f", {cleared} cleared." if cleared else "."), "success")
        return redirect(url_for("hr.attendance", date=day.isoformat()))

    day = parse_date(request.args.get("date")) or today
    is_future = day > today
    users = User.query.filter_by(is_active=True).order_by(
        User.department, User.full_name).all()
    records = {a.user_id: a for a in Attendance.query.filter_by(att_date=day).all()}

    counts = defaultdict(int)
    for a in records.values():
        counts[a.status] += 1
    day_summary = {
        "marked": len(records),
        "pending": len(users) - len(records),
        "present": counts["Present"] + counts["Site Duty"] + counts["Half Day"],
        "absent": counts["Absent"],
        "leave": counts["Leave"],
        "site": counts["Site Duty"],
    }
    logged = [a.hours_worked for a in records.values() if a.hours_worked is not None]
    day_summary["avg_hours"] = round(sum(logged) / len(logged), 1) if logged else 0
    day_summary["timed"] = len(logged)
    marked_by = None
    if records:
        latest = max(records.values(), key=lambda a: a.marked_at or datetime.min)
        marked_by = latest

    # last 10 working days, so gaps in the register are obvious
    recent = []
    probe = day
    for _ in range(10):
        n = Attendance.query.filter_by(att_date=probe).count()
        recent.append({"date": probe, "marked": n,
                       "complete": n >= len(users) and n > 0})
        probe -= timedelta(days=1)

    return render_template("attendance.html", users=users, records=records,
                           day=day, att_status=ATT_STATUS, today=today,
                           is_future=is_future, day_summary=day_summary,
                           marked_by=marked_by, recent=recent,
                           prev_day=(day - timedelta(days=1)).isoformat(),
                           next_day=(day + timedelta(days=1)).isoformat())


@bp.route("/attendance/register")
@login_required
def register():
    """Month-at-a-glance attendance register with per-employee totals."""
    today = date.today()
    year = parse_int(request.args.get("year"), today.year)
    month = parse_int(request.args.get("month"), today.month)
    if not 1 <= month <= 12:
        month, year = today.month, today.year

    first = date(year, month, 1)
    last_day = calendar.monthrange(year, month)[1]
    last = date(year, month, last_day)
    days = [date(year, month, d) for d in range(1, last_day + 1)]

    users = User.query.filter_by(is_active=True).order_by(
        User.department, User.full_name).all()
    rows = (Attendance.query.filter(Attendance.att_date >= first,
                                    Attendance.att_date <= last).all())

    grid = defaultdict(dict)
    for a in rows:
        grid[a.user_id][a.att_date.day] = a

    people = []
    for u in users:
        marks = grid.get(u.id, {})
        present = sum(a.day_value for a in marks.values())
        counts = defaultdict(int)
        for a in marks.values():
            counts[a.status] += 1
        people.append({
            "user": u, "marks": marks,
            "present": round(present, 1),
            "absent": counts["Absent"],
            "leave": counts["Leave"],
            "site": counts["Site Duty"],
            "marked": len(marks),
        })

    working = len([d for d in days if d.weekday() != 6 and d <= today])
    summary = {
        "employees": len(users),
        "days": last_day,
        "working": working,
        "marked_days": len({a.att_date for a in rows}),
        "records": len(rows),
        "avg_present": (round(sum(p["present"] for p in people) / len(people), 1)
                        if people else 0),
    }
    prev_m = (first - timedelta(days=1))
    next_m = (last + timedelta(days=1))
    return render_template("attendance_register.html", people=people, days=days,
                           month=month, year=year, summary=summary, today=today,
                           month_name=calendar.month_name[month],
                           prev_year=prev_m.year, prev_month=prev_m.month,
                           next_year=next_m.year, next_month=next_m.month,
                           att_status=ATT_STATUS)


@bp.route("/attendance/register.csv")
@login_required
def export_register():
    today = date.today()
    year = parse_int(request.args.get("year"), today.year)
    month = parse_int(request.args.get("month"), today.month)
    last_day = calendar.monthrange(year, month)[1]
    first, last = date(year, month, 1), date(year, month, last_day)

    users = User.query.filter_by(is_active=True).order_by(
        User.department, User.full_name).all()
    rows = (Attendance.query.filter(Attendance.att_date >= first,
                                    Attendance.att_date <= last).all())
    grid = defaultdict(dict)
    for a in rows:
        grid[a.user_id][a.att_date.day] = a

    codes = {"Present": "P", "Absent": "A", "Leave": "L", "Site Duty": "S",
             "Half Day": "H", "Week Off": "W"}
    headers = (["Employee Code", "Name", "Department"]
               + [str(d) for d in range(1, last_day + 1)]
               + ["Days Present", "Absent", "Leave", "Site Duty"])
    data = []
    for u in users:
        marks = grid.get(u.id, {})
        line = [u.emp_code or "", u.full_name, u.department or ""]
        for dnum in range(1, last_day + 1):
            a = marks.get(dnum)
            line.append(codes.get(a.status, "-") if a else "")
        line += [round(sum(a.day_value for a in marks.values()), 1),
                 len([a for a in marks.values() if a.status == "Absent"]),
                 len([a for a in marks.values() if a.status == "Leave"]),
                 len([a for a in marks.values() if a.status == "Site Duty"])]
        data.append(line)
    return csv_response(f"atmos_attendance_register_{year}_{month:02d}.csv",
                        headers, data)


@bp.route("/leave/save", methods=["POST"])
@login_required
def save_leave():
    lid = parse_int(request.form.get("id"), 0)
    l = LeaveRequest.query.get(lid) if lid else LeaveRequest()
    if not lid:
        l.user_id = parse_int(request.form.get("user_id")) or current_user().id
    l.leave_type = request.form.get("leave_type") or "Casual Leave"
    l.from_date = parse_date(request.form.get("from_date"))
    l.to_date = parse_date(request.form.get("to_date"))
    if l.from_date and l.to_date:
        if l.to_date < l.from_date:
            flash("The last day cannot be before the first day.", "danger")
            return redirect(request.referrer or url_for("hr.index"))
        l.days = (l.to_date - l.from_date).days + 1
    l.reason = request.form.get("reason")
    if not lid:
        l.status = "Pending"
        db.session.add(l)
    db.session.commit()
    flash("Leave application submitted.", "success")
    return redirect(request.referrer or url_for("hr.index"))


@bp.route("/leave/<int:lid>/<string:decision>", methods=["POST"])
@login_required
def decide_leave(lid, decision):
    u = current_user()
    if u.role not in ("admin", "manager"):
        flash("Only a manager or administrator can approve leave.", "danger")
        return redirect(request.referrer or url_for("hr.index"))
    l = LeaveRequest.query.get_or_404(lid)
    l.status = "Approved" if decision == "approve" else "Rejected"
    l.approver_id = u.id
    log_activity(u, "HR", f"{l.status} leave for {l.user.full_name}", request.remote_addr)
    db.session.commit()
    flash(f"Leave {l.status.lower()}.", "success")
    return redirect(request.referrer or url_for("hr.index"))


@bp.route("/leave")
@login_required
def leaves():
    status = request.args.get("status", "")
    q = LeaveRequest.query
    if status:
        q = q.filter(LeaveRequest.status == status)
    rows = q.order_by(LeaveRequest.applied_on.desc()).all()
    return render_template("leaves.html", leaves=rows, leave_types=LEAVE_TYPES,
                           users=User.query.order_by(User.full_name).all(),
                           f=request.args)


@bp.route("/export.csv")
@login_required
def export_csv():
    rows = User.query.order_by(User.emp_code).all()
    headers = ["Employee Code", "Name", "Username", "Designation", "Department",
               "Email", "Phone", "Location", "Role", "Date of Joining", "Active"]
    data = [[u.emp_code, u.full_name, u.username, u.designation, u.department,
             u.email, u.phone, u.location, u.role.title(),
             val(u, "date_of_joining", ""), "Yes" if u.is_active else "No"]
            for u in rows]
    return csv_response("atmos_employees.csv", headers, data)


@bp.route("/attendance/export.csv")
@login_required
def export_attendance():
    frm = parse_date(request.args.get("from")) or (date.today() - timedelta(days=30))
    to = parse_date(request.args.get("to")) or date.today()
    rows = (Attendance.query.filter(Attendance.att_date >= frm,
                                    Attendance.att_date <= to)
            .order_by(Attendance.att_date.desc()).all())
    headers = ["Date", "Employee Code", "Name", "Department", "Status",
               "In Time", "Out Time", "Hours", "Work Location"]
    data = [[val(a, "att_date", ""), a.user.emp_code if a.user else "",
             a.user.full_name if a.user else "", a.user.department if a.user else "",
             a.status, a.in_time or "", a.out_time or "",
             a.hours_worked if a.hours_worked is not None else "",
             a.work_location] for a in rows]
    return csv_response("atmos_attendance.csv", headers, data)


@bp.route("/leave/export.csv")
@login_required
def export_leaves():
    rows = LeaveRequest.query.order_by(LeaveRequest.from_date.desc()).all()
    headers = ["Employee", "Department", "Leave Type", "From", "To", "Days",
               "Reason", "Status"]
    data = [[l.user.full_name if l.user else "", l.user.department if l.user else "",
             l.leave_type, val(l, "from_date", ""), val(l, "to_date", ""),
             l.days, l.reason, l.status] for l in rows]
    return csv_response("atmos_leave_register.csv", headers, data)
