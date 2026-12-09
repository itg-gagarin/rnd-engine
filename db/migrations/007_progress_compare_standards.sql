-- Owner's requests of 9 Dec 2026 (D-24): see where a run is while it works, compare an engine result with a manual
-- costing, and upload standards / master data that the engine uses on the next run.

-- Live progress: the worker writes each step as it starts and ends: [{step, status, at, info}]
ALTER TABLE run ADD COLUMN progress jsonb;

-- A comparison is a run of its own: it reads the source run's outputs and the uploaded manual costing (no engine run)
ALTER TABLE run ADD COLUMN kind text NOT NULL DEFAULT 'cost' CHECK (kind IN ('cost', 'compare'));
ALTER TABLE run ADD COLUMN source_run_id bigint REFERENCES run(id);
CREATE INDEX run_source ON run (source_run_id) WHERE source_run_id IS NOT NULL;

-- Standards and master data uploaded on the Standards screen. The newest active file per target path replaces the
-- repository's copy for the next runs (the worker writes it into engine/standards before it starts). "reference" files
-- (costing standards, master-data sheets as PDF / Excel) are kept for people and not read by the engine.
CREATE TABLE standard_file (
  id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  kind         text NOT NULL CHECK (kind IN ('house_rules', 'buyer_table', 'price_book', 'rulebook', 'known_product', 'reference')),
  file_name    text NOT NULL,
  target_path  text,                         -- path under engine/standards (null for reference files)
  meta         jsonb NOT NULL DEFAULT '{}',  -- known_product: {code, type, buyer}
  content      bytea NOT NULL,
  size_bytes   integer NOT NULL,
  sha256       text NOT NULL,
  note         text,
  created_at   timestamptz NOT NULL DEFAULT now(),
  updated_at   timestamptz NOT NULL DEFAULT now(),
  created_by   bigint REFERENCES app_user(id),
  updated_by   bigint REFERENCES app_user(id),
  deleted_at   timestamptz
);
CREATE INDEX standard_file_target ON standard_file (target_path, id DESC) WHERE deleted_at IS NULL;
CREATE TRIGGER standard_file_updated_at BEFORE UPDATE ON standard_file FOR EACH ROW EXECUTE FUNCTION set_updated_at();
