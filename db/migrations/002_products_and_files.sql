-- Slice P2: products and their files (DWG, parts file, views, resolutions, R&D workbook).
-- Files are stored in pieces (file_part) because a Vercel Function accepts and returns at most about 4.5 MB per request
-- (docs/ARCHITECTURE.md section 4). A file is "ready" only when every piece is there and the sha256 matches.

CREATE TABLE product (
  id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  code         text NOT NULL CHECK (length(trim(code)) > 0),   -- buyer / ITG master-data code, never invented
  name         text NOT NULL CHECK (length(trim(name)) > 0),
  buyer        text NOT NULL DEFAULT '',
  buyer_table  text,                                           -- e.g. buyer_BJS.json (engine/standards)
  price_book   text,                                           -- e.g. price_books/april_2025_bjs.json
  in_sample    boolean NOT NULL DEFAULT false,                 -- true once R&D's sheet for it has been seen
  notes        text NOT NULL DEFAULT '',
  created_at   timestamptz NOT NULL DEFAULT now(),
  updated_at   timestamptz NOT NULL DEFAULT now(),
  created_by   bigint REFERENCES app_user(id),
  updated_by   bigint REFERENCES app_user(id),
  deleted_at   timestamptz
);
CREATE UNIQUE INDEX product_code_active ON product (lower(code)) WHERE deleted_at IS NULL;
CREATE TRIGGER product_updated_at BEFORE UPDATE ON product FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE product_file (
  id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  product_id    bigint NOT NULL REFERENCES product(id),
  kind          text NOT NULL CHECK (kind IN ('dwg', 'parts', 'views', 'resolutions', 'conv_resolutions', 'rnd_workbook', 'other')),
  file_name     text NOT NULL,
  content_type  text NOT NULL DEFAULT 'application/octet-stream',
  size_bytes    bigint NOT NULL CHECK (size_bytes > 0),
  sha256        text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{64}$'),
  part_size     integer NOT NULL CHECK (part_size > 0),
  part_count    integer NOT NULL CHECK (part_count > 0),
  status        text NOT NULL DEFAULT 'uploading' CHECK (status IN ('uploading', 'ready', 'purged')),
  created_at    timestamptz NOT NULL DEFAULT now(),
  updated_at    timestamptz NOT NULL DEFAULT now(),
  created_by    bigint REFERENCES app_user(id),
  updated_by    bigint REFERENCES app_user(id),
  deleted_at    timestamptz
);
CREATE INDEX product_file_product ON product_file (product_id, kind) WHERE deleted_at IS NULL;
CREATE TRIGGER product_file_updated_at BEFORE UPDATE ON product_file FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- The bytes. Rows here are storage, not records: they are removed when a file's content is purged (D-12),
-- while the product_file row stays as the record that the file existed.
CREATE TABLE file_part (
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  file_id     bigint NOT NULL REFERENCES product_file(id) ON DELETE CASCADE,
  idx         integer NOT NULL CHECK (idx >= 0),
  content     bytea NOT NULL,
  created_at  timestamptz NOT NULL DEFAULT now(),
  updated_at  timestamptz NOT NULL DEFAULT now(),
  created_by  bigint REFERENCES app_user(id),
  updated_by  bigint REFERENCES app_user(id),
  deleted_at  timestamptz,
  UNIQUE (file_id, idx)
);
CREATE TRIGGER file_part_updated_at BEFORE UPDATE ON file_part FOR EACH ROW EXECUTE FUNCTION set_updated_at();
