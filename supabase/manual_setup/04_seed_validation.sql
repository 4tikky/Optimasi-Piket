BEGIN READ ONLY;
SET LOCAL search_path = pg_catalog;
SET LOCAL timezone = 'UTC';
SET LOCAL datestyle = 'ISO, YMD';
SELECT check_name,
    CASE WHEN actual=expected THEN 'PASS' ELSE 'STOP' END AS status, actual, expected
FROM (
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
) checks ORDER BY check_name;
COMMIT;
