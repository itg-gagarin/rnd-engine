-- Slice P3: engine runs. The API queues a run; a worker (GitHub Actions, or `python -m ladder.platform_worker --poll`)
-- claims it, runs the engine on the product's current files, and writes the summary and output files back.

CREATE TABLE run (
  id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  product_id     bigint NOT NULL REFERENCES product(id),
  status         text NOT NULL DEFAULT 'queued' CHECK (status IN ('queued', 'running', 'blocked', 'done', 'failed')),
  until_stage    integer NOT NULL DEFAULT 5 CHECK (until_stage IN (0, 2, 4, 5)),
  input_files    jsonb NOT NULL,          -- {"dwg": 12, "parts": 13, ...}: the exact files this run used
  dispatch_note  text,                    -- how the worker was asked to start (GitHub workflow, or waiting for a poller)
  worker         text,                    -- who ran it, e.g. github-actions run 123 / host name
  github_run_url text,
  summary        jsonb,                   -- run_summary.json from the engine
  blocked_reason text,
  error          text,
  log            text,                    -- the engine's own messages (kept here, not in the public GitHub log)
  started_at     timestamptz,
  finished_at    timestamptz,
  created_at     timestamptz NOT NULL DEFAULT now(),
  updated_at     timestamptz NOT NULL DEFAULT now(),
  created_by     bigint REFERENCES app_user(id),
  updated_by     bigint REFERENCES app_user(id),
  deleted_at     timestamptz
);
CREATE INDEX run_product ON run (product_id, id DESC) WHERE deleted_at IS NULL;
CREATE INDEX run_queued ON run (id) WHERE status = 'queued' AND deleted_at IS NULL;
CREATE TRIGGER run_updated_at BEFORE UPDATE ON run FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- Output files belong to a run.
ALTER TABLE product_file ADD COLUMN run_id bigint REFERENCES run(id);
ALTER TABLE product_file DROP CONSTRAINT product_file_kind_check;
ALTER TABLE product_file ADD CONSTRAINT product_file_kind_check
  CHECK (kind IN ('dwg', 'parts', 'views', 'resolutions', 'conv_resolutions', 'rnd_workbook', 'other', 'output'));
ALTER TABLE product_file ADD CONSTRAINT product_file_output_has_run CHECK ((kind = 'output') = (run_id IS NOT NULL));
CREATE INDEX product_file_run ON product_file (run_id) WHERE run_id IS NOT NULL;
