"""
SkillSync Configuration File
Modify DB_USER, DB_PASSWORD, and DB_DSN to match your Oracle 21c setup.
"""

import os
import secrets

class Config:
    # ─── Flask ────────────────────────────────────────────────────────────────
    SECRET_KEY = os.environ.get('SECRET_KEY', secrets.token_hex(32))
    DEBUG = os.environ.get('DEBUG', 'True') == 'True'

    # ─── Oracle 21c Database ─────────────────────────────────────────────────
   
    DB_USER     = os.environ.get('DB_USER',     'skillsync')
    DB_PASSWORD = os.environ.get('DB_PASSWORD', 'skill123')
    DB_DSN      = os.environ.get('DB_DSN',      'localhost:1521/XEPDB1')

    # Connection pool settings
    DB_POOL_MIN  = 1
    DB_POOL_MAX  = 10
    DB_POOL_INC  = 1

    # ─── Upload settings ──────────────────────────────────────────────────────
    UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'static', 'uploads')
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB max upload
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

    # ─── Pagination ───────────────────────────────────────────────────────────
    SKILLS_PER_PAGE = 12
    USERS_PER_PAGE  = 12
    LOGS_PER_PAGE   = 20