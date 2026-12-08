import { closeDb, db } from '../server/db.js';
import { migrate } from '../server/migrate.js';
import { dispatch } from '../server/router.js';
import { COOKIE, makeToken } from '../server/session.js';

export async function resetDb(): Promise<void> {
  await db().query('DROP SCHEMA public CASCADE; CREATE SCHEMA public;');
  await migrate(db(), () => {});
}

export { closeDb };

export async function addUser(role: string, email = `${role}-${Math.random().toString(36).slice(2, 7)}@example.com`, name = `Test ${role}`) {
  const r = await db().query('INSERT INTO app_user (email, name, role) VALUES ($1, $2, $3) RETURNING id::int, email, name, role', [email, name, role]);
  return r.rows[0] as { id: number; email: string; name: string; role: string };
}

export function cookieFor(user: { id: number }): string {
  return `${COOKIE}=${makeToken(user.id)}`;
}

export async function call(method: string, path: string, opts: { body?: unknown; cookie?: string; raw?: BodyInit } = {}) {
  const headers: Record<string, string> = {};
  if (opts.cookie) headers.cookie = opts.cookie;
  if (opts.body !== undefined) headers['content-type'] = 'application/json';
  const res = await dispatch(new Request(`https://test.local${path}`, {
    method, headers, body: opts.raw ?? (opts.body === undefined ? undefined : JSON.stringify(opts.body)),
  }));
  const text = await res.text();
  let data: any = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  return { status: res.status, data, headers: res.headers };
}

export async function auditActions(): Promise<string[]> {
  return (await db().query('SELECT action FROM audit_log ORDER BY id')).rows.map((r) => r.action);
}
