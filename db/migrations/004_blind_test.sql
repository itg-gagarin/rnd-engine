-- Slice P6: blind tests (docs/engine/RULEBOOK_AND_TEST_PROTOCOL.md "Test protocol").
-- The prediction is written BEFORE R&D's sheet is seen; uploading R&D's workbook locks it for good.

CREATE TABLE prediction (
  id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  product_id   bigint NOT NULL REFERENCES product(id),
  identified   numeric NOT NULL CHECK (identified BETWEEN 0 AND 100),
  mat          numeric NOT NULL CHECK (mat BETWEEN 0 AND 100),
  size         numeric NOT NULL CHECK (size BETWEEN 0 AND 100),
  part         numeric NOT NULL CHECK (part BETWEEN 0 AND 100),
  price_pct    numeric NOT NULL CHECK (price_pct BETWEEN 0 AND 100),   -- expected price difference, plus or minus
  locked_at    timestamptz,                                           -- set when R&D's workbook is uploaded
  created_at   timestamptz NOT NULL DEFAULT now(),
  updated_at   timestamptz NOT NULL DEFAULT now(),
  created_by   bigint REFERENCES app_user(id),
  updated_by   bigint REFERENCES app_user(id),
  deleted_at   timestamptz
);
CREATE UNIQUE INDEX prediction_one_per_product ON prediction (product_id) WHERE deleted_at IS NULL;
CREATE TRIGGER prediction_updated_at BEFORE UPDATE ON prediction FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- Which sheet of R&D's workbook holds this product's costing.
ALTER TABLE product ADD COLUMN rnd_sheet text NOT NULL DEFAULT '';
-- Was this run the blind test (scored before anyone saw R&D's sheet), or in-sample?
ALTER TABLE run ADD COLUMN blind boolean;
