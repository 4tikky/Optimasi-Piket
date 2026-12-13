-- Phase 6.3C.1.2. Execute the whole file once against the selected database.
-- Dashboard fallback. Expected P6312 with the inventory JSON in DETAIL.
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;
SET LOCAL statement_timeout = '20s';
SET LOCAL lock_timeout = '3s';
SET LOCAL search_path = pg_catalog;
DO $preflight$
DECLARE report jsonb;
BEGIN
    SELECT result.piketopt_release_preflight INTO STRICT report
    FROM (
WITH
as_of AS (
    SELECT transaction_timestamp() AS observed_at,
           (transaction_timestamp() AT TIME ZONE 'Asia/Jakarta')::date AS today
),
ledger AS (
    SELECT name FROM piketopt_meta.migrations ORDER BY name
),
term AS (
    SELECT s.id,s.starts,s.ends,s.active,s.synthetic,s.commitment_open,
           to_jsonb(s)->>'archived_at' AS archived_at,
           to_jsonb(s)->>'commitment_opens_at' AS commitment_opens_at,
           to_jsonb(s)->>'commitment_closes_at' AS commitment_closes_at,
           CASE WHEN to_jsonb(s)->>'archived_at' IS NOT NULL THEN 'ARCHIVED'
                WHEN s.ends<t.today THEN 'ENDED' WHEN s.starts>t.today THEN 'UPCOMING'
                WHEN s.active THEN 'ACTIVE' ELSE 'INACTIVE' END AS date_status
    FROM piketopt.semesters s CROSS JOIN as_of t
    ORDER BY s.starts,s.id
),
commitment_counts AS (
    SELECT semester_id,status,count(*) AS records
    FROM piketopt.commitments GROUP BY semester_id,status ORDER BY semester_id,status
),
pending AS (
    SELECT k.id AS commitment_id,k.semester_id,k.slot_id,k.submitted_at,term.date_status
    FROM piketopt.commitments k JOIN term ON term.id=k.semester_id
    WHERE k.status='PENDING' ORDER BY k.semester_id,k.submitted_at,k.id
),
slot_demand AS (
    SELECT d.semester_id,d.week,d.slot_id,d.workers,s.synthetic,s.date_status,
           s.starts+(d.week-1)*7 AS monday,
           EXISTS (SELECT 1 FROM piketopt.schedules q WHERE q.semester_id=d.semester_id
                   AND q.week=d.week AND q.kind='REGULER' AND q.published) AS has_published_regular
    FROM piketopt.regular_demand d JOIN term s ON s.id=d.semester_id
    WHERE d.workers>2 ORDER BY d.semester_id,d.week,d.slot_id
),
latest AS (
    SELECT DISTINCT ON (schedule_id) schedule_id,id,version
    FROM piketopt.schedule_versions ORDER BY schedule_id,version DESC
),
first_assignment AS (
    SELECT a.version_id,min((a.work_date+a.work_time) AT TIME ZONE 'Asia/Jakarta') AS first_task_at
    FROM piketopt.assignments a JOIN latest v ON v.id=a.version_id
    GROUP BY a.version_id
),
schedule_inventory AS (
    SELECT s.id AS schedule_id,s.semester_id,s.week,s.kind,s.published,s.anchor,s.run_id,
           v.version,a.first_task_at,
           CASE WHEN s.published THEN 'PUBLISHED' WHEN s.anchor THEN 'UNPUBLISHED_ANCHOR'
                WHEN a.first_task_at IS NULL THEN 'NO_TASK'
                WHEN a.first_task_at<=t.observed_at THEN 'EXPIRED' ELSE 'FUTURE' END AS schedule_state
    FROM piketopt.schedules s LEFT JOIN latest v ON v.schedule_id=s.id
    LEFT JOIN first_assignment a ON a.version_id=v.id
    CROSS JOIN as_of t ORDER BY s.semester_id,s.week,s.kind,s.id
),
oversized_versions AS (
    SELECT s.id AS schedule_id,s.semester_id,s.week,s.published,v.version,
           position->>'key' AS slot_id,count(*) AS workers
    FROM piketopt.schedules s JOIN piketopt.schedule_versions v ON v.schedule_id=s.id
    CROSS JOIN LATERAL jsonb_array_elements(v.snapshot->'assignments') AS position
    WHERE s.kind='REGULER' GROUP BY s.id,s.semester_id,s.week,s.published,v.version,position->>'key'
    HAVING count(*)>2 ORDER BY s.semester_id,s.week,s.id,v.version,slot_id
),
optimization_inventory AS (
    SELECT r.id AS run_id,r.semester_id,r.week,r.kind,r.status,r.created_at,r.finished_at,
           s.schedule_id,coalesce(s.schedule_state,'NO_SCHEDULE') AS schedule_state
    FROM piketopt.optimization_runs r LEFT JOIN schedule_inventory s ON s.run_id=r.id
    ORDER BY r.created_at,r.id
),
executions AS (
    SELECT semester_id,historical_import,terminal,count(*) AS records
    FROM piketopt.execution_events GROUP BY semester_id,historical_import,terminal
    ORDER BY semester_id,historical_import,terminal
),
namespace AS (
    SELECT oid,nspname,nspowner,nspacl FROM pg_namespace WHERE nspname IN ('piketopt','piketopt_meta')
),
client_roles AS (
    SELECT oid,rolname FROM pg_roles WHERE rolname IN ('anon','authenticated','service_role')
),
schema_acl AS (
    SELECT n.nspname AS schema,
           ARRAY(SELECT privilege_type FROM aclexplode(coalesce(n.nspacl,acldefault('n',n.nspowner)))
                 WHERE grantee=0 ORDER BY privilege_type) AS public_privileges,
           ARRAY(SELECT rolname FROM client_roles WHERE has_schema_privilege(oid,n.oid,'USAGE,CREATE')
                 ORDER BY rolname) AS effective_client_roles
    FROM namespace n ORDER BY n.nspname
),
table_acl AS (
    SELECT n.nspname AS schema,c.relname AS relation,c.relrowsecurity AS rls,c.relforcerowsecurity AS force_rls,
           ARRAY(SELECT privilege_type FROM aclexplode(coalesce(c.relacl,acldefault('r',c.relowner)))
                 WHERE grantee=0 ORDER BY privilege_type) AS public_privileges,
           ARRAY(SELECT rolname FROM client_roles
                 WHERE has_table_privilege(oid,c.oid,'SELECT,INSERT,UPDATE,DELETE,TRUNCATE,REFERENCES,TRIGGER')
                    OR has_any_column_privilege(oid,c.oid,'SELECT,INSERT,UPDATE,REFERENCES')
                 ORDER BY rolname) AS effective_client_roles
    FROM pg_class c JOIN namespace n ON n.oid=c.relnamespace
    WHERE c.relkind IN ('r','p') ORDER BY n.nspname,c.relname
),
other_acl AS (
    SELECT n.nspname AS schema,c.relname AS object_name,'SEQUENCE' AS kind,
           ARRAY(SELECT privilege_type FROM aclexplode(coalesce(c.relacl,acldefault('s',c.relowner)))
                 WHERE grantee=0 ORDER BY privilege_type) AS public_privileges,
           ARRAY(SELECT rolname FROM client_roles WHERE has_sequence_privilege(oid,c.oid,'USAGE,SELECT,UPDATE')
                 ORDER BY rolname) AS effective_client_roles
    FROM pg_class c JOIN namespace n ON n.oid=c.relnamespace WHERE c.relkind='S'
    UNION ALL
    SELECT n.nspname,p.proname,'FUNCTION',
           ARRAY(SELECT privilege_type FROM aclexplode(coalesce(p.proacl,acldefault('f',p.proowner)))
                 WHERE grantee=0 ORDER BY privilege_type),
           ARRAY(SELECT rolname FROM client_roles WHERE has_function_privilege(oid,p.oid,'EXECUTE') ORDER BY rolname)
    FROM pg_proc p JOIN namespace n ON n.oid=p.pronamespace ORDER BY 1,2,3
)
SELECT jsonb_build_object(
  'format_version','6.3C.1.2',
  'observed_at',(SELECT observed_at FROM as_of),
  'server_version',current_setting('server_version'),
  'transaction_read_only',current_setting('transaction_read_only'),
  'transaction_isolation',current_setting('transaction_isolation'),
  'migration_ledger',(SELECT coalesce(jsonb_agg(name),'[]') FROM ledger),
  'semesters',(SELECT coalesce(jsonb_agg(to_jsonb(x)),'[]') FROM term x),
  'commitment_status_counts',(SELECT coalesce(jsonb_agg(to_jsonb(x)),'[]') FROM commitment_counts x),
  'legacy_pending',(SELECT coalesce(jsonb_agg(to_jsonb(x)),'[]') FROM pending x),
  'regular_demand_over_two',(SELECT coalesce(jsonb_agg(to_jsonb(x)),'[]') FROM slot_demand x),
  'schedules',(SELECT coalesce(jsonb_agg(to_jsonb(x)),'[]') FROM schedule_inventory x),
  'regular_versions_over_two',(SELECT coalesce(jsonb_agg(to_jsonb(x)),'[]') FROM oversized_versions x),
  'optimization_runs',(SELECT coalesce(jsonb_agg(to_jsonb(x)),'[]') FROM optimization_inventory x),
  'execution_counts',(SELECT coalesce(jsonb_agg(to_jsonb(x)),'[]') FROM executions x),
  'existing_client_roles',(SELECT coalesce(jsonb_agg(rolname ORDER BY rolname),'[]') FROM client_roles),
  'schema_privileges',(SELECT coalesce(jsonb_agg(to_jsonb(x)),'[]') FROM schema_acl x),
  'table_rls_and_privileges',(SELECT coalesce(jsonb_agg(to_jsonb(x)),'[]') FROM table_acl x),
  'function_and_sequence_privileges',(SELECT coalesce(jsonb_agg(to_jsonb(x)),'[]') FROM other_acl x)
) AS piketopt_release_preflight
    ) AS result;
    RAISE EXCEPTION USING ERRCODE='P6312', MESSAGE='PIKETOPT_READ_ONLY_PREFLIGHT_COMPLETE',
        DETAIL=report::text;
END
$preflight$;
ROLLBACK;
