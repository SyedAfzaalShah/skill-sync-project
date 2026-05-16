"""
utils/helpers.py — Miscellaneous helpers for SkillSync.
"""

import os
import uuid
import json
from datetime import datetime
from werkzeug.utils import secure_filename
from flask import current_app


# ─── File Upload ─────────────────────────────────────────────────────────────

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in current_app.config['ALLOWED_EXTENSIONS']


def save_profile_picture(file_storage):
    """Save uploaded profile picture and return its URL path."""
    if not file_storage or file_storage.filename == '':
        return None
    if not allowed_file(file_storage.filename):
        return None
    ext = file_storage.filename.rsplit('.', 1)[1].lower()
    filename = f"{uuid.uuid4().hex}.{ext}"
    upload_dir = os.path.join(current_app.config['UPLOAD_FOLDER'])
    os.makedirs(upload_dir, exist_ok=True)
    file_storage.save(os.path.join(upload_dir, filename))
    return f"uploads/{filename}"


# ─── JSON helpers for admin logs ─────────────────────────────────────────────

def to_json(obj):
    """Convert dict to JSON string safely."""
    try:
        return json.dumps(obj, default=str)
    except Exception:
        return '{}'


# ─── Star rating helper ───────────────────────────────────────────────────────

def stars(rating):
    """Return filled/empty star chars for display."""
    try:
        r = float(rating or 0)
        filled = int(round(r))
        return '★' * filled + '☆' * (5 - filled)
    except Exception:
        return '☆☆☆☆☆'


# ─── Date formatting ─────────────────────────────────────────────────────────

def format_dt(dt):
    if dt is None:
        return '—'
    if isinstance(dt, str):
        try:
            dt = datetime.fromisoformat(dt)
        except Exception:
            return dt
    return dt.strftime('%b %d, %Y  %H:%M')


# ─── Pagination helper ────────────────────────────────────────────────────────

class Pagination:
    def __init__(self, page, per_page, total):
        self.page = page
        self.per_page = per_page
        self.total = total

    @property
    def pages(self):
        if self.per_page == 0:
            return 0
        from math import ceil
        return ceil(self.total / self.per_page)

    @property
    def has_prev(self):
        return self.page > 1

    @property
    def has_next(self):
        return self.page < self.pages

    @property
    def prev_num(self):
        return self.page - 1

    @property
    def next_num(self):
        return self.page + 1

    def iter_pages(self, left_edge=2, right_edge=2, left_current=2, right_current=2):
        last = 0
        for num in range(1, self.pages + 1):
            if (num <= left_edge or
                    (self.page - left_current - 1 < num < self.page + right_current) or
                    num > self.pages - right_edge):
                if last + 1 != num:
                    yield None
                yield num
                last = num