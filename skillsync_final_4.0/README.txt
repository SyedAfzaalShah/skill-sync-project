============================================================
  SkillSync — Skill Exchange Platform
  Database Systems Project 
============================================================

SETUP INSTRUCTIONS
==================

STEP 1 — Oracle Database Setup
--------------------------------
1. Open SQL Developer and connect as SYSTEM (or SYSDBA).
2. Run sql/01_create_user.sql  → creates 'skillsync' Oracle user
3. Connect to Oracle as: skillsync / SkillSync123 @ localhost:1521/XEPDB1
4. Run sql/02_schema.sql       → creates all 8 tables + indexes
5. Run sql/03_triggers.sql     → creates 4 Oracle triggers
6. Run sql/04_views.sql        → creates database views
7. Run sql/05_seed_data.sql    → inserts sample data (1 admin + 5 users + skills)

STEP 2 — Python Setup
----------------------
1. Make sure Python 3.9+ is installed.
2. Install dependencies:
       pip install -r requirements.txt

3. Edit config.py if needed (line ~11):
       DB_USER     = 'skillsync'
       DB_PASSWORD = 'SkillSync123'
       DB_DSN      = 'localhost:1521/XEPDB1'
   
   If your Oracle uses a different service name (e.g. XE instead of XEPDB1),
   change DB_DSN accordingly.

STEP 3 — Run the Application
-----------------------------
   python app.py

Then open your browser:  http://localhost:5000

DEFAULT ACCOUNTS (from seed data)
===================================
Admin:   admin@skillsync.com  /  Admin123!
User 1:  sara@example.com     /  Pass123!
User 2:  ahmed@example.com    /  Pass123!
User 3:  maya@example.com     /  Pass123!
User 4:  zain@example.com     /  Pass123!
User 5:  layla@example.com    /  Pass123!

FOLDER STRUCTURE
================
skillsync/
├── app.py              ← Flask app factory + run
├── config.py           ← DB credentials + settings
├── requirements.txt    ← pip dependencies
├── routes/
│   ├── auth.py         ← Login, register, logout, setup profile
│   ├── dashboard.py    ← Dashboard with stats
│   ├── skills.py       ← Browse/add/edit/delete skills + session creation
│   ├── users.py        ← Browse users, view profiles, edit own profile
│   ├── sessions.py     ← Session lifecycle, counter-requests, feedback
│   └── admin.py        ← Admin panel: users, skills, categories, logs
├── utils/
│   ├── db.py           ← Oracle connection pool + query helpers
│   ├── decorators.py   ← login_required, admin_required, active_required
│   └── helpers.py      ← File upload, star ratings, pagination, date format
├── sql/
│   ├── 01_create_user.sql  ← Create Oracle user
│   ├── 02_schema.sql       ← All 8 tables + constraints + indexes
│   ├── 03_triggers.sql     ← 4 Oracle triggers (session activation, completion)
│   ├── 04_views.sql        ← Database views for reporting
│   └── 05_seed_data.sql    ← Sample data
├── templates/          ← Jinja2 HTML templates
│   ├── base.html       ← Sidebar layout
│   ├── auth/           ← login, register, setup_profile
│   ├── skills/         ← browse, detail, my_skills, skill_form
│   ├── users/          ← browse, profile
│   ├── sessions/       ← list, detail
│   ├── profile/        ← edit
│   ├── admin/          ← dashboard, users, skills, categories, logs
│   └── errors/         ← 403, 404, 500
└── static/
    ├── css/style.css   ← Custom sidebar layout + component styles
    ├── js/main.js      ← Sidebar toggle + UI helpers
    └── uploads/        ← Profile pictures (auto-created)

FEATURES
=========
- Registration / Login with bcrypt password hashing
- Profile setup with photo upload
- Browse skills (search by name, category, user)
- Add/Edit/Delete/Toggle own skills
- Skill exchange session system:
    Pending → Active (both requests accepted) → Completed (both feedback given)
    OR Pending → Cancelled
- Shared session notepad (CLOB, both participants can read/write)
- Mutual feedback system (1-5 stars + comment)
- Admin panel:
    - Activate/deactivate users
    - Activate/deactivate skills
    - Manage categories
    - View tamper-proof audit logs with before/after JSON snapshots
- Left-sidebar navigation

DATABASE DESIGN
================
8 Tables: USERS, PROFILE, CATEGORY, SKILLS, EXCHANGE_SESSION,
          SKILL_REQUEST, FEEDBACK, ADMIN_LOGS

Normalized to BCNF — provider_id and receiver_id removed (BCNF violations).
4 Oracle Triggers:
  - trg_session_updated_at    : auto-stamps updated_at on every session change
  - trg_session_activate      : activates session when both requests accepted
  - trg_session_complete      : completes session + recalculates avg_rating
  - trg_validate_skill_request: DB-level guard against self-requesting skills
