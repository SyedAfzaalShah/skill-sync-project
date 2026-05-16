"""
routes/admin.py — Admin panel: dashboard, manage users/skills/categories, view logs.
"""

import json
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from utils.db import query, execute, insert_returning
from utils.decorators import login_required, admin_required
from utils.helpers import to_json, Pagination

admin_bp = Blueprint('admin', __name__, url_prefix='/admin')


def log_action(admin_id, action_type, target_table, entity_id, old_val=None, new_val=None):
    """Write a tamper-proof entry to ADMIN_LOGS."""
    execute(
        """INSERT INTO admin_logs (admin_id, action_type, target_table, target_entity_id, old_value, new_value)
           VALUES (:admin_id, :act, :tbl, :eid, :old, :new)""",
        {'admin_id': admin_id, 'act': action_type, 'tbl': target_table,
         'eid': entity_id, 'old': old_val, 'new': new_val}
    )


# ─── Admin Dashboard ──────────────────────────────────────────────────────────

@admin_bp.route('/')
@login_required
@admin_required
def dashboard():
    stats = query(
        """SELECT
                (SELECT COUNT(*) FROM users WHERE role = 'user') AS total_users,
                (SELECT COUNT(*) FROM users WHERE role = 'user' AND is_active = 1) AS active_users,
                (SELECT COUNT(*) FROM users WHERE role = 'user' AND is_active = 0) AS banned_users,
                (SELECT COUNT(*) FROM skills) AS total_skills,
                (SELECT COUNT(*) FROM skills WHERE status = 'active') AS active_skills,
                (SELECT COUNT(*) FROM exchange_session) AS total_sessions,
                (SELECT COUNT(*) FROM exchange_session WHERE status = 'completed') AS completed_sessions,
                (SELECT COUNT(*) FROM exchange_session WHERE status = 'pending') AS pending_sessions,
                (SELECT COUNT(*) FROM feedback) AS total_feedbacks,
                (SELECT COUNT(*) FROM category) AS total_categories,
                (SELECT ROUND(AVG(rating), 2) FROM feedback) AS avg_platform_rating,
                (SELECT COUNT(*) FROM admin_logs) AS total_log_entries
            FROM DUAL""",
        fetch='one'
    )

    new_users_month = query(
        """SELECT COUNT(*) AS cnt FROM users
           WHERE role = 'user'
             AND TRUNC(created_at, 'MM') = TRUNC(SYSTIMESTAMP, 'MM')""",
        fetch='one'
    )['cnt']

    skills_by_category = query(
        """SELECT c.category_name,
                  COUNT(s.skill_id) AS total_skills,
                  SUM(CASE WHEN s.status = 'active' THEN 1 ELSE 0 END) AS active_skills
           FROM category c
           LEFT JOIN skills s ON s.category_id = c.category_id
           GROUP BY c.category_name
           ORDER BY total_skills DESC"""
    )

    sessions_by_status = query(
        """SELECT status, COUNT(*) AS cnt
           FROM exchange_session
           GROUP BY status
           ORDER BY cnt DESC"""
    )

    top_users = query(
        """SELECT p.full_name, p.avg_rating,
                  COUNT(DISTINCT es.session_id) AS completed_sessions,
                  COUNT(DISTINCT s.skill_id) AS skill_count
           FROM profile p
           JOIN users u ON u.user_id = p.user_id
           LEFT JOIN exchange_session es ON (es.user_a_id = p.user_id OR es.user_b_id = p.user_id)
               AND es.status = 'completed'
           LEFT JOIN skills s ON s.user_id = p.user_id AND s.status = 'active'
           WHERE u.role = 'user'
           GROUP BY p.full_name, p.avg_rating
           ORDER BY completed_sessions DESC, p.avg_rating DESC
           FETCH FIRST 10 ROWS ONLY"""
    )

    recent_logs = query(
        """SELECT al.log_id, al.action_type, al.target_table, al.target_entity_id,
                  al.created_at, COALESCE(p.full_name, 'Admin') AS admin_name
           FROM admin_logs al
           LEFT JOIN profile p ON p.user_id = al.admin_id
           ORDER BY al.created_at DESC
           FETCH FIRST 8 ROWS ONLY"""
    )

    return render_template('admin/dashboard.html',
        stats=stats,
        new_users_month=new_users_month,
        skills_by_category=skills_by_category,
        sessions_by_status=sessions_by_status,
        top_users=top_users,
        recent_logs=recent_logs,
    )


# ─── Manage Users ─────────────────────────────────────────────────────────────

@admin_bp.route('/users')
@login_required
@admin_required
def users():
    search   = request.args.get('q', '').strip()
    status   = request.args.get('status', 'all')
    page     = max(1, request.args.get('page', 1, type=int))
    per_page = 20

    conditions = ["u.role = 'user'"]
    params = {}

    if search:
        conditions.append("(LOWER(p.full_name) LIKE :q OR LOWER(u.email) LIKE :q)")
        params['q'] = f'%{search.lower()}%'

    if status == 'active':
        conditions.append("u.is_active = 1")
    elif status == 'banned':
        conditions.append("u.is_active = 0")

    where = ' AND '.join(conditions)

    total = query(
        f"""SELECT COUNT(*) AS cnt
            FROM users u LEFT JOIN profile p ON p.user_id = u.user_id
            WHERE {where}""",
        params, fetch='one'
    )['cnt']

    offset = (page - 1) * per_page
    users_list = query(
        f"""SELECT u.user_id, u.email, u.is_active, u.created_at,
                   COALESCE(p.full_name, '(No profile)') AS full_name,
                   COALESCE(p.avg_rating, 0) AS avg_rating,
                   p.profile_picture,
                   (SELECT COUNT(*) FROM skills WHERE user_id = u.user_id) AS skill_count,
                   (SELECT COUNT(*) FROM exchange_session
                    WHERE user_a_id = u.user_id OR user_b_id = u.user_id) AS session_count
            FROM users u LEFT JOIN profile p ON p.user_id = u.user_id
            WHERE {where}
            ORDER BY u.created_at DESC
            OFFSET :offset ROWS FETCH NEXT :per_page ROWS ONLY""",
        {**params, 'offset': offset, 'per_page': per_page}
    )

    pagination = Pagination(page, per_page, total)
    return render_template('admin/users.html',
        users_list=users_list, pagination=pagination,
        search=search, active_status=status
    )


@admin_bp.route('/users/<int:target_uid>/toggle', methods=['POST'])
@login_required
@admin_required
def toggle_user(target_uid):
    admin_id = session['user_id']

    user = query(
        "SELECT user_id, email, is_active FROM users WHERE user_id = :target_id AND role = 'user'",
        {'target_id': target_uid}, fetch='one'
    )
    if not user:
        flash('User not found.', 'danger')
        return redirect(url_for('admin.users'))

    new_status = 0 if user['is_active'] else 1
    action     = 'ACTIVATE_USER' if new_status == 1 else 'DEACTIVATE_USER'

    old_snap = to_json({'user_id': user['user_id'], 'email': user['email'], 'is_active': user['is_active']})
    execute(
        "UPDATE users SET is_active = :st WHERE user_id = :target_id",
        {'st': new_status, 'target_id': target_uid}
    )
    new_snap = to_json({'user_id': user['user_id'], 'email': user['email'], 'is_active': new_status})
    log_action(admin_id, action, 'USERS', target_uid, old_snap, new_snap)

    verb = 'activated' if new_status else 'deactivated'
    flash(f'User {user["email"]} has been {verb}.', 'success')
    return redirect(url_for('admin.users'))


# ─── Manage Skills ────────────────────────────────────────────────────────────

@admin_bp.route('/skills')
@login_required
@admin_required
def skills():
    search   = request.args.get('q', '').strip()
    cat_id   = request.args.get('category', '')
    status   = request.args.get('status', 'all')
    page     = max(1, request.args.get('page', 1, type=int))
    per_page = 20

    conditions = []
    params = {}

    if search:
        conditions.append("LOWER(s.skill_name) LIKE :q")
        params['q'] = f'%{search.lower()}%'

    if cat_id:
        conditions.append("s.category_id = :cat_id")
        params['cat_id'] = int(cat_id)

    if status == 'active':
        conditions.append("s.status = 'active'")
    elif status == 'inactive':
        conditions.append("s.status = 'inactive'")

    where = ('WHERE ' + ' AND '.join(conditions)) if conditions else ''

    total = query(
        f"SELECT COUNT(*) AS cnt FROM skills s {where}", params, fetch='one'
    )['cnt']

    offset = (page - 1) * per_page
    skills_list = query(
        f"""SELECT s.skill_id, s.skill_name, s.status, s.created_at,
                   c.category_name, COALESCE(p.full_name, '(No profile)') AS owner_name,
                   u.email AS owner_email
            FROM skills s
            JOIN category c ON c.category_id = s.category_id
            JOIN users u ON u.user_id = s.user_id
            LEFT JOIN profile p ON p.user_id = s.user_id
            {where}
            ORDER BY s.created_at DESC
            OFFSET :offset ROWS FETCH NEXT :per_page ROWS ONLY""",
        {**params, 'offset': offset, 'per_page': per_page}
    )

    categories = query("SELECT category_id, category_name FROM category ORDER BY category_name")
    pagination = Pagination(page, per_page, total)
    return render_template('admin/skills.html',
        skills_list=skills_list, categories=categories,
        pagination=pagination, search=search,
        selected_cat=cat_id, active_status=status
    )


@admin_bp.route('/skills/<int:skill_id>/toggle', methods=['POST'])
@login_required
@admin_required
def toggle_skill(skill_id):
    admin_id = session['user_id']

    skill = query(
        "SELECT skill_id, skill_name, status, user_id FROM skills WHERE skill_id = :sid",
        {'sid': skill_id}, fetch='one'
    )
    if not skill:
        flash('Skill not found.', 'danger')
        return redirect(url_for('admin.skills'))

    new_status = 'inactive' if skill['status'] == 'active' else 'active'
    action     = 'ACTIVATE_SKILL' if new_status == 'active' else 'DEACTIVATE_SKILL'

    old_snap = to_json({'skill_id': skill['skill_id'], 'skill_name': skill['skill_name'], 'status': skill['status']})
    execute("UPDATE skills SET status = :st WHERE skill_id = :sid", {'st': new_status, 'sid': skill_id})
    new_snap = to_json({'skill_id': skill['skill_id'], 'skill_name': skill['skill_name'], 'status': new_status})
    log_action(admin_id, action, 'SKILLS', skill_id, old_snap, new_snap)

    flash(f'Skill "{skill["skill_name"]}" {new_status}d.', 'success')
    return redirect(url_for('admin.skills'))


# ─── Manage Categories ────────────────────────────────────────────────────────

@admin_bp.route('/categories')
@login_required
@admin_required
def categories():
    cats = query(
        """SELECT c.category_id, c.category_name, c.created_at,
                  p.full_name AS created_by_name,
                  COUNT(s.skill_id) AS skill_count
           FROM category c
           JOIN profile p ON p.user_id = c.created_by
           LEFT JOIN skills s ON s.category_id = c.category_id
           GROUP BY c.category_id, c.category_name, c.created_at, p.full_name
           ORDER BY c.category_name"""
    )
    return render_template('admin/categories.html', categories=cats)


@admin_bp.route('/categories/add', methods=['POST'])
@login_required
@admin_required
def add_category():
    admin_id = session['user_id']
    name     = request.form.get('category_name', '').strip()

    if not name:
        flash('Category name is required.', 'danger')
        return redirect(url_for('admin.categories'))

    existing = query(
        "SELECT category_id FROM category WHERE LOWER(category_name) = :name",
        {'name': name.lower()}, fetch='one'
    )
    if existing:
        flash(f'Category "{name}" already exists.', 'danger')
        return redirect(url_for('admin.categories'))

    cat_id = insert_returning(
        """INSERT INTO category (category_name, created_by)
           VALUES (:name, :admin_id) RETURNING category_id INTO :out_id""",
        {'name': name, 'admin_id': admin_id}
    )
    log_action(admin_id, 'ADD_CATEGORY', 'CATEGORY', cat_id, None,
               to_json({'category_id': cat_id, 'category_name': name}))
    flash(f'Category "{name}" added.', 'success')
    return redirect(url_for('admin.categories'))


@admin_bp.route('/categories/<int:cat_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_category(cat_id):
    admin_id = session['user_id']

   
    cat = query("SELECT * FROM category WHERE category_id = :cid", {'cid': cat_id}, fetch='one')
    if not cat:
        flash('Category not found.', 'danger')
        return redirect(url_for('admin.categories'))

    in_use = query(
        "SELECT COUNT(*) AS cnt FROM skills WHERE category_id = :cid",
        {'cid': cat_id}, fetch='one'
    )
    if in_use['cnt'] > 0:
        flash(f'Cannot delete — {in_use["cnt"]} skill(s) use this category.', 'danger')
        return redirect(url_for('admin.categories'))

    old_snap = to_json({'category_id': cat['category_id'], 'category_name': cat['category_name']})
    execute("DELETE FROM category WHERE category_id = :cid", {'cid': cat_id})
    log_action(admin_id, 'DELETE_CATEGORY', 'CATEGORY', cat_id, old_snap, None)
    flash(f'Category "{cat["category_name"]}" deleted.', 'success')
    return redirect(url_for('admin.categories'))


# ─── Admin Logs ───────────────────────────────────────────────────────────────

@admin_bp.route('/logs')
@login_required
@admin_required
def logs():
    search   = request.args.get('q', '').strip()
    action   = request.args.get('action', '')
    page     = max(1, request.args.get('page', 1, type=int))
    per_page = 20

    conditions = []
    params = {}

    if search:
        conditions.append("(LOWER(p.full_name) LIKE :q OR LOWER(al.action_type) LIKE :q)")
        params['q'] = f'%{search.lower()}%'

    if action:
        conditions.append("al.action_type = :action")
        params['action'] = action

    where = ('WHERE ' + ' AND '.join(conditions)) if conditions else ''

    total = query(
        f"""SELECT COUNT(*) AS cnt
            FROM admin_logs al
            LEFT JOIN profile p ON p.user_id = al.admin_id
            {where}""",
        params, fetch='one'
    )['cnt']

    offset = (page - 1) * per_page
    logs_list = query(
        f"""SELECT al.log_id, al.action_type, al.target_table, al.target_entity_id,
                   al.old_value, al.new_value, al.created_at,
                   COALESCE(p.full_name, 'Admin') AS admin_name, p.profile_picture AS admin_pic
            FROM admin_logs al
            LEFT JOIN profile p ON p.user_id = al.admin_id
            {where}
            ORDER BY al.created_at DESC
            OFFSET :offset ROWS FETCH NEXT :per_page ROWS ONLY""",
        {**params, 'offset': offset, 'per_page': per_page}
    )

    action_types = query("SELECT DISTINCT action_type FROM admin_logs ORDER BY action_type")
    pagination = Pagination(page, per_page, total)

    return render_template('admin/logs.html',
        logs_list=logs_list, pagination=pagination,
        search=search, active_action=action,
        action_types=action_types,
    )
