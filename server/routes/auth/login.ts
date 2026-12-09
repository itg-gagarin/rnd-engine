// POST /api/auth/login  {email, password}
// Temporary dummy login (owner's answer Q1, D-11): the person must already have an account, and everyone types the
// same shared password (DEV_LOGIN_PASSWORD). Switched off in production. Google login replaces it later.
import { timingSafeEqual } from 'node:crypto';
import { audit } from '../../audit.js';
import { authMode, devLoginPassword, isProduction, demoProduction } from '../../config.js';
import { db } from '../../db.js';
import { HttpError, handle, json, readJson } from '../../http.js';
import { makeToken, setCookie } from '../../session.js';

function same(a: string, b: string): boolean {
  const x = Buffer.from(a), y = Buffer.from(b);
  return x.length === y.length && timingSafeEqual(x, y);
}

export const POST = handle(async (request) => {
  if (authMode() !== 'dummy') throw new HttpError(400, 'This login form is switched off. Use "Sign in with Google".');
  if (isProduction() && !demoProduction()) throw new HttpError(403, 'The test login is not allowed in production. Google login is needed first (docs/DECISIONS.md D-11).');
  const body = await readJson(request);
  const email = typeof body.email === 'string' ? body.email.trim().toLowerCase() : '';
  const password = typeof body.password === 'string' ? body.password : '';
  const r = await db().query('SELECT id::int, email, name, role FROM app_user WHERE email = $1 AND deleted_at IS NULL', [email]);
  const user = r.rows[0];
  const ok = same(password, devLoginPassword());
  if (!user || !ok) throw new HttpError(401, 'The email or the password is wrong.');
  await audit(db(), { actor: user.id, action: 'auth.login', entity: 'app_user', entityId: user.id, after: { mode: 'dummy' } });
  return json({ user }, 200, { 'set-cookie': setCookie(request, makeToken(user.id)) });
});
