"""
routes/sessions.py — Full session lifecycle: list, detail, counter-request,
                     accept/cancel, session notes update, feedback.
"""

from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify
from utils.db import query, execute, insert_returning, get_db
from utils.decorators import login_required, active_required, user_only, profile_required  # ← updated import

sessions_bp = Blueprint('sessions', __name__, url_prefix='/sessions')


# ─── My Sessions List (user_only + profile_required) ─────────────────────────

@sessions_bp.route('/')
@login_required
@active_required
@user_only
@profile_required   
def list_sessions():
    uid    = session['user_id']
    status = request.args.get('status', 'all')

    sql_base = """
        SELECT es.session_id, es.status, es.created_at, es.updated_at, es.session_notes,
               CASE WHEN es.user_a_id = :u_id THEN pb.full_name ELSE pa.full_name END AS partner_name,
               CASE WHEN es.user_a_id = :u_id THEN pb.profile_picture ELSE pa.profile_picture END AS partner_pic,
               CASE WHEN es.user_a_id = :u_id THEN es.user_b_id ELSE es.user_a_id END AS partner_id,
               (SELECT COUNT(*) FROM skill_request sr WHERE sr.session_id = es.session_id) AS req_count,
               (SELECT COUNT(*) FROM feedback f WHERE f.session_id = es.session_id) AS fb_count
        FROM exchange_session es
        JOIN profile pa ON pa.user_id = es.user_a_id
        JOIN profile pb ON pb.user_id = es.user_b_id
        WHERE (es.user_a_id = :u_id OR es.user_b_id = :u_id)
    """

    params = {'u_id': uid}
    if status != 'all':
        sql_base += " AND es.status = :status"
        params['status'] = status

    sql_base += " ORDER BY es.updated_at DESC NULLS LAST, es.created_at DESC"

    sessions_list = query(sql_base, params)

    counts = query(
        """SELECT
               SUM(CASE WHEN status = 'pending'   THEN 1 ELSE 0 END) AS pending_cnt,
               SUM(CASE WHEN status = 'active'    THEN 1 ELSE 0 END) AS active_cnt,
               SUM(CASE WHEN status = 'cancelled' THEN 1 ELSE 0 END) AS cancelled_cnt,
               SUM(CASE WHEN status = 'completed' THEN 1 ELSE 0 END) AS completed_cnt,
               COUNT(*) AS total_cnt
           FROM exchange_session
           WHERE user_a_id = :u_id OR user_b_id = :u_id""",
        {'u_id': uid}, fetch='one'
    )

    return render_template('sessions/list.html',
        sessions_list=sessions_list,
        counts=counts,
        active_status=status,
    )


# ─── Session Detail (user_only + profile_required) ───────────────────────────

@sessions_bp.route('/<int:session_id>')
@login_required
@active_required
@user_only
@profile_required   
def detail(session_id):
    uid = session['user_id']

    sess = query(
        """SELECT es.session_id, es.status, es.created_at, es.updated_at,
                  es.session_notes, es.user_a_id, es.user_b_id,
                  pa.full_name AS user_a_name, pa.profile_picture AS user_a_pic,
                  pb.full_name AS user_b_name, pb.profile_picture AS user_b_pic,
                  pa.avg_rating AS user_a_rating, pb.avg_rating AS user_b_rating
           FROM exchange_session es
           JOIN profile pa ON pa.user_id = es.user_a_id
           JOIN profile pb ON pb.user_id = es.user_b_id
           WHERE es.session_id = :sid
             AND (es.user_a_id = :u_id OR es.user_b_id = :u_id)""",
        {'sid': session_id, 'u_id': uid}, fetch='one'
    )
    if not sess:
        flash('Session not found.', 'danger')
        return redirect(url_for('sessions.list_sessions'))

    partner_id = sess['user_b_id'] if sess['user_a_id'] == uid else sess['user_a_id']

    requests_list = query(
        """SELECT sr.request_id, sr.status AS req_status, sr.created_at,
                  sr.requester_id, pr.full_name AS requester_name,
                  sk.skill_id, sk.skill_name, sk.description,
                  c.category_name,
                  pu.full_name AS provider_name, sk.user_id AS provider_id
           FROM skill_request sr
           JOIN users ur ON ur.user_id = sr.requester_id
           JOIN profile pr ON pr.user_id = sr.requester_id
           JOIN skills sk ON sk.skill_id = sr.skill_id
           JOIN category c ON c.category_id = sk.category_id
           JOIN profile pu ON pu.user_id = sk.user_id
           WHERE sr.session_id = :sid
           ORDER BY sr.created_at""",
        {'sid': session_id}
    )

    my_request    = next((r for r in requests_list if r['requester_id'] == uid), None)
    their_request = next((r for r in requests_list if r['provider_id'] == uid), None)

    partner_skills = []
    if sess['status'] == 'pending' and not my_request:
        partner_skills = query(
            """SELECT s.skill_id, s.skill_name, c.category_name
               FROM skills s JOIN category c ON c.category_id = s.category_id
               WHERE s.user_id = :pid AND s.status = 'active'""",
            {'pid': partner_id}
        )

    feedbacks = query(
        """SELECT f.feedback_id, f.sender_id, f.rating, f.feedback_msg, f.created_at,
                  p.full_name AS sender_name
           FROM feedback f JOIN profile p ON p.user_id = f.sender_id
           WHERE f.session_id = :sid
           ORDER BY f.created_at""",
        {'sid': session_id}
    )
    my_feedback      = next((f for f in feedbacks if f['sender_id'] == uid), None)
    partner_feedback = next((f for f in feedbacks if f['sender_id'] == partner_id), None)

    return render_template('sessions/detail.html',
        sess=sess,
        uid=uid,
        partner_id=partner_id,
        requests_list=requests_list,
        my_request=my_request,
        their_request=their_request,
        partner_skills=partner_skills,
        feedbacks=feedbacks,
        my_feedback=my_feedback,
        partner_feedback=partner_feedback,
    )


# ─── Counter-request (user_only + profile_required) ──────────────────────────

@sessions_bp.route('/<int:session_id>/counter-request', methods=['POST'])
@login_required
@active_required
@user_only
@profile_required   
def counter_request(session_id):
    uid      = session['user_id']
    skill_id = request.form.get('skill_id', type=int)

    sess = query(
        "SELECT user_a_id, user_b_id, status FROM exchange_session WHERE session_id = :sid",
        {'sid': session_id}, fetch='one'
    )
    if not sess or (sess['user_a_id'] != uid and sess['user_b_id'] != uid):
        flash('Session not found.', 'danger')
        return redirect(url_for('sessions.list_sessions'))

    if sess['status'] != 'pending':
        flash('Can only add requests to pending sessions.', 'danger')
        return redirect(url_for('sessions.detail', session_id=session_id))

    skill_check = query(
        "SELECT skill_id, user_id FROM skills WHERE skill_id = :sid AND status = 'active'",
        {'sid': skill_id}, fetch='one'
    )
    if not skill_check:
        flash('Skill not found.', 'danger')
        return redirect(url_for('sessions.detail', session_id=session_id))

    partner_id = sess['user_b_id'] if sess['user_a_id'] == uid else sess['user_a_id']
    if skill_check['user_id'] != partner_id:
        flash('You can only request skills from the other participant.', 'danger')
        return redirect(url_for('sessions.detail', session_id=session_id))

    already = query(
        "SELECT request_id FROM skill_request WHERE session_id = :sid AND requester_id = :u_id",
        {'sid': session_id, 'u_id': uid}, fetch='one'
    )
    if already:
        flash('You have already made a request in this session.', 'danger')
        return redirect(url_for('sessions.detail', session_id=session_id))

    execute(
        """INSERT INTO skill_request (session_id, requester_id, skill_id, status)
           VALUES (:sid, :u_id, :skill_id, 'pending')""",
        {'sid': session_id, 'u_id': uid, 'skill_id': skill_id}
    )
    flash('Your skill request has been sent! Waiting for acceptance.', 'success')
    return redirect(url_for('sessions.detail', session_id=session_id))


# ─── Accept Skill Request (user_only + profile_required) ─────────────────────

@sessions_bp.route('/request/<int:request_id>/accept', methods=['POST'])
@login_required
@active_required
@user_only
@profile_required   
def accept_request(request_id):
    uid = session['user_id']

    req = query(
        """SELECT sr.request_id, sr.session_id, sr.skill_id, sr.status,
                  sk.user_id AS provider_id, es.status AS session_status
           FROM skill_request sr
           JOIN skills sk ON sk.skill_id = sr.skill_id
           JOIN exchange_session es ON es.session_id = sr.session_id
           WHERE sr.request_id = :rid""",
        {'rid': request_id}, fetch='one'
    )

    if not req or req['provider_id'] != uid:
        flash('Request not found or you are not the provider.', 'danger')
        return redirect(url_for('sessions.list_sessions'))

    if req['session_status'] != 'pending':
        flash('This session is no longer in pending state.', 'warning')
        return redirect(url_for('sessions.detail', session_id=req['session_id']))

    execute(
        "UPDATE skill_request SET status = 'accepted' WHERE request_id = :rid",
        {'rid': request_id}
    )
    flash('Request accepted! The session will activate when both requests are accepted.', 'success')
    return redirect(url_for('sessions.detail', session_id=req['session_id']))


# ─── Cancel Session (user_only + profile_required) ───────────────────────────

@sessions_bp.route('/<int:session_id>/cancel', methods=['POST'])
@login_required
@active_required
@user_only
@profile_required   
def cancel_session(session_id):
    uid = session['user_id']

    sess = query(
        "SELECT user_a_id, user_b_id, status FROM exchange_session WHERE session_id = :sid",
        {'sid': session_id}, fetch='one'
    )
    if not sess or (sess['user_a_id'] != uid and sess['user_b_id'] != uid):
        flash('Session not found.', 'danger')
        return redirect(url_for('sessions.list_sessions'))

    if sess['status'] != 'pending':
        flash('Only pending sessions can be cancelled.', 'danger')
        return redirect(url_for('sessions.detail', session_id=session_id))

    execute(
        "UPDATE exchange_session SET status = 'cancelled', updated_at = SYSTIMESTAMP WHERE session_id = :sid",
        {'sid': session_id}
    )
    flash('Session cancelled.', 'info')
    return redirect(url_for('sessions.list_sessions'))


# ─── Update Session Notes (user_only + profile_required) ─────────────────────

@sessions_bp.route('/<int:session_id>/notes', methods=['POST'])
@login_required
@active_required
@user_only
@profile_required   # ← NEW
def update_notes(session_id):
    uid   = session['user_id']
    notes = request.form.get('session_notes', '').strip() or None

    rows = execute(
        """UPDATE exchange_session
           SET session_notes = :notes
           WHERE session_id = :sid
             AND (user_a_id = :u_id OR user_b_id = :u_id)""",
        {'notes': notes, 'sid': session_id, 'u_id': uid}
    )
    if rows == 0:
        flash('Session not found.', 'danger')
    else:
        flash('Session notes updated.', 'success')
    return redirect(url_for('sessions.detail', session_id=session_id))


# ─── Submit Feedback (user_only + profile_required) ───────────────────────────

@sessions_bp.route('/<int:session_id>/feedback', methods=['POST'])
@login_required
@active_required
@user_only
@profile_required   # ← NEW
def submit_feedback(session_id):
    uid     = session['user_id']
    rating  = request.form.get('rating', type=int)
    comment = request.form.get('feedback_msg', '').strip() or None

    if not rating or not (1 <= rating <= 5):
        flash('Rating must be between 1 and 5.', 'danger')
        return redirect(url_for('sessions.detail', session_id=session_id))

    sess = query(
        "SELECT user_a_id, user_b_id, status FROM exchange_session WHERE session_id = :sid",
        {'sid': session_id}, fetch='one'
    )
    if not sess or (sess['user_a_id'] != uid and sess['user_b_id'] != uid):
        flash('Session not found.', 'danger')
        return redirect(url_for('sessions.list_sessions'))

    if sess['status'] != 'active':
        flash('Feedback can only be submitted for active sessions.', 'danger')
        return redirect(url_for('sessions.detail', session_id=session_id))

    already = query(
        "SELECT feedback_id FROM feedback WHERE session_id = :sid AND sender_id = :u_id",
        {'sid': session_id, 'u_id': uid}, fetch='one'
    )
    if already:
        flash('You have already submitted feedback for this session.', 'warning')
        return redirect(url_for('sessions.detail', session_id=session_id))

    execute(
        """INSERT INTO feedback (session_id, sender_id, rating, feedback_msg)
           VALUES (:sid, :u_id, :rating, :feedback_msg)""",
        {'sid': session_id, 'u_id': uid, 'rating': rating, 'feedback_msg': comment}
    )
    flash('Feedback submitted! Session will complete when both participants give feedback.', 'success')
    return redirect(url_for('sessions.detail', session_id=session_id))
