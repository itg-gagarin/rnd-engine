// Every API request that shows or changes data goes through requireUser (CLAUDE.md: role check on every API).
import { db } from './db.js';
import { HttpError } from './http.js';
import { Action, can } from './roles.js';
import { cookieFrom, readToken } from './session.js';

export interface User { id: number; email: string; name: string; role: string }

export async function currentUser(request: Request): Promise<User | null> {
  const uid = readToken(cookieFrom(request));
  if (!uid) return null;
  const r = await db().query('SELECT id::int, email, name, role FROM app_user WHERE id = $1 AND deleted_at IS NULL', [uid]);
  return r.rows[0] || null;
}

/** The logged-in user, allowed to do `action`; otherwise 401 (not logged in) or 403 (no permission). */
export async function requireUser(request: Request, action?: Action): Promise<User> {
  const u = await currentUser(request);
  if (!u) throw new HttpError(401, 'Please log in.');
  if (action && !can(u.role, action)) throw new HttpError(403, 'Your role does not allow this.');
  return u;
}
