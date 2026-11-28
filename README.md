# ATMOS ERP

An enterprise resource planning system for **Atmos Power Pvt Ltd**, Ahmedabad — EPC contractors for
compressed biogas (CBG) plants, biogas upgradation units, and PSA nitrogen and oxygen plants.

Built with Flask, SQLAlchemy and SQLite. No JavaScript frameworks, no CDN dependencies — it runs
fully offline on a laptop or an office server.

---

## Running it locally

```bash
pip install -r requirements.txt
python app.py
```

Then open **http://localhost:5000** in a browser.

On first run the application creates `atmos_erp.db` and seeds it with the live order book, staff,
inventory, sites, assets and a year of supporting transactions. To start over, delete that file and
run again, or run `python app.py --reset`.

---

## Deploying to Railway

The repository is Railway-ready — `Procfile`, `railway.json`, `.python-version` and a `/healthz`
endpoint are all included. Nixpacks detects Python from `requirements.txt` and builds its own
environment; there is deliberately **no `nixpacks.toml`**, because overriding the install phase
bypasses that environment and breaks the build with `pip: command not found`.

**1. Push the code to GitHub**, then in Railway choose *New Project → Deploy from GitHub repo*.

**2. Add a database.** In the same project, *New → Database → PostgreSQL*. Railway injects
`DATABASE_URL` automatically; the app detects it, normalises the legacy `postgres://` scheme and
switches off SQLite. Without it the app still runs on SQLite, but Railway containers have
**ephemeral disks** — an SQLite file is wiped on every redeploy, so use Postgres for anything real.

**3. Set the variables** under *Service → Variables*:

| Variable | Value | Why |
|---|---|---|
| `SECRET_KEY` | output of `python -c "import secrets; print(secrets.token_hex(32))"` | Signs sessions. The app refuses to boot in production without it |
| `ATMOS_PRODUCTION` | `1` | Secure cookies, proxy headers, debug off |
| `SEED_DEMO` | `0` | Start clean with only the admin account. `1` loads the demo dataset |
| `ADMIN_USERNAME` | `Admin` | First administrator login ID |
| `ADMIN_PASSWORD` | a strong password | Set this — do not ship `Atmos@123` |

`PORT` is provided by Railway and read automatically. `DATABASE_URL` comes from the Postgres
service — do not set it by hand.

**4. Deploy.** Railway builds with Nixpacks and starts gunicorn (2 workers, 4 threads, `--preload`
so the schema is created once in the master process rather than raced by both workers). The health
check at `/healthz` returns `{"status":"ok","database":"up"}` once the schema is live. Generate a
public domain under *Settings → Networking*.

**5. First login.** Sign in as your `ADMIN_USERNAME`, change the password immediately from
**My profile**, then create real users under **Administration → Users**.

### Notes for a real deployment

- **Backups.** Railway Postgres supports scheduled backups — turn them on. The whole system lives in
  that one database.
- **Scaling.** Two gunicorn workers handle a small office comfortably. Raise `--workers` in the
  `Procfile` if you outgrow it; Postgres handles the concurrency that SQLite could not.
- **Uploads.** Documents are tracked by name and revision, not stored as files. If you want actual
  file storage, attach a Railway volume or an S3-compatible bucket — the container filesystem does
  not survive a redeploy.
- **Time zone.** The container runs UTC. Dates entered by hand are unaffected; if timestamps look
  shifted, set `TZ=Asia/Kolkata` in the variables.

### Sign-in credentials

| Access level | Login ID | Password |
|---|---|---|
| Administrator | `Admin` | `Atmos@123` |
| Manager | `mlakhani` | `Emp@123` |
| Employee | `dpandya`, `schauhan`, `ssolanki`, `ashish`, `sekhar`, `rohit`, `arjunbhai` | `Emp@123` |

### Staff on the system

| Name | Login ID | Department | Role |
|---|---|---|---|
| Montu Lakhani | `mlakhani` | Management | Manager |
| Deep Pandya | `dpandya` | Sales & Marketing | Employee |
| Sachin Chauhan | `schauhan` | Sales & Marketing | Employee |
| Sachin Solanki | `ssolanki` | Purchase | Employee |
| Ashish | `ashish` | Design | Employee |
| Sekhar | `sekhar` | HR | Employee |
| Rohit | `rohit` | HR | Employee |
| Arjunbhai | `arjunbhai` | Accounting | Employee |

Further departments are available when you create users — Projects, Production, Stores, Logistics,
Site Execution, QA/QC & HSE, Service and IT & Systems — so the list grows as the team does.

Change the administrator password from **My profile** before putting this on a shared network.

---

## Access levels

| | Employee | Manager | Administrator |
|---|---|---|---|
| View all operational modules | ✓ | ✓ | ✓ |
| Create and edit records | ✓ | ✓ | ✓ |
| Read announcements for them | ✓ | ✓ | ✓ |
| Approve leave | | ✓ | ✓ |
| Publish announcements | | ✓ | ✓ |
| Delete master records | | | ✓ |
| Provision users, reset passwords | | | ✓ |
| Company settings, activity log | | | ✓ |

Administrators create accounts from **Administration → Users**, issuing a login ID and password and
optionally forcing a password change at first sign-in.

---

## Modules

**Operations**
- **Dashboard** — order book, billing position, schedule health, sites, stock and safety on one panel
- **Projects** — the job register. Each job file carries milestones (weighted, driving progress
  automatically), tasks, documents, dispatches, material issues and review meetings. Milestones
  tick off in one click and the job's progress and health update without a page reload
- **Project Board** — every live job as a card, grouped by execution stage. Drag a card between
  stages, or nudge progress up and down from the card. Changes save instantly and the card's
  colour follows the job's schedule health
- **Sites** — mobilised sites with daily progress reports; filing a DPR updates the site's progress
  and manpower
- **HSE** — near misses, unsafe acts and incidents, with a days-since-lost-time-injury counter
- **Tasks** — a kanban board across Open / In Progress / On Hold / Completed
- **Documents** — P&IDs, GA drawings, datasheets, QAPs and manuals with revision control
- **Announcements** — a company noticeboard for policy changes, holiday schedules, safety
  stand-downs and wins. Notices can go to everyone or to a single department, be pinned to the top,
  be scheduled to go live on a future date and expire on their own. Managers and administrators
  publish; everyone reads. Live notices surface on the dashboard
- **Civil Work** — the digester construction sequence, activity by activity: excavation, sand
  filling, PCC, RCC raft casting, RCC wall casting, internal plaster, external painting and
  backfilling. One click drops the standard eight-step sequence onto a new structure
- **Equipment Schedule** — the bill of equipment per plant (agitators, feed pumps, membrane
  balloon, solid-liquid separator, purification system, booster compressor and the rest), each
  line carrying capacity, quantity, make, price, package and whether it sits in Atmos Power or
  client scope, tracked from Ordered through Under Manufacturing, Inspected, Dispatched to Installed
- **Project Timeline** — the post-PO execution schedule, with every activity marked Atmos Power or
  client scope so it is obvious which side is holding up the job

**Supply chain**
- **Stores** — item master and live stock, showing opening balance, quantity received, quantity
  consumed and what is left, with a used-percentage bar per item. Every item carries a type
  (Raw Material, Bought Out, Consumable, Capital Item, Spare, Tool & Tackle, Safety Item) alongside
  its category. Goods receipts and issues post against a job, and issuing more than the balance is
  blocked
- **Procurement** — purchase orders and the vendor master with spend rolled up per vendor
- **Logistics** — consignments from the works to site, with on-time delivery performance
- **CRM** — the sales enquiry funnel from first contact to order

**Workplace**
- **Calendar** — month grid with room booking. Double-booking a room is rejected with the clashing
  meeting named
- **HR** — employee directory, attendance and leave. Each entry records in time, out time and the
  hours worked, calculated live as you type, with a one-click button to fill the standard
  09:00–18:00 shift for everyone present. Attendance can be marked or corrected for
  **any past date** as well as today; re-saving a day overwrites it rather than duplicating, leaving
  a row blank clears that person's mark, and future dates are refused. Every entry records who
  marked it and when. A **monthly register** shows the whole month as a grid with days-present
  totalled for payroll, and exports to CSV in the P/A/L/S/H/W format
- **Assets** — plant and equipment with straight-line depreciation and a maintenance cost history

**Insights**
- **Reports** — 13 branded PDF packs on the company letterhead, plus CSV extracts of every register

---

## Reports and exports

Every register has a **CSV** button that respects the filters currently applied, so what you export
is what you see on screen. CSV files carry a company header block for filing.

The report centre generates 15 PDF packs with the Atmos Power letterhead, KPI strips, tables and
charts: project status, order book, milestones, site progress, inventory valuation, stock ledger,
logistics, assets and depreciation, procurement, sales pipeline, HSE, attendance, and a consolidated
management summary, plus civil work progress, the equipment schedule and the execution timeline.

---

## Live order book

The system is seeded with all 18 current jobs:

| Job | Line | Client | Scope |
|---|---|---|---|
| 1433 | CBG | Jaivamrit Energies LLP | 3 TPD turnkey |
| 1434 | CBG | Shivarth Krishi Bio Energy LLP | 3 TPD turnkey |
| 1435 | N2 | Tailstorm Health / Medivant Healthcare | 36 CMH @ 99.99% PSA N₂ |
| 1436 | O2 | IIT (BHU) | 5 CMH @ 91% PSA O₂ |
| 1437 | CBG | Kesari Renewable Energy LLP | 3 TPD turnkey |
| 1438 | CBG | Reeva, Sangali | 6 TPD |
| 1439 | BGU | OPLUS Agrovet | 750 CMH two-stage BGU |
| 1440 | BGU | Natural Sugar & Allied Industries | 600 NCMH |
| 1443 | BGU | Sundaram Fab Pvt Ltd | 150 CMH |
| 1447 | BGU | Shree Balaji BioCNG | 1000 CMH |
| 1448 | N2 | Ingersoll-Rand (India) | 500 CMH @ 99.9% |
| 1449 | CBG | Darsh, Bharuch | 3 TPD |
| 1451 | N2 | Badri Cotsyn | 3 CMH @ 99.999% |
| 1452 | N2 | Viaz Tyre | 70 NCMH @ 99.999% |
| 1453 | O2 | Atrium, Pune | 30 Nm³/hr |
| 1456 | CBG | Axora, Kadi | 9 TPD |
| 1458 | CBG | Sohamvan, Morbi | 3 TPD |
| 1459 | CBG | Kasht Bhanjan, Amreli | 3 TPD |

---

## Technical notes

```
atmos_erp/
├── app.py              application factory, navigation, error handlers
├── models.py           27 SQLAlchemy models
├── seed.py             deterministic seed data
├── utils.py            auth decorators, CSV helper, Indian number formatting
├── Procfile            gunicorn start command
├── railway.json        Railway build, start and health check config
├── .python-version     Python version Nixpacks builds against
├── .env.example        every environment variable, documented
├── blueprints/         15 route modules
├── templates/          37 Jinja templates
└── static/
    ├── css/atmos.css   the complete design system
    ├── js/atmos.js     modals, filters, table sorting
    └── js/charts.js    dependency-free SVG chart engine
```

- **Authentication** is session based, with password hashing via Werkzeug.
- **Charts** are rendered as SVG by `charts.js` — bars, grouped bars, horizontal bars, donuts and
  line/area. Nothing is fetched from a CDN.
- **No financial data.** The system deliberately holds no order values, rates, costs or prices.
  Every module reports in counts, quantities, progress and dates instead, so the ERP can be
  shared across the team without exposing commercial figures.
- **Backups** are a file copy: `atmos_erp.db` holds everything.
- **Deployment** is handled: gunicorn, Postgres detection, proxy-aware sessions and a health check
  are all wired in. See the Railway section above.

---

## The 3 TPD CBG build, as modelled

Each CBG job is seeded with the standard build so the system is useful from the first login:

- **Civil**: the eight digester activities, repeated for the digester and the slurry preparation tank
- **Equipment**: the twenty-line schedule, split between Atmos Power supply and the six client-scope
  items (Napier harvester, fire fighting, gas odorizer, genset, plant lighting & CCTV, weigh bridge)
- **Timeline**: the twenty-four post-PO activities, from detailed engineering through to
  commissioning on gas generation, each tagged with its owning scope

Dates are laid out from each job's own start date, so the schedule is plausible rather than generic.
Edit any of it from the module screens — nothing is hardcoded.

---

*Atmos Power Pvt Ltd · Plot No. 315, Phase-II, GIDC Vatva, Ahmedabad 382445 · atmospower.in*
