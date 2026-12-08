// Admin overview (slice P5): storage warning at 70% of the limit, stuck and failed runs.
import { afterAll, beforeEach, describe, expect, it } from 'vitest';
import { db } from '../../server/db.js';
import { addUser, call, closeDb, cookieFor, resetDb, upload } from '../helpers.js';

beforeEach(resetDb);
afterAll(closeDb);

describe('admin overview', () => {
  it('shows space used per file kind, and warns at 70% of DB_STORAGE_LIMIT_MB', async () => {
    const c = cookieFor(await addUser('admin'));
    const id = (await call('POST', '/api/products', { cookie: c, body: { code: 'A-1', name: 'x' } })).data.product.id;
    await upload(c, id, 'dwg', 'a.dwg', Buffer.alloc(2000, 1));
    let r = await call('GET', '/api/admin/overview', { cookie: c });
    expect(r.status).toBe(200);
    expect(r.data.storage.files).toEqual([{ kind: 'dwg', files: 1, bytes: 2000 }]);
    expect(r.data.storage.warn).toBe(false);
    expect(r.data.counts).toEqual({ products: 1, users: 1 });
    process.env.DB_STORAGE_LIMIT_MB = '1';                    // a tiny limit: the database is already over 70% of it
    try {
      r = await call('GET', '/api/admin/overview', { cookie: c });
      expect(r.data.storage.warn).toBe(true);
    } finally { delete process.env.DB_STORAGE_LIMIT_MB; }
  });

  it('lists runs waiting too long and recent failures', async () => {
    const c = cookieFor(await addUser('admin'));
    const id = (await call('POST', '/api/products', { cookie: c, body: { code: 'A-2', name: 'x' } })).data.product.id;
    await upload(c, id, 'dwg', 'a.dwg', Buffer.alloc(10, 1));
    const run = (await call('POST', `/api/products/${id}/runs`, { cookie: c, body: { until: 0 } })).data.run;
    await db().query("UPDATE run SET created_at = now() - interval '1 hour' WHERE id = $1", [run.id]);
    let r = await call('GET', '/api/admin/overview', { cookie: c });
    expect(r.data.stuck.map((x: any) => x.id)).toEqual([run.id]);
    await call('POST', `/api/runs/${run.id}/cancel`, { cookie: c });
    r = await call('GET', '/api/admin/overview', { cookie: c });
    expect(r.data.stuck).toEqual([]);
    expect(r.data.failed[0]).toMatchObject({ id: run.id, code: 'A-2' });
    expect(r.data.runs).toEqual({ failed: 1 });
  });

  it('only admins and engine owners see it', async () => {
    expect((await call('GET', '/api/admin/overview', { cookie: cookieFor(await addUser('engineer')) })).status).toBe(403);
    expect((await call('GET', '/api/admin/overview', { cookie: cookieFor(await addUser('engine_owner')) })).status).toBe(200);
  });
});
