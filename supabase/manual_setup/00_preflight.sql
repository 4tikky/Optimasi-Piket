-- Run this file before making any database changes. Inspect results privately.
BEGIN READ ONLY;
SET LOCAL search_path = pg_catalog;

-- The temporary settings last only until COMMIT. Dynamic reads avoid referencing absent tables.
DO $preflight$
DECLARE
    rel record;
    row_count bigint;
    counts jsonb := '{}';
    cli_version_count bigint;
    application_version_count bigint;
BEGIN
    FOR rel IN SELECT n.nspname,c.relname,c.oid FROM pg_class c
        JOIN pg_namespace n ON n.oid=c.relnamespace
        WHERE c.relkind IN ('r','p') AND (n.nspname='piketopt'
            OR (n.nspname='piketopt_meta' AND c.relname='migrations'))
    LOOP
        IF has_table_privilege(rel.oid,'SELECT') AND NOT row_security_active(rel.oid) THEN
            EXECUTE format('SELECT count(*) FROM %I.%I',rel.nspname,rel.relname) INTO row_count;
            counts := counts || jsonb_build_object(rel.nspname || '.' || rel.relname,row_count);
        END IF;
    END LOOP;

    IF EXISTS (
        SELECT 1 FROM pg_attribute WHERE attrelid=to_regclass('supabase_migrations.schema_migrations')
        AND attname='version' AND NOT attisdropped
        AND has_table_privilege(attrelid,'SELECT') AND NOT row_security_active(attrelid)
    ) THEN
        EXECUTE 'SELECT count(*) FROM supabase_migrations.schema_migrations WHERE version::text=$1'
            INTO cli_version_count USING '202612120001';
    END IF;
    IF EXISTS (
        SELECT 1 FROM pg_attribute WHERE attrelid=to_regclass('piketopt_meta.migrations')
        AND attname='name' AND atttypid='text'::regtype AND NOT attisdropped
        AND has_table_privilege(attrelid,'SELECT') AND NOT row_security_active(attrelid)
    ) THEN
        EXECUTE 'SELECT count(*) FROM piketopt_meta.migrations WHERE name=$1'
            INTO application_version_count USING '202612120001_backend.sql';
    END IF;
    PERFORM set_config('piketopt.preflight_app',coalesce(application_version_count::text,'not_visible'),true);
    PERFORM set_config('piketopt.preflight_counts',counts::text,true);
    PERFORM set_config('piketopt.preflight_cli',coalesce(cli_version_count::text,'not_visible'),true);
END $preflight$;

WITH relevant AS (
    SELECT n.oid,n.nspname FROM pg_namespace n
    WHERE n.nspname IN ('auth','piketopt','piketopt_meta','supabase_migrations')
), relations AS (
    SELECT n.nspname,c.relname,c.oid,c.relrowsecurity,c.relforcerowsecurity
    FROM relevant n JOIN pg_class c ON c.relnamespace=n.oid AND c.relkind IN ('r','p')
    WHERE n.nspname IN ('piketopt','piketopt_meta')
       OR (n.nspname='auth' AND c.relname='users')
       OR (n.nspname='supabase_migrations' AND c.relname='schema_migrations')
), checks AS (
    SELECT 'database' AS check_name, current_database()::text AS detail
    UNION ALL SELECT 'role',current_user::text
    UNION ALL SELECT 'postgresql',current_setting('server_version')
    UNION ALL SELECT 'database_create',has_database_privilege(current_database(),'CREATE')::text
    UNION ALL SELECT 'auth_users',CASE WHEN to_regclass('auth.users') IS NULL THEN 'STOP_MISSING'
        WHEN has_table_privilege(to_regclass('auth.users'),'SELECT') THEN 'PRESENT'
        ELSE 'STOP_NO_READ_ACCESS' END
    UNION ALL SELECT 'ledger/application_expected_filename_matches',current_setting('piketopt.preflight_app')
    UNION ALL SELECT 'ledger/cli_target_version_matches',current_setting('piketopt.preflight_cli')
    UNION ALL SELECT 'schema/' || names.name,CASE WHEN r.oid IS NULL THEN 'ABSENT' ELSE 'PRESENT' END
        FROM (VALUES ('auth'),('piketopt'),('piketopt_meta'),('supabase_migrations')) AS names(name)
        LEFT JOIN relevant r ON r.nspname=names.name
    UNION ALL SELECT 'table/' || nspname || '.' || relname,
        format('rls=%s, force_rls=%s',relrowsecurity,relforcerowsecurity)
        FROM relations
    UNION ALL SELECT 'row_count/' || nspname || '.' || relname,
        coalesce(current_setting('piketopt.preflight_counts')::jsonb->>(nspname || '.' || relname),'NOT_VISIBLE')
        FROM relations WHERE nspname='piketopt' OR (nspname='piketopt_meta' AND relname='migrations')
    UNION ALL SELECT 'schema_grants/' || n.nspname || '/' || r.rolname,
        format('usage=%s, create=%s',has_schema_privilege(r.oid,n.oid,'USAGE'),
               has_schema_privilege(r.oid,n.oid,'CREATE'))
        FROM relevant n CROSS JOIN pg_roles r
        WHERE n.nspname IN ('piketopt','piketopt_meta') AND r.rolname IN ('anon','authenticated','service_role')
    UNION ALL SELECT 'table_grants/' || t.nspname || '.' || t.relname || '/' || r.rolname,
        CASE WHEN has_table_privilege(r.oid,t.oid,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')
               OR has_any_column_privilege(r.oid,t.oid,'SELECT,INSERT,UPDATE,REFERENCES')
            THEN 'GRANTED' ELSE 'NONE' END
        FROM relations t CROSS JOIN pg_roles r
        WHERE t.nspname IN ('piketopt','piketopt_meta') AND r.rolname IN ('anon','authenticated','service_role')
    UNION ALL SELECT 'public_grants/' || n.nspname,
        CASE WHEN EXISTS (SELECT 1 FROM pg_namespace s, LATERAL aclexplode(s.nspacl) a
                          WHERE s.oid=n.oid AND a.grantee=0)
               OR EXISTS (SELECT 1 FROM pg_class c, LATERAL aclexplode(c.relacl) a
                          WHERE c.relnamespace=n.oid AND a.grantee=0)
               OR EXISTS (SELECT 1 FROM pg_class c JOIN pg_attribute p ON p.attrelid=c.oid
                          CROSS JOIN LATERAL aclexplode(p.attacl) a WHERE c.relnamespace=n.oid AND a.grantee=0)
            THEN 'GRANTED' ELSE 'NONE' END
        FROM relevant n WHERE n.nspname IN ('piketopt','piketopt_meta')
    UNION ALL SELECT 'potential_conflict', CASE
        WHEN to_regnamespace('piketopt') IS NOT NULL OR to_regnamespace('piketopt_meta') IS NOT NULL
            THEN 'STOP_EXISTING_PIKETOPT_SCHEMA_OR_LEDGER'
        WHEN NOT has_database_privilege(current_database(),'CREATE') THEN 'STOP_NO_DATABASE_CREATE'
        WHEN to_regclass('auth.users') IS NULL THEN 'STOP_MISSING_AUTH'
        WHEN NOT has_table_privilege(to_regclass('auth.users'),'SELECT') THEN 'STOP_NO_AUTH_READ_ACCESS'
        WHEN to_regnamespace('supabase_migrations') IS NULL THEN 'CLEAR_FRESH_INSTALL'
        WHEN to_regclass('supabase_migrations.schema_migrations') IS NULL OR NOT EXISTS (
            SELECT 1 FROM pg_attribute WHERE attrelid=to_regclass('supabase_migrations.schema_migrations')
            AND attname='version' AND NOT attisdropped
        ) THEN 'STOP_UNRECOGNIZED_CLI_LEDGER'
        WHEN NOT has_table_privilege(to_regclass('supabase_migrations.schema_migrations'),'SELECT')
          OR row_security_active(to_regclass('supabase_migrations.schema_migrations')::oid)
            THEN 'STOP_CLI_LEDGER_NOT_VISIBLE'
        WHEN current_setting('piketopt.preflight_cli') <> '0' THEN 'STOP_CLI_VERSION_ALREADY_PRESENT'
        ELSE 'CLEAR_UNRELATED_CLI_LEDGER' END
)
SELECT check_name,detail FROM checks ORDER BY check_name;
COMMIT;
