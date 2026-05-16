from routes.auth import auth_bp
from routes.dashboard import dashboard_bp
from routes.skills import skills_bp
from routes.users import users_bp
from routes.sessions import sessions_bp
from routes.admin import admin_bp

__all__ = ['auth_bp', 'dashboard_bp', 'skills_bp', 'users_bp', 'sessions_bp', 'admin_bp']
