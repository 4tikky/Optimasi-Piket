-- Generated from supabase/migrations/202612120001_backend.sql; run the entire file.
BEGIN;
SELECT pg_catalog.pg_advisory_xact_lock(60510001);
SET LOCAL search_path = pg_catalog;
DO $ledger$
DECLARE
    cli_count bigint := 0;
    app_ok boolean;
BEGIN
    IF to_regnamespace('supabase_migrations') IS NOT NULL THEN
        IF NOT EXISTS (
            SELECT 1 FROM pg_attribute WHERE attrelid=to_regclass('supabase_migrations.schema_migrations')
            AND attname='version' AND NOT attisdropped
        ) THEN
            cli_count := -1;
        ELSIF NOT has_table_privilege(to_regclass('supabase_migrations.schema_migrations'),'SELECT')
           OR row_security_active(to_regclass('supabase_migrations.schema_migrations')::oid) THEN
            cli_count := -1;
        ELSE
            EXECUTE 'SELECT count(*) FROM supabase_migrations.schema_migrations WHERE version::text = $1'
                INTO cli_count USING '202612120001';
        END IF;
    END IF;

    IF EXISTS (
        SELECT 1 FROM pg_attribute a
        JOIN pg_constraint c ON c.conrelid=a.attrelid AND c.contype='p' AND c.convalidated
        WHERE a.attrelid=to_regclass('piketopt_meta.migrations')
        AND a.attname='name' AND a.atttypid='text'::regtype AND NOT a.attisdropped
        AND c.conkey=ARRAY[a.attnum]
        AND has_table_privilege(a.attrelid,'SELECT') AND NOT row_security_active(a.attrelid)
    ) THEN
        EXECUTE 'SELECT count(*) = 1 AND count(*) FILTER (WHERE name = $1) = 1 FROM piketopt_meta.migrations'
            INTO app_ok USING '202612120001_backend.sql';
    END IF;
    PERFORM set_config('piketopt.manual_cli_count',cli_count::text,true);
    PERFORM set_config('piketopt.manual_ledger_status',
        CASE WHEN app_ok THEN 'ok' WHEN app_ok IS NULL THEN 'absent_or_invalid'
             ELSE 'unexpected_entries' END,true);
END $ledger$;
DO $guard$
BEGIN
    IF to_regnamespace('piketopt') IS NOT NULL OR to_regnamespace('piketopt_meta') IS NOT NULL
       OR current_setting('piketopt.manual_cli_count') <> '0' THEN
        RAISE EXCEPTION 'STOP: existing PiketOpt schema or conflicting/unrecognized migration ledger';
    END IF;
END $guard$;

-- BEGIN CANONICAL MIGRATION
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
-- END CANONICAL MIGRATION

SET LOCAL search_path = pg_catalog;
DO $validate$
BEGIN
    IF EXISTS (SELECT 1 FROM (
WITH expected(kind,name,definition) AS (VALUES
    ('column', 'assignments.id', '3|text|t|||'),
    ('column', 'assignments.schedule_id', '1|uuid|t|||'),
    ('column', 'assignments.semester_id', '5|text|t|||'),
    ('column', 'assignments.student_id', '4|text|t|||'),
    ('column', 'assignments.version_id', '2|text|t|||'),
    ('column', 'assignments.work_date', '6|date|t|||'),
    ('column', 'assignments.work_time', '7|time without time zone|t|||'),
    ('column', 'audit_logs.action', '5|text|t|||'),
    ('column', 'audit_logs.at', '3|timestamp with time zone|t|||'),
    ('column', 'audit_logs.detail', '6|jsonb|t|||''{}''::jsonb'),
    ('column', 'audit_logs.id', '1|bigint|t|a||'),
    ('column', 'audit_logs.object_id', '4|text|t|||'),
    ('column', 'audit_logs.subject', '2|uuid|f|||'),
    ('column', 'audit_logs_id_seq.is_called', '3|boolean|t|||'),
    ('column', 'audit_logs_id_seq.last_value', '1|bigint|t|||'),
    ('column', 'audit_logs_id_seq.log_cnt', '2|bigint|t|||'),
    ('column', 'availability.available', '6|boolean|t|||'),
    ('column', 'availability.present', '5|boolean|t|||'),
    ('column', 'availability.semester_id', '1|text|t|||'),
    ('column', 'availability.slot_id', '4|text|t|||'),
    ('column', 'availability.student_id', '3|text|t|||'),
    ('column', 'availability.week', '2|integer|t|||'),
    ('column', 'commitments.effective_from', '10|date|f|||'),
    ('column', 'commitments.id', '1|text|t|||'),
    ('column', 'commitments.reason', '9|text|f|||'),
    ('column', 'commitments.reviewed_at', '7|timestamp with time zone|f|||'),
    ('column', 'commitments.reviewed_by', '8|uuid|f|||'),
    ('column', 'commitments.semester_id', '2|text|t|||'),
    ('column', 'commitments.slot_id', '4|text|t|||'),
    ('column', 'commitments.status', '5|text|t|||'),
    ('column', 'commitments.student_id', '3|text|t|||'),
    ('column', 'commitments.submitted_at', '6|timestamp with time zone|t|||'),
    ('column', 'complexes.duty_group', '2|text|t|||'),
    ('column', 'complexes.id', '1|text|t|||'),
    ('column', 'execution_events.actual_student', '8|text|f|||'),
    ('column', 'execution_events.assignment_id', '3|text|t|||'),
    ('column', 'execution_events.event_id', '1|text|t|||'),
    ('column', 'execution_events.historical_import', '11|boolean|t|||false'),
    ('column', 'execution_events.payload', '10|jsonb|t|||'),
    ('column', 'execution_events.recorded_at', '9|timestamp with time zone|t|||'),
    ('column', 'execution_events.schedule_id', '4|uuid|f|||'),
    ('column', 'execution_events.scheduled_student', '7|text|t|||'),
    ('column', 'execution_events.semester_id', '2|text|t|||'),
    ('column', 'execution_events.terminal', '6|boolean|t|||'),
    ('column', 'execution_events.version_id', '5|text|f|||'),
    ('column', 'fitness_history.generation', '2|integer|t|||'),
    ('column', 'fitness_history.payload', '3|jsonb|t|||'),
    ('column', 'fitness_history.run_id', '1|uuid|t|||'),
    ('column', 'leaves.id', '1|uuid|t|||'),
    ('column', 'leaves.payload', '5|jsonb|t|||'),
    ('column', 'leaves.schedule_id', '2|uuid|t|||'),
    ('column', 'leaves.state', '4|text|t|||'),
    ('column', 'leaves.student_id', '3|text|t|||'),
    ('column', 'memberships.active', '3|boolean|t|||true'),
    ('column', 'memberships.semester_id', '1|text|t|||'),
    ('column', 'memberships.student_id', '2|text|t|||'),
    ('column', 'merges.reason', '5|text|t|||'),
    ('column', 'merges.semester_id', '1|text|t|||'),
    ('column', 'merges.source', '3|text|t|||'),
    ('column', 'merges.target', '4|text|f|||'),
    ('column', 'merges.week', '2|integer|t|||'),
    ('column', 'optimization_runs.config', '9|jsonb|t|||'),
    ('column', 'optimization_runs.created_at', '13|timestamp with time zone|t|||'),
    ('column', 'optimization_runs.diagnostics', '10|jsonb|t|||''{}''::jsonb'),
    ('column', 'optimization_runs.finished_at', '14|timestamp with time zone|f|||'),
    ('column', 'optimization_runs.id', '1|uuid|t|||'),
    ('column', 'optimization_runs.input_stamp', '8|jsonb|t|||'),
    ('column', 'optimization_runs.kind', '4|text|t|||'),
    ('column', 'optimization_runs.metrics', '11|jsonb|f|||'),
    ('column', 'optimization_runs.request_key', '7|text|f|||'),
    ('column', 'optimization_runs.runtime_seconds', '12|double precision|f|||'),
    ('column', 'optimization_runs.semester_id', '2|text|t|||'),
    ('column', 'optimization_runs.status', '5|text|t|||'),
    ('column', 'optimization_runs.subject', '6|uuid|t|||'),
    ('column', 'optimization_runs.week', '3|integer|t|||'),
    ('column', 'profiles.active', '4|boolean|t|||true'),
    ('column', 'profiles.role', '2|text|t|||'),
    ('column', 'profiles.student_id', '3|text|f|||'),
    ('column', 'profiles.subject', '1|uuid|t|||'),
    ('column', 'profiles.synthetic', '5|boolean|t|||false'),
    ('column', 'regular_demand.semester_id', '1|text|t|||'),
    ('column', 'regular_demand.slot_id', '3|text|t|||'),
    ('column', 'regular_demand.week', '2|integer|t|||'),
    ('column', 'regular_demand.workers', '4|integer|t|||'),
    ('column', 'repair_previews.base_revision', '3|text|t|||'),
    ('column', 'repair_previews.can_apply', '6|boolean|t|||'),
    ('column', 'repair_previews.epoch', '5|integer|t|||'),
    ('column', 'repair_previews.id', '1|uuid|t|||'),
    ('column', 'repair_previews.input_stamp', '4|jsonb|t|||'),
    ('column', 'repair_previews.payload', '7|jsonb|t|||'),
    ('column', 'repair_previews.schedule_id', '2|uuid|t|||'),
    ('column', 'roan_participants.semester_id', '1|text|t|||'),
    ('column', 'roan_participants.status', '4|text|t|||'),
    ('column', 'roan_participants.student_id', '3|text|t|||'),
    ('column', 'roan_participants.week', '2|integer|t|||'),
    ('column', 'schedule_versions.id', '1|text|t|||'),
    ('column', 'schedule_versions.parent_id', '4|text|f|||'),
    ('column', 'schedule_versions.revision', '6|jsonb|f|||'),
    ('column', 'schedule_versions.schedule_id', '2|uuid|t|||'),
    ('column', 'schedule_versions.snapshot', '5|jsonb|t|||'),
    ('column', 'schedule_versions.version', '3|integer|t|||'),
    ('column', 'schedules.anchor', '6|boolean|t|||false'),
    ('column', 'schedules.id', '1|uuid|t|||'),
    ('column', 'schedules.input_stamp', '8|jsonb|t|||'),
    ('column', 'schedules.kind', '4|text|t|||'),
    ('column', 'schedules.published', '5|boolean|t|||false'),
    ('column', 'schedules.run_id', '7|uuid|f|||'),
    ('column', 'schedules.semester_id', '2|text|t|||'),
    ('column', 'schedules.week', '3|integer|t|||'),
    ('column', 'schedules.workflow', '9|jsonb|t|||''{}''::jsonb'),
    ('column', 'semesters.active', '4|boolean|t|||false'),
    ('column', 'semesters.commitment_open', '5|boolean|t|||false'),
    ('column', 'semesters.ends', '3|date|t|||'),
    ('column', 'semesters.history_version', '7|bigint|t|||0'),
    ('column', 'semesters.id', '1|text|t|||'),
    ('column', 'semesters.roster_version', '6|bigint|t|||0'),
    ('column', 'semesters.starts', '2|date|t|||'),
    ('column', 'semesters.synthetic', '8|boolean|t|||false'),
    ('column', 'slots.id', '1|text|t|||'),
    ('column', 'slots.payload', '2|jsonb|t|||'),
    ('column', 'students.active', '3|boolean|t|||true'),
    ('column', 'students.complex_id', '2|text|t|||'),
    ('column', 'students.id', '1|text|t|||'),
    ('column', 'students.synthetic', '4|boolean|t|||false'),
    ('column', 'tasks.id', '1|text|t|||'),
    ('column', 'tasks.payload', '2|jsonb|t|||'),
    ('column', 'weekly_tasks.capacity', '4|integer|t|||'),
    ('column', 'weekly_tasks.reason', '7|text|t|||'),
    ('column', 'weekly_tasks.semester_id', '1|text|t|||'),
    ('column', 'weekly_tasks.status', '5|text|t|||'),
    ('column', 'weekly_tasks.task_id', '3|text|t|||'),
    ('column', 'weekly_tasks.week', '2|integer|t|||'),
    ('column', 'weekly_tasks.weight', '6|integer|t|||'),
    ('column', 'weeks.holiday', '4|boolean|t|||false'),
    ('column', 'weeks.holiday_reason', '5|text|f|||'),
    ('column', 'weeks.input_version', '3|bigint|t|||0'),
    ('column', 'weeks.number', '2|integer|t|||'),
    ('column', 'weeks.semester_id', '1|text|t|||'),
    ('constraint', 'assignments.assignments_pkey', 'PRIMARY KEY (version_id, id)|validated=true'),
    ('constraint', 'assignments.assignments_schedule_id_semester_id_fkey', 'FOREIGN KEY (schedule_id, semester_id) REFERENCES piketopt.schedules(id, semester_id)|validated=true'),
    ('constraint', 'assignments.assignments_schedule_id_version_id_fkey', 'FOREIGN KEY (schedule_id, version_id) REFERENCES piketopt.schedule_versions(schedule_id, id)|validated=true'),
    ('constraint', 'assignments.assignments_semester_id_student_id_fkey', 'FOREIGN KEY (semester_id, student_id) REFERENCES piketopt.memberships(semester_id, student_id)|validated=true'),
    ('constraint', 'assignments.assignments_version_id_student_id_work_date_work_time_key', 'UNIQUE (version_id, student_id, work_date, work_time)|validated=true'),
    ('constraint', 'audit_logs.audit_logs_pkey', 'PRIMARY KEY (id)|validated=true'),
    ('constraint', 'audit_logs.audit_logs_subject_fkey', 'FOREIGN KEY (subject) REFERENCES piketopt.profiles(subject)|validated=true'),
    ('constraint', 'availability.availability_check', 'CHECK (((NOT available) OR present))|validated=true'),
    ('constraint', 'availability.availability_pkey', 'PRIMARY KEY (semester_id, week, student_id, slot_id)|validated=true'),
    ('constraint', 'availability.availability_semester_id_student_id_fkey', 'FOREIGN KEY (semester_id, student_id) REFERENCES piketopt.memberships(semester_id, student_id)|validated=true'),
    ('constraint', 'availability.availability_semester_id_week_fkey', 'FOREIGN KEY (semester_id, week) REFERENCES piketopt.weeks(semester_id, number)|validated=true'),
    ('constraint', 'availability.availability_slot_id_fkey', 'FOREIGN KEY (slot_id) REFERENCES piketopt.slots(id)|validated=true'),
    ('constraint', 'commitments.commitments_check', 'CHECK (((status <> ''APPROVED''::text) OR (effective_from IS NOT NULL)))|validated=true'),
    ('constraint', 'commitments.commitments_pkey', 'PRIMARY KEY (id)|validated=true'),
    ('constraint', 'commitments.commitments_reviewed_by_fkey', 'FOREIGN KEY (reviewed_by) REFERENCES piketopt.profiles(subject)|validated=true'),
    ('constraint', 'commitments.commitments_semester_id_student_id_fkey', 'FOREIGN KEY (semester_id, student_id) REFERENCES piketopt.memberships(semester_id, student_id)|validated=true'),
    ('constraint', 'commitments.commitments_slot_id_fkey', 'FOREIGN KEY (slot_id) REFERENCES piketopt.slots(id)|validated=true'),
    ('constraint', 'commitments.commitments_status_check', 'CHECK ((status = ANY (ARRAY[''PENDING''::text, ''APPROVED''::text, ''REJECTED''::text, ''SUPERSEDED''::text, ''REVOKED''::text])))|validated=true'),
    ('constraint', 'complexes.complexes_duty_group_check', 'CHECK ((duty_group = ANY (ARRAY[''AB''::text, ''DS''::text])))|validated=true'),
    ('constraint', 'complexes.complexes_pkey', 'PRIMARY KEY (id)|validated=true'),
    ('constraint', 'execution_events.execution_events_actual_student_fkey', 'FOREIGN KEY (actual_student) REFERENCES piketopt.students(id)|validated=true'),
    ('constraint', 'execution_events.execution_events_check', 'CHECK ((historical_import = (schedule_id IS NULL)))|validated=true'),
    ('constraint', 'execution_events.execution_events_check1', 'CHECK (((schedule_id IS NULL) = (version_id IS NULL)))|validated=true'),
    ('constraint', 'execution_events.execution_events_pkey', 'PRIMARY KEY (event_id)|validated=true'),
    ('constraint', 'execution_events.execution_events_schedule_id_fkey', 'FOREIGN KEY (schedule_id) REFERENCES piketopt.schedules(id)|validated=true'),
    ('constraint', 'execution_events.execution_events_schedule_id_version_id_fkey', 'FOREIGN KEY (schedule_id, version_id) REFERENCES piketopt.schedule_versions(schedule_id, id)|validated=true'),
    ('constraint', 'execution_events.execution_events_scheduled_student_fkey', 'FOREIGN KEY (scheduled_student) REFERENCES piketopt.students(id)|validated=true'),
    ('constraint', 'execution_events.execution_events_semester_id_fkey', 'FOREIGN KEY (semester_id) REFERENCES piketopt.semesters(id)|validated=true'),
    ('constraint', 'execution_events.execution_events_version_id_assignment_id_fkey', 'FOREIGN KEY (version_id, assignment_id) REFERENCES piketopt.assignments(version_id, id)|validated=true'),
    ('constraint', 'fitness_history.fitness_history_generation_check', 'CHECK ((generation >= 0))|validated=true'),
    ('constraint', 'fitness_history.fitness_history_pkey', 'PRIMARY KEY (run_id, generation)|validated=true'),
    ('constraint', 'fitness_history.fitness_history_run_id_fkey', 'FOREIGN KEY (run_id) REFERENCES piketopt.optimization_runs(id)|validated=true'),
    ('constraint', 'leaves.leaves_pkey', 'PRIMARY KEY (id)|validated=true'),
    ('constraint', 'leaves.leaves_schedule_id_fkey', 'FOREIGN KEY (schedule_id) REFERENCES piketopt.schedules(id)|validated=true'),
    ('constraint', 'leaves.leaves_student_id_fkey', 'FOREIGN KEY (student_id) REFERENCES piketopt.students(id)|validated=true'),
    ('constraint', 'memberships.memberships_pkey', 'PRIMARY KEY (semester_id, student_id)|validated=true'),
    ('constraint', 'memberships.memberships_semester_id_fkey', 'FOREIGN KEY (semester_id) REFERENCES piketopt.semesters(id)|validated=true'),
    ('constraint', 'memberships.memberships_student_id_fkey', 'FOREIGN KEY (student_id) REFERENCES piketopt.students(id)|validated=true'),
    ('constraint', 'merges.merges_check', 'CHECK ((source <> target))|validated=true'),
    ('constraint', 'merges.merges_pkey', 'PRIMARY KEY (semester_id, week, source)|validated=true'),
    ('constraint', 'merges.merges_reason_check', 'CHECK ((length(TRIM(BOTH FROM reason)) > 0))|validated=true'),
    ('constraint', 'merges.merges_semester_id_week_source_fkey', 'FOREIGN KEY (semester_id, week, source) REFERENCES piketopt.weekly_tasks(semester_id, week, task_id)|validated=true'),
    ('constraint', 'merges.merges_semester_id_week_target_fkey', 'FOREIGN KEY (semester_id, week, target) REFERENCES piketopt.weekly_tasks(semester_id, week, task_id)|validated=true'),
    ('constraint', 'optimization_runs.optimization_runs_kind_check', 'CHECK ((kind = ANY (ARRAY[''REGULER''::text, ''ROAN''::text])))|validated=true'),
    ('constraint', 'optimization_runs.optimization_runs_pkey', 'PRIMARY KEY (id)|validated=true'),
    ('constraint', 'optimization_runs.optimization_runs_semester_id_week_fkey', 'FOREIGN KEY (semester_id, week) REFERENCES piketopt.weeks(semester_id, number)|validated=true'),
    ('constraint', 'optimization_runs.optimization_runs_semester_id_week_kind_request_key_key', 'UNIQUE (semester_id, week, kind, request_key)|validated=true'),
    ('constraint', 'optimization_runs.optimization_runs_status_check', 'CHECK ((status = ANY (ARRAY[''RUNNING''::text, ''COMPLETED''::text, ''INFEASIBLE''::text, ''FAILED''::text])))|validated=true'),
    ('constraint', 'optimization_runs.optimization_runs_subject_fkey', 'FOREIGN KEY (subject) REFERENCES piketopt.profiles(subject)|validated=true'),
    ('constraint', 'profiles.profiles_check', 'CHECK (((role = ''STUDENT''::text) = (student_id IS NOT NULL)))|validated=true'),
    ('constraint', 'profiles.profiles_pkey', 'PRIMARY KEY (subject)|validated=true'),
    ('constraint', 'profiles.profiles_role_check', 'CHECK ((role = ANY (ARRAY[''ADMIN''::text, ''STUDENT''::text])))|validated=true'),
    ('constraint', 'profiles.profiles_student_id_fkey', 'FOREIGN KEY (student_id) REFERENCES piketopt.students(id)|validated=true'),
    ('constraint', 'profiles.profiles_student_id_key', 'UNIQUE (student_id)|validated=true'),
    ('constraint', 'regular_demand.regular_demand_pkey', 'PRIMARY KEY (semester_id, week, slot_id)|validated=true'),
    ('constraint', 'regular_demand.regular_demand_semester_id_week_fkey', 'FOREIGN KEY (semester_id, week) REFERENCES piketopt.weeks(semester_id, number)|validated=true'),
    ('constraint', 'regular_demand.regular_demand_slot_id_fkey', 'FOREIGN KEY (slot_id) REFERENCES piketopt.slots(id)|validated=true'),
    ('constraint', 'regular_demand.regular_demand_workers_check', 'CHECK (((workers >= 0) AND (workers <= 5)))|validated=true'),
    ('constraint', 'repair_previews.repair_previews_pkey', 'PRIMARY KEY (id)|validated=true'),
    ('constraint', 'repair_previews.repair_previews_schedule_id_base_revision_fkey', 'FOREIGN KEY (schedule_id, base_revision) REFERENCES piketopt.schedule_versions(schedule_id, id)|validated=true'),
    ('constraint', 'repair_previews.repair_previews_schedule_id_fkey', 'FOREIGN KEY (schedule_id) REFERENCES piketopt.schedules(id)|validated=true'),
    ('constraint', 'roan_participants.roan_participants_pkey', 'PRIMARY KEY (semester_id, week, student_id)|validated=true'),
    ('constraint', 'roan_participants.roan_participants_semester_id_student_id_fkey', 'FOREIGN KEY (semester_id, student_id) REFERENCES piketopt.memberships(semester_id, student_id)|validated=true'),
    ('constraint', 'roan_participants.roan_participants_semester_id_week_fkey', 'FOREIGN KEY (semester_id, week) REFERENCES piketopt.weeks(semester_id, number)|validated=true'),
    ('constraint', 'roan_participants.roan_participants_status_check', 'CHECK ((status = ANY (ARRAY[''TERSEDIA''::text, ''IZIN''::text, ''TIDAK_HADIR''::text])))|validated=true'),
    ('constraint', 'schedule_versions.schedule_versions_check', 'CHECK (((version = 0) = (parent_id IS NULL)))|validated=true'),
    ('constraint', 'schedule_versions.schedule_versions_pkey', 'PRIMARY KEY (id)|validated=true'),
    ('constraint', 'schedule_versions.schedule_versions_schedule_id_fkey', 'FOREIGN KEY (schedule_id) REFERENCES piketopt.schedules(id)|validated=true'),
    ('constraint', 'schedule_versions.schedule_versions_schedule_id_id_key', 'UNIQUE (schedule_id, id)|validated=true'),
    ('constraint', 'schedule_versions.schedule_versions_schedule_id_parent_id_fkey', 'FOREIGN KEY (schedule_id, parent_id) REFERENCES piketopt.schedule_versions(schedule_id, id)|validated=true'),
    ('constraint', 'schedule_versions.schedule_versions_schedule_id_version_key', 'UNIQUE (schedule_id, version)|validated=true'),
    ('constraint', 'schedule_versions.schedule_versions_version_check', 'CHECK ((version >= 0))|validated=true'),
    ('constraint', 'schedules.schedules_id_semester_id_key', 'UNIQUE (id, semester_id)|validated=true'),
    ('constraint', 'schedules.schedules_kind_check', 'CHECK ((kind = ANY (ARRAY[''REGULER''::text, ''ROAN''::text])))|validated=true'),
    ('constraint', 'schedules.schedules_pkey', 'PRIMARY KEY (id)|validated=true'),
    ('constraint', 'schedules.schedules_run_id_fkey', 'FOREIGN KEY (run_id) REFERENCES piketopt.optimization_runs(id)|validated=true'),
    ('constraint', 'schedules.schedules_run_id_key', 'UNIQUE (run_id)|validated=true'),
    ('constraint', 'schedules.schedules_semester_id_week_fkey', 'FOREIGN KEY (semester_id, week) REFERENCES piketopt.weeks(semester_id, number)|validated=true'),
    ('constraint', 'semesters.semesters_check', 'CHECK (((ends >= (starts + 6)) AND (EXTRACT(isodow FROM starts) = (1)::numeric)))|validated=true'),
    ('constraint', 'semesters.semesters_pkey', 'PRIMARY KEY (id)|validated=true'),
    ('constraint', 'slots.slots_pkey', 'PRIMARY KEY (id)|validated=true'),
    ('constraint', 'students.students_complex_id_fkey', 'FOREIGN KEY (complex_id) REFERENCES piketopt.complexes(id)|validated=true'),
    ('constraint', 'students.students_pkey', 'PRIMARY KEY (id)|validated=true'),
    ('constraint', 'tasks.tasks_pkey', 'PRIMARY KEY (id)|validated=true'),
    ('constraint', 'weekly_tasks.weekly_tasks_capacity_check', 'CHECK (((capacity >= 0) AND (capacity <= 200)))|validated=true'),
    ('constraint', 'weekly_tasks.weekly_tasks_check', 'CHECK (((capacity > 0) = (status = ''AKTIF''::text)))|validated=true'),
    ('constraint', 'weekly_tasks.weekly_tasks_pkey', 'PRIMARY KEY (semester_id, week, task_id)|validated=true'),
    ('constraint', 'weekly_tasks.weekly_tasks_reason_check', 'CHECK ((length(TRIM(BOTH FROM reason)) > 0))|validated=true'),
    ('constraint', 'weekly_tasks.weekly_tasks_semester_id_week_fkey', 'FOREIGN KEY (semester_id, week) REFERENCES piketopt.weeks(semester_id, number)|validated=true'),
    ('constraint', 'weekly_tasks.weekly_tasks_status_check', 'CHECK ((status = ANY (ARRAY[''AKTIF''::text, ''NONAKTIF''::text, ''DIGABUNG''::text])))|validated=true'),
    ('constraint', 'weekly_tasks.weekly_tasks_task_id_fkey', 'FOREIGN KEY (task_id) REFERENCES piketopt.tasks(id)|validated=true'),
    ('constraint', 'weekly_tasks.weekly_tasks_weight_check', 'CHECK (((weight >= 1) AND (weight <= 5)))|validated=true'),
    ('constraint', 'weeks.weeks_check', 'CHECK (((NOT holiday) OR ((length(TRIM(BOTH FROM holiday_reason)) > 0) AND (holiday_reason IS NOT NULL))))|validated=true'),
    ('constraint', 'weeks.weeks_number_check', 'CHECK (((number >= 1) AND (number <= 60)))|validated=true'),
    ('constraint', 'weeks.weeks_pkey', 'PRIMARY KEY (semester_id, number)|validated=true'),
    ('constraint', 'weeks.weeks_semester_id_fkey', 'FOREIGN KEY (semester_id) REFERENCES piketopt.semesters(id)|validated=true'),
    ('function', 'guard_commitment()', 'CREATE OR REPLACE FUNCTION piketopt.guard_commitment()
 RETURNS trigger
 LANGUAGE plpgsql
 SET search_path TO ''piketopt'', ''pg_catalog''
AS $function$
BEGIN
    IF NEW.status = ''APPROVED'' THEN
        PERFORM 1 FROM semesters WHERE id = NEW.semester_id FOR UPDATE;
        IF NOT EXISTS (
            SELECT 1 FROM memberships m JOIN students s ON s.id=m.student_id
            JOIN complexes c ON c.id=s.complex_id JOIN slots t ON t.id=NEW.slot_id
            WHERE m.semester_id=NEW.semester_id AND m.student_id=NEW.student_id
                AND s.active AND m.active AND c.duty_group=t.payload->>''kelompok_piket''
        ) THEN RAISE EXCEPTION ''ineligible commitment'' USING ERRCODE=''23514''; END IF;
        IF (SELECT count(*) FROM commitments WHERE semester_id=NEW.semester_id AND slot_id=NEW.slot_id
            AND status=''APPROVED'' AND id<>NEW.id) >= 5
        THEN RAISE EXCEPTION ''commitment capacity exceeded'' USING ERRCODE=''23514''; END IF;
    END IF;
    RETURN NEW;
END $function$
'),
    ('function', 'immutable_record()', 'CREATE OR REPLACE FUNCTION piketopt.immutable_record()
 RETURNS trigger
 LANGUAGE plpgsql
AS $function$
BEGIN
    RAISE EXCEPTION ''immutable record'' USING ERRCODE=''55000'';
END $function$
'),
    ('index', 'assignment_student_lookup', 'CREATE INDEX assignment_student_lookup ON piketopt.assignments USING btree (student_id, schedule_id)|valid=true'),
    ('index', 'assignments_pkey', 'CREATE UNIQUE INDEX assignments_pkey ON piketopt.assignments USING btree (version_id, id)|valid=true'),
    ('index', 'assignments_version_id_student_id_work_date_work_time_key', 'CREATE UNIQUE INDEX assignments_version_id_student_id_work_date_work_time_key ON piketopt.assignments USING btree (version_id, student_id, work_date, work_time)|valid=true'),
    ('index', 'audit_logs_pkey', 'CREATE UNIQUE INDEX audit_logs_pkey ON piketopt.audit_logs USING btree (id)|valid=true'),
    ('index', 'availability_pkey', 'CREATE UNIQUE INDEX availability_pkey ON piketopt.availability USING btree (semester_id, week, student_id, slot_id)|valid=true'),
    ('index', 'commitments_pkey', 'CREATE UNIQUE INDEX commitments_pkey ON piketopt.commitments USING btree (id)|valid=true'),
    ('index', 'complexes_pkey', 'CREATE UNIQUE INDEX complexes_pkey ON piketopt.complexes USING btree (id)|valid=true'),
    ('index', 'execution_events_pkey', 'CREATE UNIQUE INDEX execution_events_pkey ON piketopt.execution_events USING btree (event_id)|valid=true'),
    ('index', 'execution_schedule_lookup', 'CREATE INDEX execution_schedule_lookup ON piketopt.execution_events USING btree (schedule_id, assignment_id)|valid=true'),
    ('index', 'execution_student_lookup', 'CREATE INDEX execution_student_lookup ON piketopt.execution_events USING btree (actual_student, semester_id) WHERE terminal|valid=true'),
    ('index', 'fitness_history_pkey', 'CREATE UNIQUE INDEX fitness_history_pkey ON piketopt.fitness_history USING btree (run_id, generation)|valid=true'),
    ('index', 'leave_schedule_lookup', 'CREATE INDEX leave_schedule_lookup ON piketopt.leaves USING btree (schedule_id)|valid=true'),
    ('index', 'leave_student_lookup', 'CREATE INDEX leave_student_lookup ON piketopt.leaves USING btree (student_id)|valid=true'),
    ('index', 'leaves_pkey', 'CREATE UNIQUE INDEX leaves_pkey ON piketopt.leaves USING btree (id)|valid=true'),
    ('index', 'memberships_pkey', 'CREATE UNIQUE INDEX memberships_pkey ON piketopt.memberships USING btree (semester_id, student_id)|valid=true'),
    ('index', 'merges_pkey', 'CREATE UNIQUE INDEX merges_pkey ON piketopt.merges USING btree (semester_id, week, source)|valid=true'),
    ('index', 'one_active_semester', 'CREATE UNIQUE INDEX one_active_semester ON piketopt.semesters USING btree (active) WHERE active|valid=true'),
    ('index', 'one_approved_commitment', 'CREATE UNIQUE INDEX one_approved_commitment ON piketopt.commitments USING btree (semester_id, student_id) WHERE (status = ''APPROVED''::text)|valid=true'),
    ('index', 'one_pending_commitment', 'CREATE UNIQUE INDEX one_pending_commitment ON piketopt.commitments USING btree (semester_id, student_id) WHERE (status = ''PENDING''::text)|valid=true'),
    ('index', 'one_pending_execution', 'CREATE UNIQUE INDEX one_pending_execution ON piketopt.execution_events USING btree (semester_id, assignment_id) WHERE (NOT terminal)|valid=true'),
    ('index', 'one_published_schedule', 'CREATE UNIQUE INDEX one_published_schedule ON piketopt.schedules USING btree (semester_id, week, kind) WHERE published|valid=true'),
    ('index', 'one_roan_leave_anchor', 'CREATE UNIQUE INDEX one_roan_leave_anchor ON piketopt.schedules USING btree (semester_id, week, kind) WHERE (anchor AND (NOT published))|valid=true'),
    ('index', 'one_running_run', 'CREATE UNIQUE INDEX one_running_run ON piketopt.optimization_runs USING btree (semester_id, week, kind) WHERE (status = ''RUNNING''::text)|valid=true'),
    ('index', 'one_terminal_execution', 'CREATE UNIQUE INDEX one_terminal_execution ON piketopt.execution_events USING btree (semester_id, assignment_id) WHERE terminal|valid=true'),
    ('index', 'optimization_runs_pkey', 'CREATE UNIQUE INDEX optimization_runs_pkey ON piketopt.optimization_runs USING btree (id)|valid=true'),
    ('index', 'optimization_runs_semester_id_week_kind_request_key_key', 'CREATE UNIQUE INDEX optimization_runs_semester_id_week_kind_request_key_key ON piketopt.optimization_runs USING btree (semester_id, week, kind, request_key)|valid=true'),
    ('index', 'profiles_pkey', 'CREATE UNIQUE INDEX profiles_pkey ON piketopt.profiles USING btree (subject)|valid=true'),
    ('index', 'profiles_student_id_key', 'CREATE UNIQUE INDEX profiles_student_id_key ON piketopt.profiles USING btree (student_id)|valid=true'),
    ('index', 'regular_demand_pkey', 'CREATE UNIQUE INDEX regular_demand_pkey ON piketopt.regular_demand USING btree (semester_id, week, slot_id)|valid=true'),
    ('index', 'repair_previews_pkey', 'CREATE UNIQUE INDEX repair_previews_pkey ON piketopt.repair_previews USING btree (id)|valid=true'),
    ('index', 'roan_participants_pkey', 'CREATE UNIQUE INDEX roan_participants_pkey ON piketopt.roan_participants USING btree (semester_id, week, student_id)|valid=true'),
    ('index', 'schedule_versions_pkey', 'CREATE UNIQUE INDEX schedule_versions_pkey ON piketopt.schedule_versions USING btree (id)|valid=true'),
    ('index', 'schedule_versions_schedule_id_id_key', 'CREATE UNIQUE INDEX schedule_versions_schedule_id_id_key ON piketopt.schedule_versions USING btree (schedule_id, id)|valid=true'),
    ('index', 'schedule_versions_schedule_id_version_key', 'CREATE UNIQUE INDEX schedule_versions_schedule_id_version_key ON piketopt.schedule_versions USING btree (schedule_id, version)|valid=true'),
    ('index', 'schedules_id_semester_id_key', 'CREATE UNIQUE INDEX schedules_id_semester_id_key ON piketopt.schedules USING btree (id, semester_id)|valid=true'),
    ('index', 'schedules_pkey', 'CREATE UNIQUE INDEX schedules_pkey ON piketopt.schedules USING btree (id)|valid=true'),
    ('index', 'schedules_run_id_key', 'CREATE UNIQUE INDEX schedules_run_id_key ON piketopt.schedules USING btree (run_id)|valid=true'),
    ('index', 'semesters_pkey', 'CREATE UNIQUE INDEX semesters_pkey ON piketopt.semesters USING btree (id)|valid=true'),
    ('index', 'slots_pkey', 'CREATE UNIQUE INDEX slots_pkey ON piketopt.slots USING btree (id)|valid=true'),
    ('index', 'students_pkey', 'CREATE UNIQUE INDEX students_pkey ON piketopt.students USING btree (id)|valid=true'),
    ('index', 'tasks_pkey', 'CREATE UNIQUE INDEX tasks_pkey ON piketopt.tasks USING btree (id)|valid=true'),
    ('index', 'weekly_tasks_pkey', 'CREATE UNIQUE INDEX weekly_tasks_pkey ON piketopt.weekly_tasks USING btree (semester_id, week, task_id)|valid=true'),
    ('index', 'weeks_pkey', 'CREATE UNIQUE INDEX weeks_pkey ON piketopt.weeks USING btree (semester_id, number)|valid=true'),
    ('relation', 'assignments', 'r:true:false'),
    ('relation', 'audit_logs', 'r:true:false'),
    ('relation', 'audit_logs_id_seq', 'S:false:false'),
    ('relation', 'availability', 'r:true:false'),
    ('relation', 'commitments', 'r:true:false'),
    ('relation', 'complexes', 'r:true:false'),
    ('relation', 'execution_events', 'r:true:false'),
    ('relation', 'fitness_history', 'r:true:false'),
    ('relation', 'leaves', 'r:true:false'),
    ('relation', 'memberships', 'r:true:false'),
    ('relation', 'merges', 'r:true:false'),
    ('relation', 'optimization_runs', 'r:true:false'),
    ('relation', 'profiles', 'r:true:false'),
    ('relation', 'regular_demand', 'r:true:false'),
    ('relation', 'repair_previews', 'r:true:false'),
    ('relation', 'roan_participants', 'r:true:false'),
    ('relation', 'schedule_versions', 'r:true:false'),
    ('relation', 'schedules', 'r:true:false'),
    ('relation', 'semesters', 'r:true:false'),
    ('relation', 'slots', 'r:true:false'),
    ('relation', 'students', 'r:true:false'),
    ('relation', 'tasks', 'r:true:false'),
    ('relation', 'weekly_tasks', 'r:true:false'),
    ('relation', 'weeks', 'r:true:false'),
    ('trigger', 'assignments.immutable_assignment', 'CREATE TRIGGER immutable_assignment BEFORE DELETE OR UPDATE ON piketopt.assignments FOR EACH ROW EXECUTE FUNCTION piketopt.immutable_record()|O'),
    ('trigger', 'audit_logs.immutable_audit', 'CREATE TRIGGER immutable_audit BEFORE DELETE OR UPDATE ON piketopt.audit_logs FOR EACH ROW EXECUTE FUNCTION piketopt.immutable_record()|O'),
    ('trigger', 'commitments.commitment_guard', 'CREATE TRIGGER commitment_guard BEFORE INSERT OR UPDATE ON piketopt.commitments FOR EACH ROW EXECUTE FUNCTION piketopt.guard_commitment()|O'),
    ('trigger', 'execution_events.immutable_execution', 'CREATE TRIGGER immutable_execution BEFORE DELETE OR UPDATE ON piketopt.execution_events FOR EACH ROW EXECUTE FUNCTION piketopt.immutable_record()|O'),
    ('trigger', 'schedule_versions.immutable_version', 'CREATE TRIGGER immutable_version BEFORE DELETE OR UPDATE ON piketopt.schedule_versions FOR EACH ROW EXECUTE FUNCTION piketopt.immutable_record()|O')
), actual AS (
WITH rel AS (
    SELECT c.* FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE n.nspname = 'piketopt' AND c.relkind IN ('r', 'p', 'S', 'v', 'm', 'f')
)
SELECT 'relation' AS kind, relname::text AS name,
       relkind::text || ':' || relrowsecurity || ':' || relforcerowsecurity AS definition FROM rel
UNION ALL
SELECT 'column', r.relname || '.' || a.attname,
       concat_ws('|', a.attnum, format_type(a.atttypid,a.atttypmod), a.attnotnull,
                 a.attidentity, a.attgenerated, coalesce(pg_get_expr(d.adbin,d.adrelid),''))
FROM rel r JOIN pg_attribute a ON a.attrelid=r.oid AND a.attnum>0 AND NOT a.attisdropped
LEFT JOIN pg_attrdef d ON d.adrelid=r.oid AND d.adnum=a.attnum
UNION ALL
SELECT 'constraint', r.relname || '.' || c.conname,
       pg_get_constraintdef(c.oid) || '|validated=' || c.convalidated
FROM rel r JOIN pg_constraint c ON c.conrelid=r.oid
UNION ALL
SELECT 'index', c.relname, pg_get_indexdef(c.oid) || '|valid=' || i.indisvalid
FROM rel r JOIN pg_index i ON i.indrelid=r.oid JOIN pg_class c ON c.oid=i.indexrelid
UNION ALL
SELECT 'trigger', r.relname || '.' || t.tgname, pg_get_triggerdef(t.oid) || '|' || t.tgenabled::text
FROM rel r JOIN pg_trigger t ON t.tgrelid=r.oid AND NOT t.tgisinternal
UNION ALL
SELECT 'function', p.proname || '(' || pg_get_function_identity_arguments(p.oid) || ')',
       pg_get_functiondef(p.oid)
FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
WHERE n.nspname='piketopt' AND p.prokind IN ('f','p')
UNION ALL
SELECT 'policy', r.relname || '.' || p.polname, '' FROM rel r JOIN pg_policy p ON p.polrelid=r.oid
), differences AS (
    (SELECT * FROM expected EXCEPT ALL SELECT * FROM actual)
    UNION ALL
    (SELECT * FROM actual EXCEPT ALL SELECT * FROM expected)
)
SELECT 'catalog_' || kinds.kind AS check_name, count(d.kind)::text AS actual, '0' AS expected
FROM (SELECT DISTINCT kind FROM expected UNION SELECT kind FROM actual) kinds
LEFT JOIN differences d ON d.kind=kinds.kind GROUP BY kinds.kind
UNION ALL SELECT 'application_tables',count(*)::text,'23' FROM actual
    WHERE kind='relation' AND definition LIKE 'r:%'
UNION ALL SELECT 'user_triggers',count(*)::text,'5' FROM actual WHERE kind='trigger'
UNION ALL SELECT 'private_grant_violations',(SELECT count(*) FROM (
    SELECT n.oid
    FROM pg_namespace n
    WHERE n.nspname IN ('piketopt','piketopt_meta') AND (
        EXISTS (SELECT 1 FROM aclexplode(n.nspacl) a WHERE a.grantee=0)
        OR EXISTS (
            SELECT 1 FROM pg_roles r WHERE r.rolname IN ('anon','authenticated','service_role')
            AND has_schema_privilege(r.oid,n.oid,'USAGE,CREATE')
        )
    )
    UNION ALL
    SELECT c.oid
    FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname IN ('piketopt','piketopt_meta') AND c.relkind IN ('r','p','S','v','m','f')
    AND (
        EXISTS (SELECT 1 FROM aclexplode(c.relacl) a WHERE a.grantee=0)
        OR EXISTS (
            SELECT 1 FROM pg_attribute a CROSS JOIN LATERAL aclexplode(a.attacl) acl
            WHERE a.attrelid=c.oid AND acl.grantee=0
        )
        OR EXISTS (
            SELECT 1 FROM pg_roles r WHERE r.rolname IN ('anon','authenticated','service_role')
            AND CASE WHEN c.relkind='S' THEN has_sequence_privilege(r.oid,c.oid,'USAGE,SELECT,UPDATE')
                ELSE has_table_privilege(r.oid,c.oid,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')
                  OR has_any_column_privilege(r.oid,c.oid,'SELECT,INSERT,UPDATE,REFERENCES') END
        )
    )
) AS exposed)::text,'0'
    ) checks WHERE actual IS DISTINCT FROM expected) THEN
        RAISE EXCEPTION 'STOP: schema or private grants differ from the canonical migration';
    END IF;
END $validate$;

CREATE SCHEMA piketopt_meta;
REVOKE ALL ON SCHEMA piketopt_meta FROM PUBLIC;
CREATE TABLE piketopt_meta.migrations (name text PRIMARY KEY);
DO $validate_meta$
BEGIN
    IF (SELECT count(*) FROM (
    SELECT n.oid
    FROM pg_namespace n
    WHERE n.nspname IN ('piketopt','piketopt_meta') AND (
        EXISTS (SELECT 1 FROM aclexplode(n.nspacl) a WHERE a.grantee=0)
        OR EXISTS (
            SELECT 1 FROM pg_roles r WHERE r.rolname IN ('anon','authenticated','service_role')
            AND has_schema_privilege(r.oid,n.oid,'USAGE,CREATE')
        )
    )
    UNION ALL
    SELECT c.oid
    FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname IN ('piketopt','piketopt_meta') AND c.relkind IN ('r','p','S','v','m','f')
    AND (
        EXISTS (SELECT 1 FROM aclexplode(c.relacl) a WHERE a.grantee=0)
        OR EXISTS (
            SELECT 1 FROM pg_attribute a CROSS JOIN LATERAL aclexplode(a.attacl) acl
            WHERE a.attrelid=c.oid AND acl.grantee=0
        )
        OR EXISTS (
            SELECT 1 FROM pg_roles r WHERE r.rolname IN ('anon','authenticated','service_role')
            AND CASE WHEN c.relkind='S' THEN has_sequence_privilege(r.oid,c.oid,'USAGE,SELECT,UPDATE')
                ELSE has_table_privilege(r.oid,c.oid,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')
                  OR has_any_column_privilege(r.oid,c.oid,'SELECT,INSERT,UPDATE,REFERENCES') END
        )
    )
) AS exposed) <> 0 THEN
        RAISE EXCEPTION 'STOP: unexpected client grants in PiketOpt schemas';
    END IF;
END $validate_meta$;
INSERT INTO piketopt_meta.migrations (name) VALUES ('202612120001_backend.sql');
SELECT 'schema_installed' AS result, '202612120001_backend.sql' AS application_migration;
COMMIT;
