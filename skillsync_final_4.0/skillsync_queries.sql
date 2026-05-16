-- ────────────────────────────────────────────────────────────
-- QUERY 1: All Users with Profile Info
-- Role: Admin

SELECT
    u.user_id,
    u.email,
    p.full_name,
    NVL(p.education, 'Not specified')      AS education,
    NVL(p.bio,       'No bio provided')    AS bio,
    p.avg_rating,
    u.role,
    CASE u.is_active
        WHEN 1 THEN 'Active'
        ELSE        'Deactivated'
    END                                     AS account_status,
    TO_CHAR(u.created_at, 'DD-Mon-YYYY')   AS joined_on
FROM   users u
JOIN   profile p ON p.user_id = u.user_id
ORDER  BY u.created_at DESC;


-- ────────────────────────────────────────────────────────────
-- QUERY 2: All Skills with Category and Owner Details
-- Role: Regular User (Browse Skills page)

SELECT
    s.skill_id,
    s.skill_name,
    NVL(s.description, 'No description') AS description,
    c.category_name,
    p.full_name                           AS offered_by,
    p.avg_rating                          AS owner_rating,
    s.status,
    TO_CHAR(s.created_at, 'DD-Mon-YYYY') AS posted_on,
    (SELECT COUNT(*)
     FROM   skill_request sr
     WHERE  sr.skill_id = s.skill_id)     AS total_requests
FROM   skills s
JOIN   category c ON c.category_id = s.category_id
JOIN   users    u ON u.user_id     = s.user_id
JOIN   profile  p ON p.user_id     = u.user_id
WHERE  s.status    = 'active'
AND    u.is_active = 1
ORDER  BY total_requests DESC, s.created_at DESC;


-- ────────────────────────────────────────────────────────────
-- QUERY 3: Search Skills by Category (Dynamic User Input)
-- Role: Regular User

SELECT
    s.skill_id,
    s.skill_name,
    c.category_name,
    p.full_name   AS offered_by,
    p.avg_rating,
    s.status
FROM   skills   s
JOIN   category c ON c.category_id = s.category_id
JOIN   users    u ON u.user_id     = s.user_id
JOIN   profile  p ON p.user_id     = u.user_id
WHERE  UPPER(c.category_name) LIKE UPPER('%' || :search_category || '%')
AND    s.status    = 'active'
AND    u.is_active = 1
ORDER  BY p.avg_rating DESC;


-- ────────────────────────────────────────────────────────────
-- QUERY 4: A Specific User's Session History with Full Detail
-- Role: Regular User (My Sessions page)

SELECT
    es.session_id,
    CASE
        WHEN es.user_a_id = :logged_in_user_id THEN pb.full_name
        ELSE                                        pa.full_name
    END                                              AS partner_name,
    CASE
        WHEN es.user_a_id = :logged_in_user_id THEN pb.avg_rating
        ELSE                                        pa.avg_rating
    END                                              AS partner_rating,
    es.status                                        AS session_status,
    (SELECT sr.status
     FROM   skill_request sr
     WHERE  sr.session_id   = es.session_id
     AND    sr.requester_id = :logged_in_user_id
     AND    ROWNUM = 1)                               AS my_request_status,
    (SELECT COUNT(*)
     FROM   feedback f
     WHERE  f.session_id = es.session_id)            AS feedback_submitted,
    TO_CHAR(es.created_at, 'DD-Mon-YYYY HH24:MI')   AS started_on,
    TO_CHAR(es.updated_at, 'DD-Mon-YYYY HH24:MI')   AS last_updated
FROM   exchange_session es
JOIN   profile pa ON pa.user_id = es.user_a_id
JOIN   profile pb ON pb.user_id = es.user_b_id
WHERE  es.user_a_id = :logged_in_user_id
   OR  es.user_b_id = :logged_in_user_id
ORDER  BY es.updated_at DESC;


-- ────────────────────────────────────────────────────────────
-- QUERY 5: Category Popularity Report
-- Role: Admin

SELECT
    c.category_id,
    c.category_name,
    COUNT(DISTINCT s.skill_id)                                       AS total_skills,
    COUNT(DISTINCT sr.request_id)                                    AS total_requests,
    ROUND(
        COUNT(DISTINCT sr.request_id)
        / NULLIF(COUNT(DISTINCT s.skill_id), 0),
    2)                                                               AS requests_per_skill,
    TO_CHAR(c.created_at, 'DD-Mon-YYYY')                            AS category_created
FROM   category c
LEFT JOIN skills       s  ON s.category_id  = c.category_id
                          AND s.status      = 'active'
LEFT JOIN skill_request sr ON sr.skill_id   = s.skill_id
GROUP  BY c.category_id, c.category_name, c.created_at
HAVING COUNT(DISTINCT s.skill_id) > 0
ORDER  BY total_requests DESC, total_skills DESC;








-- ────────────────────────────────────────────────────────────
-- QUERY 6: Feedback Analysis per Session
-- Role: Admin / Regular User

SELECT
    es.session_id,
    pa.full_name                          AS user_a,
    pb.full_name                          AS user_b,
    es.status                             AS session_status,
    COUNT(f.feedback_id)                  AS feedback_count,
    ROUND(AVG(f.rating), 2)              AS avg_rating,
    MIN(f.rating)                         AS lowest_rating,
    MAX(f.rating)                         AS highest_rating,
    CASE COUNT(f.feedback_id)
        WHEN 2 THEN 'Both submitted'
        WHEN 1 THEN 'One pending'
        ELSE        'No feedback yet'
    END                                   AS feedback_status,
    TO_CHAR(es.created_at, 'DD-Mon-YYYY') AS session_date
FROM   exchange_session es
JOIN   profile pa ON pa.user_id = es.user_a_id
JOIN   profile pb ON pb.user_id = es.user_b_id
LEFT JOIN feedback f ON f.session_id = es.session_id
GROUP  BY es.session_id, pa.full_name, pb.full_name,
          es.status, es.created_at
ORDER  BY es.created_at DESC;


-- ────────────────────────────────────────────────────────────
-- QUERY 7: Skill Request Status Summary per User
-- Role: Regular User

SELECT
    NVL(p.full_name, '*** GRAND TOTAL ***') AS user_name,
    NVL(s.skill_name, '(All Skills)')       AS skill_requested,
    COUNT(sr.request_id)                    AS total_requests,
    SUM(CASE WHEN sr.status = 'accepted' THEN 1 ELSE 0 END) AS accepted,
    SUM(CASE WHEN sr.status = 'pending'  THEN 1 ELSE 0 END) AS still_pending,
    ROUND(
        SUM(CASE WHEN sr.status = 'accepted' THEN 1 ELSE 0 END)
        * 100.0
        / NULLIF(COUNT(sr.request_id), 0),
    1)                                      AS acceptance_rate_pct
FROM   skill_request sr
JOIN   users    u ON u.user_id     = sr.requester_id
JOIN   profile  p ON p.user_id     = u.user_id
JOIN   skills   s ON s.skill_id    = sr.skill_id
GROUP  BY ROLLUP(p.full_name, s.skill_name)
ORDER  BY user_name NULLS LAST, total_requests DESC;


-- ────────────────────────────────────────────────────────────
-- QUERY 8: Monthly User Registration Trend
-- Role: Admin (Platform Growth Report)

SELECT
    TO_CHAR(TRUNC(u.created_at, 'MM'), 'Mon-YYYY') AS registration_month,
    COUNT(u.user_id)                                AS new_users,
    SUM(CASE WHEN p.profile_id IS NOT NULL
             THEN 1 ELSE 0 END)                     AS profiles_completed,
    ROUND(
        SUM(CASE WHEN p.profile_id IS NOT NULL
                 THEN 1 ELSE 0 END) * 100.0
        / COUNT(u.user_id),
    1)                                              AS profile_completion_pct
FROM   users u
LEFT JOIN profile p ON p.user_id = u.user_id
WHERE  u.role = 'user'
GROUP  BY TRUNC(u.created_at, 'MM')
ORDER  BY TRUNC(u.created_at, 'MM');


-- ────────────────────────────────────────────────────────────
-- QUERY 9: Admin Audit Log Summary
-- Role: Admin

SELECT
    p.full_name                              AS admin_name,
    u.email                                  AS admin_email,
    al.action_type,
    al.target_table,
    COUNT(al.log_id)                         AS times_performed,
    TO_CHAR(MAX(al.created_at),
            'DD-Mon-YYYY HH24:MI')           AS last_performed_at,
    TO_CHAR(MIN(al.created_at),
            'DD-Mon-YYYY HH24:MI')           AS first_performed_at
FROM   admin_logs al
JOIN   users   u ON u.user_id = al.admin_id
JOIN   profile p ON p.user_id = u.user_id
GROUP  BY p.full_name, u.email, al.action_type, al.target_table
ORDER  BY admin_name, times_performed DESC;


-- ────────────────────────────────────────────────────────────
-- QUERY 10: Complete Platform Health Report (Admin Dashboard)
-- Role: Admin

SELECT
    -- Users
    (SELECT COUNT(*) FROM users WHERE role = 'user')                          AS total_users,
    (SELECT COUNT(*) FROM users WHERE role = 'user' AND is_active = 1)        AS active_users,
    (SELECT COUNT(*) FROM users WHERE role = 'user' AND is_active = 0)        AS deactivated_users,
    -- Skills
    (SELECT COUNT(*) FROM skills WHERE status = 'active')                     AS active_skills,
    (SELECT COUNT(*) FROM skills WHERE status = 'inactive')                   AS inactive_skills,
    (SELECT COUNT(*) FROM category)                                           AS total_categories,
    -- Sessions
    (SELECT COUNT(*) FROM exchange_session WHERE status = 'pending')          AS pending_sessions,
    (SELECT COUNT(*) FROM exchange_session WHERE status = 'active')           AS active_sessions,
    (SELECT COUNT(*) FROM exchange_session WHERE status = 'completed')        AS completed_sessions,
    (SELECT COUNT(*) FROM exchange_session WHERE status = 'cancelled')        AS cancelled_sessions,
    -- Feedback & Ratings
    (SELECT COUNT(*)         FROM feedback)                                   AS total_feedback,
    (SELECT ROUND(AVG(rating), 2) FROM feedback)                             AS avg_platform_rating,
    -- Skill Requests
    (SELECT COUNT(*) FROM skill_request WHERE status = 'pending')             AS open_requests,
    (SELECT COUNT(*) FROM skill_request WHERE status = 'accepted')            AS accepted_requests,
    -- Admin Activity
    (SELECT COUNT(*) FROM admin_logs)                                         AS total_admin_actions,
    (SELECT COUNT(DISTINCT admin_id) FROM admin_logs)                         AS active_admins
FROM   DUAL;
