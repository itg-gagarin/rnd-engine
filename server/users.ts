// Business rules for people and roles (docs/SPEC.md 7.1, tests in tests/api/users.test.ts):
//  - one active account per email; emails are stored in lower case
//  - only an admin may give the admin role, take it away, or change / delete an admin's account
//  - nobody can delete their own account
//  - there is always at least one active admin
//  - deleting is a soft delete (deleted_at); the person can no longer log in
import type pg from 'pg';
import { audit } from './audit.js';
import { tx } from './db.js';
import { HttpError } from './http.js';
import { isRole } from './roles.js';
import type { User } from './auth.js';

const COLS = 'id::int, email, name, role, created_at, updated_at';

export function cleanEmail(x: unknown): string {
  const e = typeof x === 'string' ? x.trim().toLowerCase() : '';
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(e)) throw new HttpError(400, 'Enter a valid email address.');
  return e;
}

export function cleanName(x: unknown): string {
  const n = typeof x === 'string' ? x.trim() : '';
  if (!n) throw new HttpError(400, 'Enter a name.');
  if (n.length > 120) throw new HttpError(400, 'The name is too long (120 characters at most).');
  return n;
}

function cleanRole(x: unknown): string {
  if (!isRole(x)) throw new HttpError(400, 'Choose a valid role.');
  return x;
}

async function activeAdmins(c: pg.PoolClient): Promise<number[]> {
  const r = await c.query("SELECT id::int FROM app_user WHERE role = 'admin' AND deleted_at IS NULL FOR UPDATE");
  return r.rows.map((x) => x.id);
}

async function getForUpdate(c: pg.PoolClient, id: number) {
  const r = await c.query(`SELECT ${COLS} FROM app_user WHERE id = $1 AND deleted_at IS NULL FOR UPDATE`, [id]);
  if (!r.rows[0]) throw new HttpError(404, 'This person does not exist or was deleted.');
  return r.rows[0];
}

export async function listUsers(c: pg.Pool | pg.PoolClient) {
  return (await c.query(`SELECT ${COLS} FROM app_user WHERE deleted_at IS NULL ORDER BY name`)).rows;
}

export async function createUser(actor: User | null, body: Record<string, unknown>) {
  const email = cleanEmail(body.email), name = cleanName(body.name), role = cleanRole(body.role);
  if (role === 'admin' && actor && actor.role !== 'admin') throw new HttpError(403, 'Only an admin can create another admin.');
  return tx(async (c) => {
    const dup = await c.query('SELECT 1 FROM app_user WHERE email = $1 AND deleted_at IS NULL', [email]);
    if (dup.rowCount) throw new HttpError(409, 'Someone with this email already has an account.');
    const r = await c.query(
      `INSERT INTO app_user (email, name, role, created_by, updated_by) VALUES ($1, $2, $3, $4, $4) RETURNING ${COLS}`,
      [email, name, role, actor?.id ?? null]);
    await audit(c, { actor: actor?.id ?? null, action: 'user.create', entity: 'app_user', entityId: r.rows[0].id, after: { email, name, role } });
    return r.rows[0];
  });
}

export async function updateUser(actor: User, id: number, body: Record<string, unknown>) {
  return tx(async (c) => {
    const before = await getForUpdate(c, id);
    const name = body.name === undefined ? before.name : cleanName(body.name);
    const role = body.role === undefined ? before.role : cleanRole(body.role);
    const touchesAdmin = before.role === 'admin' || role === 'admin';
    if (touchesAdmin && actor.role !== 'admin') throw new HttpError(403, 'Only an admin can change an admin, or make someone admin.');
    if (before.role === 'admin' && role !== 'admin') {
      const admins = await activeAdmins(c);
      if (admins.length <= 1) throw new HttpError(409, 'This is the last admin. Make someone else admin first.');
    }
    const r = await c.query(`UPDATE app_user SET name = $2, role = $3, updated_by = $4 WHERE id = $1 RETURNING ${COLS}`, [id, name, role, actor.id]);
    await audit(c, { actor: actor.id, action: 'user.update', entity: 'app_user', entityId: id,
                     before: { name: before.name, role: before.role }, after: { name, role } });
    return r.rows[0];
  });
}

export async function deleteUser(actor: User, id: number) {
  if (actor.id === id) throw new HttpError(409, 'You cannot delete your own account.');
  return tx(async (c) => {
    const before = await getForUpdate(c, id);
    if (before.role === 'admin') {
      if (actor.role !== 'admin') throw new HttpError(403, 'Only an admin can delete an admin.');
      if ((await activeAdmins(c)).length <= 1) throw new HttpError(409, 'This is the last admin.');
    }
    await c.query('UPDATE app_user SET deleted_at = now(), updated_by = $2 WHERE id = $1', [id, actor.id]);
    await audit(c, { actor: actor.id, action: 'user.delete', entity: 'app_user', entityId: id, before: { email: before.email, role: before.role } });
    return { deleted: id };
  });
}
