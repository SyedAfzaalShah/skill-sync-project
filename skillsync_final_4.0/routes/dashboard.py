"""
routes/dashboard.py — Main dashboard with platform statistics.
"""

from flask import Blueprint, render_template, session
from utils.db import query
from utils.decorators import login_required, active_required, user_only

dashboard_bp = Blueprint('dashboard', __name__)


@dashboard_bp.route('/dashboard')
@login_required
@active_required
@user_only
def index():
    uid = session['user_id']

    # ── Personal stats ────────────────────────────────────────────────────────
    my_skills_count = query(
        "SELECT COUNT(*) AS cnt FROM skills WHERE user_id = :u_id AND status = 'active'",
        {'u_id': uid}, fetch='one'
    )['cnt']

    my_sessions = query(
        """SELECT
               SUM(CASE WHEN status = 'pending'   THEN 1 ELSE 0 END) AS pending_cnt,
               SUM(CASE WHEN status = 'active'    THEN 1 ELSE 0 END) AS active_cnt,
               SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) AS completed_cnt,
               COUNT(*) AS total_cnt
           FROM exchange_session
           WHERE user_a_id = :u_id OR user_b_id = :u_id""",
        {'u_id': uid}, fetch='one'
    )

    my_profile = query(
        "SELECT full_name, avg_rating, profile_picture FROM profile WHERE user_id = :u_id",
        {'u_id': uid}, fetch='one'
    )

    feedback_received = query(
        """SELECT COUNT(*) AS cnt
           FROM feedback f
           JOIN exchange_session es ON es.session_id = f.session_id
           WHERE f.sender_id <> :u_id
             AND (es.user_a_id = :u_id OR es.user_b_id = :u_id)""",
        {'u_id': uid}, fetch='one'
    )['cnt']

  
    recent_sessions = query(
        """SELECT es.session_id, es.status, es.created_at,
                  CASE WHEN es.user_a_id = :u_id THEN pb.full_name ELSE pa.full_name END AS partner_name,
                  CASE WHEN es.user_a_id = :u_id THEN pb.profile_picture ELSE pa.profile_picture END AS partner_pic
           FROM exchange_session es
           LEFT JOIN profile pa ON pa.user_id = es.user_a_id
           LEFT JOIN profile pb ON pb.user_id = es.user_b_id
           WHERE es.user_a_id = :u_id OR es.user_b_id = :u_id
           ORDER BY es.updated_at DESC NULLS LAST, es.created_at DESC
           FETCH FIRST 5 ROWS ONLY""",
        {'u_id': uid}
    )

    platform_stats = query(
        """SELECT
               (SELECT COUNT(*) FROM users WHERE is_active = 1 AND role = 'user') AS total_users,
               (SELECT COUNT(*) FROM skills WHERE status = 'active') AS total_skills,
               (SELECT COUNT(*) FROM exchange_session WHERE status = 'completed') AS completed_sessions,
               (SELECT COUNT(*) FROM category) AS total_categories
           FROM DUAL""",
        fetch='one'
    )

    top_users = query(
        """SELECT p.user_id, p.full_name, p.avg_rating, p.profile_picture,
                  COUNT(DISTINCT s.skill_id) AS skill_count
           FROM profile p
           JOIN users u ON u.user_id = p.user_id
           LEFT JOIN skills s ON s.user_id = p.user_id AND s.status = 'active'
           WHERE u.is_active = 1 AND p.avg_rating > 0
           GROUP BY p.user_id, p.full_name, p.avg_rating, p.profile_picture
           ORDER BY p.avg_rating DESC, skill_count DESC
           FETCH FIRST 5 ROWS ONLY"""
    )

    pending_requests = query(
        """SELECT sr.request_id, sr.skill_id, sk.skill_name,
                  p.full_name AS requester_name, es.session_id, es.status AS session_status
           FROM skill_request sr
           JOIN skills sk ON sk.skill_id = sr.skill_id
           JOIN users u2 ON u2.user_id = sr.requester_id
           JOIN profile p ON p.user_id = u2.user_id
           JOIN exchange_session es ON es.session_id = sr.session_id
           WHERE sk.user_id = :u_id
             AND sr.status = 'pending'
             AND es.status = 'pending'
           ORDER BY sr.created_at DESC
           FETCH FIRST 5 ROWS ONLY""",
        {'u_id': uid}
    )

    category_distribution = query(
        """SELECT c.category_name,
                  COUNT(s.skill_id) AS skill_count
           FROM category c
           LEFT JOIN skills s ON s.category_id = c.category_id AND s.status = 'active'
           GROUP BY c.category_name
           ORDER BY skill_count DESC
           FETCH FIRST 6 ROWS ONLY"""
    )

    return render_template('dashboard.html',
        my_skills_count=my_skills_count,
        my_sessions=my_sessions,
        my_profile=my_profile,
        feedback_received=feedback_received,
        recent_sessions=recent_sessions,
        platform_stats=platform_stats,
        top_users=top_users,
        pending_requests=pending_requests,
        category_distribution=category_distribution,
    )
