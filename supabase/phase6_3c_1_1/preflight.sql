-- Execute as the operator against the explicitly approved database. No changes.
BEGIN READ ONLY;
SET LOCAL search_path=piketopt,pg_catalog;
SELECT name FROM piketopt_meta.migrations ORDER BY name;
SELECT s.synthetic AS synthetic_semester, d.semester_id,d.week,d.slot_id,d.workers,
       count(sch.id) FILTER (WHERE sch.published) AS published_regular,
       count(sch.id) FILTER (WHERE NOT sch.published) AS unpublished_regular
FROM regular_demand d JOIN semesters s ON s.id=d.semester_id
LEFT JOIN schedules sch ON sch.semester_id=d.semester_id AND sch.week=d.week AND sch.kind='REGULER'
WHERE d.workers>2
GROUP BY s.synthetic,d.semester_id,d.week,d.slot_id,d.workers
ORDER BY d.semester_id,d.week,d.slot_id;
SELECT semester_id,status,count(*) FROM commitments GROUP BY semester_id,status ORDER BY 1,2;
SELECT semester_id,week,kind,published,count(*) FROM schedules GROUP BY 1,2,3,4 ORDER BY 1,2,3,4;
ROLLBACK;
