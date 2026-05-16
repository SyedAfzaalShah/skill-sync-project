"""
SkillSync — Skill Exchange Platform
Main Flask application factory.

Run:  python app.py
      or
      flask run
"""

import os
from flask import Flask, render_template, session, redirect, url_for
from config import Config
from utils.db import init_app as init_db
from utils.helpers import stars, format_dt
from routes import auth_bp, dashboard_bp, skills_bp, users_bp, sessions_bp, admin_bp


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Ensure upload folder exists
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    # Initialize DB connection 
    init_db(app)

    # ── Register blueprints ────────────────────────────────────────────────────
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(skills_bp)
    app.register_blueprint(users_bp)
    app.register_blueprint(sessions_bp)
    app.register_blueprint(admin_bp)

    # ── Jinja2 globals / filters ───────────────────────────────────────────────
    app.jinja_env.globals['stars']     = stars
    app.jinja_env.globals['format_dt'] = format_dt
    app.jinja_env.filters['stars']     = stars
    app.jinja_env.filters['format_dt'] = format_dt

    # ── Root redirect ──────────────────────────────────────────────────────────
    @app.route('/')
    def index():
        if 'user_id' in session:
            return redirect(url_for('dashboard.index'))
        return redirect(url_for('auth.login'))

    # ── Error handlers ─────────────────────────────────────────────────────────
    @app.errorhandler(403)
    def forbidden(e):
        return render_template('errors/403.html'), 403

    @app.errorhandler(404)
    def not_found(e):
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def server_error(e):
        return render_template('errors/500.html'), 500

    return app


if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, host='0.0.0.0', port=5000)