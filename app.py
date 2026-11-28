"""
ATMOS ERP  |  Atmos Power Pvt Ltd
Enterprise Resource Planning for CBG / Biogas Upgradation / PSA Gas Plant EPC

Run:  python app.py     ->  http://127.0.0.1:5000
"""
import os
from datetime import datetime, date, timedelta

from flask import Flask, g, redirect, url_for, render_template, request

from models import db, Setting, Notification, User
from utils import current_user, inr, fmt_date

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "atmos_erp.db")


def _database_url():
    """Resolve the database URL, preferring a managed database when present.

    Railway injects DATABASE_URL for a provisioned Postgres service. SQLAlchemy
    needs the postgresql:// scheme, while some providers still hand out the
    legacy postgres:// prefix, so normalise it here. Falling back to SQLite
    keeps a local checkout working with no configuration at all.
    """
    url = (os.environ.get("DATABASE_URL")
           or os.environ.get("POSTGRES_URL")
           or "").strip()
    if not url:
        return f"sqlite:///{DB_PATH}"
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    if url.startswith("postgresql://") and "+psycopg" not in url:
        url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
    return url


def _truthy(name, default="0"):
    return os.environ.get(name, default).strip().lower() in ("1", "true", "yes", "on")

NAV = [
    ("Operations", [
        ("dashboard.home", "Dashboard", "grid", "DSH"),
        ("projects.index", "Projects", "layers", "PRJ"),
        ("projects.board", "Project Board", "grid", "BRD"),
        ("sites.index", "Site Management", "map-pin", "SIT"),
        ("build.civil", "Civil Work", "layers", "CIV"),
        ("build.equipment", "Equipment Schedule", "package", "EQP"),
        ("build.timeline", "Project Timeline", "clock", "TML"),
        ("tasks.index", "Tasks", "check-square", "TSK"),
        ("documents.index", "Documents", "file-text", "DOC"),
    ]),
    ("Supply Chain", [
        ("store.index", "Store & Inventory", "package", "STR"),
        ("procurement.index", "Procurement", "shopping-cart", "PRC"),
        ("logistics.index", "Logistics", "truck", "LOG"),
        ("assets.index", "Asset Management", "tool", "AST"),
    ]),
    ("Workplace", [
        ("announcements.index", "Announcements", "bell", "ANN"),
        ("scheduling.calendar_view", "Calendar & Meetings", "calendar", "CAL"),
        ("hr.index", "Human Resources", "users", "HRM"),
        ("procurement.enquiries", "Sales Pipeline", "trending-up", "CRM"),
        ("sites.hse", "Safety (HSE)", "shield", "HSE"),
    ]),
    ("Insights", [
        ("reports.index", "Reports & Analytics", "bar-chart", "RPT"),
    ]),
    ("Administration", [
        ("admin.users", "User Management", "user-check", "USR"),
        ("admin.activity", "Activity Log", "activity", "LOG"),
        ("admin.settings_view", "Company Settings", "settings", "CFG"),
    ]),
]


def create_app():
    app = Flask(__name__, instance_relative_config=False)
    db_url = _database_url()
    secret = (os.environ.get("SECRET_KEY") or os.environ.get("ATMOS_SECRET") or "").strip()
    if not secret:
        if _truthy("ATMOS_PRODUCTION"):
            raise RuntimeError(
                "SECRET_KEY must be set when ATMOS_PRODUCTION is enabled. "
                "Generate one with: python -c \"import secrets; print(secrets.token_hex(32))\"")
        secret = "atmos-power-erp-development-key-not-for-production"

    app.config.update(
        SECRET_KEY=secret,
        SQLALCHEMY_DATABASE_URI=db_url,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SQLALCHEMY_ENGINE_OPTIONS=(
            {"pool_pre_ping": True, "pool_recycle": 280}
            if db_url.startswith("postgresql") else {}
        ),
        JSON_SORT_KEYS=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=_truthy("ATMOS_PRODUCTION"),
        PERMANENT_SESSION_LIFETIME=timedelta(hours=12),
        MAX_CONTENT_LENGTH=16 * 1024 * 1024,
        TEMPLATES_AUTO_RELOAD=False,
    )
    if _truthy("ATMOS_PRODUCTION"):
        # Railway terminates TLS at its edge and forwards over HTTP
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    db.init_app(app)

    # ---- blueprints ----
    from blueprints.auth import bp as auth_bp
    from blueprints.dashboard import bp as dashboard_bp
    from blueprints.projects import bp as projects_bp, tasks_bp, documents_bp
    from blueprints.sites import bp as sites_bp
    from blueprints.store import bp as store_bp
    from blueprints.procurement import bp as procurement_bp
    from blueprints.logistics import bp as logistics_bp
    from blueprints.assets import bp as assets_bp
    from blueprints.scheduling import bp as scheduling_bp
    from blueprints.hr import bp as hr_bp
    from blueprints.reports import bp as reports_bp
    from blueprints.admin import bp as admin_bp
    from blueprints.build import bp as build_bp
    from blueprints.announcements import bp as announcements_bp
    from blueprints.search import bp as search_bp

    for bp in (auth_bp, dashboard_bp, projects_bp, tasks_bp, documents_bp,
               sites_bp, store_bp, procurement_bp, logistics_bp, assets_bp,
               scheduling_bp, hr_bp, reports_bp, admin_bp, build_bp,
               announcements_bp, search_bp):
        app.register_blueprint(bp)

    # ---- request context ----
    @app.before_request
    def _reset_user_cache():
        g._user = None

    @app.context_processor
    def inject_globals():
        u = current_user()
        settings = {}
        unread = 0
        alerts = []
        try:
            settings = {s.key: s.value for s in Setting.query.all()}
            if u:
                alerts = (Notification.query
                          .filter_by(user_id=u.id, is_read=False)
                          .order_by(Notification.created_at.desc()).limit(8).all())
                unread = len(alerts)
        except Exception:
            pass
        endpoints = [e for _, items in NAV for e, *_ in items]
        active = None
        if request.endpoint in endpoints:
            active = request.endpoint
        elif request.blueprint:
            for e in endpoints:
                if e.split(".")[0] == request.blueprint:
                    active = e
                    break
        return dict(current_user=u, nav=NAV, settings=settings,
                    alerts=alerts, unread=unread, today=date.today(),
                    now=datetime.now(), active_nav=active)

    # ---- filters ----
    app.jinja_env.filters["inr"] = inr
    app.jinja_env.filters["date"] = fmt_date

    @app.template_filter("slug")
    def slug(value):
        return "".join(c.lower() if c.isalnum() else "-" for c in str(value)).strip("-")

    @app.route("/")
    def root():
        return redirect(url_for("dashboard.home") if current_user()
                        else url_for("auth.login"))

    @app.route("/healthz")
    def healthz():
        """Railway health check - confirms the process and database are up."""
        try:
            db.session.execute(db.text("SELECT 1"))
            return {"status": "ok", "database": "up"}, 200
        except Exception as exc:
            return {"status": "degraded", "database": str(exc)[:120]}, 503

    @app.errorhandler(404)
    def not_found(e):
        return render_template("error.html", code=404,
                               title="Page not found",
                               message="That screen does not exist in ATMOS ERP. "
                                       "Use the navigation rail to get back to work."), 404

    @app.errorhandler(500)
    def server_error(e):
        db.session.rollback()
        return render_template("error.html", code=500,
                               title="Something broke on our side",
                               message="The action could not be completed. "
                                       "Try again, and tell the administrator if it repeats."), 500

    return app


def init_db(app, force=False):
    """Create the schema and, on an empty database, load starting data.

    Works the same against SQLite or Postgres: emptiness is decided by whether
    any user exists, not by whether a file is on disk. Set SEED_DEMO=1 to load
    the full demonstration dataset; a real deployment leaves it off and starts
    with just the administrator account.
    """
    with app.app_context():
        from sqlalchemy.exc import IntegrityError, OperationalError, ProgrammingError

        if force:
            db.drop_all()

        # Two gunicorn workers can reach this at the same moment. create_all is
        # check-then-create, so the loser of that race sees "already exists" -
        # which is harmless and means the winner did the job.
        try:
            db.create_all()
        except (OperationalError, ProgrammingError) as exc:
            if "already exists" not in str(exc).lower():
                raise
            db.session.rollback()

        try:
            has_users = User.query.first() is not None
        except Exception:
            db.session.rollback()
            has_users = False

        if has_users and not force:
            print("  Existing database loaded.")
            return

        # If another worker seeded between our check and here, the unique
        # constraint on username rejects the duplicate - which is the outcome
        # we want, so treat it as success rather than crashing the boot.
        try:
            if _truthy("SEED_DEMO", "1" if not _truthy("ATMOS_PRODUCTION") else "0"):
                from seed import seed_all
                seed_all()
                print("  Database created with demonstration data.")
            else:
                _bootstrap_admin()
                print("  Database created. Administrator account provisioned.")
        except IntegrityError:
            db.session.rollback()
            print("  Database already initialised by another worker.")


def _bootstrap_admin():
    """Provision a single administrator plus company settings - no demo data."""
    from models import Setting

    username = os.environ.get("ADMIN_USERNAME", "Admin").strip() or "Admin"
    password = os.environ.get("ADMIN_PASSWORD", "Atmos@123")
    admin = User(username=username, emp_code="ATM-ADM-001",
                 full_name=os.environ.get("ADMIN_NAME", "System Administrator"),
                 email=os.environ.get("ADMIN_EMAIL", "erp@atmospower.in"),
                 role="admin", department="Management",
                 designation="ERP Administrator",
                 date_of_joining=date.today(),
                 must_change_password=(password == "Atmos@123"))
    admin.set_password(password)
    db.session.add(admin)

    for key, value in [
        ("company_name", "Atmos Power Pvt Ltd"),
        ("company_tagline", "Committed to the Environment"),
        ("company_address",
         "Plot No. 315, Phase-II, GIDC Vatva, Ahmedabad - 382445, Gujarat, India"),
        ("company_phone", "+91 79 4032 5500"),
        ("company_email", "info@atmospower.in"),
        ("company_website", "https://www.atmospower.in/"),
        ("company_gstin", ""),
        ("financial_year", f"{date.today().year}-{str(date.today().year + 1)[2:]}"),
    ]:
        if not Setting.query.filter_by(key=key).first():
            db.session.add(Setting(key=key, value=value))
    db.session.commit()


app = create_app()

# Under gunicorn there is no __main__ block, so make sure the schema exists.
if _truthy("ATMOS_AUTO_INIT", "1"):
    try:
        init_db(app)
        # gunicorn runs this with --preload, so the master forks after we are
        # done. Drop the pool first: a live socket inherited by two workers
        # gets corrupted the moment both use it.
        with app.app_context():
            db.engine.dispose()
    except Exception as exc:                  # never take the process down for this
        print(f"  Startup database check failed: {exc}")

if __name__ == "__main__":
    import sys
    init_db(app, force="--reset" in sys.argv)
    print("\n" + "=" * 64)
    print("  ATMOS ERP  |  Atmos Power Pvt Ltd")
    print("  Committed to the Environment")
    print("=" * 64)
    port = int(os.environ.get("PORT", 5000))
    print(f"  URL       : http://127.0.0.1:{port}")
    print("  Admin     : Admin / Atmos@123")
    print("  Employee  : mlakhani / Emp@123   (any username from User Management)")
    print("=" * 64 + "\n")
    app.run(debug=not _truthy("ATMOS_PRODUCTION"), host="0.0.0.0", port=port)
