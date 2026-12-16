-- S4 (owner, 16 Dec 2026; D-46): engine settings are saved as they are changed on the Engine settings page, instead of a pull
-- request. The saved file is kept like an uploaded standard (the worker writes it into engine/standards before every run);
-- each save is a row in tuning_proposal with status 'applied', and the worker runs the regression check after it.
ALTER TABLE tuning_proposal DROP CONSTRAINT tuning_proposal_status_check;
ALTER TABLE tuning_proposal ADD CONSTRAINT tuning_proposal_status_check CHECK (status IN ('saved', 'pr_opened', 'failed', 'applied'));
ALTER TABLE tuning_proposal ADD COLUMN regress_status text CHECK (regress_status IN ('queued', 'running', 'done', 'failed'));
ALTER TABLE tuning_proposal ADD COLUMN regress_result jsonb;
ALTER TABLE tuning_proposal ADD COLUMN regress_at timestamptz;
CREATE INDEX tuning_proposal_regress ON tuning_proposal (id) WHERE regress_status = 'queued' AND deleted_at IS NULL;
ALTER TABLE standard_file DROP CONSTRAINT standard_file_kind_check;
ALTER TABLE standard_file ADD CONSTRAINT standard_file_kind_check
  CHECK (kind IN ('house_rules', 'buyer_table', 'price_book', 'rulebook', 'known_product', 'reference', 'supplier', 'price_list', 'fx', 'settings'));
