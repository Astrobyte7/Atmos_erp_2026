"""
ATMOS ERP - Data model
Atmos Power Pvt Ltd | CBG / Biogas Upgradation / PSA N2 & O2 - EPC
"""
from datetime import datetime, date, timedelta
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()


# --------------------------------------------------------------------------
# People & access
# --------------------------------------------------------------------------
class User(db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False)
    emp_code = db.Column(db.String(24), unique=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(120))
    phone = db.Column(db.String(32))
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(24), default="employee")     # admin | manager | employee
    department = db.Column(db.String(64))
    designation = db.Column(db.String(80))
    location = db.Column(db.String(80), default="Ahmedabad")
    date_of_joining = db.Column(db.Date)
    is_active = db.Column(db.Boolean, default=True)
    must_change_password = db.Column(db.Boolean, default=False)
    last_login = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def set_password(self, raw):
        self.password_hash = generate_password_hash(raw)

    def check_password(self, raw):
        return check_password_hash(self.password_hash, raw)

    @property
    def is_admin(self):
        return self.role == "admin"

    @property
    def initials(self):
        parts = [p for p in (self.full_name or "").split() if p]
        return "".join(p[0].upper() for p in parts[:2]) or "U"

    def __repr__(self):
        return f"<User {self.username}>"


# --------------------------------------------------------------------------
# Clients & projects
# --------------------------------------------------------------------------
class Client(db.Model):
    __tablename__ = "clients"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    contact_person = db.Column(db.String(120))
    email = db.Column(db.String(120))
    phone = db.Column(db.String(32))
    city = db.Column(db.String(80))
    state = db.Column(db.String(80))
    gstin = db.Column(db.String(24))
    segment = db.Column(db.String(40))           # CBG | BGU | N2 | O2
    projects = db.relationship("Project", backref="client", lazy=True)


class Project(db.Model):
    __tablename__ = "projects"
    id = db.Column(db.Integer, primary_key=True)
    job_no = db.Column(db.String(16), unique=True, nullable=False)
    category = db.Column(db.String(12), nullable=False)     # CBG | BGU | N2 | O2
    client_id = db.Column(db.Integer, db.ForeignKey("clients.id"))
    client_name = db.Column(db.String(160), nullable=False)
    scope = db.Column(db.Text)
    capacity = db.Column(db.String(64))
    status = db.Column(db.String(32), default="In Progress")
    stage = db.Column(db.String(40), default="Engineering")
    progress = db.Column(db.Integer, default=0)
    priority = db.Column(db.String(16), default="Medium")
    po_date = db.Column(db.Date)
    start_date = db.Column(db.Date)
    target_date = db.Column(db.Date)
    site_location = db.Column(db.String(120))
    state = db.Column(db.String(80))
    manager_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    remarks = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    manager = db.relationship("User", foreign_keys=[manager_id])
    milestones = db.relationship("Milestone", backref="project",
                                 lazy=True, cascade="all, delete-orphan")

    @property
    def days_left(self):
        if not self.target_date:
            return None
        return (self.target_date - date.today()).days

    @property
    def health(self):
        """Schedule health derived from elapsed time vs progress."""
        if self.status == "Completed":
            return "On Track"
        if not (self.start_date and self.target_date):
            return "On Track"
        total = (self.target_date - self.start_date).days or 1
        elapsed = (date.today() - self.start_date).days
        expected = max(0, min(100, elapsed / total * 100))
        gap = (self.progress or 0) - expected
        if gap < -18:
            return "Critical"
        if gap < -7:
            return "At Risk"
        return "On Track"


class Milestone(db.Model):
    __tablename__ = "milestones"
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=False)
    name = db.Column(db.String(140), nullable=False)
    weightage = db.Column(db.Integer, default=10)
    planned_date = db.Column(db.Date)
    actual_date = db.Column(db.Date)
    status = db.Column(db.String(24), default="Pending")   # Pending|In Progress|Completed|Delayed
    remarks = db.Column(db.String(240))


class Task(db.Model):
    __tablename__ = "tasks"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"))
    assigned_to = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    due_date = db.Column(db.Date)
    priority = db.Column(db.String(16), default="Medium")
    status = db.Column(db.String(24), default="Open")     # Open|In Progress|Completed|On Hold
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    project = db.relationship("Project")
    owner = db.relationship("User", foreign_keys=[assigned_to])

    @property
    def is_overdue(self):
        return (self.due_date and self.status != "Completed"
                and self.due_date < date.today())


class Document(db.Model):
    __tablename__ = "documents"
    id = db.Column(db.Integer, primary_key=True)
    doc_no = db.Column(db.String(48))
    title = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(60))     # P&ID | GA Drawing | Datasheet | QAP | O&M Manual
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"))
    revision = db.Column(db.String(12), default="R0")
    status = db.Column(db.String(28), default="For Approval")
    issued_on = db.Column(db.Date, default=date.today)
    uploaded_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    file_name = db.Column(db.String(200))
    project = db.relationship("Project")
    uploader = db.relationship("User")


# --------------------------------------------------------------------------
# Calendar & meetings
# --------------------------------------------------------------------------
class MeetingRoom(db.Model):
    __tablename__ = "meeting_rooms"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    capacity = db.Column(db.Integer, default=8)
    location = db.Column(db.String(120))
    facilities = db.Column(db.String(200))
    is_active = db.Column(db.Boolean, default=True)


class Meeting(db.Model):
    __tablename__ = "meetings"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    agenda = db.Column(db.Text)
    meeting_date = db.Column(db.Date, nullable=False)
    start_time = db.Column(db.String(8), nullable=False)   # HH:MM
    end_time = db.Column(db.String(8), nullable=False)
    room_id = db.Column(db.Integer, db.ForeignKey("meeting_rooms.id"))
    mode = db.Column(db.String(24), default="In Person")   # In Person | Video Call | Site Visit
    meeting_type = db.Column(db.String(40), default="Internal Review")
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"))
    organizer_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    attendees = db.Column(db.String(400))
    status = db.Column(db.String(20), default="Scheduled")
    minutes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    room = db.relationship("MeetingRoom")
    project = db.relationship("Project")
    organizer = db.relationship("User")


# --------------------------------------------------------------------------
# Store / inventory
# --------------------------------------------------------------------------
class StoreItem(db.Model):
    __tablename__ = "store_items"
    id = db.Column(db.Integer, primary_key=True)
    item_code = db.Column(db.String(32), unique=True, nullable=False)
    name = db.Column(db.String(200), nullable=False)
    category = db.Column(db.String(60))
    uom = db.Column(db.String(16), default="Nos")
    quantity = db.Column(db.Float, default=0)
    min_level = db.Column(db.Float, default=0)
    rack_location = db.Column(db.String(60))
    vendor_id = db.Column(db.Integer, db.ForeignKey("vendors.id"))
    hsn_code = db.Column(db.String(20))
    item_type = db.Column(db.String(32), default="Consumable")
    opening_qty = db.Column(db.Float, default=0)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow)
    vendor = db.relationship("Vendor")

    @property
    def received_qty(self):
        """Total quantity taken into stock through goods receipts."""
        total = db.session.query(db.func.sum(StockMove.quantity)).filter(
            StockMove.item_id == self.id, StockMove.move_type == "IN").scalar()
        return round(total or 0, 2)

    @property
    def consumed_qty(self):
        """Total quantity issued out of stock to jobs."""
        total = db.session.query(db.func.sum(StockMove.quantity)).filter(
            StockMove.item_id == self.id, StockMove.move_type == "OUT").scalar()
        return round(total or 0, 2)

    @property
    def total_inward(self):
        """Opening balance plus everything received."""
        return round((self.opening_qty or 0) + self.received_qty, 2)

    @property
    def consumed_pct(self):
        inward = self.total_inward
        if inward <= 0:
            return 0
        return min(100, round(self.consumed_qty / inward * 100))

    @property
    def stock_state(self):
        if (self.quantity or 0) <= 0:
            return "Out of Stock"
        if (self.quantity or 0) <= (self.min_level or 0):
            return "Low Stock"
        return "In Stock"


class StockMove(db.Model):
    __tablename__ = "stock_moves"
    id = db.Column(db.Integer, primary_key=True)
    item_id = db.Column(db.Integer, db.ForeignKey("store_items.id"), nullable=False)
    move_type = db.Column(db.String(8), nullable=False)   # IN | OUT
    quantity = db.Column(db.Float, nullable=False)
    ref_no = db.Column(db.String(48))
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"))
    move_date = db.Column(db.Date, default=date.today)
    handled_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    remarks = db.Column(db.String(240))

    item = db.relationship("StoreItem")
    project = db.relationship("Project")
    user = db.relationship("User")


# --------------------------------------------------------------------------
# Procurement
# --------------------------------------------------------------------------
class Vendor(db.Model):
    __tablename__ = "vendors"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    category = db.Column(db.String(80))
    contact_person = db.Column(db.String(120))
    email = db.Column(db.String(120))
    phone = db.Column(db.String(32))
    city = db.Column(db.String(80))
    gstin = db.Column(db.String(24))
    rating = db.Column(db.Integer, default=4)
    is_approved = db.Column(db.Boolean, default=True)


class PurchaseOrder(db.Model):
    __tablename__ = "purchase_orders"
    id = db.Column(db.Integer, primary_key=True)
    po_no = db.Column(db.String(40), unique=True, nullable=False)
    vendor_id = db.Column(db.Integer, db.ForeignKey("vendors.id"))
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"))
    description = db.Column(db.String(300))
    po_date = db.Column(db.Date, default=date.today)
    delivery_date = db.Column(db.Date)
    status = db.Column(db.String(28), default="Released")  # Draft|Released|Partially Received|Received|Cancelled
    raised_by = db.Column(db.Integer, db.ForeignKey("users.id"))

    vendor = db.relationship("Vendor")
    project = db.relationship("Project")


class Enquiry(db.Model):
    __tablename__ = "enquiries"
    id = db.Column(db.Integer, primary_key=True)
    company = db.Column(db.String(180), nullable=False)
    contact_person = db.Column(db.String(120))
    phone = db.Column(db.String(32))
    email = db.Column(db.String(120))
    category = db.Column(db.String(12), default="CBG")
    requirement = db.Column(db.String(300))
    stage = db.Column(db.String(28), default="Enquiry")   # Enquiry|Offer Submitted|Negotiation|Won|Lost
    source = db.Column(db.String(60))
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    enquiry_date = db.Column(db.Date, default=date.today)
    next_followup = db.Column(db.Date)
    remarks = db.Column(db.String(300))
    owner = db.relationship("User")


# --------------------------------------------------------------------------
# Logistics
# --------------------------------------------------------------------------
class Consignment(db.Model):
    __tablename__ = "consignments"
    id = db.Column(db.Integer, primary_key=True)
    lr_no = db.Column(db.String(40), unique=True, nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"))
    description = db.Column(db.String(300))
    transporter = db.Column(db.String(120))
    vehicle_no = db.Column(db.String(32))
    driver_name = db.Column(db.String(80))
    driver_phone = db.Column(db.String(32))
    from_location = db.Column(db.String(120), default="Ahmedabad Works")
    to_location = db.Column(db.String(160))
    dispatch_date = db.Column(db.Date)
    expected_date = db.Column(db.Date)
    delivered_date = db.Column(db.Date)
    gross_weight = db.Column(db.Float, default=0)         # MT
    packages = db.Column(db.Integer, default=1)
    eway_bill = db.Column(db.String(40))
    status = db.Column(db.String(28), default="In Transit")  # Planned|In Transit|Delivered|Delayed
    remarks = db.Column(db.String(300))
    project = db.relationship("Project")


# --------------------------------------------------------------------------
# Sites
# --------------------------------------------------------------------------
class Site(db.Model):
    __tablename__ = "sites"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"))
    location = db.Column(db.String(160))
    state = db.Column(db.String(80))
    incharge_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    mobilised_on = db.Column(db.Date)
    target_completion = db.Column(db.Date)
    manpower = db.Column(db.Integer, default=0)
    current_activity = db.Column(db.String(200))
    progress = db.Column(db.Integer, default=0)
    status = db.Column(db.String(28), default="Active")   # Active|Mobilising|Commissioning|Closed
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)

    project = db.relationship("Project")
    incharge = db.relationship("User")
    reports = db.relationship("SiteReport", backref="site",
                              lazy=True, cascade="all, delete-orphan")


class SiteReport(db.Model):
    """Daily Progress Report (DPR)."""
    __tablename__ = "site_reports"
    id = db.Column(db.Integer, primary_key=True)
    site_id = db.Column(db.Integer, db.ForeignKey("sites.id"), nullable=False)
    report_date = db.Column(db.Date, default=date.today)
    manpower = db.Column(db.Integer, default=0)
    weather = db.Column(db.String(40), default="Clear")
    work_done = db.Column(db.Text)
    planned_next = db.Column(db.Text)
    issues = db.Column(db.Text)
    safety_note = db.Column(db.String(300))
    progress = db.Column(db.Integer, default=0)
    reported_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    reporter = db.relationship("User")


class HSEIncident(db.Model):
    __tablename__ = "hse_incidents"
    id = db.Column(db.Integer, primary_key=True)
    ref_no = db.Column(db.String(32))
    site_id = db.Column(db.Integer, db.ForeignKey("sites.id"))
    incident_date = db.Column(db.Date, default=date.today)
    incident_type = db.Column(db.String(60))     # Near Miss | First Aid | Unsafe Act | Property Damage
    severity = db.Column(db.String(20), default="Low")
    description = db.Column(db.Text)
    corrective_action = db.Column(db.Text)
    status = db.Column(db.String(24), default="Open")
    reported_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    site = db.relationship("Site")


# --------------------------------------------------------------------------
# Assets
# --------------------------------------------------------------------------
class Asset(db.Model):
    __tablename__ = "assets"
    id = db.Column(db.Integer, primary_key=True)
    asset_code = db.Column(db.String(32), unique=True, nullable=False)
    name = db.Column(db.String(180), nullable=False)
    category = db.Column(db.String(60))
    make_model = db.Column(db.String(140))
    serial_no = db.Column(db.String(80))
    purchase_date = db.Column(db.Date)
    useful_life = db.Column(db.Integer, default=10)       # years
    location = db.Column(db.String(140))
    assigned_to = db.Column(db.Integer, db.ForeignKey("users.id"))
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"))
    status = db.Column(db.String(28), default="In Use")   # In Use|Idle|Under Maintenance|Scrapped
    condition = db.Column(db.String(24), default="Good")
    warranty_upto = db.Column(db.Date)
    next_service = db.Column(db.Date)
    remarks = db.Column(db.String(240))

    holder = db.relationship("User")
    project = db.relationship("Project")
    logs = db.relationship("AssetLog", backref="asset",
                           lazy=True, cascade="all, delete-orphan")


class AssetLog(db.Model):
    __tablename__ = "asset_logs"
    id = db.Column(db.Integer, primary_key=True)
    asset_id = db.Column(db.Integer, db.ForeignKey("assets.id"), nullable=False)
    log_date = db.Column(db.Date, default=date.today)
    log_type = db.Column(db.String(40), default="Preventive Maintenance")
    description = db.Column(db.String(300))
    done_by = db.Column(db.String(120))
    next_due = db.Column(db.Date)


# --------------------------------------------------------------------------
# HR
# --------------------------------------------------------------------------
class Attendance(db.Model):
    __tablename__ = "attendance"
    __table_args__ = (
        db.UniqueConstraint("user_id", "att_date", name="uq_attendance_user_date"),
    )
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    att_date = db.Column(db.Date, default=date.today, index=True)
    status = db.Column(db.String(20), default="Present")   # Present|Absent|Leave|Site Duty|Half Day
    in_time = db.Column(db.String(8))
    out_time = db.Column(db.String(8))
    work_location = db.Column(db.String(80), default="Head Office")
    remarks = db.Column(db.String(200))
    marked_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    marked_at = db.Column(db.DateTime, default=datetime.utcnow)
    user = db.relationship("User", foreign_keys=[user_id])
    marker = db.relationship("User", foreign_keys=[marked_by])

    # Statuses that count as a working day present
    PRESENT_STATES = ("Present", "Site Duty", "Half Day")

    @property
    def hours_worked(self):
        """Clock hours between in and out, when both are recorded."""
        if not self.in_time or not self.out_time:
            return None
        try:
            h1, m1 = (int(x) for x in self.in_time.split(":")[:2])
            h2, m2 = (int(x) for x in self.out_time.split(":")[:2])
        except (ValueError, AttributeError):
            return None
        mins = (h2 * 60 + m2) - (h1 * 60 + m1)
        if mins <= 0:                      # night shift crossing midnight
            mins += 24 * 60
        return round(mins / 60, 1)

    @property
    def day_value(self):
        """How much of a working day this record represents."""
        if self.status == "Half Day":
            return 0.5
        return 1.0 if self.status in ("Present", "Site Duty") else 0.0


class LeaveRequest(db.Model):
    __tablename__ = "leave_requests"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    leave_type = db.Column(db.String(28), default="Casual Leave")
    from_date = db.Column(db.Date)
    to_date = db.Column(db.Date)
    days = db.Column(db.Float, default=1)
    reason = db.Column(db.String(300))
    status = db.Column(db.String(20), default="Pending")
    applied_on = db.Column(db.DateTime, default=datetime.utcnow)
    approver_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    user = db.relationship("User", foreign_keys=[user_id])


# --------------------------------------------------------------------------
# System
# --------------------------------------------------------------------------
class ActivityLog(db.Model):
    __tablename__ = "activity_log"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    username = db.Column(db.String(64))
    module = db.Column(db.String(40))
    action = db.Column(db.String(240))
    ip_address = db.Column(db.String(64))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Notification(db.Model):
    __tablename__ = "notifications"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    message = db.Column(db.String(300), nullable=False)
    link = db.Column(db.String(200))
    level = db.Column(db.String(20), default="info")
    is_read = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


# --------------------------------------------------------------------------
# Plant build - civil work, equipment schedule and project timeline
# --------------------------------------------------------------------------
class CivilWork(db.Model):
    """Civil construction activities, e.g. the digester work sequence."""
    __tablename__ = "civil_works"
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=False)
    structure = db.Column(db.String(60), default="Digester")   # Digester | Slurry Tank | Control Room
    sn = db.Column(db.Integer, default=1)
    activity = db.Column(db.String(160), nullable=False)
    contractor = db.Column(db.String(120))
    planned_start = db.Column(db.Date)
    planned_end = db.Column(db.Date)
    actual_start = db.Column(db.Date)
    actual_end = db.Column(db.Date)
    progress = db.Column(db.Integer, default=0)
    status = db.Column(db.String(24), default="Pending")   # Pending|In Progress|Completed|Delayed
    remarks = db.Column(db.String(300))
    project = db.relationship("Project")


class Equipment(db.Model):
    """Equipment schedule / bill of materials for a plant package."""
    __tablename__ = "equipment"
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=False)
    sn = db.Column(db.Integer, default=1)
    description = db.Column(db.String(240), nullable=False)
    capacity = db.Column(db.String(80))
    qty = db.Column(db.String(24), default="1")
    make = db.Column(db.String(120))
    scope = db.Column(db.String(20), default="Atmos Power")   # Atmos Power | Client
    package = db.Column(db.String(60), default="Digester")
    status = db.Column(db.String(28), default="Not Started")
    # Not Started | Ordered | Under Manufacturing | Inspected | Dispatched | Installed
    vendor_id = db.Column(db.Integer, db.ForeignKey("vendors.id"))
    remark = db.Column(db.String(400))
    project = db.relationship("Project")
    vendor = db.relationship("Vendor")


class TimelineActivity(db.Model):
    """Post-PO execution timeline, split by Atmos Power / Client scope."""
    __tablename__ = "timeline_activities"
    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=False)
    sn = db.Column(db.Integer, default=1)
    activity = db.Column(db.String(400), nullable=False)
    scope = db.Column(db.String(20), default="Atmos Power")   # Atmos Power | Client
    planned_start = db.Column(db.Date)
    planned_end = db.Column(db.Date)
    actual_end = db.Column(db.Date)
    status = db.Column(db.String(24), default="Pending")
    progress = db.Column(db.Integer, default=0)
    remarks = db.Column(db.String(300))
    project = db.relationship("Project")

    @property
    def is_delayed(self):
        if self.status == "Completed" or not self.planned_end:
            return False
        return self.planned_end < date.today()


class Announcement(db.Model):
    """Company-wide notices - policy, holidays, safety alerts, wins."""
    __tablename__ = "announcements"
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    body = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(40), default="General")
    # General | Policy | Holiday | Safety | Achievement | Maintenance | Urgent
    priority = db.Column(db.String(16), default="Normal")     # Normal | Important | Urgent
    audience = db.Column(db.String(64), default="All")        # All | a department name
    posted_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    publish_from = db.Column(db.Date, default=date.today)
    expires_on = db.Column(db.Date)
    is_pinned = db.Column(db.Boolean, default=False)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    author = db.relationship("User")

    @property
    def is_live(self):
        today = date.today()
        if not self.is_active:
            return False
        if self.publish_from and self.publish_from > today:
            return False
        if self.expires_on and self.expires_on < today:
            return False
        return True

    @property
    def state(self):
        today = date.today()
        if not self.is_active:
            return "Archived"
        if self.publish_from and self.publish_from > today:
            return "Scheduled"
        if self.expires_on and self.expires_on < today:
            return "Expired"
        return "Live"

    def visible_to(self, user):
        if not self.is_live:
            return False
        return self.audience in ("All", None, "") or self.audience == user.department


class Setting(db.Model):
    __tablename__ = "settings"
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(64), unique=True, nullable=False)
    value = db.Column(db.String(400))


def log_activity(user, module, action, ip=None):
    entry = ActivityLog(
        user_id=getattr(user, "id", None),
        username=getattr(user, "username", "system"),
        module=module, action=action, ip_address=ip,
    )
    db.session.add(entry)
