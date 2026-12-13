SET LOCAL search_path=piketopt,pg_catalog;

ALTER TABLE weeks ADD COLUMN attendance_confirmed boolean NOT NULL DEFAULT true;
ALTER TABLE regular_demand ADD COLUMN desired_workers integer CHECK (desired_workers BETWEEN 0 AND 2);
ALTER TABLE regular_demand ADD COLUMN exception_reason text
    CHECK (exception_reason IS NULL OR length(btrim(exception_reason)) BETWEEN 1 AND 500);
ALTER TABLE regular_demand ADD CONSTRAINT regular_effective_not_above_target
    CHECK (desired_workers IS NULL OR workers <= desired_workers);
