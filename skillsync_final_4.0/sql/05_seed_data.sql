-- ============================================================
-- SkillSync — Step 5: Seed Data (Clean Version)
-- Connect as: skillsync / SkillSync123 @ XEPDB1
-- ============================================================

-- 1. DISABLE TRIGGER (Prevents errors during bulk data entry)
ALTER TRIGGER trg_session_complete DISABLE;

-- ─── USERS ───────────────────────────────────────────────────
INSERT INTO users (email, password_hash, role, is_active)
VALUES ('admin@skillsync.com', 'scrypt:32768:8:1$96LDn72jLfLnMif9$7afd2cadcfe79d90e44ac13636f6acda9e6f53ea1f2bd4449a07921c941c23933c98d47ae48c395bd4b042638760891a1dab269b41abc865c6b318476f1ba947', 'admin', 1);

INSERT INTO users (email, password_hash, role, is_active)
VALUES ('ahmed@test.com', 'scrypt:32768:8:1$96LDn72jLfLnMif9$7afd2cadcfe79d90e44ac13636f6acda9e6f53ea1f2bd4449a07921c941c23933c98d47ae48c395bd4b042638760891a1dab269b41abc865c6b318476f1ba947', 'user', 1);

INSERT INTO users (email, password_hash, role, is_active)
VALUES ('sara@test.com', 'scrypt:32768:8:1$96LDn72jLfLnMif9$7afd2cadcfe79d90e44ac13636f6acda9e6f53ea1f2bd4449a07921c941c23933c98d47ae48c395bd4b042638760891a1dab269b41abc865c6b318476f1ba947', 'user', 1);

INSERT INTO users (email, password_hash, role, is_active)
VALUES ('ali@test.com', 'scrypt:32768:8:1$96LDn72jLfLnMif9$7afd2cadcfe79d90e44ac13636f6acda9e6f53ea1f2bd4449a07921c941c23933c98d47ae48c395bd4b042638760891a1dab269b41abc865c6b318476f1ba947', 'user', 1);

INSERT INTO users (email, password_hash, role, is_active)
VALUES ('fatima@test.com', 'scrypt:32768:8:1$96LDn72jLfLnMif9$7afd2cadcfe79d90e44ac13636f6acda9e6f53ea1f2bd4449a07921c941c23933c98d47ae48c395bd4b042638760891a1dab269b41abc865c6b318476f1ba947', 'user', 1);

INSERT INTO users (email, password_hash, role, is_active)
VALUES ('omar@test.com', 'scrypt:32768:8:1$96LDn72jLfLnMif9$7afd2cadcfe79d90e44ac13636f6acda9e6f53ea1f2bd4449a07921c941c23933c98d47ae48c395bd4b042638760891a1dab269b41abc865c6b318476f1ba947', 'user', 1);

-- ─── PROFILES ────────────────────────────────────────────────
INSERT INTO profile (user_id, full_name, education, bio, avg_rating)
VALUES (1, 'Admin Khan', 'MSc Computer Science', 'Platform administrator.', 0);

INSERT INTO profile (user_id, full_name, education, bio, avg_rating)
VALUES (2, 'Ahmed Raza', 'BSc Software Engineering, FAST', 'Passionate about web development and guitar.', 4.5);

INSERT INTO profile (user_id, full_name, education, bio, avg_rating)
VALUES (3, 'Sara Ahmed', 'BSc Computer Science, NUST', 'Data science enthusiast and artist.', 4.8);

INSERT INTO profile (user_id, full_name, education, bio, avg_rating)
VALUES (4, 'Ali Hassan', 'MBA, IBA Karachi', 'Business strategist and photographer.', 4.2);

INSERT INTO profile (user_id, full_name, education, bio, avg_rating)
VALUES (5, 'Fatima Malik', 'BFA Fine Arts, NCA Lahore', 'Graphic designer and painter.', 4.7);

INSERT INTO profile (user_id, full_name, education, bio, avg_rating)
VALUES (6, 'Omar Sheikh', 'BSc Electronics, UET', 'Electronics hobbyist and chess player.', 3.9);

-- ─── CATEGORIES (One-Word, No Symbols) ───────────────────────
INSERT INTO category (category_name, created_by) VALUES ('Technology', 1);
INSERT INTO category (category_name, created_by) VALUES ('Arts', 1);
INSERT INTO category (category_name, created_by) VALUES ('Languages', 1);
INSERT INTO category (category_name, created_by) VALUES ('Business', 1);
INSERT INTO category (category_name, created_by) VALUES ('Design', 1);
INSERT INTO category (category_name, created_by) VALUES ('Engineering', 1);
INSERT INTO category (category_name, created_by) VALUES ('Fitness', 1);
INSERT INTO category (category_name, created_by) VALUES ('Cooking', 1);

-- ─── SKILLS ──────────────────────────────────────────────────
INSERT INTO skills (user_id, category_id, skill_name, description, status)
VALUES (2, 1, 'Python Programming', 'I can teach Python from basics to intermediate level.', 'active');

INSERT INTO skills (user_id, category_id, skill_name, description, status)
VALUES (2, 2, 'Guitar - Acoustic', 'I can teach chords and strumming patterns.', 'active');

INSERT INTO skills (user_id, category_id, skill_name, description, status)
VALUES (3, 1, 'Data Science', 'Pandas, NumPy, and scikit-learn basics.', 'active');

INSERT INTO skills (user_id, category_id, skill_name, description, status)
VALUES (4, 4, 'Business Strategy', 'Market analysis and business model canvas.', 'active');

-- ─── EXCHANGE SESSIONS ───────────────────────────────────────
INSERT INTO exchange_session (user_a_id, user_b_id, status, session_notes, updated_at)
VALUES (2, 3, 'completed', 'Great collaboration on Python.', SYSTIMESTAMP);

INSERT INTO exchange_session (user_a_id, user_b_id, status, updated_at)
VALUES (5, 6, 'completed', SYSTIMESTAMP);

-- ─── SKILL REQUESTS ──────────────────────────────────────────
INSERT INTO skill_request (session_id, requester_id, skill_id, status)
VALUES (1, 2, 3, 'accepted'); -- Ahmed requests Sara's Skill

INSERT INTO skill_request (session_id, requester_id, skill_id, status)
VALUES (1, 3, 1, 'accepted'); -- Sara requests Ahmed's Skill

-- ─── FEEDBACK (Using feedback_msg) ───────────────────────────
INSERT INTO feedback (session_id, sender_id, rating, feedback_msg)
VALUES (1, 2, 5, 'Sara is an incredible teacher! Highly productive.');

INSERT INTO feedback (session_id, sender_id, rating, feedback_msg)
VALUES (1, 3, 4, 'Ahmed taught Python very patiently.');

-- ─── ADMIN LOGS (Updated to match One-Word names) ───────────
INSERT INTO admin_logs (admin_id, action_type, target_table, target_entity_id, old_value, new_value)
VALUES (1, 'ADD_CATEGORY', 'CATEGORY', 1, NULL, '{"category_id":1,"category_name":"Technology"}');

INSERT INTO admin_logs (admin_id, action_type, target_table, target_entity_id, old_value, new_value)
VALUES (1, 'ADD_CATEGORY', 'CATEGORY', 2, NULL, '{"category_id":2,"category_name":"Arts"}');

COMMIT;

-- RE-ENABLE TRIGGER
ALTER TRIGGER trg_session_complete ENABLE;

PROMPT ==========================================
PROMPT SkillSync seed data inserted successfully.
PROMPT All categories updated to one-word names.
PROMPT ==========================================