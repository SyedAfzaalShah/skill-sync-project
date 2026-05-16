
CREATE OR REPLACE TRIGGER trg_session_activate
FOR UPDATE OF status ON skill_request
COMPOUND TRIGGER

    -- Collect the session_ids that were updated in this statement
    TYPE t_id_list IS TABLE OF NUMBER INDEX BY PLS_INTEGER;
    v_sessions t_id_list;
    v_idx      PLS_INTEGER := 0;

    -- AFTER EACH ROW: just record which sessions were touched
    AFTER EACH ROW IS
    BEGIN
        IF :NEW.status = 'accepted' THEN
            v_idx := v_idx + 1;
            v_sessions(v_idx) := :NEW.session_id;
        END IF;
    END AFTER EACH ROW;

    -- AFTER STATEMENT: table is no longer mutating — safe to query now
    AFTER STATEMENT IS
        v_accepted_count  NUMBER;
        v_session_status  VARCHAR2(12);
    BEGIN
        FOR i IN 1 .. v_idx LOOP

            BEGIN
                SELECT status
                INTO   v_session_status
                FROM   exchange_session
                WHERE  session_id = v_sessions(i);
            EXCEPTION
                WHEN NO_DATA_FOUND THEN CONTINUE;
            END;

            IF v_session_status = 'pending' THEN

                SELECT COUNT(*)
                INTO   v_accepted_count
                FROM   skill_request
                WHERE  session_id = v_sessions(i)
                  AND  status = 'accepted';

                IF v_accepted_count = 2 THEN
                    UPDATE exchange_session
                    SET    status     = 'active',
                           updated_at = SYSTIMESTAMP
                    WHERE  session_id = v_sessions(i);
                END IF;

            END IF;
        END LOOP;
    END AFTER STATEMENT;

END trg_session_activate;
/


-- ────────────────────────────────────────────────────────────
-- TRIGGER 2: TRG_SESSION_COMPLETE  (COMPOUND — avoids mutating table)

CREATE OR REPLACE TRIGGER trg_session_complete
FOR INSERT ON feedback
COMPOUND TRIGGER

    -- Collect inserted rows info
    TYPE t_rec IS RECORD (
        session_id NUMBER,
        sender_id  NUMBER
    );
    TYPE t_tab IS TABLE OF t_rec INDEX BY PLS_INTEGER;
    v_rows t_tab;
    v_idx  PLS_INTEGER := 0;

    -- AFTER EACH ROW: just record what was inserted
    AFTER EACH ROW IS
    BEGIN
        v_idx := v_idx + 1;
        v_rows(v_idx).session_id := :NEW.session_id;
        v_rows(v_idx).sender_id  := :NEW.sender_id;
    END AFTER EACH ROW;

    -- AFTER STATEMENT: table no longer mutating — safe to count now
    AFTER STATEMENT IS
        v_feedback_count  NUMBER;
        v_session_status  VARCHAR2(12);
        v_user_a_id       NUMBER;
        v_user_b_id       NUMBER;
        v_avg_a           NUMBER(3,2);
        v_avg_b           NUMBER(3,2);
    BEGIN
        FOR i IN 1 .. v_idx LOOP

            BEGIN
                SELECT status, user_a_id, user_b_id
                INTO   v_session_status, v_user_a_id, v_user_b_id
                FROM   exchange_session
                WHERE  session_id = v_rows(i).session_id;
            EXCEPTION
                WHEN NO_DATA_FOUND THEN CONTINUE;
            END;

            IF v_session_status = 'active' THEN

                -- Now safe to count feedback rows (statement is complete)
                SELECT COUNT(*)
                INTO   v_feedback_count
                FROM   feedback
                WHERE  session_id = v_rows(i).session_id;

                IF v_feedback_count = 2 THEN

                    -- 1. Mark session completed
                    UPDATE exchange_session
                    SET    status     = 'completed',
                           updated_at = SYSTIMESTAMP
                    WHERE  session_id = v_rows(i).session_id;

                    -- 2. Recalculate avg_rating for user_a
                    --    (average of all ratings RECEIVED by user_a across all sessions)
                    SELECT ROUND(AVG(f.rating), 2)
                    INTO   v_avg_a
                    FROM   feedback f
                    JOIN   exchange_session es ON es.session_id = f.session_id
                    WHERE  (es.user_a_id = v_user_a_id OR es.user_b_id = v_user_a_id)
                      AND  f.sender_id <> v_user_a_id;

                    UPDATE profile
                    SET    avg_rating = NVL(v_avg_a, 0)
                    WHERE  user_id = v_user_a_id;

                    -- 3. Recalculate avg_rating for user_b
                    SELECT ROUND(AVG(f.rating), 2)
                    INTO   v_avg_b
                    FROM   feedback f
                    JOIN   exchange_session es ON es.session_id = f.session_id
                    WHERE  (es.user_a_id = v_user_b_id OR es.user_b_id = v_user_b_id)
                      AND  f.sender_id <> v_user_b_id;

                    UPDATE profile
                    SET    avg_rating = NVL(v_avg_b, 0)
                    WHERE  user_id = v_user_b_id;

                END IF;
            END IF;
        END LOOP;
    END AFTER STATEMENT;

END trg_session_complete;
/


-- ────────────────────────────────────────────────────────────
-- TRIGGER 3: TRG_SESSION_UPDATED_AT
-- ────────────────────────────────────────────────────────────
CREATE OR REPLACE TRIGGER trg_session_updated_at
BEFORE UPDATE ON exchange_session
FOR EACH ROW
BEGIN
    :NEW.updated_at := SYSTIMESTAMP;
END;
/