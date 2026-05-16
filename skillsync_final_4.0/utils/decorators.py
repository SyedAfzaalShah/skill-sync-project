"""
utils/decorators.py — Auth decorators for route protection.
"""

from functools import wraps
from flask import session, redirect, url_for, flash, abort


def login_required(f):
    """Redirect to login if user is not authenticated."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    """Abort 403 if logged-in user is not an admin."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'warning')
            return redirect(url_for('auth.login'))
        if session.get('role') != 'admin':
            abort(403)
        return f(*args, **kwargs)
    return decorated


def active_required(f):
    """Block deactivated users."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get('is_active', True):
            flash('Your account has been deactivated. Contact an administrator.', 'danger')
            return redirect(url_for('auth.logout'))
        return f(*args, **kwargs)
    return decorated


def user_only(f):
    """Block admins from accessing regular user features.
    Admin role = observer/manager only. They do NOT create skills,
    start sessions, give feedback, or use any user-facing platform feature.
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get('role') == 'admin':
            flash('Admins manage the platform — they do not participate as users. '
                  'Use the Admin Panel instead.', 'warning')
            return redirect(url_for('admin.dashboard'))
        return f(*args, **kwargs)
    return decorated


# ── NEW: profile_required ──────────────────────────────────────────────────────
def profile_required(f):
    """Block users who have not completed their profile setup.
    Users can browse skills/users freely, but cannot:
      - Add or manage skills
      - Send session requests
    They are redirected to the profile setup page with a clear message.
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        # Fast path: session flag already set
        if session.get('has_profile') is True:
            return f(*args, **kwargs)

        # Fallback: query DB in case session was created before this flag existed
        from utils.db import query as db_query
        uid = session.get('user_id')
        if uid:
            profile = db_query(
                "SELECT profile_id FROM profile WHERE user_id = :u_id",
                {'u_id': uid}, fetch='one'
            )
            if profile:
                session['has_profile'] = True   # cache it for next time
                return f(*args, **kwargs)

        flash('Please complete your profile first before using this feature.', 'warning')
        return redirect(url_for('auth.setup_profile'))
    return decorated
