

-- ────────────────────────────────────────────────────────────
-- VIEW 1: VW_USER_SKILLS

-- ────────────────────────────────────────────────────────────
CREATE OR REPLACE VIEW vw_user_skills AS
SELECT
    u.user_id,
    u.email,
    p.full_name,
    p.bio,
    p.education,
    p.avg_rating,
    p.profile_picture,
    COUNT(DISTINCT s.skill_id) AS active_skill_count,
    LISTAGG(c.category_name, ', ')
        WITHIN GROUP (ORDER BY c.category_name) AS skill_categories
FROM  users u
JOIN  profile p ON p.user_id = u.user_id
LEFT JOIN skills s ON s.user_id = u.user_id AND s.status = 'active'
LEFT JOIN category c ON c.category_id = s.category_id
WHERE u.is_active = 1 AND u.role = 'user'
GROUP BY u.user_id, u.email, p.full_name, p.bio, p.education, p.avg_rating, p.profile_picture;


-- ────────────────────────────────────────────────────────────
-- VIEW 2: VW_SESSION_DETAILS

-- ────────────────────────────────────────────────────────────
CREATE OR REPLACE VIEW vw_session_details AS
SELECT
    es.session_id,
    es.status,
    es.created_at,
    es.updated_at,
    es.session_notes,
    -- User A info
    es.user_a_id,
    pa.full_name      AS user_a_name,
    pa.avg_rating     AS user_a_rating,
    pa.profile_picture AS user_a_pic,
    -- User B info
    es.user_b_id,
    pb.full_name      AS user_b_name,
    pb.avg_rating     AS user_b_rating,
    pb.profile_picture AS user_b_pic,
    -- Aggregates
    (SELECT COUNT(*) FROM skill_request sr WHERE sr.session_id = es.session_id) AS request_count,
    (SELECT COUNT(*) FROM skill_request sr WHERE sr.session_id = es.session_id AND sr.status = 'accepted') AS accepted_count,
    (SELECT COUNT(*) FROM feedback f WHERE f.session_id = es.session_id) AS feedback_count
FROM  exchange_session es
JOIN  profile pa ON pa.user_id = es.user_a_id
JOIN  profile pb ON pb.user_id = es.user_b_id;


-- ────────────────────────────────────────────────────────────
-- VIEW 3: VW_SKILL_BROWSE
-- Active skills with owner info. Main browse view.
-- ────────────────────────────────────────────────────────────
CREATE OR REPLACE VIEW vw_skill_browse AS
SELECT
    s.skill_id,
    s.skill_name,
    s.description,
    s.created_at,
    s.status,
    c.category_id,
    c.category_name,
    u.user_id   AS owner_id,
    p.full_name AS owner_name,
    p.avg_rating AS owner_rating,
    p.profile_picture AS owner_pic,
    (SELECT COUNT(*) FROM skill_request sr WHERE sr.skill_id = s.skill_id) AS request_count
FROM  skills s
JOIN  category c ON c.category_id = s.category_id
JOIN  users u    ON u.user_id = s.user_id
JOIN  profile p  ON p.user_id = s.user_id
WHERE s.status = 'active' AND u.is_active = 1;


-- ────────────────────────────────────────────────────────────
-- VIEW 4: VW_LEADERBOARD
-- Top users ranked by avg_rating, with session and skill stats.
-- ────────────────────────────────────────────────────────────
CREATE OR REPLACE VIEW vw_leaderboard AS
SELECT
    RANK() OVER (ORDER BY p.avg_rating DESC, completed_sessions DESC) AS rank_position,
    u.user_id,
    p.full_name,
    p.avg_rating,
    p.profile_picture,
    COUNT(DISTINCT s.skill_id) AS active_skills,
    NVL(cs.completed_sessions, 0) AS completed_sessions,
    NVL(fc.feedback_count, 0) AS feedback_received
FROM  users u
JOIN  profile p ON p.user_id = u.user_id
LEFT JOIN skills s ON s.user_id = u.user_id AND s.status = 'active'
LEFT JOIN (
    SELECT
        CASE WHEN user_a_id < user_b_id THEN user_a_id ELSE user_b_id END AS uid1,
        CASE WHEN user_a_id < user_b_id THEN user_b_id ELSE user_a_id END AS uid2,
        COUNT(*) AS completed_sessions
    FROM  exchange_session
    WHERE status = 'completed'
    GROUP BY
        CASE WHEN user_a_id < user_b_id THEN user_a_id ELSE user_b_id END,
        CASE WHEN user_a_id < user_b_id THEN user_b_id ELSE user_a_id END
) cs ON cs.uid1 = u.user_id OR cs.uid2 = u.user_id
LEFT JOIN (
    SELECT f.sender_id, COUNT(*) AS feedback_count
    FROM   feedback f
    JOIN   exchange_session es ON es.session_id = f.session_id
    GROUP  BY f.sender_id
) fc ON fc.sender_id <> u.user_id
WHERE u.is_active = 1 AND u.role = 'user' AND p.avg_rating > 0
GROUP BY u.user_id, p.full_name, p.avg_rating, p.profile_picture, cs.completed_sessions, fc.feedback_count;


-- ────────────────────────────────────────────────────────────
-- VIEW 5: VW_ADMIN_STATS
-- Aggregated platform statistics for admin dashboard.
-- ────────────────────────────────────────────────────────────
CREATE OR REPLACE VIEW vw_admin_stats AS
SELECT
    (SELECT COUNT(*) FROM users WHERE role = 'user') AS total_users,
    (SELECT COUNT(*) FROM users WHERE role = 'user' AND is_active = 1) AS active_users,
    (SELECT COUNT(*) FROM users WHERE role = 'user' AND is_active = 0) AS deactivated_users,
    (SELECT COUNT(*) FROM skills) AS total_skills,
    (SELECT COUNT(*) FROM skills WHERE status = 'active') AS active_skills,
    (SELECT COUNT(*) FROM category) AS total_categories,
    (SELECT COUNT(*) FROM exchange_session) AS total_sessions,
    (SELECT COUNT(*) FROM exchange_session WHERE status = 'pending') AS pending_sessions,
    (SELECT COUNT(*) FROM exchange_session WHERE status = 'active') AS active_sessions,
    (SELECT COUNT(*) FROM exchange_session WHERE status = 'completed') AS completed_sessions,
    (SELECT COUNT(*) FROM exchange_session WHERE status = 'cancelled') AS cancelled_sessions,
    (SELECT COUNT(*) FROM feedback) AS total_feedback,
    (SELECT ROUND(AVG(rating), 2) FROM feedback) AS avg_platform_rating,
    (SELECT COUNT(*) FROM admin_logs) AS total_log_entries
FROM DUAL;



PROMPT SkillSync views created successfully.