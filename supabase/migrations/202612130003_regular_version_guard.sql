SET LOCAL search_path=piketopt,pg_catalog;

CREATE FUNCTION guard_regular_version() RETURNS trigger LANGUAGE plpgsql
SET search_path=piketopt,pg_catalog AS $$
BEGIN
    IF EXISTS (SELECT 1 FROM schedules WHERE id=NEW.schedule_id AND kind='REGULER')
       AND EXISTS (
           SELECT 1 FROM jsonb_array_elements(NEW.snapshot->'assignments') AS item
           GROUP BY item->>'key' HAVING count(*)>2
       ) THEN
        RAISE EXCEPTION 'regular version exceeds worker limit' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;

CREATE TRIGGER regular_version_worker_limit BEFORE INSERT ON schedule_versions
FOR EACH ROW EXECUTE FUNCTION guard_regular_version();

REVOKE EXECUTE ON FUNCTION guard_regular_version() FROM PUBLIC;
DO $$
DECLARE client text;
BEGIN
    FOREACH client IN ARRAY ARRAY['anon','authenticated','service_role'] LOOP
        IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname=client) THEN
            EXECUTE format('REVOKE EXECUTE ON FUNCTION piketopt.guard_regular_version() FROM %I',client);
        END IF;
    END LOOP;
END $$;
