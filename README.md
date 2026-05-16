# SkillSync — Skill Exchange Platform

A full-stack web application built with Flask and Oracle Database that allows users to exchange skills with each other. Users can list skills they offer, browse skills others offer, and create skill exchange sessions with a complete lifecycle management system.

---

## Project Overview

SkillSync is a Database Systems project that enables peer-to-peer skill exchange. Users register, set up profiles, list their skills, and connect with others for mutual learning sessions. The platform includes an admin panel, audit logging, a session notepad, and a mutual feedback system.

---

## Project Structure

```
skillsync/
│
├── app.py                      # Flask app factory and run
├── config.py                   # DB credentials and settings
├── requirements.txt            # pip dependencies
│
├── routes/
│   ├── auth.py                 # Login, register, logout, setup profile
│   ├── dashboard.py            # Dashboard with stats
│   ├── skills.py               # Browse, add, edit, delete skills and session creation
│   ├── users.py                # Browse users, view profiles, edit own profile
│   ├── sessions.py             # Session lifecycle, counter-requests, feedback
│   └── admin.py                # Admin panel: users, skills, categories, logs
│
├── utils/
│   ├── db.py                   # Oracle connection pool and query helpers
│   ├── decorators.py           # login_required, admin_required, active_required
│   └── helpers.py              # File upload, star ratings, pagination, date format
│
├── sql/
│   ├── 01_create_user.sql      # Create Oracle user
│   ├── 02_schema.sql           # All 8 tables + constraints + indexes
│   ├── 03_triggers.sql         # 4 Oracle triggers
│   ├── 04_views.sql            # Database views for reporting
│   └── 05_seed_data.sql        # Sample data
│
├── templates/                  # Jinja2 HTML templates
│   ├── base.html               # Sidebar layout
│   ├── auth/                   # login, register, setup_profile
│   ├── skills/                 # browse, detail, my_skills, skill_form
│   ├── users/                  # browse, profile
│   ├── sessions/               # list, detail
│   ├── profile/                # edit
│   ├── admin/                  # dashboard, users, skills, categories, logs
│   └── errors/                 # 403, 404, 500
│
└── static/
    ├── css/style.css           # Custom sidebar layout and component styles
    ├── js/main.js              # Sidebar toggle and UI helpers
    └── uploads/                # Profile pictures (auto-created)
```

---

## Features

- Registration and Login with bcrypt password hashing
- Profile setup with photo upload
- Browse skills with search by name, category, and user
- Add, Edit, Delete, and Toggle own skills
- Skill exchange session lifecycle system:
  - Pending → Active (both requests accepted) → Completed (both feedback given)
  - Pending → Cancelled
- Shared session notepad (CLOB) — both participants can read and write
- Mutual feedback system with 1 to 5 star ratings and comments
- Admin panel:
  - Activate and deactivate users
  - Activate and deactivate skills
  - Manage categories
  - View tamper-proof audit logs with before and after JSON snapshots
- Left sidebar navigation

---

## Database Design

**8 Tables:** USERS, PROFILE, CATEGORY, SKILLS, EXCHANGE_SESSION, SKILL_REQUEST, FEEDBACK, ADMIN_LOGS

Normalized to BCNF.

**4 Oracle Triggers:**

| Trigger | Description |
|---|---|
| trg_session_updated_at | Auto-stamps updated_at on every session change |
| trg_session_activate | Activates session when both requests are accepted |
| trg_session_complete | Completes session and recalculates avg_rating |
| trg_validate_skill_request | Database-level guard against self-requesting skills |

---

## Setup Instructions

### Step 1 — Oracle Database Setup

1. Open SQL Developer and connect as SYSTEM or SYSDBA
2. Run `sql/01_create_user.sql` — creates the skillsync Oracle user
3. Connect to Oracle as: `skillsync / SkillSync123 @ localhost:1521/XEPDB1`
4. Run `sql/02_schema.sql` — creates all 8 tables and indexes
5. Run `sql/03_triggers.sql` — creates 4 Oracle triggers
6. Run `sql/04_views.sql` — creates database views
7. Run `sql/05_seed_data.sql` — inserts sample data (1 admin + 5 users + skills)

### Step 2 — Python Setup

1. Make sure Python 3.9 or higher is installed

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Edit `config.py` if needed (line ~11):
```python
DB_USER     = 'skillsync'
DB_PASSWORD = 'SkillSync123'
DB_DSN      = 'localhost:1521/XEPDB1'
```

If your Oracle uses a different service name such as XE instead of XEPDB1, change DB_DSN accordingly.

### Step 3 — Run the Application

```bash
python app.py
```

Then open your browser at: **http://localhost:5000**

---

## Default Accounts

| Role | Email | Password |
|---|---|---|
| Admin | admin@skillsync.com | 123456 |
| User 1 | sara@example.com   | 123456 |
| User 2 | ahmed@example.com  | 123456 |
| User 3 | maya@example.com   | 123456 |
| User 4 | zain@example.com   | 123456 |
| User 5 | layla@example.com  | 123456 |

---

## Tech Stack

- Python 3.9+
- Flask
- Oracle Database (XE / XEPDB1)
- cx_Oracle
- Jinja2
- bcrypt
- HTML, CSS, JavaScript

---

## Contributing

Pull requests are welcome. For major changes, please open an issue first to discuss what you would like to change.
