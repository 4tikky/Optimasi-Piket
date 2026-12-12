CREATE SCHEMA piketopt;
REVOKE ALL ON SCHEMA piketopt FROM PUBLIC;
SET LOCAL search_path = piketopt, pg_catalog;

CREATE TABLE complexes (
    id text PRIMARY KEY, duty_group text NOT NULL CHECK (duty_group IN ('AB','DS'))
);
CREATE TABLE students (
    id text PRIMARY KEY, complex_id text NOT NULL REFERENCES complexes,
    active boolean NOT NULL DEFAULT true, synthetic boolean NOT NULL DEFAULT false
);
CREATE TABLE profiles (
    subject uuid PRIMARY KEY, role text NOT NULL CHECK (role IN ('ADMIN','STUDENT')),
    student_id text UNIQUE REFERENCES students, active boolean NOT NULL DEFAULT true,
    synthetic boolean NOT NULL DEFAULT false,
    CHECK ((role = 'STUDENT') = (student_id IS NOT NULL))
);
CREATE TABLE semesters (
    id text PRIMARY KEY, starts date NOT NULL, ends date NOT NULL, active boolean NOT NULL DEFAULT false,
    commitment_open boolean NOT NULL DEFAULT false, roster_version bigint NOT NULL DEFAULT 0,
    history_version bigint NOT NULL DEFAULT 0, synthetic boolean NOT NULL DEFAULT false,
    CHECK (ends >= starts + 6 AND extract(isodow FROM starts) = 1)
);
CREATE UNIQUE INDEX one_active_semester ON semesters (active) WHERE active;
CREATE TABLE memberships (
    semester_id text REFERENCES semesters, student_id text REFERENCES students, active boolean NOT NULL DEFAULT true,
    PRIMARY KEY (semester_id, student_id)
);
CREATE TABLE slots (
    id text PRIMARY KEY, payload jsonb NOT NULL
);
CREATE TABLE tasks (
    id text PRIMARY KEY, payload jsonb NOT NULL
);
CREATE TABLE commitments (
    id text PRIMARY KEY, semester_id text NOT NULL, student_id text NOT NULL, slot_id text NOT NULL REFERENCES slots,
    status text NOT NULL CHECK (status IN ('PENDING','APPROVED','REJECTED','SUPERSEDED','REVOKED')),
    submitted_at timestamptz NOT NULL, reviewed_at timestamptz, reviewed_by uuid REFERENCES profiles,
    reason text, effective_from date,
    FOREIGN KEY (semester_id, student_id) REFERENCES memberships,
    CHECK (status <> 'APPROVED' OR effective_from IS NOT NULL)
);
CREATE UNIQUE INDEX one_approved_commitment ON commitments (semester_id, student_id) WHERE status = 'APPROVED';
CREATE UNIQUE INDEX one_pending_commitment ON commitments (semester_id, student_id) WHERE status = 'PENDING';
CREATE FUNCTION guard_commitment() RETURNS trigger LANGUAGE plpgsql SET search_path = piketopt, pg_catalog AS $$
BEGIN
    IF NEW.status = 'APPROVED' THEN
        PERFORM 1 FROM semesters WHERE id = NEW.semester_id FOR UPDATE;
        IF NOT EXISTS (
            SELECT 1 FROM memberships m JOIN students s ON s.id=m.student_id
            JOIN complexes c ON c.id=s.complex_id JOIN slots t ON t.id=NEW.slot_id
            WHERE m.semester_id=NEW.semester_id AND m.student_id=NEW.student_id
                AND s.active AND m.active AND c.duty_group=t.payload->>'kelompok_piket'
        ) THEN RAISE EXCEPTION 'ineligible commitment' USING ERRCODE='23514'; END IF;
        IF (SELECT count(*) FROM commitments WHERE semester_id=NEW.semester_id AND slot_id=NEW.slot_id
            AND status='APPROVED' AND id<>NEW.id) >= 5
        THEN RAISE EXCEPTION 'commitment capacity exceeded' USING ERRCODE='23514'; END IF;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER commitment_guard BEFORE INSERT OR UPDATE ON commitments
    FOR EACH ROW EXECUTE FUNCTION guard_commitment();

CREATE TABLE weeks (
    semester_id text REFERENCES semesters, number integer CHECK (number BETWEEN 1 AND 60),
    input_version bigint NOT NULL DEFAULT 0, holiday boolean NOT NULL DEFAULT false,
    holiday_reason text, PRIMARY KEY (semester_id, number),
    CHECK (NOT holiday OR length(trim(holiday_reason)) > 0 AND holiday_reason IS NOT NULL)
);
CREATE TABLE availability (
    semester_id text, week integer, student_id text, slot_id text REFERENCES slots,
    present boolean NOT NULL, available boolean NOT NULL CHECK (NOT available OR present),
    PRIMARY KEY (semester_id, week, student_id, slot_id),
    FOREIGN KEY (semester_id, week) REFERENCES weeks, FOREIGN KEY (semester_id, student_id) REFERENCES memberships
);
CREATE TABLE regular_demand (
    semester_id text, week integer, slot_id text REFERENCES slots,
    workers integer NOT NULL CHECK (workers BETWEEN 0 AND 5),
    PRIMARY KEY (semester_id, week, slot_id), FOREIGN KEY (semester_id, week) REFERENCES weeks
);
CREATE TABLE roan_participants (
    semester_id text, week integer, student_id text,
    status text NOT NULL CHECK (status IN ('TERSEDIA','IZIN','TIDAK_HADIR')),
    PRIMARY KEY (semester_id, week, student_id),
    FOREIGN KEY (semester_id, week) REFERENCES weeks, FOREIGN KEY (semester_id, student_id) REFERENCES memberships
);
CREATE TABLE weekly_tasks (
    semester_id text, week integer, task_id text REFERENCES tasks,
    capacity integer NOT NULL CHECK (capacity BETWEEN 0 AND 200),
    status text NOT NULL CHECK (status IN ('AKTIF','NONAKTIF','DIGABUNG')),
    weight integer NOT NULL CHECK (weight BETWEEN 1 AND 5), reason text NOT NULL CHECK (length(trim(reason)) > 0),
    PRIMARY KEY (semester_id, week, task_id), FOREIGN KEY (semester_id, week) REFERENCES weeks,
    CHECK ((capacity > 0) = (status = 'AKTIF'))
);
CREATE TABLE merges (
    semester_id text, week integer, source text, target text,
    reason text NOT NULL CHECK (length(trim(reason)) > 0), PRIMARY KEY (semester_id, week, source),
    FOREIGN KEY (semester_id, week, source) REFERENCES weekly_tasks,
    FOREIGN KEY (semester_id, week, target) REFERENCES weekly_tasks, CHECK (source<>target)
);
CREATE TABLE optimization_runs (
    id uuid PRIMARY KEY, semester_id text NOT NULL, week integer NOT NULL,
    kind text NOT NULL CHECK (kind IN ('REGULER','ROAN')),
    status text NOT NULL CHECK (status IN ('RUNNING','COMPLETED','INFEASIBLE','FAILED')),
    subject uuid NOT NULL REFERENCES profiles, request_key text, input_stamp jsonb NOT NULL, config jsonb NOT NULL,
    diagnostics jsonb NOT NULL DEFAULT '{}', metrics jsonb, runtime_seconds double precision,
    created_at timestamptz NOT NULL, finished_at timestamptz,
    FOREIGN KEY (semester_id, week) REFERENCES weeks,
    UNIQUE (semester_id, week, kind, request_key)
);
CREATE UNIQUE INDEX one_running_run ON optimization_runs (semester_id, week, kind) WHERE status='RUNNING';
CREATE TABLE fitness_history (
    run_id uuid REFERENCES optimization_runs, generation integer CHECK(generation>=0), payload jsonb NOT NULL,
    PRIMARY KEY (run_id, generation)
);
CREATE TABLE schedules (
    id uuid PRIMARY KEY, semester_id text NOT NULL, week integer NOT NULL,
    kind text NOT NULL CHECK (kind IN ('REGULER','ROAN')), published boolean NOT NULL DEFAULT false,
    anchor boolean NOT NULL DEFAULT false,
    run_id uuid UNIQUE REFERENCES optimization_runs, input_stamp jsonb NOT NULL, workflow jsonb NOT NULL DEFAULT '{}',
    UNIQUE(id,semester_id), FOREIGN KEY (semester_id, week) REFERENCES weeks
);
CREATE UNIQUE INDEX one_published_schedule ON schedules(semester_id,week,kind) WHERE published;
CREATE UNIQUE INDEX one_roan_leave_anchor ON schedules(semester_id,week,kind) WHERE anchor AND NOT published;
CREATE TABLE schedule_versions (
    id text PRIMARY KEY, schedule_id uuid NOT NULL REFERENCES schedules, version integer NOT NULL CHECK(version>=0),
    parent_id text, snapshot jsonb NOT NULL, revision jsonb, UNIQUE (schedule_id,version), UNIQUE (schedule_id,id),
    FOREIGN KEY (schedule_id,parent_id) REFERENCES schedule_versions (schedule_id,id),
    CHECK ((version=0)=(parent_id IS NULL))
);
CREATE TABLE assignments (
    schedule_id uuid NOT NULL, version_id text NOT NULL, id text NOT NULL, student_id text NOT NULL, semester_id text NOT NULL,
    work_date date NOT NULL, work_time time NOT NULL,
    PRIMARY KEY (version_id,id), FOREIGN KEY (schedule_id,version_id) REFERENCES schedule_versions (schedule_id,id),
    FOREIGN KEY (schedule_id,semester_id) REFERENCES schedules(id,semester_id),
    FOREIGN KEY (semester_id,student_id) REFERENCES memberships,
    UNIQUE (version_id,student_id,work_date,work_time)
);
CREATE INDEX assignment_student_lookup ON assignments(student_id,schedule_id);
CREATE TABLE leaves (
    id uuid PRIMARY KEY, schedule_id uuid NOT NULL REFERENCES schedules, student_id text NOT NULL REFERENCES students,
    state text NOT NULL, payload jsonb NOT NULL
);
CREATE INDEX leave_student_lookup ON leaves(student_id);
CREATE INDEX leave_schedule_lookup ON leaves(schedule_id);
CREATE TABLE repair_previews (
    id uuid PRIMARY KEY, schedule_id uuid NOT NULL REFERENCES schedules, base_revision text NOT NULL,
    input_stamp jsonb NOT NULL, epoch integer NOT NULL, can_apply boolean NOT NULL, payload jsonb NOT NULL,
    FOREIGN KEY (schedule_id,base_revision) REFERENCES schedule_versions (schedule_id,id)
);
CREATE TABLE execution_events (
    event_id text PRIMARY KEY, semester_id text NOT NULL REFERENCES semesters, assignment_id text NOT NULL,
    schedule_id uuid REFERENCES schedules, version_id text, terminal boolean NOT NULL,
    scheduled_student text NOT NULL REFERENCES students, actual_student text REFERENCES students,
    recorded_at timestamptz NOT NULL, payload jsonb NOT NULL, historical_import boolean NOT NULL DEFAULT false,
    CHECK (historical_import = (schedule_id IS NULL)), CHECK ((schedule_id IS NULL)=(version_id IS NULL)),
    FOREIGN KEY (schedule_id,version_id) REFERENCES schedule_versions (schedule_id,id),
    FOREIGN KEY (version_id,assignment_id) REFERENCES assignments (version_id,id)
);
CREATE UNIQUE INDEX one_terminal_execution ON execution_events (semester_id,assignment_id) WHERE terminal;
CREATE UNIQUE INDEX one_pending_execution ON execution_events (semester_id,assignment_id) WHERE NOT terminal;
CREATE INDEX execution_student_lookup ON execution_events(actual_student,semester_id) WHERE terminal;
CREATE INDEX execution_schedule_lookup ON execution_events(schedule_id,assignment_id);
CREATE TABLE audit_logs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, subject uuid REFERENCES profiles, at timestamptz NOT NULL,
    object_id text NOT NULL, action text NOT NULL, detail jsonb NOT NULL DEFAULT '{}'
);

CREATE FUNCTION immutable_record() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'immutable record' USING ERRCODE='55000';
END $$;
CREATE TRIGGER immutable_version BEFORE UPDATE OR DELETE ON schedule_versions FOR EACH ROW EXECUTE FUNCTION immutable_record();
CREATE TRIGGER immutable_assignment BEFORE UPDATE OR DELETE ON assignments FOR EACH ROW EXECUTE FUNCTION immutable_record();
CREATE TRIGGER immutable_execution BEFORE UPDATE OR DELETE ON execution_events FOR EACH ROW EXECUTE FUNCTION immutable_record();
CREATE TRIGGER immutable_audit BEFORE UPDATE OR DELETE ON audit_logs FOR EACH ROW EXECUTE FUNCTION immutable_record();
DO $$
DECLARE tbl record; client text;
BEGIN
    FOR tbl IN SELECT tablename FROM pg_catalog.pg_tables WHERE schemaname='piketopt' LOOP
        EXECUTE format('ALTER TABLE piketopt.%I ENABLE ROW LEVEL SECURITY',tbl.tablename);
        EXECUTE format('REVOKE ALL ON piketopt.%I FROM PUBLIC',tbl.tablename);
    END LOOP;
    FOREACH client IN ARRAY ARRAY['anon','authenticated','service_role'] LOOP
        IF EXISTS (SELECT 1 FROM pg_catalog.pg_roles WHERE rolname=client) THEN
            EXECUTE format('REVOKE ALL ON SCHEMA piketopt FROM %I',client);
            EXECUTE format('REVOKE ALL ON ALL TABLES IN SCHEMA piketopt FROM %I',client);
            EXECUTE format('REVOKE ALL ON ALL SEQUENCES IN SCHEMA piketopt FROM %I',client);
        END IF;
    END LOOP;
END $$;
