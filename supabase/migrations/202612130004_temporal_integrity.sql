SET LOCAL search_path = piketopt, pg_catalog;

ALTER TABLE weeks ADD COLUMN historical_roster jsonb
    CHECK (historical_roster IS NULL OR jsonb_typeof(historical_roster)='object');

-- The next accepted choice closes legacy open-ended superseded rows. Existing history stays intact.
CREATE FUNCTION commitment_intervals(term text)
RETURNS TABLE(commitment_id text, student_id text, slot_id text, span daterange)
LANGUAGE sql STABLE SET search_path = piketopt, pg_catalog AS $$
    WITH revisions AS (
        SELECT k.id,k.student_id,k.slot_id,greatest(k.effective_from,s.starts) AS starts,
               least(k.effective_until+1,s.ends+1) AS explicit_stop,
               lead(k.effective_from) OVER (
                   PARTITION BY k.student_id ORDER BY k.effective_from,k.reviewed_at NULLS FIRST,k.id
               ) AS next_start
        FROM commitments k JOIN semesters s ON s.id=k.semester_id
        WHERE k.semester_id=term AND k.status IN ('APPROVED','SUPERSEDED') AND k.effective_from IS NOT NULL
    ), bounded AS (
        SELECT id,student_id,slot_id,starts,least(explicit_stop,next_start) AS stops
        FROM revisions
    )
    SELECT id,student_id,slot_id,daterange(starts,stops,'[)') FROM bounded WHERE starts<stops;
$$;

CREATE FUNCTION commitment_occupancy(term text, slots text[], boundary date)
RETURNS TABLE(slot_id text, day date, occupied numeric)
LANGUAGE sql STABLE SET search_path = piketopt, pg_catalog AS $$
    WITH intervals AS (
        SELECT k.slot_id,greatest(lower(k.span),boundary) AS starts,upper(k.span) AS stops
        FROM commitment_intervals(term) k
        WHERE k.slot_id=ANY(slots) AND upper(k.span)>boundary
    ), changes AS (
        SELECT slot_id,starts AS day,1 AS delta FROM intervals
        UNION ALL SELECT slot_id,stops,-1 FROM intervals
    )
    SELECT slot_id,day,sum(sum(delta)) OVER (PARTITION BY slot_id ORDER BY day)
    FROM changes GROUP BY slot_id,day;
$$;

CREATE OR REPLACE FUNCTION guard_commitment() RETURNS trigger LANGUAGE plpgsql
SET search_path = piketopt, pg_catalog AS $$
BEGIN
    IF NEW.status='APPROVED' THEN
        PERFORM 1 FROM semesters WHERE id=NEW.semester_id FOR UPDATE;
        IF NOT EXISTS (
            SELECT 1 FROM memberships m JOIN students s ON s.id=m.student_id
            JOIN complexes c ON c.id=s.complex_id JOIN slots t ON t.id=NEW.slot_id
            WHERE m.semester_id=NEW.semester_id AND m.student_id=NEW.student_id
                AND s.active AND m.active AND c.duty_group=t.payload->>'kelompok_piket'
        ) THEN RAISE EXCEPTION 'ineligible commitment' USING ERRCODE='23514'; END IF;
        IF EXISTS (
            SELECT 1 FROM commitment_occupancy(NEW.semester_id,ARRAY[NEW.slot_id],NEW.effective_from) peak
            WHERE peak.occupied>commitment_capacity(NEW.semester_id,NEW.slot_id)
        ) THEN
            RAISE EXCEPTION 'commitment capacity exceeded' USING ERRCODE='23514', CONSTRAINT='commitment_temporal_capacity';
        END IF;
    END IF;
    RETURN NEW;
END $$;

DROP TRIGGER commitment_guard ON commitments;
CREATE TRIGGER commitment_guard AFTER INSERT OR UPDATE ON commitments
    FOR EACH ROW EXECUTE FUNCTION guard_commitment();

REVOKE EXECUTE ON FUNCTION commitment_intervals(text),commitment_occupancy(text,text[],date),guard_commitment() FROM PUBLIC;
DO $$
DECLARE client text;
BEGIN
    FOREACH client IN ARRAY ARRAY['anon','authenticated','service_role'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname=client) THEN
            EXECUTE format('REVOKE EXECUTE ON FUNCTION piketopt.commitment_intervals(text),piketopt.commitment_occupancy(text,text[],date),piketopt.guard_commitment() FROM %I',client);
        END IF;
    END LOOP;
END $$;
