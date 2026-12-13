SET LOCAL search_path = piketopt, pg_catalog;

ALTER TABLE semesters
    ADD COLUMN archived_at timestamptz,
    ADD COLUMN commitment_opens_at timestamptz,
    ADD COLUMN commitment_closes_at timestamptz,
    ADD CONSTRAINT semester_commitment_window CHECK (
        commitment_opens_at IS NULL OR commitment_closes_at IS NULL
        OR commitment_opens_at < commitment_closes_at
    ),
    ADD CONSTRAINT archived_semester_inactive CHECK (
        archived_at IS NULL OR (NOT active AND NOT commitment_open)
    );

ALTER TABLE students ADD COLUMN display_name text
    CHECK (display_name IS NULL OR length(btrim(display_name)) BETWEEN 1 AND 120);

ALTER TABLE commitments ADD COLUMN effective_until date
    CHECK (effective_until IS NULL OR (effective_from IS NOT NULL AND effective_until >= effective_from));

CREATE TABLE semester_group_capacity (
    semester_id text REFERENCES semesters,
    duty_group text CHECK (duty_group IN ('AB','DS')),
    capacity integer NOT NULL CHECK (capacity BETWEEN 1 AND 250),
    PRIMARY KEY (semester_id, duty_group)
);

CREATE TABLE semester_slot_settings (
    semester_id text REFERENCES semesters,
    slot_id text REFERENCES slots,
    capacity integer CHECK (capacity BETWEEN 1 AND 250),
    enrollment_open boolean NOT NULL DEFAULT true,
    operational_active boolean NOT NULL DEFAULT true,
    PRIMARY KEY (semester_id, slot_id)
);

CREATE TABLE placement_requests (
    id uuid PRIMARY KEY,
    semester_id text NOT NULL,
    student_id text NOT NULL,
    preferred_days text[] NOT NULL,
    preferred_shifts text[] NOT NULL,
    explanation text NOT NULL CHECK (length(btrim(explanation)) BETWEEN 1 AND 500),
    status text NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING','IN_PROGRESS','RESOLVED','CLOSED')),
    submitted_at timestamptz NOT NULL,
    handled_at timestamptz,
    handled_by uuid REFERENCES profiles,
    resolution_note text,
    FOREIGN KEY (semester_id,student_id) REFERENCES memberships
);

CREATE UNIQUE INDEX one_open_placement_request ON placement_requests(semester_id,student_id)
WHERE status IN ('PENDING','IN_PROGRESS');

-- Preserve existing occupancy when it exceeds the new defaults. No commitment is reassigned.
INSERT INTO semester_slot_settings (semester_id, slot_id, capacity)
SELECT k.semester_id, k.slot_id, count(k.id)::int
FROM commitments k JOIN slots s ON s.id=k.slot_id
WHERE k.status='APPROVED'
GROUP BY k.semester_id,k.slot_id,s.payload->>'kelompok_piket'
HAVING count(k.id) > CASE WHEN s.payload->>'kelompok_piket'='AB' THEN 5 ELSE 4 END;

CREATE FUNCTION commitment_capacity(term text, slot text) RETURNS integer
LANGUAGE sql STABLE SET search_path = piketopt, pg_catalog AS $$
    SELECT coalesce(setting.capacity, defaults.capacity,
                    CASE WHEN s.payload->>'kelompok_piket'='AB' THEN 5 ELSE 4 END)
    FROM slots s
    LEFT JOIN semester_slot_settings setting ON setting.slot_id=s.id AND setting.semester_id=term
    LEFT JOIN semester_group_capacity defaults ON defaults.semester_id=term
        AND defaults.duty_group=s.payload->>'kelompok_piket'
    WHERE s.id=slot;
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
        IF (SELECT count(*) FROM commitments WHERE semester_id=NEW.semester_id AND slot_id=NEW.slot_id
            AND status='APPROVED' AND id<>NEW.id) >= commitment_capacity(NEW.semester_id, NEW.slot_id)
        THEN RAISE EXCEPTION 'commitment capacity exceeded' USING ERRCODE='23514'; END IF;
    END IF;
    RETURN NEW;
END $$;

-- Existing rows are retained verbatim. This constraint applies immediately to inserts and updates.
ALTER TABLE regular_demand ADD CONSTRAINT regular_demand_operational_maximum
    CHECK (workers BETWEEN 0 AND 2) NOT VALID;

DO $$
DECLARE client text; relation text;
BEGIN
    FOREACH relation IN ARRAY ARRAY['semester_group_capacity','semester_slot_settings','placement_requests'] LOOP
        EXECUTE format('ALTER TABLE piketopt.%I ENABLE ROW LEVEL SECURITY',relation);
        EXECUTE format('REVOKE ALL ON TABLE piketopt.%I FROM PUBLIC',relation);
    END LOOP;
    REVOKE EXECUTE ON FUNCTION commitment_capacity(text,text), guard_commitment() FROM PUBLIC;
    FOREACH client IN ARRAY ARRAY['anon','authenticated','service_role'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname=client) THEN
            FOREACH relation IN ARRAY ARRAY['semester_group_capacity','semester_slot_settings','placement_requests'] LOOP
                EXECUTE format('REVOKE ALL ON TABLE piketopt.%I FROM %I',relation,client);
            END LOOP;
            EXECUTE format('REVOKE EXECUTE ON FUNCTION piketopt.commitment_capacity(text,text), piketopt.guard_commitment() FROM %I',client);
        END IF;
    END LOOP;
END $$;
