"""Shared helpers - access control, exports, formatting."""
import csv
import io
from datetime import datetime, date
from functools import wraps

from flask import session, redirect, url_for, flash, g, request, Response

from models import User


# --------------------------------------------------------------------------
# Access control
# --------------------------------------------------------------------------
def current_user():
    if "user_id" not in session:
        return None
    if getattr(g, "_user", None) is None:
        g._user = User.query.get(session["user_id"])
    return g._user


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            flash("Sign in to continue.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        u = current_user()
        if not u:
            return redirect(url_for("auth.login", next=request.path))
        if not u.is_admin:
            flash("That area is restricted to administrators.", "danger")
            return redirect(url_for("dashboard.home"))
        return view(*args, **kwargs)
    return wrapped


# --------------------------------------------------------------------------
# Parsing
# --------------------------------------------------------------------------
def parse_date(value):
    if not value:
        return None
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(value.strip(), fmt).date()
        except (ValueError, AttributeError):
            continue
    return None


def parse_float(value, default=0.0):
    try:
        return float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        return default


def parse_int(value, default=0):
    try:
        return int(float(str(value).replace(",", "").strip()))
    except (TypeError, ValueError):
        return default


# --------------------------------------------------------------------------
# Formatting
# --------------------------------------------------------------------------
def inr(value, decimals=2):
    """Indian digit grouping: 1234567.5 -> 12,34,567.50"""
    try:
        value = float(value or 0)
    except (TypeError, ValueError):
        return "0"
    neg = value < 0
    value = abs(value)
    whole = int(value)
    frac = value - whole
    s = str(whole)
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        s = ",".join(parts) + "," + tail
    if decimals:
        s += ("%.*f" % (decimals, frac))[1:]
    return ("-" if neg else "") + s


def fmt_date(value, fmt="%d %b %Y"):
    if not value:
        return "—"
    return value.strftime(fmt)


def days_between(a, b):
    if not a or not b:
        return None
    return (a - b).days


# --------------------------------------------------------------------------
# CSV export
# --------------------------------------------------------------------------
def csv_response(filename, headers, rows):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Atmos Power Pvt Ltd - " + filename.replace("_", " ").replace(".csv", "").title()])
    writer.writerow(["Generated", datetime.now().strftime("%d %b %Y %H:%M")])
    writer.writerow([])
    writer.writerow(headers)
    for r in rows:
        writer.writerow(["" if c is None else c for c in r])
    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


def val(obj, attr, default="—"):
    v = getattr(obj, attr, None)
    if v is None or v == "":
        return default
    if isinstance(v, (date, datetime)):
        return v.strftime("%d-%m-%Y")
    return v
