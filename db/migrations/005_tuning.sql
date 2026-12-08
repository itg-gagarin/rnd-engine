-- Slice P7: proposed changes to the engine's settings. Git stays the master copy (D-13): a proposal opens a pull request
-- with the new engine/standards/engine_settings.json, which a person reviews and merges.
CREATE TABLE tuning_proposal (
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  changes     jsonb NOT NULL,          -- {"reconcile.closure_block_min_mm": {"old": 80, "new": 100}, ...}
  reason      text NOT NULL,
  status      text NOT NULL CHECK (status IN ('saved', 'pr_opened', 'failed')),
  base_ref    text,
  pr_url      text,
  note        text,
  file_text   text NOT NULL,           -- the full new engine_settings.json, for download when GitHub is not connected
  created_at  timestamptz NOT NULL DEFAULT now(),
  updated_at  timestamptz NOT NULL DEFAULT now(),
  created_by  bigint REFERENCES app_user(id),
  updated_by  bigint REFERENCES app_user(id),
  deleted_at  timestamptz
);
CREATE TRIGGER tuning_proposal_updated_at BEFORE UPDATE ON tuning_proposal FOR EACH ROW EXECUTE FUNCTION set_updated_at();
