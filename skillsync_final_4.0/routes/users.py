"""
routes/users.py — Browse users, view public profiles, edit own profile.
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from utils.db import query, execute
from utils.decorators import login_required, active_required, user_only
from utils.helpers import save_profile_picture, Pagination

users_bp = Blueprint('users', __name__, url_prefix='/users')


# ─── Browse Users (admin CAN view, so no @user_only here) ────────────────────

@users_bp.route('/')
@login_required
@active_required
def browse():
    u_id     = session['user_id']
    search   = request.args.get('q', '').strip()
    page     = max(1, request.args.get('page', 1, type=int))
    per_page = 12
    sort     = request.args.get('sort', 'rating')  # rating | skills | name

    # Admin sees all users; regular user excludes themselves
    if session.get('role') == 'admin':
        conditions = ["u.is_active = 1", "u.role = 'user'"]
        params = {}
    else:
        conditions = ["u.is_active = 1", "u.role = 'user'", "u.user_id <> :u_id"]
        params = {'u_id': u_id}

    if search:
        conditions.append("(LOWER(p.full_name) LIKE :q OR LOWER(p.bio) LIKE :q)")
        params['q'] = f'%{search.lower()}%'

    where = ' AND '.join(conditions)

    order_clause = {
        'rating': 'p.avg_rating DESC',
        'skills': 'skill_count DESC',
        'name':   'p.full_name ASC',
    }.get(sort, 'p.avg_rating DESC')

    total = query(
        f"""SELECT COUNT(*) AS cnt
            FROM users u JOIN profile p ON p.user_id = u.user_id
            WHERE {where}""",
        params, fetch='one'
    )['cnt']

    offset = (page - 1) * per_page
    users = query(
        f"""SELECT u.user_id, p.full_name, p.bio, p.avg_rating, p.profile_picture,
                   COUNT(DISTINCT s.skill_id) AS skill_count,
                   COUNT(DISTINCT es.session_id) AS session_count
            FROM users u
            JOIN profile p ON p.user_id = u.user_id
            LEFT JOIN skills s ON s.user_id = u.user_id AND s.status = 'active'
            LEFT JOIN exchange_session es ON (es.user_a_id = u.user_id OR es.user_b_id = u.user_id)
                AND es.status = 'completed'
            WHERE {where}
            GROUP BY u.user_id, p.full_name, p.bio, p.avg_rating, p.profile_picture
            ORDER BY {order_clause}
            OFFSET :offset ROWS FETCH NEXT :per_page ROWS ONLY""",
        {**params, 'offset': offset, 'per_page': per_page}
    )

    pagination = Pagination(page, per_page, total)
    return render_template('users/browse.html',
        users=users, pagination=pagination,
        search=search, sort=sort
    )


# ─── Public Profile (admin CAN view profiles, so no @user_only here) ─────────

@users_bp.route('/<int:target_uid>')
@login_required
@active_required
def profile(target_uid):
    viewer_id = session['user_id']

    user_exists = query(
        "SELECT user_id FROM users WHERE user_id = :t_id AND is_active = 1",
        {'t_id': target_uid}, fetch='one'
    )
    if not user_exists:
        flash('User not found.', 'warning')
        return redirect(url_for('users.browse'))

    user = query(
        """SELECT u.user_id, u.email, u.is_active,
                  p.full_name, p.bio, p.education, p.avg_rating, p.profile_picture, p.created_at
           FROM users u JOIN profile p ON p.user_id = u.user_id
           WHERE u.user_id = :t_id AND u.is_active = 1""",
        {'t_id': target_uid}, fetch='one'
    )
    if not user:
        if viewer_id == target_uid:
            flash('You have not created your profile yet. Please complete your profile.', 'warning')
            return redirect(url_for('auth.setup_profile'))
        else:
            flash('This user has not set up their profile yet.', 'warning')
            return redirect(url_for('users.browse'))

    skills = query(
        """SELECT s.skill_id, s.skill_name, s.description, s.status, c.category_name
           FROM skills s JOIN category c ON c.category_id = s.category_id
           WHERE s.user_id = :t_id AND s.status = 'active'
           ORDER BY s.created_at DESC""",
        {'t_id': target_uid}
    )

    reviews = query(
        """SELECT f.rating, f.feedback_msg, f.created_at,
                  p.full_name AS reviewer, p.profile_picture AS reviewer_pic
           FROM feedback f
           JOIN exchange_session es ON es.session_id = f.session_id
           JOIN profile p ON p.user_id = f.sender_id
           WHERE (es.user_a_id = :t_id OR es.user_b_id = :t_id)
             AND f.sender_id <> :t_id
           ORDER BY f.created_at DESC
           FETCH FIRST 10 ROWS ONLY""",
        {'t_id': target_uid}
    )

    session_stats = query(
        """SELECT
               SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) AS completed,
               SUM(CASE WHEN status = 'active'    THEN 1 ELSE 0 END) AS active,
               SUM(CASE WHEN status IN ('active','completed') THEN 1 ELSE 0 END) AS total
           FROM exchange_session
           WHERE user_a_id = :t_id OR user_b_id = :t_id""",
        {'t_id': target_uid}, fetch='one'
    )

    existing_session = query(
        """SELECT session_id, status FROM exchange_session
           WHERE ((user_a_id = :v_id AND user_b_id = :t_id)
               OR (user_a_id = :t_id AND user_b_id = :v_id))
             AND status IN ('pending','active')
           FETCH FIRST 1 ROWS ONLY""",
        {'v_id': viewer_id, 't_id': target_uid}, fetch='one'
    )

    is_own_profile = (viewer_id == target_uid)
    return render_template('users/profile.html',
        user=user, skills=skills, reviews=reviews,
        session_stats=session_stats,
        existing_session=existing_session,
        is_own_profile=is_own_profile,
    )


# ─── Edit Own Profile (user_only — admin has no personal profile to edit) ────

@users_bp.route('/profile/edit', methods=['GET', 'POST'])
@login_required
@active_required
@user_only
def edit_profile():
    u_id = session['user_id']
    profile_data = query(
        "SELECT * FROM profile WHERE user_id = :u_id",
        {'u_id': u_id}, fetch='one'
    )
    if not profile_data:
        flash('Please complete your profile setup first.', 'warning')
        return redirect(url_for('auth.setup_profile'))

    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        education = request.form.get('education', '').strip()
        bio       = request.form.get('bio', '').strip()
        pic_file  = request.files.get('profile_picture')

        if not full_name:
            flash('Full name is required.', 'danger')
            return render_template('profile/edit.html', profile=profile_data)

        pic_path = profile_data.get('profile_picture')
        if pic_file and pic_file.filename:
            new_pic = save_profile_picture(pic_file)
            if new_pic:
                pic_path = new_pic

        execute(
            """UPDATE profile
               SET full_name = :name, education = :edu, bio = :bio, profile_picture = :pic
               WHERE user_id = :u_id""",
            {'name': full_name, 'edu': education or None,
             'bio': bio or None, 'pic': pic_path, 'u_id': u_id}
        )

        session['full_name']       = full_name
        session['profile_picture'] = pic_path
        flash('Profile updated successfully!', 'success')
        return redirect(url_for('users.profile', target_uid=u_id))

    return render_template('profile/edit.html', profile=profile_data)


# ─── Change Password (user_only) ──────────────────────────────────────────────

@users_bp.route('/profile/change-password', methods=['POST'])
@login_required
@active_required
@user_only
def change_password():
    from werkzeug.security import check_password_hash, generate_password_hash
    u_id    = session['user_id']
    old_pw  = request.form.get('old_password', '')
    new_pw  = request.form.get('new_password', '')
    confirm = request.form.get('confirm_password', '')

    user = query(
        "SELECT password_hash FROM users WHERE user_id = :u_id",
        {'u_id': u_id}, fetch='one'
    )
    if not check_password_hash(user['password_hash'], old_pw):
        flash('Current password is incorrect.', 'danger')
        return redirect(url_for('users.edit_profile'))

    if new_pw != confirm:
        flash('New passwords do not match.', 'danger')
        return redirect(url_for('users.edit_profile'))

    if len(new_pw) < 6:
        flash('Password must be at least 6 characters.', 'danger')
        return redirect(url_for('users.edit_profile'))

    execute(
        "UPDATE users SET password_hash = :pw WHERE user_id = :u_id",
        {'pw': generate_password_hash(new_pw), 'u_id': u_id}
    )
    flash('Password changed successfully.', 'success')
    return redirect(url_for('users.edit_profile'))
