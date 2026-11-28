from datetime import datetime

from flask import (Blueprint, render_template, request, redirect, url_for,
                   session, flash)

from models import db, User, log_activity, Attendance
from utils import current_user, login_required

bp = Blueprint("auth", __name__)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user():
        return redirect(url_for("dashboard.home"))

    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        user = User.query.filter(db.func.lower(User.username) == username.lower()).first()

        if not user or not user.check_password(password):
            flash("Wrong username or password. Check your credentials and try again.", "danger")
            return render_template("login.html", username=username)
        if not user.is_active:
            flash("This account has been deactivated. Contact the administrator.", "danger")
            return render_template("login.html", username=username)

        session.clear()
        session["user_id"] = user.id
        session.permanent = True
        user.last_login = datetime.utcnow()
        log_activity(user, "Auth", "Signed in", request.remote_addr)
        db.session.commit()

        nxt = request.args.get("next")
        return redirect(nxt if nxt and nxt.startswith("/") else url_for("dashboard.home"))

    return render_template("login.html", username="")


@bp.route("/logout")
def logout():
    u = current_user()
    if u:
        log_activity(u, "Auth", "Signed out", request.remote_addr)
        db.session.commit()
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("auth.login"))


@bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    u = current_user()
    if request.method == "POST":
        if request.form.get("form_type") == "password":
            old = request.form.get("current_password") or ""
            new = request.form.get("new_password") or ""
            confirm = request.form.get("confirm_password") or ""
            if not u.check_password(old):
                flash("Current password is not correct.", "danger")
            elif len(new) < 6:
                flash("Use at least 6 characters for the new password.", "danger")
            elif new != confirm:
                flash("The two new passwords do not match.", "danger")
            else:
                u.set_password(new)
                u.must_change_password = False
                log_activity(u, "Auth", "Changed own password", request.remote_addr)
                db.session.commit()
                flash("Password changed.", "success")
        else:
            u.full_name = request.form.get("full_name") or u.full_name
            u.email = request.form.get("email")
            u.phone = request.form.get("phone")
            u.location = request.form.get("location")
            db.session.commit()
            flash("Profile updated.", "success")
        return redirect(url_for("auth.profile"))

    recent = (Attendance.query.filter_by(user_id=u.id)
              .order_by(Attendance.att_date.desc()).limit(12).all())
    return render_template("profile.html", user=u, recent=recent)
