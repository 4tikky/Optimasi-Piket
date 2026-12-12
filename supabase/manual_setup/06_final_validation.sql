BEGIN READ ONLY;
SET LOCAL search_path = pg_catalog;
SET LOCAL quote_all_identifiers = off;
SET LOCAL standard_conforming_strings = on;
SET LOCAL datestyle = 'ISO, YMD';
SET LOCAL timezone = 'UTC';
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
SELECT check_name,
    CASE WHEN actual=expected THEN 'PASS' ELSE 'STOP' END AS status, actual, expected
FROM (
(WITH expected(kind,name,definition) AS (VALUES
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
SELECT 'catalog_' || kinds.kind AS check_name, count(d.kind)::text AS actual, '0' AS expected
FROM (SELECT DISTINCT kind FROM expected UNION SELECT kind FROM actual) kinds
LEFT JOIN differences d ON d.kind=kinds.kind GROUP BY kinds.kind
UNION ALL SELECT 'application_tables',count(*)::text,'23' FROM actual
    WHERE kind='relation' AND definition LIKE 'r:%'
UNION ALL SELECT 'user_triggers',count(*)::text,'5' FROM actual WHERE kind='trigger'
UNION ALL SELECT 'private_grant_violations',(SELECT count(*) FROM security_issues)::text,'0')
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
