-- Target engine (D-14, D-15): the LLM gateway's answer cache and usage log, the per-run "ask Claude" switch,
-- holdout sets with merge-gate runs, and the key-numbers file for the parts generator.

-- Answer cache: one answer per question key (files + finding + prompt, rulebook, settings, model and engine versions).
CREATE TABLE llm_answer (
  id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  key            text NOT NULL,
  task           text NOT NULL,
  prompt_version text NOT NULL,
  model          text NOT NULL,
  answer         jsonb NOT NULL,
  created_at     timestamptz NOT NULL DEFAULT now(),
  updated_at     timestamptz NOT NULL DEFAULT now(),
  created_by     bigint REFERENCES app_user(id),
  updated_by     bigint REFERENCES app_user(id),
  deleted_at     timestamptz
);
CREATE UNIQUE INDEX llm_answer_key ON llm_answer (key);
CREATE TRIGGER llm_answer_updated_at BEFORE UPDATE ON llm_answer FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- Usage log (D-15): tokens and cost per call. No prompt or answer text is stored here.
CREATE TABLE llm_call (
  id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  run_id             bigint REFERENCES run(id),
  gate_run_id        bigint,
  stage              text,
  task               text NOT NULL,
  prompt_version     text,
  model              text,
  status             text NOT NULL CHECK (status IN ('answered', 'cached', 'refused', 'invalid', 'error')),
  cache_hit          boolean NOT NULL DEFAULT false,
  batch              boolean NOT NULL DEFAULT false,
  input_tokens       integer NOT NULL DEFAULT 0,
  cache_read_tokens  integer NOT NULL DEFAULT 0,
  cache_write_tokens integer NOT NULL DEFAULT 0,
  output_tokens      integer NOT NULL DEFAULT 0,
  cost_usd           numeric,
  duration_ms        integer,
  note               text,
  created_at         timestamptz NOT NULL DEFAULT now(),
  updated_at         timestamptz NOT NULL DEFAULT now(),
  created_by         bigint REFERENCES app_user(id),
  updated_by         bigint REFERENCES app_user(id),
  deleted_at         timestamptz
);
CREATE INDEX llm_call_run ON llm_call (run_id);
CREATE INDEX llm_call_created ON llm_call (created_at DESC);
CREATE TRIGGER llm_call_updated_at BEFORE UPDATE ON llm_call FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- A run may ask Claude (needs the API key; drawing content only when llm.send_drawing_content is on).
ALTER TABLE run ADD COLUMN use_llm boolean NOT NULL DEFAULT false;

-- Holdout sets (D-14): development products gate every change; sealed products are run only at milestones.
ALTER TABLE product ADD COLUMN holdout text NOT NULL DEFAULT 'none' CHECK (holdout IN ('none', 'development', 'sealed'));

CREATE TABLE gate_run (
  id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  holdout_set    text NOT NULL CHECK (holdout_set IN ('development', 'sealed')),
  label          text NOT NULL,                -- e.g. "pull request 12" or "milestone: before decision gate"
  git_ref        text,
  status         text NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'passed', 'failed', 'error', 'baseline')),
  baseline_id    bigint REFERENCES gate_run(id),
  results        jsonb,                        -- per product: part, size, price diff, cost, tokens; plus the verdict lines
  mean_part      numeric,
  mean_size      numeric,
  median_cost_usd numeric,
  note           text,
  created_at     timestamptz NOT NULL DEFAULT now(),
  updated_at     timestamptz NOT NULL DEFAULT now(),
  created_by     bigint REFERENCES app_user(id),
  updated_by     bigint REFERENCES app_user(id),
  deleted_at     timestamptz
);
CREATE INDEX gate_run_set ON gate_run (holdout_set, id DESC);
CREATE TRIGGER gate_run_updated_at BEFORE UPDATE ON gate_run FOR EACH ROW EXECUTE FUNCTION set_updated_at();
ALTER TABLE llm_call ADD CONSTRAINT llm_call_gate_run FOREIGN KEY (gate_run_id) REFERENCES gate_run(id);

-- Key numbers for the parts generator (step 3-4) are a product file of their own.
ALTER TABLE product_file DROP CONSTRAINT product_file_kind_check;
ALTER TABLE product_file ADD CONSTRAINT product_file_kind_check
  CHECK (kind IN ('dwg', 'parts', 'views', 'resolutions', 'conv_resolutions', 'rnd_workbook', 'key_numbers', 'other', 'output'));
