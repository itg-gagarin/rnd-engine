// Login, sessions and the role check on every API (SPEC 7.5 P-01, P-02; D-11 dummy login rules).
import { afterAll, beforeEach, describe, expect, it } from 'vitest';
import { makeToken, readToken } from '../../server/session.js';
import { addUser, auditActions, call, closeDb, cookieFor, resetDb } from '../helpers.js';

beforeEach(resetDb);
afterAll(closeDb);

describe('dummy login', () => {
  it('logs in an existing person with the shared password and sets a secure, http-only cookie', async () => {
    const u = await addUser('admin', 'boss@example.com');
    const r = await call('POST', '/api/auth/login', { body: { email: ' BOSS@example.com ', password: 'test-password-123' } });
    expect(r.status).toBe(200);
    expect(r.data.user.id).toBe(u.id);
    const cookie = r.headers.get('set-cookie')!;
    expect(cookie).toMatch(/HttpOnly/);
    expect(cookie).toMatch(/Secure/);
    expect(cookie).toMatch(/SameSite=Lax/);
    expect(await auditActions()).toEqual(['auth.login']);
  });

  it('gives the same message for an unknown email and a wrong password', async () => {
    await addUser('admin', 'boss@example.com');
    const a = await call('POST', '/api/auth/login', { body: { email: 'nobody@example.com', password: 'test-password-123' } });
    const b = await call('POST', '/api/auth/login', { body: { email: 'boss@example.com', password: 'wrong-password!!' } });
    expect(a.status).toBe(401);
    expect(b.status).toBe(401);
    expect(a.data.error).toBe(b.data.error);
  });

  it('is refused in production', async () => {
    await addUser('admin', 'boss@example.com');
    process.env.VERCEL_ENV = 'production';
    try {
      const r = await call('POST', '/api/auth/login', { body: { email: 'boss@example.com', password: 'test-password-123' } });
      expect(r.status).toBe(403);
      expect(r.data.error).toMatch(/production/);
    } finally {
      delete process.env.VERCEL_ENV;
    }
  });

  it('a deleted person cannot log in', async () => {
    const u = await addUser('admin', 'gone@example.com');
    await addUser('admin');
    await (await import('../../server/db.js')).db().query('UPDATE app_user SET deleted_at = now() WHERE id = $1', [u.id]);
    const r = await call('POST', '/api/auth/login', { body: { email: 'gone@example.com', password: 'test-password-123' } });
    expect(r.status).toBe(401);
  });
});

describe('sessions', () => {
  it('rejects a tampered or expired token', () => {
    const t = makeToken(5);
    expect(readToken(t)).toBe(5);
    const [data, sig] = t.split('.');
    const forged = Buffer.from(JSON.stringify({ uid: 1, exp: Date.now() + 1e9 })).toString('base64url');
    expect(readToken(`${forged}.${sig}`)).toBeNull();
    expect(readToken(`${data}.x${sig}`)).toBeNull();
    expect(readToken(makeToken(5, Date.now() - 13 * 3600_000))).toBeNull();
  });

  it('logout clears the cookie', async () => {
    const r = await call('POST', '/api/auth/logout');
    expect(r.headers.get('set-cookie')).toMatch(/Max-Age=0/);
  });
});

describe('role check on every API (P-01)', () => {
  it('without a login, nothing is shown', async () => {
    for (const [m, p] of [['GET', '/api/me'], ['GET', '/api/users'], ['GET', '/api/audit'], ['POST', '/api/users'], ['PATCH', '/api/users/1'], ['DELETE', '/api/users/1']]) {
      const r = await call(m, p, { body: m === 'GET' || m === 'DELETE' ? undefined : {} });
      expect(r.status, `${m} ${p}`).toBe(401);
    }
  });

  it('a viewer cannot see people or the audit log', async () => {
    const v = await addUser('viewer');
    expect((await call('GET', '/api/users', { cookie: cookieFor(v) })).status).toBe(403);
    expect((await call('GET', '/api/audit', { cookie: cookieFor(v) })).status).toBe(403);
    const me = await call('GET', '/api/me', { cookie: cookieFor(v) });
    expect(me.status).toBe(200);
    expect(me.data.permissions).toEqual(['products.view']);
  });

  it('a role change applies on the next request (role read from the database, not the cookie)', async () => {
    const a = await addUser('admin');
    const e = await addUser('engineer');
    await call('PATCH', `/api/users/${e.id}`, { cookie: cookieFor(a), body: { role: 'viewer' } });
    const me = await call('GET', '/api/me', { cookie: cookieFor(e) });
    expect(me.data.user.role).toBe('viewer');
  });

  it('unknown paths and methods answer 404 / 405', async () => {
    expect((await call('GET', '/api/nothing-here')).status).toBe(404);
    expect((await call('PUT', '/api/me')).status).toBe(405);
  });

  it('health answers without a login and shows no data', async () => {
    const r = await call('GET', '/api/health');
    expect(r.status).toBe(200);
    expect(r.data).toEqual({ ok: true, database: true, service: 'integra-mbf-platform' });
  });
});
