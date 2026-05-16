
-- Drop tables in reverse dependency order (safe re-run)
BEGIN
    FOR t IN (SELECT table_name FROM user_tables
              WHERE table_name IN ('ADMIN_LOGS','FEEDBACK','SKILL_REQUEST',
                                   'EXCHANGE_SESSION','SKILLS','CATEGORY',
                                   'PROFILE','USERS')
              ORDER BY DECODE(table_name,
                              'ADMIN_LOGS',1,'FEEDBACK',2,'SKILL_REQUEST',3,
                              'EXCHANGE_SESSION',4,'SKILLS',5,'CATEGORY',6,
                              'PROFILE',7,'USERS',8)) LOOP
        EXECUTE IMMEDIATE 'DROP TABLE ' || t.table_name || ' CASCADE CONSTRAINTS';
    END LOOP;
END;
/

-- ────────────────────────────────────────────────────────────
-- TABLE 1: USERS
-- Central identity table — one row per person (user or admin).
-- ────────────────────────────────────────────────────────────
CREATE TABLE users (
    user_id       NUMBER         GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email         VARCHAR2(255)  NOT NULL,
    password_hash VARCHAR2(255)  NOT NULL,
    role          VARCHAR2(10)   DEFAULT 'user' NOT NULL
                                 CONSTRAINT chk_users_role CHECK (role IN ('user','admin')),
    is_active     NUMBER(1,0)    DEFAULT 1 NOT NULL
                                 CONSTRAINT chk_users_active CHECK (is_active IN (0,1)),
    created_at    TIMESTAMP      DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT uq_users_email UNIQUE (email)
);

COMMENT ON TABLE  users                IS 'Central identity table. One row per person.';
COMMENT ON COLUMN users.role           IS 'user = regular member, admin = platform admin';
COMMENT ON COLUMN users.is_active      IS '1 = active, 0 = deactivated by admin';
COMMENT ON COLUMN users.password_hash  IS 'bcrypt hash — original password never stored';


-- ────────────────────────────────────────────────────────────
-- TABLE 2: PROFILE
-- 1-to-1 with USERS. Stores display info and cached avg rating.
-- ────────────────────────────────────────────────────────────
CREATE TABLE profile (
    profile_id      NUMBER         GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id         NUMBER         NOT NULL,
    full_name       VARCHAR2(150)  NOT NULL,
    education       VARCHAR2(300),
    bio             VARCHAR2(1000),
    profile_picture VARCHAR2(500),
    avg_rating      NUMBER(3,2)    DEFAULT 0
                                   CONSTRAINT chk_profile_rating CHECK (avg_rating BETWEEN 0 AND 5),
    created_at      TIMESTAMP      DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT fk_profile_user  FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    CONSTRAINT uq_profile_user  UNIQUE (user_id)        -- Enforces 1-to-1
);

COMMENT ON COLUMN profile.avg_rating IS 'Controlled denormalization — updated by Oracle trigger after each feedback INSERT';


-- ────────────────────────────────────────────────────────────
-- TABLE 3: CATEGORY
-- Admin-only: skill classification. One unique name per category.
-- ────────────────────────────────────────────────────────────
CREATE TABLE category (
    category_id   NUMBER        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    category_name VARCHAR2(100) NOT NULL,
    created_by    NUMBER        NOT NULL,
    created_at    TIMESTAMP     DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT fk_category_admin FOREIGN KEY (created_by) REFERENCES users(user_id),
    CONSTRAINT uq_category_name  UNIQUE (category_name)
);

COMMENT ON COLUMN category.created_by IS 'FK to USERS — must be an admin user';


-- ────────────────────────────────────────────────────────────
-- TABLE 4: SKILLS
-- Each user can post multiple skills they want to teach.
-- ────────────────────────────────────────────────────────────
CREATE TABLE skills (
    skill_id    NUMBER         GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id     NUMBER         NOT NULL,
    category_id NUMBER         NOT NULL,
    skill_name  VARCHAR2(150)  NOT NULL,
    description VARCHAR2(2000),
    status      VARCHAR2(10)   DEFAULT 'active' NOT NULL
                               CONSTRAINT chk_skills_status CHECK (status IN ('active','inactive')),
    created_at  TIMESTAMP      DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT fk_skills_user     FOREIGN KEY (user_id)     REFERENCES users(user_id)    ON DELETE CASCADE,
    CONSTRAINT fk_skills_category FOREIGN KEY (category_id) REFERENCES category(category_id)
);

COMMENT ON COLUMN skills.status IS 'inactive = hidden from browse but not deleted (preserves existing requests)';


-- ────────────────────────────────────────────────────────────
-- TABLE 5: EXCHANGE_SESSION
-- A mutual skill-swap agreement between exactly two users.
-- ────────────────────────────────────────────────────────────
CREATE TABLE exchange_session (
    session_id    NUMBER         GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_a_id     NUMBER         NOT NULL,
    user_b_id     NUMBER         NOT NULL,
    status        VARCHAR2(12)   DEFAULT 'pending' NOT NULL
                                 CONSTRAINT chk_session_status
                                     CHECK (status IN ('pending','active','cancelled','completed')),
    session_notes CLOB,
    created_at    TIMESTAMP      DEFAULT SYSTIMESTAMP NOT NULL,
    updated_at    TIMESTAMP      DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT fk_session_usera FOREIGN KEY (user_a_id) REFERENCES users(user_id),
    CONSTRAINT fk_session_userb FOREIGN KEY (user_b_id) REFERENCES users(user_id),
    CONSTRAINT chk_no_self_session CHECK (user_a_id <> user_b_id)  -- DB-level self-session guard
);

COMMENT ON COLUMN exchange_session.session_notes IS 'Mutual shared notepad — CLOB, last-write-wins, both participants can read/write';
COMMENT ON COLUMN exchange_session.updated_at    IS 'Maintained by BEFORE UPDATE trigger — never set directly by app';


-- ────────────────────────────────────────────────────────────
-- TABLE 6: SKILL_REQUEST
-- Each person in a session makes ONE request for the other's skill.
-- ────────────────────────────────────────────────────────────
CREATE TABLE skill_request (
    request_id   NUMBER       GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    session_id   NUMBER       NOT NULL,
    requester_id NUMBER       NOT NULL,
    skill_id     NUMBER       NOT NULL,
    status       VARCHAR2(10) DEFAULT 'pending' NOT NULL
                              CONSTRAINT chk_request_status CHECK (status IN ('pending','accepted')),
    created_at   TIMESTAMP    DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT fk_request_session   FOREIGN KEY (session_id)   REFERENCES exchange_session(session_id) ON DELETE CASCADE,
    CONSTRAINT fk_request_requester FOREIGN KEY (requester_id) REFERENCES users(user_id),
    CONSTRAINT fk_request_skill     FOREIGN KEY (skill_id)     REFERENCES skills(skill_id),
    CONSTRAINT uq_session_requester UNIQUE (session_id, requester_id)  -- One request per person per session
);

COMMENT ON COLUMN skill_request.status IS 'pending = awaiting provider acceptance; accepted = confirmed';


-- ────────────────────────────────────────────────────────────
-- TABLE 7: FEEDBACK
-- One feedback per participant per session.
-- ────────────────────────────────────────────────────────────
CREATE TABLE feedback (
    feedback_id NUMBER        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    session_id  NUMBER        NOT NULL,
    sender_id   NUMBER        NOT NULL,
    rating      NUMBER(1)     NOT NULL
                              CONSTRAINT chk_feedback_rating CHECK (rating BETWEEN 1 AND 5),
    feedback_msg VARCHAR2(1000), -- Changed 'comment' to 'feedback_msg'
    created_at  TIMESTAMP     DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT fk_feedback_session FOREIGN KEY (session_id) REFERENCES exchange_session(session_id) ON DELETE CASCADE,
    CONSTRAINT fk_feedback_sender  FOREIGN KEY (sender_id)  REFERENCES users(user_id),
    CONSTRAINT uq_session_sender   UNIQUE (session_id, sender_id)
);


-- ────────────────────────────────────────────────────────────
-- TABLE 8: ADMIN_LOGS
-- ────────────────────────────────────────────────────────────
CREATE TABLE admin_logs (
    log_id           NUMBER        GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    admin_id         NUMBER        NOT NULL,
    action_type      VARCHAR2(50)  NOT NULL
                                   CONSTRAINT chk_log_action CHECK (
                                       action_type IN (
                                           'ACTIVATE_USER','DEACTIVATE_USER',
                                           'ACTIVATE_SKILL','DEACTIVATE_SKILL',
                                           'ADD_CATEGORY','UPDATE_CATEGORY','DELETE_CATEGORY'
                                       )
                                   ),
    target_table     VARCHAR2(50)  NOT NULL,
    target_entity_id NUMBER        NOT NULL,
    old_value        CLOB,         
    new_value        CLOB,         
    created_at       TIMESTAMP     DEFAULT SYSTIMESTAMP NOT NULL,
    CONSTRAINT fk_log_admin FOREIGN KEY (admin_id) REFERENCES users(user_id)
);

COMMENT ON TABLE admin_logs IS 'Append-only audit log. NEVER run UPDATE or DELETE on this table.';

-- ────────────────────────────────────────────────────────────
-- Useful indexes for query performance
-- ────────────────────────────────────────────────────────────
CREATE INDEX idx_skills_user     ON skills(user_id);
CREATE INDEX idx_skills_category ON skills(category_id);
CREATE INDEX idx_skills_status   ON skills(status);
CREATE INDEX idx_session_usera   ON exchange_session(user_a_id);
CREATE INDEX idx_session_userb   ON exchange_session(user_b_id);
CREATE INDEX idx_session_status  ON exchange_session(status);
CREATE INDEX idx_request_session ON skill_request(session_id);
CREATE INDEX idx_feedback_session ON feedback(session_id);
CREATE INDEX idx_logs_admin      ON admin_logs(admin_id);
CREATE INDEX idx_logs_created    ON admin_logs(created_at);

COMMIT;
PROMPT SkillSync schema created successfully.