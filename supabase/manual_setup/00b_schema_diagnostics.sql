-- Phase 6.3A diagnostic v2.0.2. Execute this complete single DO statement.
-- Expected output transport: ERROR P6302: PIKETOPT_DIAGNOSTIC_COMPLETE <JSON>.
-- Read the JSON v2_passed flag; P6302 confirms delivery, not that checks passed.
DO $piketopt_diagnostics$
DECLARE
    -- Change these only if the SQL Editor truncates the JSON response.
    report_stage text := NULL;
    page_offset integer := 0;
    page_size integer := NULL;
    original_context jsonb;
    legacy_report jsonb;
    corrected_report jsonb;
    complete_report jsonb;
    page jsonb;
    matching_rows bigint;
    v2_passed boolean;
    payload jsonb;
BEGIN
    IF page_offset IS NULL OR page_offset < 0 OR page_size <= 0 OR (
        report_stage IS NOT NULL AND report_stage NOT IN ('context','v1','v1_detail','before_acl','v2','v2_detail')
    ) THEN
        RAISE EXCEPTION 'STOP: invalid diagnostic page settings';
    END IF;
    EXECUTE $fresh_install_guard$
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

$fresh_install_guard$;
    SELECT jsonb_agg(to_jsonb(item)) INTO original_context FROM (
        SELECT 'context','INFO',key,'','informational',value FROM (VALUES
            ('server_version',current_setting('server_version')),
            ('role',current_user::text),
            ('quote_all_identifiers',current_setting('quote_all_identifiers')),
            ('standard_conforming_strings',current_setting('standard_conforming_strings')),
            ('default_table_access_method',current_setting('default_table_access_method'))
        ) AS context(key,value)
    ) AS item(stage,status,check_name,object_name,expected,actual);

    BEGIN
        EXECUTE $legacy_migration$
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

$legacy_migration$;
        PERFORM pg_catalog.set_config('search_path','pg_catalog',true);
        SELECT jsonb_agg(to_jsonb(item)) INTO legacy_report FROM (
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
    ('function', 'guard_commitment()', convert_from(decode('435245415445204f52205245504c4143452046554e4354494f4e2070696b65746f70742e67756172645f636f6d6d69746d656e7428290a2052455455524e5320747269676765720a204c414e475541474520706c706773716c0a20534554207365617263685f7061746820544f202770696b65746f7074272c202770675f636174616c6f67270a4153202466756e6374696f6e240a424547494e0a202020204946204e45572e737461747573203d2027415050524f56454427205448454e0a2020202020202020504552464f524d20312046524f4d2073656d657374657273205748455245206964203d204e45572e73656d65737465725f696420464f52205550444154453b0a20202020202020204946204e4f542045584953545320280a20202020202020202020202053454c45435420312046524f4d206d656d6265727368697073206d204a4f494e2073747564656e74732073204f4e20732e69643d6d2e73747564656e745f69640a2020202020202020202020204a4f494e20636f6d706c657865732063204f4e20632e69643d732e636f6d706c65785f6964204a4f494e20736c6f74732074204f4e20742e69643d4e45572e736c6f745f69640a2020202020202020202020205748455245206d2e73656d65737465725f69643d4e45572e73656d65737465725f696420414e44206d2e73747564656e745f69643d4e45572e73747564656e745f69640a20202020202020202020202020202020414e4420732e61637469766520414e44206d2e61637469766520414e4420632e647574795f67726f75703d742e7061796c6f61642d3e3e276b656c6f6d706f6b5f70696b6574270a202020202020202029205448454e20524149534520455843455054494f4e2027696e656c696769626c6520636f6d6d69746d656e7427205553494e4720455252434f44453d273233353134273b20454e442049463b0a20202020202020204946202853454c45435420636f756e74282a292046524f4d20636f6d6d69746d656e74732057484552452073656d65737465725f69643d4e45572e73656d65737465725f696420414e4420736c6f745f69643d4e45572e736c6f745f69640a202020202020202020202020414e44207374617475733d27415050524f5645442720414e442069643c3e4e45572e696429203e3d20350a20202020202020205448454e20524149534520455843455054494f4e2027636f6d6d69746d656e7420636170616369747920657863656564656427205553494e4720455252434f44453d273233353134273b20454e442049463b0a20202020454e442049463b0a2020202052455455524e204e45573b0a454e44202466756e6374696f6e240a','hex'),'UTF8')),
    ('function', 'immutable_record()', convert_from(decode('435245415445204f52205245504c4143452046554e4354494f4e2070696b65746f70742e696d6d757461626c655f7265636f726428290a2052455455524e5320747269676765720a204c414e475541474520706c706773716c0a4153202466756e6374696f6e240a424547494e0a20202020524149534520455843455054494f4e2027696d6d757461626c65207265636f726427205553494e4720455252434f44453d273535303030273b0a454e44202466756e6374696f6e240a','hex'),'UTF8')),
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
       CASE WHEN l.lanname='plpgsql' AND p.pronargs=0 AND p.proname IN ('guard_commitment', 'immutable_record') AND p.prosrc<>''
                 AND strpos(pg_get_functiondef(p.oid),p.prosrc)>0
            THEN overlay(pg_get_functiondef(p.oid) placing CASE WHEN l.lanname='plpgsql' AND p.pronargs=0 AND p.proname IN ('guard_commitment', 'immutable_record')
               THEN replace(p.prosrc,chr(13) || chr(10),chr(10)) ELSE p.prosrc END
                         from strpos(pg_get_functiondef(p.oid),p.prosrc) for length(p.prosrc))
            ELSE pg_get_functiondef(p.oid) END
FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace JOIN pg_language l ON l.oid=p.prolang
WHERE n.nspname='piketopt' AND p.prokind IN ('f','p')
UNION ALL
SELECT 'policy', r.relname || '.' || p.polname, '' FROM rel r JOIN pg_policy p ON p.polrelid=r.oid
),
differences AS ((SELECT * FROM expected EXCEPT ALL SELECT * FROM actual)
    UNION ALL
    (SELECT * FROM actual EXCEPT ALL SELECT * FROM expected)),
security_issues AS (
    SELECT 'schema' AS kind,n.nspname::text AS name
    FROM pg_namespace n
    WHERE n.nspname IN ('piketopt','piketopt_meta') AND (
        EXISTS (SELECT 1 FROM aclexplode(n.nspacl) a WHERE a.grantee=0)
        OR EXISTS (
            SELECT 1 FROM pg_roles r WHERE r.rolname IN ('anon','authenticated','service_role')
            AND has_schema_privilege(r.oid,n.oid,'USAGE,CREATE')
        )
    )
    UNION ALL
    SELECT 'relation',format('%I.%I',n.nspname,c.relname)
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
)
SELECT 'v1',CASE WHEN actual=expected THEN 'PASS' ELSE 'STOP' END,check_name,'',expected,actual
FROM (SELECT 'catalog_' || kinds.kind AS check_name, count(d.kind)::text AS actual, '0' AS expected
FROM (SELECT DISTINCT kind FROM expected UNION SELECT kind FROM actual) kinds
LEFT JOIN differences d ON d.kind=kinds.kind GROUP BY kinds.kind
UNION ALL SELECT 'application_tables',count(*)::text,'23' FROM actual
    WHERE kind='relation' AND definition LIKE 'r:%'
UNION ALL SELECT 'user_triggers',count(*)::text,'5' FROM actual WHERE kind='trigger'
UNION ALL SELECT 'private_grant_violations',(SELECT count(*) FROM security_issues)::text,'0') summary
UNION ALL
SELECT 'v1_detail','STOP',kind,name,expected,actual FROM (SELECT coalesce(e.kind,a.kind) AS kind,coalesce(e.name,a.name) AS name,
       e.definition AS expected,a.definition AS actual
FROM expected e FULL JOIN actual a USING (kind,name)
WHERE e.definition IS DISTINCT FROM a.definition) details
UNION ALL
SELECT 'v1_detail','STOP','legacy_' || kind || '_acl',name,'no PUBLIC or client grant',
       'legacy ACL predicate matched; see before_acl' FROM security_issues
UNION ALL
SELECT 'before_acl','INFO',kind,name,expected,actual FROM (WITH objects AS (SELECT 'SCHEMA' AS kind, format('%I',n.nspname) AS name,
       n.nspowner AS owner, n.oid, 0::smallint AS column_number, NULL::name AS column_name,
       coalesce(n.nspacl,acldefault('n',n.nspowner)) AS acl
FROM pg_namespace n WHERE n.nspname IN ('piketopt','piketopt_meta')
UNION ALL
SELECT CASE WHEN c.relkind='S' THEN 'SEQUENCE' ELSE 'TABLE' END,
       format('%I.%I',n.nspname,c.relname),c.relowner,c.oid,0::smallint,NULL::name,
       coalesce(c.relacl,acldefault(CASE WHEN c.relkind='S' THEN 's'::"char" ELSE 'r'::"char" END,c.relowner))
FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
WHERE n.nspname IN ('piketopt','piketopt_meta') AND c.relkind IN ('r','p','S','v','m','f')
UNION ALL
SELECT 'COLUMN',format('%I.%I',n.nspname,c.relname),c.relowner,c.oid,a.attnum,a.attname,a.attacl
FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
JOIN pg_attribute a ON a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped AND a.attacl IS NOT NULL
WHERE n.nspname IN ('piketopt','piketopt_meta') AND c.relkind IN ('r','p','v','m','f')
UNION ALL
SELECT CASE WHEN p.prokind='p' THEN 'PROCEDURE' ELSE 'FUNCTION' END, p.oid::regprocedure::text,
       p.proowner,p.oid,0::smallint,NULL::name,coalesce(p.proacl,acldefault('f',p.proowner))
FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
WHERE n.nspname IN ('piketopt','piketopt_meta') AND p.prokind IN ('f','p')),
grants AS (SELECT o.kind,o.name,o.column_name,a.grantee,a.privilege_type,a.is_grantable
FROM objects o CROSS JOIN LATERAL aclexplode(o.acl) a WHERE a.grantee<>o.owner),
client_roles AS (
    SELECT oid,rolname FROM pg_roles WHERE rolname IN ('anon','authenticated','service_role')
),
client_principals AS (
    SELECT client.rolname AS client,principal.rolname AS principal,principal.oid
    FROM client_roles client JOIN pg_roles principal ON
        client.oid=principal.oid OR pg_has_role(client.oid,principal.oid,'SET')
), effective AS (
    SELECT o.kind,o.name,p.client,p.principal,priv.name AS privilege
    FROM objects o CROSS JOIN client_principals p
    CROSS JOIN LATERAL unnest(CASE o.kind
        WHEN 'SCHEMA' THEN ARRAY['USAGE','CREATE']
        WHEN 'TABLE' THEN ARRAY['SELECT','INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES','TRIGGER',
            'COLUMN SELECT','COLUMN INSERT','COLUMN UPDATE','COLUMN REFERENCES'] ||
            CASE WHEN current_setting('server_version_num')::int>=170000 THEN ARRAY['MAINTAIN'] ELSE ARRAY[]::text[] END
        WHEN 'SEQUENCE' THEN ARRAY['USAGE','SELECT','UPDATE']
        WHEN 'FUNCTION' THEN ARRAY['EXECUTE']
        WHEN 'PROCEDURE' THEN ARRAY['EXECUTE']
        ELSE ARRAY[]::text[] END) priv(name)
    WHERE CASE
        WHEN o.kind='SCHEMA' THEN has_schema_privilege(p.oid,o.oid,priv.name)
        WHEN o.kind='TABLE' AND priv.name LIKE 'COLUMN %'
            THEN has_any_column_privilege(p.oid,o.oid,split_part(priv.name,' ',2))
        WHEN o.kind='TABLE' THEN has_table_privilege(p.oid,o.oid,priv.name)
        WHEN o.kind='SEQUENCE' THEN has_sequence_privilege(p.oid,o.oid,priv.name)
        ELSE has_function_privilege(p.oid,o.oid,priv.name)
    END
)
SELECT 'non_owner_acl' AS kind, concat_ws(' ',g.kind,g.name,g.column_name) AS name,
       'none' AS expected, format('%s %s%s',CASE WHEN g.grantee=0 THEN 'PUBLIC' ELSE r.rolname END,
           g.privilege_type,CASE WHEN g.is_grantable THEN ' WITH GRANT OPTION' ELSE '' END) AS actual
FROM grants g LEFT JOIN pg_roles r ON r.oid=g.grantee
UNION ALL
SELECT 'client_privilege',e.kind || ' ' || e.name,'none',
       format('%s %s via %s',e.client,e.privilege,e.principal) FROM effective e
UNION ALL
SELECT 'object_owner',o.kind || ' ' || o.name,pg_get_userbyid(app.nspowner)::text,pg_get_userbyid(o.owner)::text
FROM objects o JOIN pg_namespace app ON app.nspname='piketopt'
WHERE o.kind<>'COLUMN' AND o.owner<>app.nspowner
UNION ALL
SELECT 'client_owner_membership',o.kind || ' ' || o.name,'none',r.rolname::text
FROM objects o CROSS JOIN client_roles r
WHERE o.kind<>'COLUMN'
AND (pg_has_role(r.oid,o.owner,'USAGE') OR pg_has_role(r.oid,o.owner,'SET'))) details
UNION ALL
SELECT 'context','INFO',kind,name,expected,actual FROM (SELECT 'default_acl' AS kind,
       format('%s / %s / %s',pg_get_userbyid(d.defaclrole),coalesce(n.nspname::text,'global'),
              d.defaclobjtype) AS name,
       'informational' AS expected,
       format('%s %s%s',CASE WHEN a.grantee=0 THEN 'PUBLIC' ELSE r.rolname END,
              a.privilege_type,CASE WHEN a.is_grantable THEN ' WITH GRANT OPTION' ELSE '' END) AS actual
FROM pg_default_acl d CROSS JOIN LATERAL aclexplode(d.defaclacl) a
LEFT JOIN pg_namespace n ON n.oid=d.defaclnamespace LEFT JOIN pg_roles r ON r.oid=a.grantee
WHERE a.grantee<>d.defaclrole
AND (d.defaclnamespace=0 OR n.nspname IN ('piketopt','piketopt_meta'))
AND d.defaclrole IN (SELECT oid FROM pg_roles WHERE rolname=current_user)
UNION ALL
SELECT 'client_role_membership',client.rolname::text,'informational',
       format('%s (inherits=%s, can_set=%s)',parent.rolname,pg_has_role(client.oid,parent.oid,'USAGE'),
              pg_has_role(client.oid,parent.oid,'SET'))
FROM pg_roles client JOIN pg_roles parent ON client.oid<>parent.oid AND pg_has_role(client.oid,parent.oid,'MEMBER')
WHERE client.rolname IN ('anon','authenticated','service_role')
UNION ALL
SELECT 'client_role_flags',rolname::text,'informational',
       format('superuser=%s, bypassrls=%s, inherit=%s',rolsuper,rolbypassrls,rolinherit)
FROM pg_roles WHERE rolname IN ('anon','authenticated','service_role')) details
        ) AS item(stage,status,check_name,object_name,expected,actual);
        RAISE SQLSTATE 'P6301' USING MESSAGE='PIKETOPT_REHEARSAL_ROLLBACK';
    EXCEPTION WHEN SQLSTATE 'P6301' THEN
        -- The exception rolls back the nested DDL. PL/pgSQL variables retain the report.
        IF SQLERRM <> 'PIKETOPT_REHEARSAL_ROLLBACK' OR legacy_report IS NULL THEN
            RAISE;
        END IF;
    END;

    BEGIN
        EXECUTE $corrected_migration$
SET LOCAL search_path = pg_catalog;
SET LOCAL quote_all_identifiers = off;
SET LOCAL standard_conforming_strings = on;
SET LOCAL datestyle = 'ISO, YMD';
SET LOCAL timezone = 'UTC';
SET LOCAL default_table_access_method = heap;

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
SET LOCAL quote_all_identifiers = off;
SET LOCAL standard_conforming_strings = on;
SET LOCAL datestyle = 'ISO, YMD';
SET LOCAL timezone = 'UTC';
SET LOCAL default_table_access_method = heap;

CREATE SCHEMA piketopt_meta;
REVOKE ALL ON SCHEMA piketopt_meta FROM PUBLIC;
CREATE TABLE piketopt_meta.migrations (name text PRIMARY KEY);

DO $private_acl$
DECLARE
    entry record;
    grantee_sql text;
BEGIN
    FOR entry IN WITH objects AS (SELECT 'SCHEMA' AS kind, format('%I',n.nspname) AS name,
       n.nspowner AS owner, n.oid, 0::smallint AS column_number, NULL::name AS column_name,
       coalesce(n.nspacl,acldefault('n',n.nspowner)) AS acl
FROM pg_namespace n WHERE n.nspname IN ('piketopt','piketopt_meta')
UNION ALL
SELECT CASE WHEN c.relkind='S' THEN 'SEQUENCE' ELSE 'TABLE' END,
       format('%I.%I',n.nspname,c.relname),c.relowner,c.oid,0::smallint,NULL::name,
       coalesce(c.relacl,acldefault(CASE WHEN c.relkind='S' THEN 's'::"char" ELSE 'r'::"char" END,c.relowner))
FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
WHERE n.nspname IN ('piketopt','piketopt_meta') AND c.relkind IN ('r','p','S','v','m','f')
UNION ALL
SELECT 'COLUMN',format('%I.%I',n.nspname,c.relname),c.relowner,c.oid,a.attnum,a.attname,a.attacl
FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
JOIN pg_attribute a ON a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped AND a.attacl IS NOT NULL
WHERE n.nspname IN ('piketopt','piketopt_meta') AND c.relkind IN ('r','p','v','m','f')
UNION ALL
SELECT CASE WHEN p.prokind='p' THEN 'PROCEDURE' ELSE 'FUNCTION' END, p.oid::regprocedure::text,
       p.proowner,p.oid,0::smallint,NULL::name,coalesce(p.proacl,acldefault('f',p.proowner))
FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
WHERE n.nspname IN ('piketopt','piketopt_meta') AND p.prokind IN ('f','p')),
        grants AS (SELECT o.kind,o.name,o.column_name,a.grantee,a.privilege_type,a.is_grantable
FROM objects o CROSS JOIN LATERAL aclexplode(o.acl) a WHERE a.grantee<>o.owner)
        SELECT DISTINCT g.kind,g.name,g.column_name,g.grantee,r.rolname
        FROM grants g LEFT JOIN pg_roles r ON r.oid=g.grantee
    LOOP
        grantee_sql := CASE WHEN entry.grantee=0 THEN 'PUBLIC' ELSE format('%I',entry.rolname) END;
        IF entry.kind='COLUMN' THEN
            EXECUTE format('REVOKE ALL PRIVILEGES (%I) ON TABLE %s FROM %s CASCADE',
                entry.column_name,entry.name,grantee_sql);
        ELSE
            EXECUTE format('REVOKE ALL PRIVILEGES ON %s %s FROM %s CASCADE',
                entry.kind,entry.name,grantee_sql);
        END IF;
    END LOOP;
END $private_acl$;

$corrected_migration$;
        SELECT jsonb_agg(to_jsonb(item)) INTO corrected_report FROM (
WITH expected(kind,name,definition) AS (VALUES
    ('column', 'assignments.id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 3, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'assignments.schedule_id', '{"type": "uuid", "default": null, "identity": "", "not_null": true, "position": 1, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'assignments.semester_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 5, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'assignments.student_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 4, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'assignments.version_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 2, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'assignments.work_date', '{"type": "date", "default": null, "identity": "", "not_null": true, "position": 6, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'assignments.work_time', '{"type": "time without time zone", "default": null, "identity": "", "not_null": true, "position": 7, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'audit_logs.action', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 5, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'audit_logs.at', '{"type": "timestamp with time zone", "default": null, "identity": "", "not_null": true, "position": 3, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'audit_logs.detail', '{"type": "jsonb", "default": "''{}''::jsonb", "identity": "", "not_null": true, "position": 6, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'audit_logs.id', '{"type": "bigint", "default": null, "identity": "a", "not_null": true, "position": 1, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'audit_logs.object_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 4, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'audit_logs.subject', '{"type": "uuid", "default": null, "identity": "", "not_null": false, "position": 2, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'audit_logs_id_seq.is_called', '{"type": "boolean", "default": null, "identity": "", "not_null": true, "position": 3, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'audit_logs_id_seq.last_value', '{"type": "bigint", "default": null, "identity": "", "not_null": true, "position": 1, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'audit_logs_id_seq.log_cnt', '{"type": "bigint", "default": null, "identity": "", "not_null": true, "position": 2, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'availability.available', '{"type": "boolean", "default": null, "identity": "", "not_null": true, "position": 6, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'availability.present', '{"type": "boolean", "default": null, "identity": "", "not_null": true, "position": 5, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'availability.semester_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 1, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'availability.slot_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 4, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'availability.student_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 3, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'availability.week', '{"type": "integer", "default": null, "identity": "", "not_null": true, "position": 2, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'commitments.effective_from', '{"type": "date", "default": null, "identity": "", "not_null": false, "position": 10, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'commitments.id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 1, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'commitments.reason', '{"type": "text", "default": null, "identity": "", "not_null": false, "position": 9, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'commitments.reviewed_at', '{"type": "timestamp with time zone", "default": null, "identity": "", "not_null": false, "position": 7, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'commitments.reviewed_by', '{"type": "uuid", "default": null, "identity": "", "not_null": false, "position": 8, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'commitments.semester_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 2, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'commitments.slot_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 4, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'commitments.status', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 5, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'commitments.student_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 3, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'commitments.submitted_at', '{"type": "timestamp with time zone", "default": null, "identity": "", "not_null": true, "position": 6, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'complexes.duty_group', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 2, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'complexes.id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 1, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'execution_events.actual_student', '{"type": "text", "default": null, "identity": "", "not_null": false, "position": 8, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'execution_events.assignment_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 3, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'execution_events.event_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 1, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'execution_events.historical_import', '{"type": "boolean", "default": "false", "identity": "", "not_null": true, "position": 11, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'execution_events.payload', '{"type": "jsonb", "default": null, "identity": "", "not_null": true, "position": 10, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'execution_events.recorded_at', '{"type": "timestamp with time zone", "default": null, "identity": "", "not_null": true, "position": 9, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'execution_events.schedule_id', '{"type": "uuid", "default": null, "identity": "", "not_null": false, "position": 4, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'execution_events.scheduled_student', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 7, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'execution_events.semester_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 2, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'execution_events.terminal', '{"type": "boolean", "default": null, "identity": "", "not_null": true, "position": 6, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'execution_events.version_id', '{"type": "text", "default": null, "identity": "", "not_null": false, "position": 5, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'fitness_history.generation', '{"type": "integer", "default": null, "identity": "", "not_null": true, "position": 2, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'fitness_history.payload', '{"type": "jsonb", "default": null, "identity": "", "not_null": true, "position": 3, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'fitness_history.run_id', '{"type": "uuid", "default": null, "identity": "", "not_null": true, "position": 1, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'leaves.id', '{"type": "uuid", "default": null, "identity": "", "not_null": true, "position": 1, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'leaves.payload', '{"type": "jsonb", "default": null, "identity": "", "not_null": true, "position": 5, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'leaves.schedule_id', '{"type": "uuid", "default": null, "identity": "", "not_null": true, "position": 2, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'leaves.state', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 4, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'leaves.student_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 3, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'memberships.active', '{"type": "boolean", "default": "true", "identity": "", "not_null": true, "position": 3, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'memberships.semester_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 1, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'memberships.student_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 2, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'merges.reason', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 5, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'merges.semester_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 1, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'merges.source', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 3, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'merges.target', '{"type": "text", "default": null, "identity": "", "not_null": false, "position": 4, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'merges.week', '{"type": "integer", "default": null, "identity": "", "not_null": true, "position": 2, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'optimization_runs.config', '{"type": "jsonb", "default": null, "identity": "", "not_null": true, "position": 9, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'optimization_runs.created_at', '{"type": "timestamp with time zone", "default": null, "identity": "", "not_null": true, "position": 13, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'optimization_runs.diagnostics', '{"type": "jsonb", "default": "''{}''::jsonb", "identity": "", "not_null": true, "position": 10, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'optimization_runs.finished_at', '{"type": "timestamp with time zone", "default": null, "identity": "", "not_null": false, "position": 14, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'optimization_runs.id', '{"type": "uuid", "default": null, "identity": "", "not_null": true, "position": 1, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'optimization_runs.input_stamp', '{"type": "jsonb", "default": null, "identity": "", "not_null": true, "position": 8, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'optimization_runs.kind', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 4, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'optimization_runs.metrics', '{"type": "jsonb", "default": null, "identity": "", "not_null": false, "position": 11, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'optimization_runs.request_key', '{"type": "text", "default": null, "identity": "", "not_null": false, "position": 7, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'optimization_runs.runtime_seconds', '{"type": "double precision", "default": null, "identity": "", "not_null": false, "position": 12, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'optimization_runs.semester_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 2, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'optimization_runs.status', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 5, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'optimization_runs.subject', '{"type": "uuid", "default": null, "identity": "", "not_null": true, "position": 6, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'optimization_runs.week', '{"type": "integer", "default": null, "identity": "", "not_null": true, "position": 3, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'profiles.active', '{"type": "boolean", "default": "true", "identity": "", "not_null": true, "position": 4, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'profiles.role', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 2, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'profiles.student_id', '{"type": "text", "default": null, "identity": "", "not_null": false, "position": 3, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'profiles.subject', '{"type": "uuid", "default": null, "identity": "", "not_null": true, "position": 1, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'profiles.synthetic', '{"type": "boolean", "default": "false", "identity": "", "not_null": true, "position": 5, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'regular_demand.semester_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 1, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'regular_demand.slot_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 3, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'regular_demand.week', '{"type": "integer", "default": null, "identity": "", "not_null": true, "position": 2, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'regular_demand.workers', '{"type": "integer", "default": null, "identity": "", "not_null": true, "position": 4, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'repair_previews.base_revision', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 3, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'repair_previews.can_apply', '{"type": "boolean", "default": null, "identity": "", "not_null": true, "position": 6, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'repair_previews.epoch', '{"type": "integer", "default": null, "identity": "", "not_null": true, "position": 5, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'repair_previews.id', '{"type": "uuid", "default": null, "identity": "", "not_null": true, "position": 1, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'repair_previews.input_stamp', '{"type": "jsonb", "default": null, "identity": "", "not_null": true, "position": 4, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'repair_previews.payload', '{"type": "jsonb", "default": null, "identity": "", "not_null": true, "position": 7, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'repair_previews.schedule_id', '{"type": "uuid", "default": null, "identity": "", "not_null": true, "position": 2, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'roan_participants.semester_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 1, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'roan_participants.status', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 4, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'roan_participants.student_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 3, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'roan_participants.week', '{"type": "integer", "default": null, "identity": "", "not_null": true, "position": 2, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'schedule_versions.id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 1, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'schedule_versions.parent_id', '{"type": "text", "default": null, "identity": "", "not_null": false, "position": 4, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'schedule_versions.revision', '{"type": "jsonb", "default": null, "identity": "", "not_null": false, "position": 6, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'schedule_versions.schedule_id', '{"type": "uuid", "default": null, "identity": "", "not_null": true, "position": 2, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'schedule_versions.snapshot', '{"type": "jsonb", "default": null, "identity": "", "not_null": true, "position": 5, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'schedule_versions.version', '{"type": "integer", "default": null, "identity": "", "not_null": true, "position": 3, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'schedules.anchor', '{"type": "boolean", "default": "false", "identity": "", "not_null": true, "position": 6, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'schedules.id', '{"type": "uuid", "default": null, "identity": "", "not_null": true, "position": 1, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'schedules.input_stamp', '{"type": "jsonb", "default": null, "identity": "", "not_null": true, "position": 8, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'schedules.kind', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 4, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'schedules.published', '{"type": "boolean", "default": "false", "identity": "", "not_null": true, "position": 5, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'schedules.run_id', '{"type": "uuid", "default": null, "identity": "", "not_null": false, "position": 7, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'schedules.semester_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 2, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'schedules.week', '{"type": "integer", "default": null, "identity": "", "not_null": true, "position": 3, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'schedules.workflow', '{"type": "jsonb", "default": "''{}''::jsonb", "identity": "", "not_null": true, "position": 9, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'semesters.active', '{"type": "boolean", "default": "false", "identity": "", "not_null": true, "position": 4, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'semesters.commitment_open', '{"type": "boolean", "default": "false", "identity": "", "not_null": true, "position": 5, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'semesters.ends', '{"type": "date", "default": null, "identity": "", "not_null": true, "position": 3, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'semesters.history_version', '{"type": "bigint", "default": "0", "identity": "", "not_null": true, "position": 7, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'semesters.id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 1, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'semesters.roster_version', '{"type": "bigint", "default": "0", "identity": "", "not_null": true, "position": 6, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'semesters.starts', '{"type": "date", "default": null, "identity": "", "not_null": true, "position": 2, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'semesters.synthetic', '{"type": "boolean", "default": "false", "identity": "", "not_null": true, "position": 8, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'slots.id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 1, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'slots.payload', '{"type": "jsonb", "default": null, "identity": "", "not_null": true, "position": 2, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'students.active', '{"type": "boolean", "default": "true", "identity": "", "not_null": true, "position": 3, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'students.complex_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 2, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'students.id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 1, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'students.synthetic', '{"type": "boolean", "default": "false", "identity": "", "not_null": true, "position": 4, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'tasks.id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 1, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'tasks.payload', '{"type": "jsonb", "default": null, "identity": "", "not_null": true, "position": 2, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'weekly_tasks.capacity', '{"type": "integer", "default": null, "identity": "", "not_null": true, "position": 4, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'weekly_tasks.reason', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 7, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'weekly_tasks.semester_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 1, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'weekly_tasks.status', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 5, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'weekly_tasks.task_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 3, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'weekly_tasks.week', '{"type": "integer", "default": null, "identity": "", "not_null": true, "position": 2, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'weekly_tasks.weight', '{"type": "integer", "default": null, "identity": "", "not_null": true, "position": 6, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'weeks.holiday', '{"type": "boolean", "default": "false", "identity": "", "not_null": true, "position": 4, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'weeks.holiday_reason', '{"type": "text", "default": null, "identity": "", "not_null": false, "position": 5, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'weeks.input_version', '{"type": "bigint", "default": "0", "identity": "", "not_null": true, "position": 3, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'weeks.number', '{"type": "integer", "default": null, "identity": "", "not_null": true, "position": 2, "collation": null, "generated": "", "type_default_collation": true}'),
    ('column', 'weeks.semester_id', '{"type": "text", "default": null, "identity": "", "not_null": true, "position": 1, "collation": null, "generated": "", "type_default_collation": true}'),
    ('constraint', 'assignments.assignments_pkey', '{"type": "p", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [2, 3], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'assignments.assignments_schedule_id_semester_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [1, 5], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.schedules", "delete_columns": null, "foreign_columns": [1, 2]}'),
    ('constraint', 'assignments.assignments_schedule_id_version_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [1, 2], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.schedule_versions", "delete_columns": null, "foreign_columns": [2, 1]}'),
    ('constraint', 'assignments.assignments_semester_id_student_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [5, 4], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.memberships", "delete_columns": null, "foreign_columns": [1, 2]}'),
    ('constraint', 'assignments.assignments_version_id_student_id_work_date_work_time_key', '{"type": "u", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [2, 4, 6, 7], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'audit_logs.audit_logs_pkey', '{"type": "p", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [1], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'audit_logs.audit_logs_subject_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [2], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.profiles", "delete_columns": null, "foreign_columns": [1]}'),
    ('constraint', 'availability.availability_check', '{"type": "c", "check": "((NOT available) OR present)", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [6, 5], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'availability.availability_pkey', '{"type": "p", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [1, 2, 3, 4], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'availability.availability_semester_id_student_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [1, 3], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.memberships", "delete_columns": null, "foreign_columns": [1, 2]}'),
    ('constraint', 'availability.availability_semester_id_week_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [1, 2], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.weeks", "delete_columns": null, "foreign_columns": [1, 2]}'),
    ('constraint', 'availability.availability_slot_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [4], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.slots", "delete_columns": null, "foreign_columns": [1]}'),
    ('constraint', 'commitments.commitments_check', '{"type": "c", "check": "((status <> ''APPROVED''::text) OR (effective_from IS NOT NULL))", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [5, 10], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'commitments.commitments_pkey', '{"type": "p", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [1], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'commitments.commitments_reviewed_by_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [8], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.profiles", "delete_columns": null, "foreign_columns": [1]}'),
    ('constraint', 'commitments.commitments_semester_id_student_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [2, 3], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.memberships", "delete_columns": null, "foreign_columns": [1, 2]}'),
    ('constraint', 'commitments.commitments_slot_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [4], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.slots", "delete_columns": null, "foreign_columns": [1]}'),
    ('constraint', 'commitments.commitments_status_check', '{"type": "c", "check": "(status = ANY (ARRAY[''PENDING''::text, ''APPROVED''::text, ''REJECTED''::text, ''SUPERSEDED''::text, ''REVOKED''::text]))", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [5], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'complexes.complexes_duty_group_check', '{"type": "c", "check": "(duty_group = ANY (ARRAY[''AB''::text, ''DS''::text]))", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [2], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'complexes.complexes_pkey', '{"type": "p", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [1], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'execution_events.execution_events_actual_student_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [8], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.students", "delete_columns": null, "foreign_columns": [1]}'),
    ('constraint', 'execution_events.execution_events_check', '{"type": "c", "check": "(historical_import = (schedule_id IS NULL))", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [11, 4], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'execution_events.execution_events_check1', '{"type": "c", "check": "((schedule_id IS NULL) = (version_id IS NULL))", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [4, 5], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'execution_events.execution_events_pkey', '{"type": "p", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [1], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'execution_events.execution_events_schedule_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [4], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.schedules", "delete_columns": null, "foreign_columns": [1]}'),
    ('constraint', 'execution_events.execution_events_schedule_id_version_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [4, 5], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.schedule_versions", "delete_columns": null, "foreign_columns": [2, 1]}'),
    ('constraint', 'execution_events.execution_events_scheduled_student_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [7], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.students", "delete_columns": null, "foreign_columns": [1]}'),
    ('constraint', 'execution_events.execution_events_semester_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [2], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.semesters", "delete_columns": null, "foreign_columns": [1]}'),
    ('constraint', 'execution_events.execution_events_version_id_assignment_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [5, 3], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.assignments", "delete_columns": null, "foreign_columns": [2, 3]}'),
    ('constraint', 'fitness_history.fitness_history_generation_check', '{"type": "c", "check": "(generation >= 0)", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [2], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'fitness_history.fitness_history_pkey', '{"type": "p", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [1, 2], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'fitness_history.fitness_history_run_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [1], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.optimization_runs", "delete_columns": null, "foreign_columns": [1]}'),
    ('constraint', 'leaves.leaves_pkey', '{"type": "p", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [1], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'leaves.leaves_schedule_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [2], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.schedules", "delete_columns": null, "foreign_columns": [1]}'),
    ('constraint', 'leaves.leaves_student_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [3], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.students", "delete_columns": null, "foreign_columns": [1]}'),
    ('constraint', 'memberships.memberships_pkey', '{"type": "p", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [1, 2], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'memberships.memberships_semester_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [1], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.semesters", "delete_columns": null, "foreign_columns": [1]}'),
    ('constraint', 'memberships.memberships_student_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [2], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.students", "delete_columns": null, "foreign_columns": [1]}'),
    ('constraint', 'merges.merges_check', '{"type": "c", "check": "(source <> target)", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [3, 4], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'merges.merges_pkey', '{"type": "p", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [1, 2, 3], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'merges.merges_reason_check', '{"type": "c", "check": "(length(TRIM(BOTH FROM reason)) > 0)", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [5], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'merges.merges_semester_id_week_source_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [1, 2, 3], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.weekly_tasks", "delete_columns": null, "foreign_columns": [1, 2, 3]}'),
    ('constraint', 'merges.merges_semester_id_week_target_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [1, 2, 4], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.weekly_tasks", "delete_columns": null, "foreign_columns": [1, 2, 3]}'),
    ('constraint', 'optimization_runs.optimization_runs_kind_check', '{"type": "c", "check": "(kind = ANY (ARRAY[''REGULER''::text, ''ROAN''::text]))", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [4], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'optimization_runs.optimization_runs_pkey', '{"type": "p", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [1], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'optimization_runs.optimization_runs_semester_id_week_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [2, 3], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.weeks", "delete_columns": null, "foreign_columns": [1, 2]}'),
    ('constraint', 'optimization_runs.optimization_runs_semester_id_week_kind_request_key_key', '{"type": "u", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [2, 3, 4, 7], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'optimization_runs.optimization_runs_status_check', '{"type": "c", "check": "(status = ANY (ARRAY[''RUNNING''::text, ''COMPLETED''::text, ''INFEASIBLE''::text, ''FAILED''::text]))", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [5], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'optimization_runs.optimization_runs_subject_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [6], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.profiles", "delete_columns": null, "foreign_columns": [1]}'),
    ('constraint', 'profiles.profiles_check', '{"type": "c", "check": "((role = ''STUDENT''::text) = (student_id IS NOT NULL))", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [2, 3], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'profiles.profiles_pkey', '{"type": "p", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [1], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'profiles.profiles_role_check', '{"type": "c", "check": "(role = ANY (ARRAY[''ADMIN''::text, ''STUDENT''::text]))", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [2], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'profiles.profiles_student_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [3], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.students", "delete_columns": null, "foreign_columns": [1]}'),
    ('constraint', 'profiles.profiles_student_id_key', '{"type": "u", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [3], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'regular_demand.regular_demand_pkey', '{"type": "p", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [1, 2, 3], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'regular_demand.regular_demand_semester_id_week_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [1, 2], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.weeks", "delete_columns": null, "foreign_columns": [1, 2]}'),
    ('constraint', 'regular_demand.regular_demand_slot_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [3], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.slots", "delete_columns": null, "foreign_columns": [1]}'),
    ('constraint', 'regular_demand.regular_demand_workers_check', '{"type": "c", "check": "((workers >= 0) AND (workers <= 5))", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [4], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'repair_previews.repair_previews_pkey', '{"type": "p", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [1], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'repair_previews.repair_previews_schedule_id_base_revision_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [2, 3], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.schedule_versions", "delete_columns": null, "foreign_columns": [2, 1]}'),
    ('constraint', 'repair_previews.repair_previews_schedule_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [2], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.schedules", "delete_columns": null, "foreign_columns": [1]}'),
    ('constraint', 'roan_participants.roan_participants_pkey', '{"type": "p", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [1, 2, 3], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'roan_participants.roan_participants_semester_id_student_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [1, 3], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.memberships", "delete_columns": null, "foreign_columns": [1, 2]}'),
    ('constraint', 'roan_participants.roan_participants_semester_id_week_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [1, 2], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.weeks", "delete_columns": null, "foreign_columns": [1, 2]}'),
    ('constraint', 'roan_participants.roan_participants_status_check', '{"type": "c", "check": "(status = ANY (ARRAY[''TERSEDIA''::text, ''IZIN''::text, ''TIDAK_HADIR''::text]))", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [4], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'schedule_versions.schedule_versions_check', '{"type": "c", "check": "((version = 0) = (parent_id IS NULL))", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [3, 4], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'schedule_versions.schedule_versions_pkey', '{"type": "p", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [1], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'schedule_versions.schedule_versions_schedule_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [2], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.schedules", "delete_columns": null, "foreign_columns": [1]}'),
    ('constraint', 'schedule_versions.schedule_versions_schedule_id_id_key', '{"type": "u", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [2, 1], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'schedule_versions.schedule_versions_schedule_id_parent_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [2, 4], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.schedule_versions", "delete_columns": null, "foreign_columns": [2, 1]}'),
    ('constraint', 'schedule_versions.schedule_versions_schedule_id_version_key', '{"type": "u", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [2, 3], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'schedule_versions.schedule_versions_version_check', '{"type": "c", "check": "(version >= 0)", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [3], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'schedules.schedules_id_semester_id_key', '{"type": "u", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [1, 2], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'schedules.schedules_kind_check', '{"type": "c", "check": "(kind = ANY (ARRAY[''REGULER''::text, ''ROAN''::text]))", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [4], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'schedules.schedules_pkey', '{"type": "p", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [1], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'schedules.schedules_run_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [7], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.optimization_runs", "delete_columns": null, "foreign_columns": [1]}'),
    ('constraint', 'schedules.schedules_run_id_key', '{"type": "u", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [7], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'schedules.schedules_semester_id_week_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [2, 3], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.weeks", "delete_columns": null, "foreign_columns": [1, 2]}'),
    ('constraint', 'semesters.semesters_check', '{"type": "c", "check": "((ends >= (starts + 6)) AND (EXTRACT(isodow FROM starts) = (1)::numeric))", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [3, 2], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'semesters.semesters_pkey', '{"type": "p", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [1], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'slots.slots_pkey', '{"type": "p", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [1], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'students.students_complex_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [2], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.complexes", "delete_columns": null, "foreign_columns": [1]}'),
    ('constraint', 'students.students_pkey', '{"type": "p", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [1], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'tasks.tasks_pkey', '{"type": "p", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [1], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'weekly_tasks.weekly_tasks_capacity_check', '{"type": "c", "check": "((capacity >= 0) AND (capacity <= 200))", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [4], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'weekly_tasks.weekly_tasks_check', '{"type": "c", "check": "((capacity > 0) = (status = ''AKTIF''::text))", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [4, 5], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'weekly_tasks.weekly_tasks_pkey', '{"type": "p", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [1, 2, 3], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'weekly_tasks.weekly_tasks_reason_check', '{"type": "c", "check": "(length(TRIM(BOTH FROM reason)) > 0)", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [7], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'weekly_tasks.weekly_tasks_semester_id_week_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [1, 2], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.weeks", "delete_columns": null, "foreign_columns": [1, 2]}'),
    ('constraint', 'weekly_tasks.weekly_tasks_status_check', '{"type": "c", "check": "(status = ANY (ARRAY[''AKTIF''::text, ''NONAKTIF''::text, ''DIGABUNG''::text]))", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [5], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'weekly_tasks.weekly_tasks_task_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [3], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.tasks", "delete_columns": null, "foreign_columns": [1]}'),
    ('constraint', 'weekly_tasks.weekly_tasks_weight_check', '{"type": "c", "check": "((weight >= 1) AND (weight <= 5))", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [6], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'weeks.weeks_check', '{"type": "c", "check": "((NOT holiday) OR ((length(TRIM(BOTH FROM holiday_reason)) > 0) AND (holiday_reason IS NOT NULL)))", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [4, 5], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'weeks.weeks_number_check', '{"type": "c", "check": "((number >= 1) AND (number <= 60))", "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [2], "deferred": false, "validated": true, "deferrable": false, "no_inherit": false, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'weeks.weeks_pkey', '{"type": "p", "check": null, "local": true, "match": " ", "other": null, "delete": " ", "update": " ", "columns": [1, 2], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": null, "delete_columns": null, "foreign_columns": null}'),
    ('constraint', 'weeks.weeks_semester_id_fkey', '{"type": "f", "check": null, "local": true, "match": "s", "other": null, "delete": "a", "update": "a", "columns": [1], "deferred": false, "validated": true, "deferrable": false, "no_inherit": true, "foreign_table": "piketopt.semesters", "delete_columns": null, "foreign_columns": [1]}'),
    ('function', 'piketopt.guard_commitment()',  E'{"args": "", "body": "\\nBEGIN\\n    IF NEW.status = ''APPROVED'' THEN\\n        PERFORM 1 FROM semesters WHERE id = NEW.semester_id FOR UPDATE;\\n        IF NOT EXISTS (\\n            SELECT 1 FROM memberships m JOIN students s ON s.id=m.student_id\\n            JOIN complexes c ON c.id=s.complex_id JOIN slots t ON t.id=NEW.slot_id\\n            WHERE m.semester_id=NEW.semester_id AND m.student_id=NEW.student_id\\n                AND s.active AND m.active AND c.duty_group=t.payload->>''kelompok_piket''\\n        ) THEN RAISE EXCEPTION ''ineligible commitment'' USING ERRCODE=''23514''; END IF;\\n        IF (SELECT count(*) FROM commitments WHERE semester_id=NEW.semester_id AND slot_id=NEW.slot_id\\n            AND status=''APPROVED'' AND id<>NEW.id) >= 5\\n        THEN RAISE EXCEPTION ''commitment capacity exceeded'' USING ERRCODE=''23514''; END IF;\\n    END IF;\\n    RETURN NEW;\\nEND ", "kind": "f", "lang": "plpgsql", "config": ["search_path=piketopt, pg_catalog"], "strict": false, "parallel": "u", "sql_body": null, "arg_modes": null, "arg_names": null, "leakproof": false, "set_return": false, "volatility": "v", "return_type": "trigger", "security_definer": false}'),
    ('function', 'piketopt.immutable_record()',  E'{"args": "", "body": "\\nBEGIN\\n    RAISE EXCEPTION ''immutable record'' USING ERRCODE=''55000'';\\nEND ", "kind": "f", "lang": "plpgsql", "config": null, "strict": false, "parallel": "u", "sql_body": null, "arg_modes": null, "arg_names": null, "leakproof": false, "set_return": false, "volatility": "v", "return_type": "trigger", "security_definer": false}'),
    ('index', 'assignment_student_lookup',  E'{"live": true, "ready": true, "table": "assignments", "valid": true, "method": "btree", "unique": false, "columns": "4 1", "options": "0 0", "primary": false, "exclusion": false, "immediate": true, "key_count": 2, "opclasses": ["pg_catalog.text_ops", "pg_catalog.uuid_ops"], "predicate": null, "collations": ["\\"default\\"", null], "expression": null, "column_count": 2, "nulls_not_distinct": false}'),
    ('index', 'assignments_pkey',  E'{"live": true, "ready": true, "table": "assignments", "valid": true, "method": "btree", "unique": true, "columns": "2 3", "options": "0 0", "primary": true, "exclusion": false, "immediate": true, "key_count": 2, "opclasses": ["pg_catalog.text_ops", "pg_catalog.text_ops"], "predicate": null, "collations": ["\\"default\\"", "\\"default\\""], "expression": null, "column_count": 2, "nulls_not_distinct": false}'),
    ('index', 'assignments_version_id_student_id_work_date_work_time_key',  E'{"live": true, "ready": true, "table": "assignments", "valid": true, "method": "btree", "unique": true, "columns": "2 4 6 7", "options": "0 0 0 0", "primary": false, "exclusion": false, "immediate": true, "key_count": 4, "opclasses": ["pg_catalog.text_ops", "pg_catalog.text_ops", "pg_catalog.date_ops", "pg_catalog.time_ops"], "predicate": null, "collations": ["\\"default\\"", "\\"default\\"", null, null], "expression": null, "column_count": 4, "nulls_not_distinct": false}'),
    ('index', 'audit_logs_pkey', '{"live": true, "ready": true, "table": "audit_logs", "valid": true, "method": "btree", "unique": true, "columns": "1", "options": "0", "primary": true, "exclusion": false, "immediate": true, "key_count": 1, "opclasses": ["pg_catalog.int8_ops"], "predicate": null, "collations": [null], "expression": null, "column_count": 1, "nulls_not_distinct": false}'),
    ('index', 'availability_pkey',  E'{"live": true, "ready": true, "table": "availability", "valid": true, "method": "btree", "unique": true, "columns": "1 2 3 4", "options": "0 0 0 0", "primary": true, "exclusion": false, "immediate": true, "key_count": 4, "opclasses": ["pg_catalog.text_ops", "pg_catalog.int4_ops", "pg_catalog.text_ops", "pg_catalog.text_ops"], "predicate": null, "collations": ["\\"default\\"", null, "\\"default\\"", "\\"default\\""], "expression": null, "column_count": 4, "nulls_not_distinct": false}'),
    ('index', 'commitments_pkey',  E'{"live": true, "ready": true, "table": "commitments", "valid": true, "method": "btree", "unique": true, "columns": "1", "options": "0", "primary": true, "exclusion": false, "immediate": true, "key_count": 1, "opclasses": ["pg_catalog.text_ops"], "predicate": null, "collations": ["\\"default\\""], "expression": null, "column_count": 1, "nulls_not_distinct": false}'),
    ('index', 'complexes_pkey',  E'{"live": true, "ready": true, "table": "complexes", "valid": true, "method": "btree", "unique": true, "columns": "1", "options": "0", "primary": true, "exclusion": false, "immediate": true, "key_count": 1, "opclasses": ["pg_catalog.text_ops"], "predicate": null, "collations": ["\\"default\\""], "expression": null, "column_count": 1, "nulls_not_distinct": false}'),
    ('index', 'execution_events_pkey',  E'{"live": true, "ready": true, "table": "execution_events", "valid": true, "method": "btree", "unique": true, "columns": "1", "options": "0", "primary": true, "exclusion": false, "immediate": true, "key_count": 1, "opclasses": ["pg_catalog.text_ops"], "predicate": null, "collations": ["\\"default\\""], "expression": null, "column_count": 1, "nulls_not_distinct": false}'),
    ('index', 'execution_schedule_lookup',  E'{"live": true, "ready": true, "table": "execution_events", "valid": true, "method": "btree", "unique": false, "columns": "4 3", "options": "0 0", "primary": false, "exclusion": false, "immediate": true, "key_count": 2, "opclasses": ["pg_catalog.uuid_ops", "pg_catalog.text_ops"], "predicate": null, "collations": [null, "\\"default\\""], "expression": null, "column_count": 2, "nulls_not_distinct": false}'),
    ('index', 'execution_student_lookup',  E'{"live": true, "ready": true, "table": "execution_events", "valid": true, "method": "btree", "unique": false, "columns": "8 2", "options": "0 0", "primary": false, "exclusion": false, "immediate": true, "key_count": 2, "opclasses": ["pg_catalog.text_ops", "pg_catalog.text_ops"], "predicate": "terminal", "collations": ["\\"default\\"", "\\"default\\""], "expression": null, "column_count": 2, "nulls_not_distinct": false}'),
    ('index', 'fitness_history_pkey', '{"live": true, "ready": true, "table": "fitness_history", "valid": true, "method": "btree", "unique": true, "columns": "1 2", "options": "0 0", "primary": true, "exclusion": false, "immediate": true, "key_count": 2, "opclasses": ["pg_catalog.uuid_ops", "pg_catalog.int4_ops"], "predicate": null, "collations": [null, null], "expression": null, "column_count": 2, "nulls_not_distinct": false}'),
    ('index', 'leave_schedule_lookup', '{"live": true, "ready": true, "table": "leaves", "valid": true, "method": "btree", "unique": false, "columns": "2", "options": "0", "primary": false, "exclusion": false, "immediate": true, "key_count": 1, "opclasses": ["pg_catalog.uuid_ops"], "predicate": null, "collations": [null], "expression": null, "column_count": 1, "nulls_not_distinct": false}'),
    ('index', 'leave_student_lookup',  E'{"live": true, "ready": true, "table": "leaves", "valid": true, "method": "btree", "unique": false, "columns": "3", "options": "0", "primary": false, "exclusion": false, "immediate": true, "key_count": 1, "opclasses": ["pg_catalog.text_ops"], "predicate": null, "collations": ["\\"default\\""], "expression": null, "column_count": 1, "nulls_not_distinct": false}'),
    ('index', 'leaves_pkey', '{"live": true, "ready": true, "table": "leaves", "valid": true, "method": "btree", "unique": true, "columns": "1", "options": "0", "primary": true, "exclusion": false, "immediate": true, "key_count": 1, "opclasses": ["pg_catalog.uuid_ops"], "predicate": null, "collations": [null], "expression": null, "column_count": 1, "nulls_not_distinct": false}'),
    ('index', 'memberships_pkey',  E'{"live": true, "ready": true, "table": "memberships", "valid": true, "method": "btree", "unique": true, "columns": "1 2", "options": "0 0", "primary": true, "exclusion": false, "immediate": true, "key_count": 2, "opclasses": ["pg_catalog.text_ops", "pg_catalog.text_ops"], "predicate": null, "collations": ["\\"default\\"", "\\"default\\""], "expression": null, "column_count": 2, "nulls_not_distinct": false}'),
    ('index', 'merges_pkey',  E'{"live": true, "ready": true, "table": "merges", "valid": true, "method": "btree", "unique": true, "columns": "1 2 3", "options": "0 0 0", "primary": true, "exclusion": false, "immediate": true, "key_count": 3, "opclasses": ["pg_catalog.text_ops", "pg_catalog.int4_ops", "pg_catalog.text_ops"], "predicate": null, "collations": ["\\"default\\"", null, "\\"default\\""], "expression": null, "column_count": 3, "nulls_not_distinct": false}'),
    ('index', 'one_active_semester', '{"live": true, "ready": true, "table": "semesters", "valid": true, "method": "btree", "unique": true, "columns": "4", "options": "0", "primary": false, "exclusion": false, "immediate": true, "key_count": 1, "opclasses": ["pg_catalog.bool_ops"], "predicate": "active", "collations": [null], "expression": null, "column_count": 1, "nulls_not_distinct": false}'),
    ('index', 'one_approved_commitment',  E'{"live": true, "ready": true, "table": "commitments", "valid": true, "method": "btree", "unique": true, "columns": "2 3", "options": "0 0", "primary": false, "exclusion": false, "immediate": true, "key_count": 2, "opclasses": ["pg_catalog.text_ops", "pg_catalog.text_ops"], "predicate": "(status = ''APPROVED''::text)", "collations": ["\\"default\\"", "\\"default\\""], "expression": null, "column_count": 2, "nulls_not_distinct": false}'),
    ('index', 'one_pending_commitment',  E'{"live": true, "ready": true, "table": "commitments", "valid": true, "method": "btree", "unique": true, "columns": "2 3", "options": "0 0", "primary": false, "exclusion": false, "immediate": true, "key_count": 2, "opclasses": ["pg_catalog.text_ops", "pg_catalog.text_ops"], "predicate": "(status = ''PENDING''::text)", "collations": ["\\"default\\"", "\\"default\\""], "expression": null, "column_count": 2, "nulls_not_distinct": false}'),
    ('index', 'one_pending_execution',  E'{"live": true, "ready": true, "table": "execution_events", "valid": true, "method": "btree", "unique": true, "columns": "2 3", "options": "0 0", "primary": false, "exclusion": false, "immediate": true, "key_count": 2, "opclasses": ["pg_catalog.text_ops", "pg_catalog.text_ops"], "predicate": "(NOT terminal)", "collations": ["\\"default\\"", "\\"default\\""], "expression": null, "column_count": 2, "nulls_not_distinct": false}'),
    ('index', 'one_published_schedule',  E'{"live": true, "ready": true, "table": "schedules", "valid": true, "method": "btree", "unique": true, "columns": "2 3 4", "options": "0 0 0", "primary": false, "exclusion": false, "immediate": true, "key_count": 3, "opclasses": ["pg_catalog.text_ops", "pg_catalog.int4_ops", "pg_catalog.text_ops"], "predicate": "published", "collations": ["\\"default\\"", null, "\\"default\\""], "expression": null, "column_count": 3, "nulls_not_distinct": false}'),
    ('index', 'one_roan_leave_anchor',  E'{"live": true, "ready": true, "table": "schedules", "valid": true, "method": "btree", "unique": true, "columns": "2 3 4", "options": "0 0 0", "primary": false, "exclusion": false, "immediate": true, "key_count": 3, "opclasses": ["pg_catalog.text_ops", "pg_catalog.int4_ops", "pg_catalog.text_ops"], "predicate": "(anchor AND (NOT published))", "collations": ["\\"default\\"", null, "\\"default\\""], "expression": null, "column_count": 3, "nulls_not_distinct": false}'),
    ('index', 'one_running_run',  E'{"live": true, "ready": true, "table": "optimization_runs", "valid": true, "method": "btree", "unique": true, "columns": "2 3 4", "options": "0 0 0", "primary": false, "exclusion": false, "immediate": true, "key_count": 3, "opclasses": ["pg_catalog.text_ops", "pg_catalog.int4_ops", "pg_catalog.text_ops"], "predicate": "(status = ''RUNNING''::text)", "collations": ["\\"default\\"", null, "\\"default\\""], "expression": null, "column_count": 3, "nulls_not_distinct": false}'),
    ('index', 'one_terminal_execution',  E'{"live": true, "ready": true, "table": "execution_events", "valid": true, "method": "btree", "unique": true, "columns": "2 3", "options": "0 0", "primary": false, "exclusion": false, "immediate": true, "key_count": 2, "opclasses": ["pg_catalog.text_ops", "pg_catalog.text_ops"], "predicate": "terminal", "collations": ["\\"default\\"", "\\"default\\""], "expression": null, "column_count": 2, "nulls_not_distinct": false}'),
    ('index', 'optimization_runs_pkey', '{"live": true, "ready": true, "table": "optimization_runs", "valid": true, "method": "btree", "unique": true, "columns": "1", "options": "0", "primary": true, "exclusion": false, "immediate": true, "key_count": 1, "opclasses": ["pg_catalog.uuid_ops"], "predicate": null, "collations": [null], "expression": null, "column_count": 1, "nulls_not_distinct": false}'),
    ('index', 'optimization_runs_semester_id_week_kind_request_key_key',  E'{"live": true, "ready": true, "table": "optimization_runs", "valid": true, "method": "btree", "unique": true, "columns": "2 3 4 7", "options": "0 0 0 0", "primary": false, "exclusion": false, "immediate": true, "key_count": 4, "opclasses": ["pg_catalog.text_ops", "pg_catalog.int4_ops", "pg_catalog.text_ops", "pg_catalog.text_ops"], "predicate": null, "collations": ["\\"default\\"", null, "\\"default\\"", "\\"default\\""], "expression": null, "column_count": 4, "nulls_not_distinct": false}'),
    ('index', 'profiles_pkey', '{"live": true, "ready": true, "table": "profiles", "valid": true, "method": "btree", "unique": true, "columns": "1", "options": "0", "primary": true, "exclusion": false, "immediate": true, "key_count": 1, "opclasses": ["pg_catalog.uuid_ops"], "predicate": null, "collations": [null], "expression": null, "column_count": 1, "nulls_not_distinct": false}'),
    ('index', 'profiles_student_id_key',  E'{"live": true, "ready": true, "table": "profiles", "valid": true, "method": "btree", "unique": true, "columns": "3", "options": "0", "primary": false, "exclusion": false, "immediate": true, "key_count": 1, "opclasses": ["pg_catalog.text_ops"], "predicate": null, "collations": ["\\"default\\""], "expression": null, "column_count": 1, "nulls_not_distinct": false}'),
    ('index', 'regular_demand_pkey',  E'{"live": true, "ready": true, "table": "regular_demand", "valid": true, "method": "btree", "unique": true, "columns": "1 2 3", "options": "0 0 0", "primary": true, "exclusion": false, "immediate": true, "key_count": 3, "opclasses": ["pg_catalog.text_ops", "pg_catalog.int4_ops", "pg_catalog.text_ops"], "predicate": null, "collations": ["\\"default\\"", null, "\\"default\\""], "expression": null, "column_count": 3, "nulls_not_distinct": false}'),
    ('index', 'repair_previews_pkey', '{"live": true, "ready": true, "table": "repair_previews", "valid": true, "method": "btree", "unique": true, "columns": "1", "options": "0", "primary": true, "exclusion": false, "immediate": true, "key_count": 1, "opclasses": ["pg_catalog.uuid_ops"], "predicate": null, "collations": [null], "expression": null, "column_count": 1, "nulls_not_distinct": false}'),
    ('index', 'roan_participants_pkey',  E'{"live": true, "ready": true, "table": "roan_participants", "valid": true, "method": "btree", "unique": true, "columns": "1 2 3", "options": "0 0 0", "primary": true, "exclusion": false, "immediate": true, "key_count": 3, "opclasses": ["pg_catalog.text_ops", "pg_catalog.int4_ops", "pg_catalog.text_ops"], "predicate": null, "collations": ["\\"default\\"", null, "\\"default\\""], "expression": null, "column_count": 3, "nulls_not_distinct": false}'),
    ('index', 'schedule_versions_pkey',  E'{"live": true, "ready": true, "table": "schedule_versions", "valid": true, "method": "btree", "unique": true, "columns": "1", "options": "0", "primary": true, "exclusion": false, "immediate": true, "key_count": 1, "opclasses": ["pg_catalog.text_ops"], "predicate": null, "collations": ["\\"default\\""], "expression": null, "column_count": 1, "nulls_not_distinct": false}'),
    ('index', 'schedule_versions_schedule_id_id_key',  E'{"live": true, "ready": true, "table": "schedule_versions", "valid": true, "method": "btree", "unique": true, "columns": "2 1", "options": "0 0", "primary": false, "exclusion": false, "immediate": true, "key_count": 2, "opclasses": ["pg_catalog.uuid_ops", "pg_catalog.text_ops"], "predicate": null, "collations": [null, "\\"default\\""], "expression": null, "column_count": 2, "nulls_not_distinct": false}'),
    ('index', 'schedule_versions_schedule_id_version_key', '{"live": true, "ready": true, "table": "schedule_versions", "valid": true, "method": "btree", "unique": true, "columns": "2 3", "options": "0 0", "primary": false, "exclusion": false, "immediate": true, "key_count": 2, "opclasses": ["pg_catalog.uuid_ops", "pg_catalog.int4_ops"], "predicate": null, "collations": [null, null], "expression": null, "column_count": 2, "nulls_not_distinct": false}'),
    ('index', 'schedules_id_semester_id_key',  E'{"live": true, "ready": true, "table": "schedules", "valid": true, "method": "btree", "unique": true, "columns": "1 2", "options": "0 0", "primary": false, "exclusion": false, "immediate": true, "key_count": 2, "opclasses": ["pg_catalog.uuid_ops", "pg_catalog.text_ops"], "predicate": null, "collations": [null, "\\"default\\""], "expression": null, "column_count": 2, "nulls_not_distinct": false}'),
    ('index', 'schedules_pkey', '{"live": true, "ready": true, "table": "schedules", "valid": true, "method": "btree", "unique": true, "columns": "1", "options": "0", "primary": true, "exclusion": false, "immediate": true, "key_count": 1, "opclasses": ["pg_catalog.uuid_ops"], "predicate": null, "collations": [null], "expression": null, "column_count": 1, "nulls_not_distinct": false}'),
    ('index', 'schedules_run_id_key', '{"live": true, "ready": true, "table": "schedules", "valid": true, "method": "btree", "unique": true, "columns": "7", "options": "0", "primary": false, "exclusion": false, "immediate": true, "key_count": 1, "opclasses": ["pg_catalog.uuid_ops"], "predicate": null, "collations": [null], "expression": null, "column_count": 1, "nulls_not_distinct": false}'),
    ('index', 'semesters_pkey',  E'{"live": true, "ready": true, "table": "semesters", "valid": true, "method": "btree", "unique": true, "columns": "1", "options": "0", "primary": true, "exclusion": false, "immediate": true, "key_count": 1, "opclasses": ["pg_catalog.text_ops"], "predicate": null, "collations": ["\\"default\\""], "expression": null, "column_count": 1, "nulls_not_distinct": false}'),
    ('index', 'slots_pkey',  E'{"live": true, "ready": true, "table": "slots", "valid": true, "method": "btree", "unique": true, "columns": "1", "options": "0", "primary": true, "exclusion": false, "immediate": true, "key_count": 1, "opclasses": ["pg_catalog.text_ops"], "predicate": null, "collations": ["\\"default\\""], "expression": null, "column_count": 1, "nulls_not_distinct": false}'),
    ('index', 'students_pkey',  E'{"live": true, "ready": true, "table": "students", "valid": true, "method": "btree", "unique": true, "columns": "1", "options": "0", "primary": true, "exclusion": false, "immediate": true, "key_count": 1, "opclasses": ["pg_catalog.text_ops"], "predicate": null, "collations": ["\\"default\\""], "expression": null, "column_count": 1, "nulls_not_distinct": false}'),
    ('index', 'tasks_pkey',  E'{"live": true, "ready": true, "table": "tasks", "valid": true, "method": "btree", "unique": true, "columns": "1", "options": "0", "primary": true, "exclusion": false, "immediate": true, "key_count": 1, "opclasses": ["pg_catalog.text_ops"], "predicate": null, "collations": ["\\"default\\""], "expression": null, "column_count": 1, "nulls_not_distinct": false}'),
    ('index', 'weekly_tasks_pkey',  E'{"live": true, "ready": true, "table": "weekly_tasks", "valid": true, "method": "btree", "unique": true, "columns": "1 2 3", "options": "0 0 0", "primary": true, "exclusion": false, "immediate": true, "key_count": 3, "opclasses": ["pg_catalog.text_ops", "pg_catalog.int4_ops", "pg_catalog.text_ops"], "predicate": null, "collations": ["\\"default\\"", null, "\\"default\\""], "expression": null, "column_count": 3, "nulls_not_distinct": false}'),
    ('index', 'weeks_pkey',  E'{"live": true, "ready": true, "table": "weeks", "valid": true, "method": "btree", "unique": true, "columns": "1 2", "options": "0 0", "primary": true, "exclusion": false, "immediate": true, "key_count": 2, "opclasses": ["pg_catalog.text_ops", "pg_catalog.int4_ops"], "predicate": null, "collations": ["\\"default\\"", null], "expression": null, "column_count": 2, "nulls_not_distinct": false}'),
    ('relation', 'assignments', 'r:true:false:p:heap'),
    ('relation', 'audit_logs', 'r:true:false:p:heap'),
    ('relation', 'audit_logs_id_seq', 'S:false:false:p:'),
    ('relation', 'availability', 'r:true:false:p:heap'),
    ('relation', 'commitments', 'r:true:false:p:heap'),
    ('relation', 'complexes', 'r:true:false:p:heap'),
    ('relation', 'execution_events', 'r:true:false:p:heap'),
    ('relation', 'fitness_history', 'r:true:false:p:heap'),
    ('relation', 'leaves', 'r:true:false:p:heap'),
    ('relation', 'memberships', 'r:true:false:p:heap'),
    ('relation', 'merges', 'r:true:false:p:heap'),
    ('relation', 'optimization_runs', 'r:true:false:p:heap'),
    ('relation', 'profiles', 'r:true:false:p:heap'),
    ('relation', 'regular_demand', 'r:true:false:p:heap'),
    ('relation', 'repair_previews', 'r:true:false:p:heap'),
    ('relation', 'roan_participants', 'r:true:false:p:heap'),
    ('relation', 'schedule_versions', 'r:true:false:p:heap'),
    ('relation', 'schedules', 'r:true:false:p:heap'),
    ('relation', 'semesters', 'r:true:false:p:heap'),
    ('relation', 'slots', 'r:true:false:p:heap'),
    ('relation', 'students', 'r:true:false:p:heap'),
    ('relation', 'tasks', 'r:true:false:p:heap'),
    ('relation', 'weekly_tasks', 'r:true:false:p:heap'),
    ('relation', 'weeks', 'r:true:false:p:heap'),
    ('trigger', 'assignments.immutable_assignment', '{"args": "", "type": 27, "columns": "", "enabled": "O", "deferred": false, "function": "piketopt.immutable_record()", "condition": null, "new_table": null, "old_table": null, "constraint": null, "deferrable": false, "constraint_table": null}'),
    ('trigger', 'audit_logs.immutable_audit', '{"args": "", "type": 27, "columns": "", "enabled": "O", "deferred": false, "function": "piketopt.immutable_record()", "condition": null, "new_table": null, "old_table": null, "constraint": null, "deferrable": false, "constraint_table": null}'),
    ('trigger', 'commitments.commitment_guard', '{"args": "", "type": 23, "columns": "", "enabled": "O", "deferred": false, "function": "piketopt.guard_commitment()", "condition": null, "new_table": null, "old_table": null, "constraint": null, "deferrable": false, "constraint_table": null}'),
    ('trigger', 'execution_events.immutable_execution', '{"args": "", "type": 27, "columns": "", "enabled": "O", "deferred": false, "function": "piketopt.immutable_record()", "condition": null, "new_table": null, "old_table": null, "constraint": null, "deferrable": false, "constraint_table": null}'),
    ('trigger', 'schedule_versions.immutable_version', '{"args": "", "type": 27, "columns": "", "enabled": "O", "deferred": false, "function": "piketopt.immutable_record()", "condition": null, "new_table": null, "old_table": null, "constraint": null, "deferrable": false, "constraint_table": null}')
), actual AS (
WITH rel AS (
    SELECT c.* FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
    WHERE n.nspname='piketopt' AND c.relkind IN ('r','p','S','v','m','f')
)
SELECT 'relation' AS kind, relname::text AS name,
       relkind::text || ':' || relrowsecurity || ':' || relforcerowsecurity
       || ':' || relpersistence::text || ':' || coalesce(am.amname,'') AS definition
FROM rel LEFT JOIN pg_am am ON am.oid=rel.relam
UNION ALL
SELECT 'column', r.relname || '.' || a.attname,
       jsonb_build_object('position',a.attnum,'type',format_type(a.atttypid,a.atttypmod),
          'not_null',a.attnotnull,'identity',a.attidentity,'generated',a.attgenerated,
          'default',pg_get_expr(d.adbin,d.adrelid),'type_default_collation',a.attcollation=t.typcollation,
          'collation',CASE WHEN a.attcollation<>t.typcollation THEN a.attcollation::regcollation::text END)::text
FROM rel r JOIN pg_attribute a ON a.attrelid=r.oid AND a.attnum>0 AND NOT a.attisdropped
JOIN pg_type t ON t.oid=a.atttypid
LEFT JOIN pg_attrdef d ON d.adrelid=r.oid AND d.adnum=a.attnum
UNION ALL
SELECT 'constraint', r.relname || '.' || c.conname,
       jsonb_build_object('type',c.contype,'columns',c.conkey,
          'foreign_table',CASE WHEN c.confrelid<>0 THEN c.confrelid::regclass::text END,
          'foreign_columns',c.confkey,'match',c.confmatchtype,'update',c.confupdtype,'delete',c.confdeltype,
          'delete_columns',c.confdelsetcols,'deferrable',c.condeferrable,'deferred',c.condeferred,
          'validated',c.convalidated,'no_inherit',c.connoinherit,'local',c.conislocal,
          'check',pg_get_expr(c.conbin,c.conrelid),
          'other',CASE WHEN c.contype NOT IN ('p','f','u','c') THEN pg_get_constraintdef(c.oid) END)::text
FROM rel r JOIN pg_constraint c ON c.conrelid=r.oid
UNION ALL
SELECT 'index', c.relname,
       jsonb_build_object('table',r.relname,'method',am.amname,'valid',i.indisvalid,'ready',i.indisready,
          'live',i.indislive,'primary',i.indisprimary,'unique',i.indisunique,
          'nulls_not_distinct',i.indnullsnotdistinct,'immediate',i.indimmediate,'exclusion',i.indisexclusion,
          'key_count',i.indnkeyatts,'column_count',i.indnatts,'columns',i.indkey::text,'options',i.indoption::text,
          'opclasses',ARRAY(SELECT format('%I.%I',ns.nspname,oc.opcname)
              FROM unnest(i.indclass) WITH ORDINALITY AS keys(oid,position)
              JOIN pg_opclass oc ON oc.oid=keys.oid JOIN pg_namespace ns ON ns.oid=oc.opcnamespace
              ORDER BY keys.position),
          'collations',ARRAY(SELECT CASE WHEN col.oid<>0 THEN col.oid::regcollation::text END
              FROM unnest(i.indcollation) WITH ORDINALITY AS col(oid,position) ORDER BY col.position),
          'expression',pg_get_expr(i.indexprs,i.indrelid),'predicate',pg_get_expr(i.indpred,i.indrelid))::text
FROM rel r JOIN pg_index i ON i.indrelid=r.oid JOIN pg_class c ON c.oid=i.indexrelid
JOIN pg_am am ON am.oid=c.relam
UNION ALL
SELECT 'trigger',r.relname || '.' || t.tgname,
       jsonb_build_object('type',t.tgtype,'enabled',t.tgenabled,'function',t.tgfoid::regprocedure::text,
          'constraint',con.conname,'constraint_table',
          CASE WHEN t.tgconstrrelid<>0 THEN t.tgconstrrelid::regclass::text END,
          'deferrable',t.tgdeferrable,'deferred',t.tginitdeferred,'columns',t.tgattr::text,
          'args',encode(t.tgargs,'hex'),'old_table',t.tgoldtable,'new_table',t.tgnewtable,
          'condition',CASE WHEN t.tgqual IS NOT NULL THEN pg_get_triggerdef(t.oid) END)::text
FROM rel r JOIN pg_trigger t ON t.tgrelid=r.oid AND NOT t.tgisinternal
LEFT JOIN pg_constraint con ON con.oid=t.tgconstraint
UNION ALL
SELECT 'function',p.oid::regprocedure::text,
       jsonb_build_object('return_type',p.prorettype::regtype::text,'set_return',p.proretset,
          'lang',l.lanname,'kind',p.prokind,'body',CASE WHEN l.lanname='plpgsql' AND p.pronargs=0 AND p.proname IN ('guard_commitment', 'immutable_record')
               THEN replace(p.prosrc,chr(13) || chr(10),chr(10)) ELSE p.prosrc END,'config',p.proconfig,'volatility',p.provolatile,
          'security_definer',p.prosecdef,'strict',p.proisstrict,'leakproof',p.proleakproof,
          'parallel',p.proparallel,'arg_names',p.proargnames,'arg_modes',p.proargmodes,
          'args',pg_get_function_arguments(p.oid),'sql_body',CASE WHEN p.prosqlbody IS NOT NULL
               THEN pg_get_functiondef(p.oid) END)::text
FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace JOIN pg_language l ON l.oid=p.prolang
WHERE n.nspname='piketopt' AND p.prokind IN ('f','p')
UNION ALL
SELECT 'policy',r.relname || '.' || p.polname,'' FROM rel r JOIN pg_policy p ON p.polrelid=r.oid
),
differences AS ((SELECT * FROM expected EXCEPT ALL SELECT * FROM actual)
    UNION ALL
    (SELECT * FROM actual EXCEPT ALL SELECT * FROM expected)),
security_issues AS (WITH objects AS (SELECT 'SCHEMA' AS kind, format('%I',n.nspname) AS name,
       n.nspowner AS owner, n.oid, 0::smallint AS column_number, NULL::name AS column_name,
       coalesce(n.nspacl,acldefault('n',n.nspowner)) AS acl
FROM pg_namespace n WHERE n.nspname IN ('piketopt','piketopt_meta')
UNION ALL
SELECT CASE WHEN c.relkind='S' THEN 'SEQUENCE' ELSE 'TABLE' END,
       format('%I.%I',n.nspname,c.relname),c.relowner,c.oid,0::smallint,NULL::name,
       coalesce(c.relacl,acldefault(CASE WHEN c.relkind='S' THEN 's'::"char" ELSE 'r'::"char" END,c.relowner))
FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
WHERE n.nspname IN ('piketopt','piketopt_meta') AND c.relkind IN ('r','p','S','v','m','f')
UNION ALL
SELECT 'COLUMN',format('%I.%I',n.nspname,c.relname),c.relowner,c.oid,a.attnum,a.attname,a.attacl
FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
JOIN pg_attribute a ON a.attrelid=c.oid AND a.attnum>0 AND NOT a.attisdropped AND a.attacl IS NOT NULL
WHERE n.nspname IN ('piketopt','piketopt_meta') AND c.relkind IN ('r','p','v','m','f')
UNION ALL
SELECT CASE WHEN p.prokind='p' THEN 'PROCEDURE' ELSE 'FUNCTION' END, p.oid::regprocedure::text,
       p.proowner,p.oid,0::smallint,NULL::name,coalesce(p.proacl,acldefault('f',p.proowner))
FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
WHERE n.nspname IN ('piketopt','piketopt_meta') AND p.prokind IN ('f','p')),
grants AS (SELECT o.kind,o.name,o.column_name,a.grantee,a.privilege_type,a.is_grantable
FROM objects o CROSS JOIN LATERAL aclexplode(o.acl) a WHERE a.grantee<>o.owner),
client_roles AS (
    SELECT oid,rolname FROM pg_roles WHERE rolname IN ('anon','authenticated','service_role')
),
client_principals AS (
    SELECT client.rolname AS client,principal.rolname AS principal,principal.oid
    FROM client_roles client JOIN pg_roles principal ON
        client.oid=principal.oid OR pg_has_role(client.oid,principal.oid,'SET')
), effective AS (
    SELECT o.kind,o.name,p.client,p.principal,priv.name AS privilege
    FROM objects o CROSS JOIN client_principals p
    CROSS JOIN LATERAL unnest(CASE o.kind
        WHEN 'SCHEMA' THEN ARRAY['USAGE','CREATE']
        WHEN 'TABLE' THEN ARRAY['SELECT','INSERT','UPDATE','DELETE','TRUNCATE','REFERENCES','TRIGGER',
            'COLUMN SELECT','COLUMN INSERT','COLUMN UPDATE','COLUMN REFERENCES'] ||
            CASE WHEN current_setting('server_version_num')::int>=170000 THEN ARRAY['MAINTAIN'] ELSE ARRAY[]::text[] END
        WHEN 'SEQUENCE' THEN ARRAY['USAGE','SELECT','UPDATE']
        WHEN 'FUNCTION' THEN ARRAY['EXECUTE']
        WHEN 'PROCEDURE' THEN ARRAY['EXECUTE']
        ELSE ARRAY[]::text[] END) priv(name)
    WHERE CASE
        WHEN o.kind='SCHEMA' THEN has_schema_privilege(p.oid,o.oid,priv.name)
        WHEN o.kind='TABLE' AND priv.name LIKE 'COLUMN %'
            THEN has_any_column_privilege(p.oid,o.oid,split_part(priv.name,' ',2))
        WHEN o.kind='TABLE' THEN has_table_privilege(p.oid,o.oid,priv.name)
        WHEN o.kind='SEQUENCE' THEN has_sequence_privilege(p.oid,o.oid,priv.name)
        ELSE has_function_privilege(p.oid,o.oid,priv.name)
    END
)
SELECT 'non_owner_acl' AS kind, concat_ws(' ',g.kind,g.name,g.column_name) AS name,
       'none' AS expected, format('%s %s%s',CASE WHEN g.grantee=0 THEN 'PUBLIC' ELSE r.rolname END,
           g.privilege_type,CASE WHEN g.is_grantable THEN ' WITH GRANT OPTION' ELSE '' END) AS actual
FROM grants g LEFT JOIN pg_roles r ON r.oid=g.grantee
UNION ALL
SELECT 'client_privilege',e.kind || ' ' || e.name,'none',
       format('%s %s via %s',e.client,e.privilege,e.principal) FROM effective e
UNION ALL
SELECT 'object_owner',o.kind || ' ' || o.name,pg_get_userbyid(app.nspowner)::text,pg_get_userbyid(o.owner)::text
FROM objects o JOIN pg_namespace app ON app.nspname='piketopt'
WHERE o.kind<>'COLUMN' AND o.owner<>app.nspowner
UNION ALL
SELECT 'client_owner_membership',o.kind || ' ' || o.name,'none',r.rolname::text
FROM objects o CROSS JOIN client_roles r
WHERE o.kind<>'COLUMN'
AND (pg_has_role(r.oid,o.owner,'USAGE') OR pg_has_role(r.oid,o.owner,'SET')))
SELECT 'v2',CASE WHEN actual=expected THEN 'PASS' ELSE 'STOP' END,check_name,'',expected,actual
FROM (SELECT 'catalog_' || kinds.kind AS check_name, count(d.kind)::text AS actual, '0' AS expected
FROM (SELECT DISTINCT kind FROM expected UNION SELECT kind FROM actual) kinds
LEFT JOIN differences d ON d.kind=kinds.kind GROUP BY kinds.kind
UNION ALL SELECT 'application_tables',count(*)::text,'23' FROM actual
    WHERE kind='relation' AND definition LIKE 'r:%'
UNION ALL SELECT 'user_triggers',count(*)::text,'5' FROM actual WHERE kind='trigger'
UNION ALL SELECT 'private_grant_violations',(SELECT count(*) FROM security_issues)::text,'0') summary
UNION ALL
SELECT 'v2_detail','STOP',kind,name,expected,actual FROM (
    SELECT coalesce(e.kind,a.kind) AS kind,coalesce(e.name,a.name) AS name,
       e.definition AS expected,a.definition AS actual
FROM expected e FULL JOIN actual a USING (kind,name)
WHERE e.definition IS DISTINCT FROM a.definition
    UNION ALL SELECT * FROM security_issues
    UNION ALL SELECT 'installer_schema_owner' AS kind,nspname::text AS name,
       current_user::text AS expected,pg_get_userbyid(nspowner)::text AS actual
FROM pg_namespace WHERE nspname IN ('piketopt','piketopt_meta')
AND pg_get_userbyid(nspowner)<>current_user
) details
        ) AS item(stage,status,check_name,object_name,expected,actual);
        RAISE SQLSTATE 'P6301' USING MESSAGE='PIKETOPT_REHEARSAL_ROLLBACK';
    EXCEPTION WHEN SQLSTATE 'P6301' THEN
        IF SQLERRM <> 'PIKETOPT_REHEARSAL_ROLLBACK' OR corrected_report IS NULL THEN
            RAISE;
        END IF;
    END;

    IF pg_catalog.to_regnamespace('piketopt') IS NOT NULL OR pg_catalog.to_regnamespace('piketopt_meta') IS NOT NULL THEN
        RAISE EXCEPTION 'STOP: rehearsal rollback did not restore the fresh schema state';
    END IF;
    complete_report := original_context || legacy_report || corrected_report;
    v2_passed := EXISTS (
        SELECT 1 FROM jsonb_array_elements(corrected_report) item WHERE item->>'stage'='v2'
    ) AND NOT EXISTS (
        SELECT 1 FROM jsonb_array_elements(corrected_report) item WHERE item->>'status'<>'PASS'
    );

    SELECT count(*) INTO matching_rows
    FROM jsonb_array_elements(complete_report) item
    WHERE report_stage IS NULL OR item->>'stage'=report_stage;
    SELECT coalesce(jsonb_agg(item ORDER BY item->>'stage',item->>'status',item->>'check_name',
                                     item->>'object_name',item->>'actual',item->>'expected'),'[]'::jsonb)
    INTO page FROM (
        SELECT item FROM jsonb_array_elements(complete_report) item
        WHERE report_stage IS NULL OR item->>'stage'=report_stage
        ORDER BY item->>'stage',item->>'status',item->>'check_name',item->>'object_name',item->>'actual',item->>'expected'
        LIMIT page_size OFFSET page_offset
    ) items;
    payload := jsonb_build_object('version','2.0.2','rollback_verified',true,'v2_passed',v2_passed,
        'report_stage',report_stage,'page_offset',page_offset,'matching_rows',matching_rows,
        'returned_rows',jsonb_array_length(page),'rows',page);

    -- Return via the Dashboard error message; it does not need to surface NOTICE or a result grid.
    -- This final uncaught diagnostic signal also aborts the enclosing statement.
    RAISE SQLSTATE 'P6302' USING MESSAGE='PIKETOPT_DIAGNOSTIC_COMPLETE ' || payload::text;
END $piketopt_diagnostics$;
