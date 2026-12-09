// Holdout sets (D-14): who may choose them, the sealed set's protection, and the gate results list.
import { afterAll, beforeEach, describe, expect, it } from 'vitest';
import { db } from '../../server/db.js';
import { addUser, auditActions, call, closeDb, cookieFor, resetDb } from '../helpers.js';

beforeEach(resetDb);
afterAll(closeDb);

describe('holdout sets', () => {
  it('engine owner, R&D lead and admin choose holdout products; an engineer cannot', async () => {
    const a = cookieFor(await addUser('admin'));
    const id = (await call('POST', '/api/products', { cookie: a, body: { code: 'H-1', name: 'x' } })).data.product.id;
    expect((await call('PUT', `/api/products/${id}/holdout`, { cookie: cookieFor(await addUser('engineer')), body: { holdout: 'development' } })).status).toBe(403);
    expect((await call('PUT', `/api/products/${id}/holdout`, { cookie: cookieFor(await addUser('rnd_lead')), body: { holdout: 'development' } })).status).toBe(200);
    expect((await call('GET', `/api/products/${id}`, { cookie: a })).data.product.holdout).toBe('development');
    expect((await call('PUT', `/api/products/${id}/holdout`, { cookie: a, body: { holdout: 'final' } })).status).toBe(400);
    expect(await auditActions()).toContain('product.holdout');
  });

  it('a sealed product leaves the sealed set only with a reason', async () => {
    const a = cookieFor(await addUser('engine_owner'));
    const id = (await call('POST', '/api/products', { cookie: a, body: { code: 'H-2', name: 'x' } })).data.product.id;
    await call('PUT', `/api/products/${id}/holdout`, { cookie: a, body: { holdout: 'sealed' } });
    expect((await call('PUT', `/api/products/${id}/holdout`, { cookie: a, body: { holdout: 'development' } })).status).toBe(409);
    expect((await call('PUT', `/api/products/${id}/holdout`, { cookie: a, body: { holdout: 'none', reason: 'R&D replaced the drawing revision' } })).status).toBe(200);
  });

  it('lists gate runs with their verdict and the set sizes', async () => {
    const a = cookieFor(await addUser('admin'));
    const id = (await call('POST', '/api/products', { cookie: a, body: { code: 'H-3', name: 'x' } })).data.product.id;
    await call('PUT', `/api/products/${id}/holdout`, { cookie: a, body: { holdout: 'development' } });
    await db().query(`INSERT INTO gate_run (holdout_set, label, status, mean_part, mean_size, results)
                      VALUES ('development', 'pull request 3', 'failed', 71.5, 60, $1)`, [JSON.stringify({ verdict: ['FAIL mean part score: 75 -> 71.5'], products: [] })]);
    const r = (await call('GET', '/api/gate-runs', { cookie: cookieFor(await addUser('viewer')) })).data;
    expect(r.set_sizes).toEqual({ development: 1 });
    expect(r.gate_runs[0]).toMatchObject({ label: 'pull request 3', status: 'failed', mean_part: 71.5, verdict: ['FAIL mean part score: 75 -> 71.5'] });
  });
});
