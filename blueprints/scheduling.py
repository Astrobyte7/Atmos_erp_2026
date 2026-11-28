import calendar as pycal
from collections import defaultdict
from datetime import date, timedelta

from flask import Blueprint, render_template, request, redirect, url_for, flash

from models import db, Meeting, MeetingRoom, Project, User, log_activity
from utils import (login_required, admin_required, current_user, parse_date,
                   parse_int, csv_response, val)

bp = Blueprint("scheduling", __name__, url_prefix="/calendar")

MEETING_TYPES = ["Internal Review", "Client Review", "Kick-off Meeting",
                 "Design Review", "Vendor Discussion", "Site Coordination",
                 "Safety Review", "Management Review", "Training"]
MODES = ["In Person", "Video Call", "Site Visit"]
SLOTS = ["09:00", "09:30", "10:00", "10:30", "11:00", "11:30", "12:00", "12:30",
         "13:00", "13:30", "14:00", "14:30", "15:00", "15:30", "16:00", "16:30",
         "17:00", "17:30", "18:00", "18:30", "19:00"]


def _minutes(hhmm):
    try:
        h, m = hhmm.split(":")
        return int(h) * 60 + int(m)
    except Exception:
        return 0


def _conflict(room_id, mdate, start, end, exclude_id=None):
    """Return the meeting that clashes with this slot, if any."""
    if not room_id:
        return None
    same = Meeting.query.filter(Meeting.room_id == room_id,
                                Meeting.meeting_date == mdate,
                                Meeting.status != "Cancelled").all()
    s, e = _minutes(start), _minutes(end)
    for m in same:
        if exclude_id and m.id == exclude_id:
            continue
        if s < _minutes(m.end_time) and _minutes(m.start_time) < e:
            return m
    return None


@bp.route("/")
@login_required
def calendar_view():
    today = date.today()
    year = parse_int(request.args.get("year"), today.year) or today.year
    month = parse_int(request.args.get("month"), today.month) or today.month
    if not 1 <= month <= 12:
        month = today.month

    cal = pycal.Calendar(firstweekday=0)          # Monday first
    weeks = cal.monthdatescalendar(year, month)

    first = date(year, month, 1)
    last = date(year, month, pycal.monthrange(year, month)[1])
    span_start, span_end = weeks[0][0], weeks[-1][-1]

    meetings = (Meeting.query
                .filter(Meeting.meeting_date >= span_start,
                        Meeting.meeting_date <= span_end)
                .order_by(Meeting.start_time).all())
    by_day = defaultdict(list)
    for m in meetings:
        by_day[m.meeting_date].append(m)

    upcoming = (Meeting.query.filter(Meeting.meeting_date >= today)
                .order_by(Meeting.meeting_date, Meeting.start_time).limit(10).all())

    prev_month = (first - timedelta(days=1))
    next_month = (last + timedelta(days=1))

    month_meetings = [m for m in meetings if first <= m.meeting_date <= last]
    stats = {
        "month_total": len(month_meetings),
        "client": len([m for m in month_meetings if m.meeting_type == "Client Review"]),
        "today": len(by_day.get(today, [])),
        "upcoming": len([m for m in Meeting.query.filter(Meeting.meeting_date >= today).all()]),
    }

    room_load = []
    for r in MeetingRoom.query.filter_by(is_active=True).all():
        booked = len([m for m in month_meetings if m.room_id == r.id])
        room_load.append({"label": r.name, "value": booked})

    return render_template("calendar.html", weeks=weeks, by_day=by_day,
                           year=year, month=month,
                           month_name=pycal.month_name[month],
                           prev_year=prev_month.year, prev_month=prev_month.month,
                           next_year=next_month.year, next_month=next_month.month,
                           today=today, upcoming=upcoming, stats=stats,
                           room_load=room_load,
                           rooms=MeetingRoom.query.filter_by(is_active=True).all(),
                           projects=Project.query.order_by(Project.job_no).all(),
                           users=User.query.order_by(User.full_name).all(),
                           meeting_types=MEETING_TYPES, modes=MODES, slots=SLOTS)


@bp.route("/meetings")
@login_required
def meetings():
    q = Meeting.query
    mtype = request.args.get("meeting_type", "")
    status = request.args.get("status", "")
    search = (request.args.get("q") or "").strip()
    if mtype:
        q = q.filter(Meeting.meeting_type == mtype)
    if status:
        q = q.filter(Meeting.status == status)
    if search:
        q = q.filter(db.or_(Meeting.title.ilike(f"%{search}%"),
                            Meeting.agenda.ilike(f"%{search}%"),
                            Meeting.attendees.ilike(f"%{search}%")))
    rows = q.order_by(Meeting.meeting_date.desc(), Meeting.start_time).all()
    return render_template("meetings.html", meetings=rows,
                           meeting_types=MEETING_TYPES, modes=MODES, slots=SLOTS,
                           rooms=MeetingRoom.query.all(),
                           projects=Project.query.order_by(Project.job_no).all(),
                           users=User.query.order_by(User.full_name).all(),
                           f=request.args)


@bp.route("/book", methods=["POST"])
@login_required
def book():
    mid = parse_int(request.form.get("id"), 0)
    m = Meeting.query.get(mid) if mid else Meeting(organizer_id=current_user().id)

    mdate = parse_date(request.form.get("meeting_date"))
    start = request.form.get("start_time") or "09:30"
    end = request.form.get("end_time") or "10:30"
    room_id = parse_int(request.form.get("room_id")) or None

    if not mdate:
        flash("Pick a date for the meeting.", "danger")
        return redirect(request.referrer or url_for("scheduling.calendar_view"))
    if _minutes(end) <= _minutes(start):
        flash("The end time must be after the start time.", "danger")
        return redirect(request.referrer or url_for("scheduling.calendar_view"))

    clash = _conflict(room_id, mdate, start, end, exclude_id=mid or None)
    if clash:
        flash(f"That room is taken from {clash.start_time} to {clash.end_time} "
              f"by '{clash.title}'. Pick another room or time.", "danger")
        return redirect(request.referrer or url_for("scheduling.calendar_view"))

    m.title = request.form.get("title")
    m.agenda = request.form.get("agenda")
    m.meeting_date = mdate
    m.start_time = start
    m.end_time = end
    m.room_id = room_id
    m.mode = request.form.get("mode") or "In Person"
    m.meeting_type = request.form.get("meeting_type") or "Internal Review"
    m.project_id = parse_int(request.form.get("project_id")) or None
    m.attendees = ", ".join(request.form.getlist("attendees")) or request.form.get("attendees_text")
    m.status = request.form.get("status") or "Scheduled"
    if not mid:
        db.session.add(m)
    log_activity(current_user(), "Calendar",
                 f"{'Updated' if mid else 'Booked'} meeting '{m.title}' on {mdate}",
                 request.remote_addr)
    db.session.commit()
    flash(f"Meeting booked for {mdate.strftime('%d %b %Y')} at {start}.", "success")
    return redirect(request.referrer or url_for("scheduling.calendar_view"))


@bp.route("/meetings/<int:mid>/minutes", methods=["POST"])
@login_required
def minutes(mid):
    m = Meeting.query.get_or_404(mid)
    m.minutes = request.form.get("minutes")
    m.status = request.form.get("status") or m.status
    db.session.commit()
    flash("Minutes saved.", "success")
    return redirect(request.referrer or url_for("scheduling.meetings"))


@bp.route("/meetings/<int:mid>/delete", methods=["POST"])
@login_required
def delete(mid):
    m = Meeting.query.get_or_404(mid)
    db.session.delete(m)
    db.session.commit()
    flash("Meeting cancelled and removed from the calendar.", "success")
    return redirect(request.referrer or url_for("scheduling.calendar_view"))


# ---------------- Rooms ----------------
@bp.route("/rooms")
@login_required
def rooms():
    today = date.today()
    rows = MeetingRoom.query.order_by(MeetingRoom.name).all()
    todays = defaultdict(list)
    for m in Meeting.query.filter_by(meeting_date=today).all():
        todays[m.room_id].append(m)
    return render_template("rooms.html", rooms=rows, todays=todays, today=today)


@bp.route("/rooms/save", methods=["POST"])
@admin_required
def save_room():
    rid = parse_int(request.form.get("id"), 0)
    r = MeetingRoom.query.get(rid) if rid else MeetingRoom()
    r.name = request.form.get("name")
    r.capacity = parse_int(request.form.get("capacity"), 8)
    r.location = request.form.get("location")
    r.facilities = request.form.get("facilities")
    r.is_active = request.form.get("is_active") == "on"
    if not rid:
        db.session.add(r)
    db.session.commit()
    flash("Meeting room saved.", "success")
    return redirect(url_for("scheduling.rooms"))


@bp.route("/export.csv")
@login_required
def export_csv():
    rows = Meeting.query.order_by(Meeting.meeting_date.desc()).all()
    headers = ["Date", "Start", "End", "Title", "Type", "Mode", "Room",
               "Job No", "Client", "Organiser", "Attendees", "Status"]
    data = [[val(m, "meeting_date", ""), m.start_time, m.end_time, m.title,
             m.meeting_type, m.mode, m.room.name if m.room else "",
             m.project.job_no if m.project else "",
             m.project.client_name if m.project else "",
             m.organizer.full_name if m.organizer else "", m.attendees, m.status]
            for m in rows]
    return csv_response("atmos_meetings.csv", headers, data)
