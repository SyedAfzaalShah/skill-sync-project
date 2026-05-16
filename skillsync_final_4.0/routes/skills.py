"""
routes/skills.py — Browse skills, manage personal skills, initiate session.
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify
from utils.db import query, execute, insert_returning, get_db
from utils.decorators import login_required, active_required, user_only, profile_required  # ← updated import
from utils.helpers import Pagination

skills_bp = Blueprint('skills', __name__, url_prefix='/skills')


# ─── Browse Skills (admin CAN view, so no @user_only here) ───────────────────

@skills_bp.route('/')
@login_required
@active_required
def browse():
    uid         = session['user_id']
    search      = request.args.get('q', '').strip()
    cat_id      = request.args.get('category', '')
    user_search = request.args.get('user', '').strip()
    page        = max(1, request.args.get('page', 1, type=int))
    per_page    = 12

    # Admin sees all active skills (not filtered by owner)
    # Regular user sees everyone else's skills
    if session.get('role') == 'admin':
        conditions = ["s.status = 'active'", "u.is_active = 1"]
        params = {}
    else:
        conditions = ["s.status = 'active'", "u.is_active = 1", "s.user_id <> :u_id"]
        params = {'u_id': uid}

    if search:
        conditions.append("(LOWER(s.skill_name) LIKE :q OR LOWER(s.description) LIKE :q)")
        params['q'] = f'%{search.lower()}%'

    if cat_id:
        conditions.append("s.category_id = :cat_id")
        params['cat_id'] = int(cat_id)

    if user_search:
        conditions.append("LOWER(p.full_name) LIKE :uq")
        params['uq'] = f'%{user_search.lower()}%'

    where = ' AND '.join(conditions)

    total_row = query(
        f"""SELECT COUNT(*) AS cnt
            FROM skills s
            JOIN users u ON u.user_id = s.user_id
            JOIN profile p ON p.user_id = s.user_id
            WHERE {where}""",
        params, fetch='one'
    )
    total = total_row['cnt'] if total_row else 0

    offset = (page - 1) * per_page

    skills = query(
        f"""SELECT s.skill_id, s.skill_name, s.description, s.created_at,
                   c.category_name,
                   p.full_name AS owner_name, p.avg_rating,
                   p.profile_picture AS owner_pic,
                   u.user_id AS owner_id
            FROM skills s
            JOIN users u ON u.user_id = s.user_id
            JOIN profile p ON p.user_id = s.user_id
            JOIN category c ON c.category_id = s.category_id
            WHERE {where}
            ORDER BY s.created_at DESC
            OFFSET :offset ROWS FETCH NEXT :per_page ROWS ONLY""",
        {**params, 'offset': offset, 'per_page': per_page}
    )

    categories = query("SELECT category_id, category_name FROM category ORDER BY category_name")
    pagination = Pagination(page, per_page, total)

    return render_template('skills/browse.html',
        skills=skills,
        categories=categories,
        pagination=pagination,
        search=search,
        selected_cat=cat_id,
        user_search=user_search,
    )


# ─── Skill Detail (admin CAN view, so no @user_only here) ────────────────────

@skills_bp.route('/<int:skill_id>')
@login_required
@active_required
def detail(skill_id):
    uid = session['user_id']

    skill = query(
        """SELECT s.skill_id, s.skill_name, s.description, s.status, s.created_at,
                  c.category_name,
                  p.full_name AS owner_name, p.avg_rating, p.bio,
                  p.profile_picture, u.user_id AS owner_id
           FROM skills s
           JOIN users u ON u.user_id = s.user_id
           JOIN profile p ON p.user_id = s.user_id
           JOIN category c ON c.category_id = s.category_id
           WHERE s.skill_id = :sid""",
        {'sid': skill_id}, fetch='one'
    )

    if not skill or skill['status'] != 'active':
        flash('Skill not found or no longer available.', 'warning')
        return redirect(url_for('skills.browse'))

    # Admins can view but not request skills
    if session.get('role') == 'admin':
        owner_skills = query(
            """SELECT skill_id, skill_name, c.category_name
               FROM skills s JOIN category c ON c.category_id = s.category_id
               WHERE s.user_id = :owner AND s.status = 'active'""",
            {'owner': skill['owner_id']}
        )
        reviews = query(
            """SELECT f.rating, f.feedback_msg, f.created_at, p.full_name AS reviewer_name
               FROM feedback f
               JOIN exchange_session es ON es.session_id = f.session_id
               JOIN profile p ON p.user_id = f.sender_id
               WHERE f.sender_id <> :owner
                 AND (es.user_a_id = :owner OR es.user_b_id = :owner)
               ORDER BY f.created_at DESC
               FETCH FIRST 10 ROWS ONLY""",
            {'owner': skill['owner_id']}
        )
        return render_template('skills/detail.html',
            skill=skill,
            existing_session=None,
            owner_skills=owner_skills,
            my_skills=[],
            reviews=reviews,
        )

    if skill['owner_id'] == uid:
        flash('This is your own skill — you cannot request it.', 'info')
        return redirect(url_for('skills.browse'))

    existing_session = query(
        """SELECT session_id, status FROM exchange_session
           WHERE ((user_a_id = :u_id AND user_b_id = :owner)
               OR (user_a_id = :owner AND user_b_id = :u_id))
             AND status IN ('pending','active')
           FETCH FIRST 1 ROWS ONLY""",
        {'u_id': uid, 'owner': skill['owner_id']}, fetch='one'
    )

    owner_skills = query(
        """SELECT skill_id, skill_name, c.category_name
           FROM skills s JOIN category c ON c.category_id = s.category_id
           WHERE s.user_id = :owner AND s.status = 'active'""",
        {'owner': skill['owner_id']}
    )

    my_skills = query(
        """SELECT skill_id, skill_name FROM skills
           WHERE user_id = :u_id AND status = 'active'""",
        {'u_id': uid}
    )

    reviews = query(
        """SELECT f.rating, f.feedback_msg, f.created_at, p.full_name AS reviewer_name
           FROM feedback f
           JOIN exchange_session es ON es.session_id = f.session_id
           JOIN profile p ON p.user_id = f.sender_id
           WHERE f.sender_id <> :owner
             AND (es.user_a_id = :owner OR es.user_b_id = :owner)
           ORDER BY f.created_at DESC
           FETCH FIRST 10 ROWS ONLY""",
        {'owner': skill['owner_id']}
    )

    return render_template('skills/detail.html',
        skill=skill,
        existing_session=existing_session,
        owner_skills=owner_skills,
        my_skills=my_skills,
        reviews=reviews,
    )


# ─── Create Session + Initial Request (user_only + profile_required) ─────────

@skills_bp.route('/<int:skill_id>/request', methods=['POST'])
@login_required
@active_required
@user_only
@profile_required   # ← NEW
def request_skill(skill_id):
    uid   = session['user_id']
    notes = request.form.get('session_notes', '').strip() or None

    skill = query(
        "SELECT skill_id, user_id FROM skills WHERE skill_id = :sid AND status = 'active'",
        {'sid': skill_id}, fetch='one'
    )
    if not skill:
        flash('Skill not found.', 'danger')
        return redirect(url_for('skills.browse'))
    if skill['user_id'] == uid:
        flash('You cannot request your own skill.', 'danger')
        return redirect(url_for('skills.browse'))

    owner_id = skill['user_id']

    existing = query(
        """SELECT session_id, status FROM exchange_session
           WHERE ((user_a_id = :u_id AND user_b_id = :owner)
               OR (user_a_id = :owner AND user_b_id = :u_id))
             AND status IN ('pending','active')
           FETCH FIRST 1 ROWS ONLY""",
        {'u_id': uid, 'owner': owner_id}, fetch='one'
    )
    if existing:
        flash('You already have an active or pending session with this user.', 'warning')
        return redirect(url_for('sessions.detail', session_id=existing['session_id']))

    conn = get_db()
    try:
        session_id = insert_returning(
            """INSERT INTO exchange_session (user_a_id, user_b_id, status, session_notes)
               VALUES (:u_id, :owner, 'pending', :notes)
               RETURNING session_id INTO :out_id""",
            {'u_id': uid, 'owner': owner_id, 'notes': notes},
            commit=False
        )

        execute(
            """INSERT INTO skill_request (session_id, requester_id, skill_id, status)
               VALUES (:sid, :u_id, :skill_id, 'pending')""",
            {'sid': session_id, 'u_id': uid, 'skill_id': skill_id},
            commit=False
        )

        conn.commit()
        flash('Session created and skill request sent! Waiting for the other user to respond.', 'success')
        return redirect(url_for('sessions.detail', session_id=session_id))

    except Exception as e:
        conn.rollback()
        flash(f'An error occurred: {str(e)}', 'danger')
        return redirect(url_for('skills.detail', skill_id=skill_id))


# ─── My Skills — CRUD (user_only + profile_required) ─────────────────────────

@skills_bp.route('/mine')
@login_required
@active_required
@user_only
@profile_required   # ← NEW
def my_skills():
    uid = session['user_id']

    skills = query(
        """SELECT s.skill_id, s.skill_name, s.description, s.status, s.created_at,
                  c.category_name, c.category_id,
                  (SELECT COUNT(*) FROM skill_request sr WHERE sr.skill_id = s.skill_id) AS request_count
           FROM skills s
           JOIN category c ON c.category_id = s.category_id
           WHERE s.user_id = :u_id
           ORDER BY s.created_at DESC""",
        {'u_id': uid}
    )
    categories = query("SELECT category_id, category_name FROM category ORDER BY category_name")

    return render_template('skills/my_skills.html', skills=skills, categories=categories)


@skills_bp.route('/add', methods=['GET', 'POST'])
@login_required
@active_required
@user_only
@profile_required   # ← NEW
def add_skill():
    uid = session['user_id']
    categories = query("SELECT category_id, category_name FROM category ORDER BY category_name")

    if request.method == 'POST':
        name   = request.form.get('skill_name', '').strip()
        desc   = request.form.get('description', '').strip()
        cat_id = request.form.get('category_id', '')

        if not name or not cat_id:
            flash('Skill name and category are required.', 'danger')
            return render_template('skills/skill_form.html', categories=categories, mode='add')

        execute(
            """INSERT INTO skills (user_id, category_id, skill_name, description, status)
               VALUES (:u_id, :cat, :name, :description, 'active')""",
            {'u_id': uid, 'cat': int(cat_id), 'name': name, 'description': desc or None}
        )
        flash(f'Skill "{name}" added successfully!', 'success')
        return redirect(url_for('skills.my_skills'))

    return render_template('skills/skill_form.html', categories=categories, mode='add', skill=None)


@skills_bp.route('/<int:skill_id>/edit', methods=['GET', 'POST'])
@login_required
@active_required
@user_only
def edit_skill(skill_id):
    uid = session['user_id']
    skill = query(
        "SELECT * FROM skills WHERE skill_id = :sid AND user_id = :u_id",
        {'sid': skill_id, 'u_id': uid}, fetch='one'
    )
    if not skill:
        flash('Skill not found.', 'danger')
        return redirect(url_for('skills.my_skills'))

    locked = query(
        """SELECT COUNT(*) AS cnt
           FROM skill_request sr
           JOIN exchange_session es ON es.session_id = sr.session_id
           WHERE sr.skill_id = :sid
             AND es.status IN ('active', 'completed')""",
        {'sid': skill_id}, fetch='one'
    )['cnt'] > 0

    categories = query("SELECT category_id, category_name FROM category ORDER BY category_name")

    if request.method == 'POST':
        desc = request.form.get('description', '').strip()

        if locked:
            name   = skill['skill_name']
            cat_id = skill['category_id']
        else:
            name   = request.form.get('skill_name', '').strip()
            cat_id = request.form.get('category_id', '')
            if not name or not cat_id:
                flash('Skill name and category are required.', 'danger')
                return render_template('skills/skill_form.html',
                                       categories=categories, skill=skill,
                                       mode='edit', locked=locked)

        execute(
            """UPDATE skills SET skill_name = :name, description = :description, category_id = :cat
               WHERE skill_id = :sid AND user_id = :u_id""",
            {'name': name, 'description': desc or None,
             'cat': int(cat_id), 'sid': skill_id, 'u_id': uid}
        )
        flash('Skill updated.' if not locked else
              'Description updated. Name and category are locked because this skill has active or completed sessions.',
              'success')
        return redirect(url_for('skills.my_skills'))

    return render_template('skills/skill_form.html',
                           categories=categories, skill=skill,
                           mode='edit', locked=locked)


@skills_bp.route('/<int:skill_id>/toggle', methods=['POST'])
@login_required
@active_required
@user_only
def toggle_skill(skill_id):
    uid = session['user_id']
    skill = query(
        "SELECT status FROM skills WHERE skill_id = :sid AND user_id = :u_id",
        {'sid': skill_id, 'u_id': uid}, fetch='one'
    )
    if not skill:
        flash('Skill not found.', 'danger')
        return redirect(url_for('skills.my_skills'))

    new_status = 'inactive' if skill['status'] == 'active' else 'active'
    execute(
        "UPDATE skills SET status = :st WHERE skill_id = :sid AND user_id = :u_id",
        {'st': new_status, 'sid': skill_id, 'u_id': uid}
    )
    flash(f'Skill {"activated" if new_status == "active" else "deactivated"}.', 'success')
    return redirect(url_for('skills.my_skills'))


@skills_bp.route('/<int:skill_id>/delete', methods=['POST'])
@login_required
@active_required
@user_only
def delete_skill(skill_id):
    uid = session['user_id']
    in_use = query(
        """SELECT COUNT(*) AS cnt FROM skill_request sr
           JOIN exchange_session es ON es.session_id = sr.session_id
           WHERE sr.skill_id = :sid AND es.status IN ('pending','active')""",
        {'sid': skill_id}, fetch='one'
    )
    if in_use and in_use['cnt'] > 0:
        flash('Cannot delete a skill that is part of an active or pending session.', 'danger')
        return redirect(url_for('skills.my_skills'))

    execute(
        "DELETE FROM skills WHERE skill_id = :sid AND user_id = :u_id",
        {'sid': skill_id, 'u_id': uid}
    )
    flash('Skill deleted.', 'success')
    return redirect(url_for('skills.my_skills'))
