// Every create, change, delete and login is written to audit_log in the same transaction as the change.
import type pg from 'pg';

export interface AuditEntry {
  actor: number | null;
  action: string;
  entity: string;
  entityId?: number | null;
  before?: unknown;
  after?: unknown;
}

export async function audit(c: pg.PoolClient | pg.Pool, e: AuditEntry): Promise<void> {
  await c.query(
    'INSERT INTO audit_log (action, entity, entity_id, before, after, created_by, updated_by) VALUES ($1, $2, $3, $4, $5, $6, $6)',
    [e.action, e.entity, e.entityId ?? null, e.before === undefined ? null : JSON.stringify(e.before),
     e.after === undefined ? null : JSON.stringify(e.after), e.actor],
  );
}
