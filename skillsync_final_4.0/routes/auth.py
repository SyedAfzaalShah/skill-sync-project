"""
routes/auth.py — Registration, Login, Logout, Profile Setup.
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from werkzeug.security import generate_password_hash, check_password_hash
from utils.db import query, execute, insert_returning
from utils.decorators import login_required
from utils.helpers import save_profile_picture

auth_bp = Blueprint('auth', __name__)


# ─── Register ─────────────────────────────────────────────────────────────────

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect(url_for('dashboard.index'))

    if request.method == 'POST':
        email    = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm  = request.form.get('confirm_password', '')

        if not email or not password:
            flash('Email and password are required.', 'danger')
            return render_template('auth/register.html')

        if password != confirm:
            flash('Passwords do not match.', 'danger')
            return render_template('auth/register.html')

        if len(password) < 6:
            flash('Password must be at least 6 characters.', 'danger')
            return render_template('auth/register.html')

        # Check duplicate email
        existing = query(
            "SELECT user_id FROM users WHERE LOWER(email) = :email",
            {'email': email}, fetch='one'
        )
        if existing:
            flash('An account with this email already exists.', 'danger')
            return render_template('auth/register.html')

        # Insert user
        hashed = generate_password_hash(password)
        user_id = insert_returning(
            """INSERT INTO users (email, password_hash, role, is_active)
               VALUES (:email, :pw, 'user', 1)
               RETURNING user_id INTO :out_id""",
            {'email': email, 'pw': hashed}
        )

        session['user_id']    = user_id
        session['email']      = email
        session['role']       = 'user'
        session['is_active']  = 1
        session['has_profile'] = False      
        flash('Account created! Please complete your profile.', 'success')
        return redirect(url_for('auth.setup_profile'))

    return render_template('auth/register.html')


# ─── Profile Setup (first-time) ───────────────────────────────────────────────

@auth_bp.route('/setup-profile', methods=['GET', 'POST'])
@login_required
def setup_profile():
    user_id = session['user_id']

    
    existing = query(
        "SELECT profile_id FROM profile WHERE user_id = :u_id",
        {'u_id': user_id}, fetch='one'
    )
    if existing:
        return redirect(url_for('dashboard.index'))

    if request.method == 'POST':
        full_name = request.form.get('full_name', '').strip()
        education = request.form.get('education', '').strip()
        bio       = request.form.get('bio', '').strip()
        pic_file  = request.files.get('profile_picture')

        if not full_name:
            flash('Full name is required.', 'danger')
            return render_template('auth/setup_profile.html')

        pic_path = save_profile_picture(pic_file) if pic_file else None

        execute(
            """INSERT INTO profile (user_id, full_name, education, bio, profile_picture, avg_rating)
               VALUES (:u_id, :name, :edu, :bio, :pic, 0)""",
            {
                'u_id': user_id,
                'name': full_name,
                'edu': education or None,
                'bio': bio or None,
                'pic': pic_path
            }
        )

        session['full_name']       = full_name
        session['profile_picture'] = pic_path
        session['has_profile']     = True   
        flash('Profile created successfully! Welcome to SkillSync.', 'success')
        return redirect(url_for('dashboard.index'))

    return render_template('auth/setup_profile.html')


# ─── Login ────────────────────────────────────────────────────────────────────

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('dashboard.index'))

    if request.method == 'POST':
        email    = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        user = query(
            """SELECT u.user_id, u.email, u.password_hash, u.role, u.is_active,
                      p.full_name, p.profile_picture, p.profile_id
               FROM users u
               LEFT JOIN profile p ON p.user_id = u.user_id
               WHERE LOWER(u.email) = :email""",
            {'email': email}, fetch='one'
        )

        if not user or not check_password_hash(user['password_hash'], password):
            flash('Invalid email or password.', 'danger')
            return render_template('auth/login.html')

        if not user['is_active']:
            flash('Your account has been deactivated.', 'danger')
            return render_template('auth/login.html')

        session.clear()
        session['user_id']         = user['user_id']
        session['email']           = user['email']
        session['role']            = user['role']
        session['is_active']       = user['is_active']
        session['full_name']       = user.get('full_name') or user['email']
        session['profile_picture'] = user.get('profile_picture')
        session['has_profile']     = bool(user.get('profile_id'))  

        flash(f"Welcome back, {session['full_name']}!", 'success')

        if not user.get('profile_id'):
            return redirect(url_for('auth.setup_profile'))

        next_page = request.args.get('next')
        return redirect(next_page or url_for('dashboard.index'))

    return render_template('auth/login.html')


# ─── Logout ───────────────────────────────────────────────────────────────────

@auth_bp.route('/logout')
def logout():
    name = session.get('full_name', 'User')
    session.clear()
    flash(f'Goodbye, {name}!', 'info')
    return redirect(url_for('auth.login'))
