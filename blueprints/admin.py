from datetime import date, timedelta

from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, jsonify)

from models import (db, User, Setting, ActivityLog, Notification, Project,
                    Task, log_activity)
from utils import (login_required, admin_required, current_user, parse_date,
                   parse_int, csv_response, val)

bp = Blueprint("admin", __name__, url_prefix="/admin")

ROLES = ["admin", "manager", "employee"]
DEPARTMENTS = ["Management", "Sales & Marketing", "Purchase", "Design", "HR",
               "Accounting", "Projects", "Production", "Stores", "Logistics",
               "Site Execution", "QA/QC & HSE", "Service", "IT & Systems"]


@bp.route("/users")
@admin_required
def users():
    q = User.query
    role = request.args.get("role", "")
    dept = request.args.get("department", "")
    search = (request.args.get("q") or "").strip()
    if role:
        q = q.filter(User.role == role)
    if dept:
        q = q.filter(User.department == dept)
    if search:
        like = f"%{search}%"
        q = q.filter(db.or_(User.full_name.ilike(like), User.username.ilike(like),
                            User.emp_code.ilike(like), User.email.ilike(like)))
    rows = q.order_by(User.role, User.full_name).all()
    all_u = User.query.all()
    summary = {
        "total": len(all_u),
        "admins": len([u for u in all_u if u.role == "admin"]),
        "managers": len([u for u in all_u if u.role == "manager"]),
        "employees": len([u for u in all_u if u.role == "employee"]),
        "inactive": len([u for u in all_u if not u.is_active]),
    }
    return render_template("admin_users.html", users=rows, summary=summary,
                           roles=ROLES, departments=DEPARTMENTS, f=request.args)


@bp.route("/users/save", methods=["POST"])
@admin_required
def save_user():
    uid = parse_int(request.form.get("id"), 0)
    u = User.query.get(uid) if uid else User()
    username = (request.form.get("username") or "").strip()
    if not username:
        flash("A login ID is required.", "danger")
        return redirect(url_for("admin.users"))
    clash = User.query.filter(db.func.lower(User.username) == username.lower(),
                              User.id != uid).first()
    if clash:
        flash(f"Login ID '{username}' is already taken by {clash.full_name}.", "danger")
        return redirect(url_for("admin.users"))

    u.username = username
    u.emp_code = request.form.get("emp_code")
    u.full_name = request.form.get("full_name")
    u.email = request.form.get("email")
    u.phone = request.form.get("phone")
    u.role = request.form.get("role") or "employee"
    u.department = request.form.get("department")
    u.designation = request.form.get("designation")
    u.location = request.form.get("location") or "Ahmedabad"
    u.date_of_joining = parse_date(request.form.get("date_of_joining"))
    u.is_active = request.form.get("is_active") == "on"

    password = request.form.get("password") or ""
    if not uid:
        if len(password) < 6:
            flash("Set a password of at least 6 characters for the new user.", "danger")
            return redirect(url_for("admin.users"))
        u.set_password(password)
        u.must_change_password = request.form.get("must_change") == "on"
        db.session.add(u)
    elif password:
        u.set_password(password)
        u.must_change_password = request.form.get("must_change") == "on"

    log_activity(current_user(), "Administration",
                 f"{'Updated' if uid else 'Created'} user account '{u.username}'",
                 request.remote_addr)
    db.session.commit()
    flash(f"User '{u.username}' saved."
          + ("" if uid else f" Share the login ID and password with {u.full_name}."),
          "success")
    return redirect(url_for("admin.users"))


@bp.route("/users/<int:uid>/reset", methods=["POST"])
@admin_required
def reset_password(uid):
    u = User.query.get_or_404(uid)
    new = request.form.get("new_password") or ""
    if len(new) < 6:
        flash("Use at least 6 characters.", "danger")
        return redirect(url_for("admin.users"))
    u.set_password(new)
    u.must_change_password = True
    log_activity(current_user(), "Administration",
                 f"Reset password for '{u.username}'", request.remote_addr)
    db.session.commit()
    flash(f"Password reset for {u.full_name}. They will be asked to change it.", "success")
    return redirect(url_for("admin.users"))


@bp.route("/users/<int:uid>/toggle", methods=["POST"])
@admin_required
def toggle_user(uid):
    u = User.query.get_or_404(uid)
    if u.id == current_user().id:
        flash("You cannot deactivate your own account.", "danger")
        return redirect(url_for("admin.users"))
    u.is_active = not u.is_active
    log_activity(current_user(), "Administration",
                 f"{'Activated' if u.is_active else 'Deactivated'} '{u.username}'",
                 request.remote_addr)
    db.session.commit()
    flash(f"{u.full_name} is now {'active' if u.is_active else 'deactivated'}.", "success")
    return redirect(url_for("admin.users"))


@bp.route("/users/<int:uid>/delete", methods=["POST"])
@admin_required
def delete_user(uid):
    u = User.query.get_or_404(uid)
    if u.id == current_user().id:
        flash("You cannot delete your own account.", "danger")
        return redirect(url_for("admin.users"))
    if u.username == "Admin":
        flash("The primary administrator account cannot be deleted.", "danger")
        return redirect(url_for("admin.users"))
    name = u.full_name
    db.session.delete(u)
    log_activity(current_user(), "Administration", f"Deleted user '{name}'",
                 request.remote_addr)
    db.session.commit()
    flash(f"{name} removed from ATMOS ERP.", "success")
    return redirect(url_for("admin.users"))


# ---------------- Activity log ----------------
@bp.route("/activity")
@admin_required
def activity():
    q = ActivityLog.query
    module = request.args.get("module", "")
    user = request.args.get("user", "")
    if module:
        q = q.filter(ActivityLog.module == module)
    if user:
        q = q.filter(ActivityLog.username == user)
    rows = q.order_by(ActivityLog.created_at.desc()).limit(400).all()
    modules = sorted({a.module for a in ActivityLog.query.all() if a.module})
    usernames = sorted({a.username for a in ActivityLog.query.all() if a.username})
    return render_template("admin_activity.html", logs=rows, modules=modules,
                           usernames=usernames, f=request.args)


@bp.route("/activity/export.csv")
@admin_required
def export_activity():
    rows = ActivityLog.query.order_by(ActivityLog.created_at.desc()).limit(2000).all()
    headers = ["Timestamp", "User", "Module", "Action", "IP Address"]
    data = [[a.created_at.strftime("%d-%m-%Y %H:%M:%S") if a.created_at else "",
             a.username, a.module, a.action, a.ip_address] for a in rows]
    return csv_response("atmos_activity_log.csv", headers, data)


# ---------------- Settings ----------------
@bp.route("/settings", methods=["GET", "POST"])
@admin_required
def settings_view():
    if request.method == "POST":
        for key, value in request.form.items():
            if key.startswith("setting_"):
                k = key[8:]
                s = Setting.query.filter_by(key=k).first()
                if s:
                    s.value = value
                else:
                    db.session.add(Setting(key=k, value=value))
        log_activity(current_user(), "Administration", "Updated company settings",
                     request.remote_addr)
        db.session.commit()
        flash("Company settings updated.", "success")
        return redirect(url_for("admin.settings_view"))

    rows = Setting.query.order_by(Setting.key).all()
    stats = {
        "users": User.query.count(),
        "projects": Project.query.count(),
        "tasks": Task.query.count(),
        "log_entries": ActivityLog.query.count(),
    }
    return render_template("admin_settings.html", settings_rows=rows, stats=stats)


# ---------------- Notifications ----------------
@bp.route("/notifications/read", methods=["POST"])
@login_required
def mark_read():
    u = current_user()
    Notification.query.filter_by(user_id=u.id, is_read=False).update({"is_read": True})
    db.session.commit()
    return jsonify({"ok": True})
