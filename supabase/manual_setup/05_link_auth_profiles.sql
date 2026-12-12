-- Replace the two UUID declarations with IDs copied from Authentication → Users.
-- Keep the file containing actual Auth UUIDs private.
BEGIN;
SET LOCAL search_path = pg_catalog;
LOCK TABLE piketopt.profiles IN SHARE ROW EXCLUSIVE MODE;

DO $link$
DECLARE
    admin_uuid CONSTANT uuid := '00000000-0000-0000-0000-000000000000';
    student_uuid CONSTANT uuid := '00000000-0000-0000-0000-000000000000';
    approved_student CONSTANT text := 'S001';
BEGIN
    IF admin_uuid='00000000-0000-0000-0000-000000000000' OR
       student_uuid='00000000-0000-0000-0000-000000000000' OR admin_uuid=student_uuid THEN
        RAISE EXCEPTION 'STOP: supply two distinct approved Auth UUIDs';
    END IF;

    -- Prevent account deletion between the check and successful commit.
    PERFORM 1 FROM auth.users WHERE id IN (admin_uuid,student_uuid) ORDER BY id FOR KEY SHARE;
    IF (SELECT count(*) FROM auth.users WHERE id IN (admin_uuid,student_uuid)) <> 2 THEN
        RAISE EXCEPTION 'STOP: both UUIDs must exist in auth.users';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM piketopt.students s
        JOIN piketopt.memberships m ON m.student_id=s.id AND m.active
        JOIN piketopt.semesters t ON t.id=m.semester_id AND t.active AND t.synthetic
        JOIN piketopt.commitments c ON c.semester_id=m.semester_id AND c.student_id=m.student_id
        WHERE s.id=approved_student AND s.active AND s.synthetic
          AND t.id='2026-GENAP' AND c.status='APPROVED'
        FOR SHARE OF s,m,t,c
    ) THEN
        RAISE EXCEPTION 'STOP: student lacks an active synthetic membership and approved commitment';
    END IF;

    IF EXISTS (
        SELECT 1 FROM piketopt.profiles p
        WHERE (p.subject=admin_uuid AND NOT
            (p.role='ADMIN' AND p.student_id IS NULL AND p.active AND p.synthetic))
           OR (p.subject=student_uuid AND NOT
            (p.role='STUDENT' AND p.student_id IS NOT DISTINCT FROM approved_student AND p.active AND p.synthetic))
           OR (p.student_id=approved_student AND p.subject<>student_uuid)
    ) THEN
        RAISE EXCEPTION 'STOP: existing application profile conflicts with the approved mapping';
    END IF;

    IF EXISTS (SELECT 1 FROM piketopt.profiles WHERE subject NOT IN (admin_uuid,student_uuid)) THEN
        RAISE EXCEPTION 'STOP: unrelated profiles already exist; review the setup manually';
    END IF;

    INSERT INTO piketopt.profiles(subject,role,student_id,active,synthetic)
    VALUES (admin_uuid,'ADMIN',NULL,true,true),
           (student_uuid,'STUDENT',approved_student,true,true)
    ON CONFLICT (subject) DO NOTHING;
END $link$;

SELECT 'profiles_linked' AS result, 1 AS admin_profiles, 1 AS student_profiles;
COMMIT;
