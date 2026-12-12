BEGIN READ ONLY;
SET LOCAL search_path = pg_catalog;
SET LOCAL timezone = 'UTC';
SET LOCAL datestyle = 'ISO, YMD';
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
SELECT check_name, CASE WHEN actual=expected THEN 'PASS' ELSE 'STOP' END AS status, actual, expected
FROM (
(WITH expected(kind,name,definition) AS (VALUES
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
) AS exposed)::text,'0')
UNION ALL SELECT 'application_ledger',current_setting('piketopt.manual_ledger_status'),'ok'
UNION ALL SELECT 'cli_version_collision_or_invalid',current_setting('piketopt.manual_cli_count'),'0'
UNION ALL
SELECT 'complexes' AS check_name, (SELECT count(*) FROM piketopt.complexes)::text AS actual, '5' AS expected
UNION ALL
SELECT 'complexes_row_checksum' AS check_name, (SELECT md5(coalesce(string_agg(encoded, E'\n' ORDER BY encoded COLLATE "C"), ''))
            FROM (SELECT to_jsonb(row)::text AS encoded FROM piketopt.complexes AS row) snapshot)::text AS actual, '6f8840e05b617b83c1893ce9a26b6816' AS expected
UNION ALL
SELECT 'students' AS check_name, (SELECT count(*) FROM piketopt.students)::text AS actual, '98' AS expected
UNION ALL
SELECT 'students_row_checksum' AS check_name, (SELECT md5(coalesce(string_agg(encoded, E'\n' ORDER BY encoded COLLATE "C"), ''))
            FROM (SELECT to_jsonb(row)::text AS encoded FROM piketopt.students AS row) snapshot)::text AS actual, '84be2346a1dbe02057e5e4b23f3ecb10' AS expected
UNION ALL
SELECT 'semesters' AS check_name, (SELECT count(*) FROM piketopt.semesters)::text AS actual, '1' AS expected
UNION ALL
SELECT 'semesters_row_checksum' AS check_name, (SELECT md5(coalesce(string_agg(encoded, E'\n' ORDER BY encoded COLLATE "C"), ''))
            FROM (SELECT to_jsonb(row)::text AS encoded FROM piketopt.semesters AS row) snapshot)::text AS actual, 'c7c3a7d69509fc308537da2d7e4d363c' AS expected
UNION ALL
SELECT 'memberships' AS check_name, (SELECT count(*) FROM piketopt.memberships)::text AS actual, '98' AS expected
UNION ALL
SELECT 'memberships_row_checksum' AS check_name, (SELECT md5(coalesce(string_agg(encoded, E'\n' ORDER BY encoded COLLATE "C"), ''))
            FROM (SELECT to_jsonb(row)::text AS encoded FROM piketopt.memberships AS row) snapshot)::text AS actual, '303efa6cc80169362f43dd0186307e6b' AS expected
UNION ALL
SELECT 'slots' AS check_name, (SELECT count(*) FROM piketopt.slots)::text AS actual, '24' AS expected
UNION ALL
SELECT 'slots_row_checksum' AS check_name, (SELECT md5(coalesce(string_agg(encoded, E'\n' ORDER BY encoded COLLATE "C"), ''))
            FROM (SELECT to_jsonb(row)::text AS encoded FROM piketopt.slots AS row) snapshot)::text AS actual, 'f3cd0be10beca4523a640c4ba57f4da5' AS expected
UNION ALL
SELECT 'tasks' AS check_name, (SELECT count(*) FROM piketopt.tasks)::text AS actual, '44' AS expected
UNION ALL
SELECT 'tasks_row_checksum' AS check_name, (SELECT md5(coalesce(string_agg(encoded, E'\n' ORDER BY encoded COLLATE "C"), ''))
            FROM (SELECT to_jsonb(row)::text AS encoded FROM piketopt.tasks AS row) snapshot)::text AS actual, '5fa06655e17089526a73b81e6e609799' AS expected
UNION ALL
SELECT 'commitments' AS check_name, (SELECT count(*) FROM piketopt.commitments)::text AS actual, '98' AS expected
UNION ALL
SELECT 'commitments_row_checksum' AS check_name, (SELECT md5(coalesce(string_agg(encoded, E'\n' ORDER BY encoded COLLATE "C"), ''))
            FROM (SELECT to_jsonb(row)::text AS encoded FROM piketopt.commitments AS row) snapshot)::text AS actual, '61b5196d7c71e5421325a0796e75afa6' AS expected
UNION ALL
SELECT 'weeks' AS check_name, (SELECT count(*) FROM piketopt.weeks)::text AS actual, '1' AS expected
UNION ALL
SELECT 'weeks_row_checksum' AS check_name, (SELECT md5(coalesce(string_agg(encoded, E'\n' ORDER BY encoded COLLATE "C"), ''))
            FROM (SELECT to_jsonb(row)::text AS encoded FROM piketopt.weeks AS row) snapshot)::text AS actual, '240520753bb2936d1c624081423cb917' AS expected
UNION ALL
SELECT 'availability' AS check_name, (SELECT count(*) FROM piketopt.availability)::text AS actual, '2352' AS expected
UNION ALL
SELECT 'availability_row_checksum' AS check_name, (SELECT md5(coalesce(string_agg(encoded, E'\n' ORDER BY encoded COLLATE "C"), ''))
            FROM (SELECT to_jsonb(row)::text AS encoded FROM piketopt.availability AS row) snapshot)::text AS actual, '08817da029392f0c5c822bd9a7611460' AS expected
UNION ALL
SELECT 'regular_demand' AS check_name, (SELECT count(*) FROM piketopt.regular_demand)::text AS actual, '24' AS expected
UNION ALL
SELECT 'regular_demand_row_checksum' AS check_name, (SELECT md5(coalesce(string_agg(encoded, E'\n' ORDER BY encoded COLLATE "C"), ''))
            FROM (SELECT to_jsonb(row)::text AS encoded FROM piketopt.regular_demand AS row) snapshot)::text AS actual, '8959dfdbdfe9925d18ca8e0d4c24f291' AS expected
UNION ALL
SELECT 'roan_participants' AS check_name, (SELECT count(*) FROM piketopt.roan_participants)::text AS actual, '98' AS expected
UNION ALL
SELECT 'roan_participants_row_checksum' AS check_name, (SELECT md5(coalesce(string_agg(encoded, E'\n' ORDER BY encoded COLLATE "C"), ''))
            FROM (SELECT to_jsonb(row)::text AS encoded FROM piketopt.roan_participants AS row) snapshot)::text AS actual, '1d95aca391ec6c02f3b9d441143d564a' AS expected
UNION ALL
SELECT 'weekly_tasks' AS check_name, (SELECT count(*) FROM piketopt.weekly_tasks)::text AS actual, '44' AS expected
UNION ALL
SELECT 'weekly_tasks_row_checksum' AS check_name, (SELECT md5(coalesce(string_agg(encoded, E'\n' ORDER BY encoded COLLATE "C"), ''))
            FROM (SELECT to_jsonb(row)::text AS encoded FROM piketopt.weekly_tasks AS row) snapshot)::text AS actual, '142f4ba160e2af5c2542c19dbd45c2ee' AS expected
UNION ALL
SELECT 'merges' AS check_name, (SELECT count(*) FROM piketopt.merges)::text AS actual, '0' AS expected
UNION ALL
SELECT 'merges_row_checksum' AS check_name, (SELECT md5(coalesce(string_agg(encoded, E'\n' ORDER BY encoded COLLATE "C"), ''))
            FROM (SELECT to_jsonb(row)::text AS encoded FROM piketopt.merges AS row) snapshot)::text AS actual, 'd41d8cd98f00b204e9800998ecf8427e' AS expected
UNION ALL
SELECT 'execution_events' AS check_name, (SELECT count(*) FROM piketopt.execution_events)::text AS actual, '583' AS expected
UNION ALL
SELECT 'execution_events_row_checksum' AS check_name, (SELECT md5(coalesce(string_agg(encoded, E'\n' ORDER BY encoded COLLATE "C"), ''))
            FROM (SELECT to_jsonb(row)::text AS encoded FROM piketopt.execution_events AS row) snapshot)::text AS actual, '6989ddc2ff1d3264c174a808fcd3d777' AS expected
UNION ALL
SELECT 'active_synthetic_semester' AS check_name, (SELECT count(*) FROM piketopt.semesters
            WHERE id='2026-GENAP' AND active AND synthetic)::text AS actual, '1' AS expected
UNION ALL
SELECT 'approved_commitments' AS check_name, (SELECT count(*) FROM piketopt.commitments WHERE status='APPROVED')::text AS actual, '98' AS expected
UNION ALL
SELECT 'approved_slot_overflows' AS check_name, (SELECT count(*) FROM (
            SELECT c.slot_id FROM piketopt.commitments c
            WHERE c.status='APPROVED' GROUP BY c.slot_id
            HAVING count(*) > 5) violations)::text AS actual, '0' AS expected
UNION ALL
SELECT 'availability_out_of_scope' AS check_name, (SELECT count(*) FROM piketopt.availability WHERE semester_id<>'2026-GENAP' OR week<>5)::text AS actual, '0' AS expected
UNION ALL
SELECT 'commitments_out_of_scope' AS check_name, (SELECT count(*) FROM piketopt.commitments WHERE semester_id<>'2026-GENAP')::text AS actual, '0' AS expected
UNION ALL
SELECT 'complex_distribution' AS check_name, (SELECT string_agg(complex_id || '=' || n, ', ' ORDER BY complex_id COLLATE "C")
            FROM (SELECT complex_id,count(*) n FROM piketopt.students GROUP BY complex_id) s)::text AS actual, 'AB Atas=24, AB Bawah=17, DS Atas=26, DS Bawah=14, NI=17' AS expected
UNION ALL
SELECT 'history_by_week' AS check_name, (SELECT string_agg(week || '=' || n, ', ' ORDER BY week)
            FROM (SELECT payload->>'minggu' AS week,count(*) n FROM piketopt.execution_events GROUP BY 1) h)::text AS actual, '1=146, 2=146, 3=146, 4=145' AS expected
UNION ALL
SELECT 'largest_approved_commitment_slot' AS check_name, (SELECT max(n) FROM (
            SELECT count(*) n FROM piketopt.commitments WHERE status='APPROVED' GROUP BY slot_id) slots)::text AS actual, '5' AS expected
UNION ALL
SELECT 'memberships_out_of_scope' AS check_name, (SELECT count(*) FROM piketopt.memberships WHERE semester_id<>'2026-GENAP')::text AS actual, '0' AS expected
UNION ALL
SELECT 'memberships_without_active_approved_commitment' AS check_name, (SELECT count(*) FROM piketopt.memberships m
            WHERE NOT m.active OR NOT EXISTS (SELECT 1 FROM piketopt.commitments c WHERE
                c.semester_id=m.semester_id AND c.student_id=m.student_id AND c.status='APPROVED'))::text AS actual, '0' AS expected
UNION ALL
SELECT 'merges_out_of_scope' AS check_name, (SELECT count(*) FROM piketopt.merges WHERE semester_id<>'2026-GENAP' OR week<>5)::text AS actual, '0' AS expected
UNION ALL
SELECT 'non_synthetic_or_inactive_students' AS check_name, (SELECT count(*) FROM piketopt.students WHERE NOT synthetic OR NOT active)::text AS actual, '0' AS expected
UNION ALL
SELECT 'non_synthetic_semesters' AS check_name, (SELECT count(*) FROM piketopt.semesters WHERE NOT synthetic)::text AS actual, '0' AS expected
UNION ALL
SELECT 'regular_demand_out_of_scope' AS check_name, (SELECT count(*) FROM piketopt.regular_demand WHERE semester_id<>'2026-GENAP' OR week<>5)::text AS actual, '0' AS expected
UNION ALL
SELECT 'regular_demand_workers' AS check_name, (SELECT sum(workers) FROM piketopt.regular_demand)::text AS actual, '46' AS expected
UNION ALL
SELECT 'roan_capacity' AS check_name, (SELECT sum(capacity) FROM piketopt.weekly_tasks)::text AS actual, '98' AS expected
UNION ALL
SELECT 'roan_capacity_by_status' AS check_name, (SELECT string_agg(status || '=' || capacity, ', ' ORDER BY status COLLATE "C")
            FROM (SELECT status,sum(capacity) capacity FROM piketopt.weekly_tasks GROUP BY status) counts)::text AS actual, 'AKTIF=98' AS expected
UNION ALL
SELECT 'roan_participants_out_of_scope' AS check_name, (SELECT count(*) FROM piketopt.roan_participants WHERE semester_id<>'2026-GENAP' OR week<>5)::text AS actual, '0' AS expected
UNION ALL
SELECT 'roan_participation_by_status' AS check_name, (SELECT string_agg(status || '=' || n, ', ' ORDER BY status COLLATE "C")
            FROM (SELECT status,count(*) n FROM piketopt.roan_participants GROUP BY status) counts)::text AS actual, 'TERSEDIA=98' AS expected
UNION ALL
SELECT 'unexpected_execution' AS check_name, (SELECT count(*) FROM piketopt.execution_events WHERE semester_id<>'2026-GENAP'
            OR NOT historical_import OR NOT terminal OR schedule_id IS NOT NULL OR version_id IS NOT NULL
            OR event_id NOT LIKE 'DEMO:%' OR (payload->>'minggu')::int NOT BETWEEN 1 AND 4
            OR payload->>'minggu' IS NULL OR payload->>'sumber_pelaksanaan' IS DISTINCT FROM 'IMPOR_SINTETIS')::text AS actual, '0' AS expected
UNION ALL
SELECT 'unseeded_assignments' AS check_name, (SELECT count(*) FROM piketopt.assignments)::text AS actual, '0' AS expected
UNION ALL
SELECT 'unseeded_audit_logs' AS check_name, (SELECT count(*) FROM piketopt.audit_logs)::text AS actual, '0' AS expected
UNION ALL
SELECT 'unseeded_fitness_history' AS check_name, (SELECT count(*) FROM piketopt.fitness_history)::text AS actual, '0' AS expected
UNION ALL
SELECT 'unseeded_leaves' AS check_name, (SELECT count(*) FROM piketopt.leaves)::text AS actual, '0' AS expected
UNION ALL
SELECT 'unseeded_optimization_runs' AS check_name, (SELECT count(*) FROM piketopt.optimization_runs)::text AS actual, '0' AS expected
UNION ALL
SELECT 'unseeded_repair_previews' AS check_name, (SELECT count(*) FROM piketopt.repair_previews)::text AS actual, '0' AS expected
UNION ALL
SELECT 'unseeded_schedule_versions' AS check_name, (SELECT count(*) FROM piketopt.schedule_versions)::text AS actual, '0' AS expected
UNION ALL
SELECT 'unseeded_schedules' AS check_name, (SELECT count(*) FROM piketopt.schedules)::text AS actual, '0' AS expected
UNION ALL
SELECT 'weekly_tasks_out_of_scope' AS check_name, (SELECT count(*) FROM piketopt.weekly_tasks WHERE semester_id<>'2026-GENAP' OR week<>5)::text AS actual, '0' AS expected
UNION ALL
SELECT 'weeks_out_of_scope' AS check_name, (SELECT count(*) FROM piketopt.weeks WHERE semester_id<>'2026-GENAP' OR number<>5)::text AS actual, '0' AS expected
UNION ALL
SELECT 'active_synthetic_admin',count(*)::text,'1'
FROM piketopt.profiles p JOIN auth.users u ON u.id=p.subject
WHERE p.role='ADMIN' AND p.active AND p.synthetic AND p.student_id IS NULL
UNION ALL
SELECT 'active_synthetic_student_with_active_commitment',count(*)::text,'1'
FROM piketopt.profiles p JOIN auth.users u ON u.id=p.subject
JOIN piketopt.students s ON s.id=p.student_id
JOIN piketopt.memberships m ON m.student_id=s.id
JOIN piketopt.semesters term ON term.id=m.semester_id
JOIN piketopt.commitments c ON c.semester_id=m.semester_id AND c.student_id=m.student_id
WHERE p.role='STUDENT' AND p.active AND p.synthetic AND s.active AND s.synthetic
  AND term.active AND term.synthetic AND m.active AND c.status='APPROVED'
UNION ALL SELECT 'setup_profiles_total', count(*)::text,'2' FROM piketopt.profiles
) checks ORDER BY check_name;
COMMIT;
