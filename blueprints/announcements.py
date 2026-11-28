"""Company announcements - notices, policy updates, holidays and safety alerts."""
from datetime import date, timedelta

from flask import Blueprint, render_template, request, redirect, url_for, flash

from models import db, Announcement, User, log_activity
from utils import (login_required, current_user, parse_date, parse_int,
                   csv_response, val)

bp = Blueprint("announcements", __name__, url_prefix="/announcements")

CATEGORIES = ["General", "Policy", "Holiday", "Safety", "Achievement",
              "Maintenance", "Urgent"]
PRIORITIES = ["Normal", "Important", "Urgent"]


def _can_post(user):
    """Managers and administrators publish; everyone else reads."""
    return user and user.role in ("admin", "manager")


def live_for(user, limit=None):
    """Announcements a given user should currently see, pinned first."""
    if not user:
        return []
    rows = (Announcement.query.filter(Announcement.is_active.is_(True))
            .order_by(Announcement.is_pinned.desc(),
                      Announcement.publish_from.desc(),
                      Announcement.id.desc()).all())
    rows = [a for a in rows if a.visible_to(user)]
    return rows[:limit] if limit else rows


@bp.route("/")
@login_required
def index():
    u = current_user()
    category = request.args.get("category", "")
    state = request.args.get("state", "")
    search = (request.args.get("q") or "").strip()
    mine = request.args.get("mine") == "1"

    q = Announcement.query
    if not _can_post(u):
        # ordinary staff only ever see live notices addressed to them
        q = q.filter(Announcement.is_active.is_(True))
    if category:
        q = q.filter(Announcement.category == category)
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(Announcement.title.ilike(like),
                            Announcement.body.ilike(like)))
    if mine:
        q = q.filter(Announcement.posted_by == u.id)
    rows = q.order_by(Announcement.is_pinned.desc(),
                      Announcement.publish_from.desc(),
                      Announcement.id.desc()).all()

    if not _can_post(u):
        rows = [a for a in rows if a.visible_to(u)]
    if state:
        rows = [a for a in rows if a.state == state]

    all_rows = Announcement.query.all()
    summary = {
        "live": len([a for a in all_rows if a.state == "Live"]),
        "pinned": len([a for a in all_rows if a.is_pinned and a.state == "Live"]),
        "scheduled": len([a for a in all_rows if a.state == "Scheduled"]),
        "urgent": len([a for a in all_rows if a.priority == "Urgent" and a.state == "Live"]),
        "expired": len([a for a in all_rows if a.state == "Expired"]),
    }
    departments = sorted({x.department for x in User.query.all() if x.department})
    return render_template("announcements.html", rows=rows, summary=summary,
                           categories=CATEGORIES, priorities=PRIORITIES,
                           departments=departments, can_post=_can_post(u),
                           today=date.today(), f=request.args)


@bp.route("/save", methods=["POST"])
@login_required
def save():
    u = current_user()
    if not _can_post(u):
        flash("Only a manager or administrator can publish announcements.", "danger")
        return redirect(url_for("announcements.index"))

    aid = parse_int(request.form.get("id"), 0)
    a = Announcement.query.get(aid) if aid else Announcement()
    title = (request.form.get("title") or "").strip()
    body = (request.form.get("body") or "").strip()
    if not title or not body:
        flash("An announcement needs both a title and a message.", "danger")
        return redirect(url_for("announcements.index"))

    a.title = title
    a.body = body
    a.category = request.form.get("category") or "General"
    a.priority = request.form.get("priority") or "Normal"
    a.audience = request.form.get("audience") or "All"
    a.publish_from = parse_date(request.form.get("publish_from")) or date.today()
    a.expires_on = parse_date(request.form.get("expires_on"))
    if a.expires_on and a.expires_on < a.publish_from:
        flash("The expiry date cannot fall before the publish date.", "danger")
        return redirect(url_for("announcements.index"))
    a.is_pinned = request.form.get("is_pinned") == "on"
    a.is_active = request.form.get("is_active") == "on"
    if not aid:
        a.posted_by = u.id
        db.session.add(a)
    log_activity(u, "Announcements",
                 f"{'Updated' if aid else 'Published'} announcement '{a.title[:60]}'",
                 request.remote_addr)
    db.session.commit()
    flash("Announcement published." if not aid else "Announcement updated.", "success")
    return redirect(url_for("announcements.index"))


@bp.route("/<int:aid>/pin", methods=["POST"])
@login_required
def toggle_pin(aid):
    u = current_user()
    if not _can_post(u):
        flash("Only a manager or administrator can pin announcements.", "danger")
        return redirect(url_for("announcements.index"))
    a = Announcement.query.get_or_404(aid)
    a.is_pinned = not a.is_pinned
    db.session.commit()
    flash("Pinned to the top." if a.is_pinned else "Unpinned.", "success")
    return redirect(request.referrer or url_for("announcements.index"))


@bp.route("/<int:aid>/archive", methods=["POST"])
@login_required
def toggle_archive(aid):
    u = current_user()
    if not _can_post(u):
        flash("Only a manager or administrator can archive announcements.", "danger")
        return redirect(url_for("announcements.index"))
    a = Announcement.query.get_or_404(aid)
    a.is_active = not a.is_active
    db.session.commit()
    flash("Announcement restored." if a.is_active else "Announcement archived.", "success")
    return redirect(request.referrer or url_for("announcements.index"))


@bp.route("/<int:aid>/delete", methods=["POST"])
@login_required
def delete(aid):
    u = current_user()
    if not u.is_admin:
        flash("Only an administrator can delete an announcement.", "danger")
        return redirect(url_for("announcements.index"))
    a = Announcement.query.get_or_404(aid)
    title = a.title
    db.session.delete(a)
    log_activity(u, "Announcements", f"Deleted announcement '{title[:60]}'",
                 request.remote_addr)
    db.session.commit()
    flash("Announcement deleted.", "success")
    return redirect(url_for("announcements.index"))


@bp.route("/export.csv")
@login_required
def export_csv():
    u = current_user()
    rows = (Announcement.query.order_by(Announcement.publish_from.desc()).all()
            if _can_post(u) else live_for(u))
    headers = ["Title", "Category", "Priority", "Audience", "Publish From",
               "Expires On", "State", "Pinned", "Posted By", "Message"]
    data = [[a.title, a.category, a.priority, a.audience,
             val(a, "publish_from", ""), val(a, "expires_on", ""), a.state,
             "Yes" if a.is_pinned else "No",
             a.author.full_name if a.author else "", a.body]
            for a in rows]
    return csv_response("atmos_announcements.csv", headers, data)
