// People and roles (SPEC 7.1, rules in server/users.ts) and the audit log (P-02).
import { afterAll, beforeEach, describe, expect, it } from 'vitest';
import { addUser, auditActions, call, closeDb, cookieFor, resetDb } from '../helpers.js';

beforeEach(resetDb);
afterAll(closeDb);

describe('users', () => {
  it('an admin adds a person; the email is stored in lower case; the audit log records who did it', async () => {
    const a = await addUser('admin');
    const r = await call('POST', '/api/users', { cookie: cookieFor(a), body: { email: ' New.Person@Example.com', name: ' New Person ', role: 'engineer' } });
    expect(r.status).toBe(201);
    expect(r.data.user).toMatchObject({ email: 'new.person@example.com', name: 'New Person', role: 'engineer' });
    const log = await call('GET', '/api/audit', { cookie: cookieFor(a) });
    expect(log.data.entries[0]).toMatchObject({ action: 'user.create', actor_email: a.email, entity_id: r.data.user.id });
  });

  it('refuses a bad email, an empty name, an unknown role and a duplicate email', async () => {
    const a = await addUser('admin', 'a@example.com');
    const c = cookieFor(a);
    expect((await call('POST', '/api/users', { cookie: c, body: { email: 'not-an-email', name: 'X', role: 'viewer' } })).status).toBe(400);
    expect((await call('POST', '/api/users', { cookie: c, body: { email: 'x@example.com', name: '  ', role: 'viewer' } })).status).toBe(400);
    expect((await call('POST', '/api/users', { cookie: c, body: { email: 'x@example.com', name: 'X', role: 'king' } })).status).toBe(400);
    expect((await call('POST', '/api/users', { cookie: c, body: { email: 'A@example.com', name: 'X', role: 'viewer' } })).status).toBe(409);
    expect((await call('POST', '/api/users', { cookie: c, raw: 'not json' })).status).toBe(400);
  });

  it('there is always at least one admin', async () => {
    const a = await addUser('admin');
    const c = cookieFor(a);
    const r = await call('PATCH', `/api/users/${a.id}`, { cookie: c, body: { role: 'viewer' } });
    expect(r.status).toBe(409);
    const b = await addUser('admin');
    expect((await call('PATCH', `/api/users/${a.id}`, { cookie: c, body: { role: 'viewer' } })).status).toBe(200);
    expect((await call('DELETE', `/api/users/${a.id}`, { cookie: cookieFor(b) })).status).toBe(200);
  });

  it('nobody can delete their own account', async () => {
    const a = await addUser('admin');
    await addUser('admin');
    expect((await call('DELETE', `/api/users/${a.id}`, { cookie: cookieFor(a) })).status).toBe(409);
  });

  it('only an admin can make an admin or change an admin (an engine owner cannot promote themselves)', async () => {
    const a = await addUser('admin');
    const o = await addUser('engine_owner');
    const c = cookieFor(o);
    expect((await call('PATCH', `/api/users/${o.id}`, { cookie: c, body: { role: 'admin' } })).status).toBe(403);
    expect((await call('POST', '/api/users', { cookie: c, body: { email: 'z@example.com', name: 'Z', role: 'admin' } })).status).toBe(403);
    expect((await call('DELETE', `/api/users/${a.id}`, { cookie: c })).status).toBe(403);
    expect((await call('POST', '/api/users', { cookie: c, body: { email: 'e@example.com', name: 'E', role: 'engineer' } })).status).toBe(201);
  });

  it('delete is a soft delete: the person disappears from the list, the email can be reused, the row stays', async () => {
    const a = await addUser('admin');
    const e = await addUser('engineer', 'eng@example.com');
    const c = cookieFor(a);
    expect((await call('DELETE', `/api/users/${e.id}`, { cookie: c })).status).toBe(200);
    expect((await call('GET', '/api/users', { cookie: c })).data.users.map((u: any) => u.id)).toEqual([a.id]);
    expect((await call('GET', '/api/me', { cookie: cookieFor(e) })).status).toBe(401);
    expect((await call('POST', '/api/users', { cookie: c, body: { email: 'eng@example.com', name: 'Again', role: 'engineer' } })).status).toBe(201);
    const { db } = await import('../../server/db.js');
    expect((await db().query('SELECT count(*)::int AS n FROM app_user')).rows[0].n).toBe(3);
    expect(await auditActions()).toEqual(['user.delete', 'user.create']);
  });

  it('changing or deleting someone who does not exist answers 404', async () => {
    const a = await addUser('admin');
    expect((await call('PATCH', '/api/users/9999', { cookie: cookieFor(a), body: { name: 'X' } })).status).toBe(404);
    expect((await call('DELETE', '/api/users/abc', { cookie: cookieFor(a) })).status).toBe(404);
  });
});
