"""
utils/db.py — Oracle connection pool management using python-oracledb (thin mode).
"""

import oracledb
from flask import g, current_app
import logging

logger = logging.getLogger(__name__)

_pool = None

# --- Handler to convert CLOB to String ---
def output_type_handler(cursor, name, default_type, size, precision, scale):
    if default_type == oracledb.DB_TYPE_CLOB:
        return cursor.var(oracledb.DB_TYPE_LONG, arraysize=cursor.arraysize)

def get_pool():
    """Return the singleton connection pool, creating it if needed."""
    global _pool
    if _pool is None:
        cfg = current_app.config
        _pool = oracledb.create_pool(
            user=cfg['DB_USER'],
            password=cfg['DB_PASSWORD'],
            dsn=cfg['DB_DSN'],
            min=cfg['DB_POOL_MIN'],
            max=cfg['DB_POOL_MAX'],
            increment=cfg['DB_POOL_INC']
        )
        logger.info("Oracle connection pool created.")
    return _pool


def get_db():
    """Return a per-request connection from the pool, stored on Flask's g."""
    if 'db' not in g:
        pool = get_pool()
        # FIX: Attach the handler here when acquiring the connection
        conn = pool.acquire()
        conn.outputtypehandler = output_type_handler
        g.db = conn
    return g.db


def close_db(e=None):
    """Release the per-request connection back to the pool."""
    db = g.pop('db', None)
    if db is not None:
        db.close()


def init_app(app):
    """Register close_db to run after every request."""
    app.teardown_appcontext(close_db)


# ─── Convenience helpers ──────────────────────────────────────────────────────

def query(sql, params=None, fetch='all'):
    """
    Execute a SELECT and return rows as list-of-dicts.
    fetch = 'all' | 'one' | 'none'
    """
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(sql, params or {})
        if fetch == 'none':
            return None
        cols = [c[0].lower() for c in cur.description]
        if fetch == 'one':
            row = cur.fetchone()
            return dict(zip(cols, row)) if row else None
        rows = cur.fetchall()
        return [dict(zip(cols, row)) for row in rows]


def execute(sql, params=None, commit=True):
    """Execute DML (INSERT / UPDATE / DELETE)."""
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(sql, params or {})
        if commit:
            conn.commit()
        return cur.rowcount


def execute_many(sql, data, commit=True):
    """Batch execute DML."""
    conn = get_db()
    with conn.cursor() as cur:
        cur.executemany(sql, data)
        if commit:
            conn.commit()


def insert_returning(sql, params, commit=True):
    """
    Execute an INSERT ... RETURNING id INTO :out_id
    Returns the generated PK value.
    """
    conn = get_db()
    out_var = conn.cursor().var(int)
    params['out_id'] = out_var
    with conn.cursor() as cur:
        cur.execute(sql, params)
        if commit:
            conn.commit()
        return out_var.getvalue()[0]


def callproc(name, params=None):
    """Call a stored procedure."""
    conn = get_db()
    with conn.cursor() as cur:
        cur.callproc(name, params or [])
        conn.commit()