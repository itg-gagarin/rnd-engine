-- Slice P1: people who can log in, and the audit log of every change (CLAUDE.md section 6).
-- Every table: id, created_at / updated_at (UTC), created_by / updated_by, deleted_at (soft delete).

CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TABLE app_user (
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  email       text NOT NULL CHECK (email = lower(email) AND email LIKE '%_@_%'),
  name        text NOT NULL CHECK (length(trim(name)) > 0),
  -- admin = every permission. The other roles exist for later (docs/SPEC.md 7.1); today only admin is used.
  role        text NOT NULL CHECK (role IN ('admin', 'engine_owner', 'rnd_lead', 'engineer', 'viewer')),
  created_at  timestamptz NOT NULL DEFAULT now(),
  updated_at  timestamptz NOT NULL DEFAULT now(),
  created_by  bigint REFERENCES app_user(id),
  updated_by  bigint REFERENCES app_user(id),
  deleted_at  timestamptz
);
-- one active account per email; a deleted account's email can be reused
CREATE UNIQUE INDEX app_user_email_active ON app_user (email) WHERE deleted_at IS NULL;
CREATE TRIGGER app_user_updated_at BEFORE UPDATE ON app_user FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE TABLE audit_log (
  id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  action      text NOT NULL,           -- e.g. user.create, user.role, user.delete, auth.login
  entity      text NOT NULL,           -- table name
  entity_id   bigint,
  before      jsonb,
  after       jsonb,
  created_at  timestamptz NOT NULL DEFAULT now(),
  updated_at  timestamptz NOT NULL DEFAULT now(),
  created_by  bigint REFERENCES app_user(id),   -- who did it (null = system)
  updated_by  bigint REFERENCES app_user(id),
  deleted_at  timestamptz
);
CREATE INDEX audit_log_entity ON audit_log (entity, entity_id);
CREATE INDEX audit_log_created ON audit_log (created_at DESC);
CREATE TRIGGER audit_log_updated_at BEFORE UPDATE ON audit_log FOR EACH ROW EXECUTE FUNCTION set_updated_at();
