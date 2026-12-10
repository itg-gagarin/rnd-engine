// One small connection pool per function instance. Works with Neon (use its pooled connection string,
// with sslmode=require) and with a local PostgreSQL for development and tests.
import pg from 'pg';
import { databaseUrl } from './config.js';

let pool: pg.Pool | null = null;

export function db(): pg.Pool {
  if (!pool) pool = new pg.Pool({ connectionString: databaseUrl(), max: 3, idleTimeoutMillis: 10_000 });
  return pool;
}

export async function closeDb(): Promise<void> {
  if (pool) { const p = pool; pool = null; await p.end(); }
}

/** Run fn inside one transaction: everything is saved, or nothing is. */
export async function tx<T>(fn: (c: pg.PoolClient) => Promise<T>): Promise<T> {
  const c = await db().connect();
  try {
    await c.query('BEGIN');
    const out = await fn(c);
    await c.query('COMMIT');
    return out;
  } catch (e) {
    await c.query('ROLLBACK');
    throw e;
  } finally {
    c.release();
  }
}

/** SQL for a number stored in a run's JSON summary: the number, or NULL when the value is missing or is not a number
 *  (an MBF cell error such as "#VALUE!" once made one run's text break every list, owner 10 Dec 2026).
 *  path is a jsonb expression, e.g. `r.summary->'vs_drawing'->'score'`. */
export const jnum = (path: string) => `(CASE WHEN jsonb_typeof(${path}) = 'number' THEN (${path})::text::float END)`;
