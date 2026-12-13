BEGIN READ ONLY;
SET LOCAL search_path=piketopt,pg_catalog;
SELECT name FROM piketopt_meta.migrations
WHERE name IN ('202612120001_backend.sql','202612130001_operational_lifecycle.sql','202612130002_weekly_preparation.sql',
               '202612130003_regular_version_guard.sql','202612130004_temporal_integrity.sql')
ORDER BY name;
SELECT conname,pg_get_constraintdef(oid) AS rule,convalidated
FROM pg_constraint WHERE conrelid='regular_demand'::regclass
  AND conname='regular_demand_operational_maximum';
SELECT c.relname,c.relrowsecurity,
       ARRAY(SELECT r.rolname FROM pg_roles r
         WHERE r.rolname IN ('anon','authenticated','service_role')
         AND (has_table_privilege(r.oid,c.oid,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')
              OR has_schema_privilege(r.oid,c.relnamespace,'USAGE,CREATE'))) AS unexpected_roles
FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
WHERE n.nspname='piketopt'
  AND c.relname IN ('semester_group_capacity','semester_slot_settings','placement_requests')
ORDER BY c.relname;
SELECT tgname,tgenabled FROM pg_trigger
WHERE tgrelid='schedule_versions'::regclass AND tgname='regular_version_worker_limit';
SELECT column_name,data_type
FROM information_schema.columns
WHERE table_schema='piketopt' AND table_name='weeks' AND column_name='historical_roster';
SELECT p.proname,r.rolname,has_function_privilege(r.oid,p.oid,'EXECUTE') AS unexpected_execute
FROM pg_roles r CROSS JOIN pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
WHERE n.nspname='piketopt' AND p.proname IN ('commitment_intervals','commitment_occupancy','guard_commitment')
  AND r.rolname IN ('anon','authenticated','service_role');
ROLLBACK;
