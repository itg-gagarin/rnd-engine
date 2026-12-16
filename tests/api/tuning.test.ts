// Tuning screen (SPEC 7.5 P-11, D-13; rules in server/tuning.ts). GitHub is replaced by a fake.
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { afterAll, afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { checkValue } from '../../server/tuning.js';
import { db } from '../../server/db.js';
import { addUser, call, closeDb, cookieFor, resetDb } from '../helpers.js';

beforeEach(resetDb);
afterAll(closeDb);
afterEach(() => { vi.unstubAllGlobals(); delete process.env.GITHUB_TUNING_TOKEN; delete process.env.GITHUB_REPOSITORY; });

const SETTINGS = readFileSync(resolve(import.meta.dirname, '..', '..', 'engine', 'standards', 'engine_settings.json'), 'utf8');

/** A fake GitHub that holds the settings file and records what the platform did. */
function fakeGitHub(fail?: string) {
  const calls: { method: string; path: string; body: any }[] = [];
  vi.stubGlobal('fetch', async (url: string, init: RequestInit = {}) => {
    const path = url.replace('https://api.github.com/repos/owner/repo', '');
    const body = init.body ? JSON.parse(init.body as string) : null;
    calls.push({ method: init.method || 'GET', path, body });
    const ok = (d: unknown, status = 200) => new Response(JSON.stringify(d), { status, headers: { 'content-type': 'application/json' } });
    if (fail && path.startsWith(fail)) return ok({ message: 'Resource not accessible by personal access token' }, 403);
    if (path.startsWith('/contents/') && (init.method || 'GET') === 'GET') return ok({ content: Buffer.from(SETTINGS).toString('base64'), sha: 'blob1' });
    if (path.startsWith('/git/ref/heads/')) return ok({ object: { sha: 'commit1' } });
    if (path === '/git/refs') return ok({}, 201);
    if (path.startsWith('/contents/')) return ok({}, 200);
    if (path === '/pulls') return ok({ html_url: 'https://github.com/owner/repo/pull/7' }, 201);
    return ok({ message: 'unexpected' }, 404);
  });
  process.env.GITHUB_TUNING_TOKEN = 'test-token'; process.env.GITHUB_REPOSITORY = 'owner/repo';
  return calls;
}

describe('tuning', () => {
  it('range check uses the same words as ladder.tune check (P-11)', () => {
    expect(checkValue('reconcile.closure_block_min_mm', 5000)).toBe('"reconcile.closure_block_min_mm" = 5000 is outside the safe range 0 to 1000');
    expect(checkValue('reconcile.closure_block_min_mm', 'two')).toBe('"reconcile.closure_block_min_mm" must be a number (got "two")');
    expect(checkValue('llm.auto_apply', 'yes')).toBe('"llm.auto_apply" must be true or false (got "yes")');
    expect(checkValue('nope.x', 1)).toBe('Unknown setting "nope.x"');
    expect(checkValue('habits.min_products', 3)).toBeNull();
  });

  it('shows every setting with its meaning, range and live value (the repository file until something is saved)', async () => {
    const c = cookieFor(await addUser('engine_owner'));
    const r = await call('GET', '/api/tuning', { cookie: c });
    expect(r.status).toBe(200);
    expect(r.data.schema.habits.min_products).toMatchObject({ min: 1, max: 20, type: 'number' });
    expect(r.data.values.habits.min_products).toBe(2);
    expect(r.data.source).toMatch(/repository file/);
  });

  it('without GitHub, a valid proposal is saved and the new file can be downloaded', async () => {
    const c = cookieFor(await addUser('admin'));
    const r = await call('POST', '/api/tuning/proposals', { cookie: c, body: { changes: { 'habits.min_products': 3, 'habits.min_agreement': 0.75 }, reason: 'trial: habits need 3 products' } });
    expect(r.status).toBe(201);
    expect(r.data).toMatchObject({ status: 'saved', pr_url: null, changes: { 'habits.min_products': { old: 2, new: 3 } } });
    expect(Object.keys(r.data.changes)).toEqual(['habits.min_products']);        // unchanged values are left out
    const file = await call('GET', `/api/tuning/proposals/${r.data.id}`, { cookie: c });
    expect(file.data.habits.min_products).toBe(3);
  });

  it('with GitHub, a proposal can still become a pull request on a new branch (the page itself saves live, S4)', async () => {
    const calls = fakeGitHub();
    const c = cookieFor(await addUser('admin'));
    const r = await call('POST', '/api/tuning/proposals', { cookie: c, body: { changes: { 'reconcile.closure_block_min_mm': 100 }, reason: 'fewer blocks on small label boxes' } });
    expect(r.status).toBe(201);
    expect(r.data).toMatchObject({ status: 'pr_opened', pr_url: 'https://github.com/owner/repo/pull/7' });
    expect(calls.find((x) => x.path === '/git/refs')!.body).toEqual({ ref: `refs/heads/tuning/proposal-${r.data.id}`, sha: 'commit1' });
    const put = calls.find((x) => x.method === 'PUT')!;
    expect(put.body.branch).toBe(`tuning/proposal-${r.data.id}`);
    const written = JSON.parse(Buffer.from(put.body.content, 'base64').toString());
    expect(written.reconcile.closure_block_min_mm).toBe(100);
    const pr = calls.find((x) => x.path === '/pulls')!.body;
    expect(pr.base).toBe('main');
    expect(pr.body).toMatch(/fewer blocks on small label boxes/);
    expect(pr.body).toMatch(/ladder.regress/);
  });

  it('saves a change now (S4): checked, logged, live from the next run, regression check queued; an unchanged value saves nothing', async () => {
    const c = cookieFor(await addUser('admin'));
    expect((await call('PUT', '/api/tuning', { cookie: c, body: { changes: { 'habits.min_products': 50 } } })).status).toBe(400);   // outside the safe range
    expect((await call('PUT', '/api/tuning', { cookie: c, body: { changes: { 'llm.flow': 'magic' } } })).status).toBe(400);
    expect((await call('PUT', '/api/tuning', { cookie: cookieFor(await addUser('engineer')), body: { changes: { 'habits.min_products': 3 } } })).status).toBe(403);
    const r = await call('PUT', '/api/tuning', { cookie: c, body: { changes: { 'habits.min_products': 3, 'finishing.visible_code': 'cd' }, reason: 'trial' } });
    expect(r.status).toBe(200);
    expect(r.data).toMatchObject({ saved: true, changes: { 'habits.min_products': { old: 2, new: 3 }, 'finishing.visible_code': { old: 'bc', new: 'cd' } } });
    const g = (await call('GET', '/api/tuning', { cookie: c })).data;
    expect(g.values.habits.min_products).toBe(3); expect(g.source).toMatch(/saved on this page/);
    expect(g.proposals[0]).toMatchObject({ status: 'applied', regress_status: 'queued', reason: 'trial' });
    const file = (await db().query("SELECT content FROM standard_file WHERE kind = 'settings' ORDER BY id DESC LIMIT 1")).rows[0].content.toString();
    expect(JSON.parse(file)).toMatchObject({ habits: { min_products: 3 }, finishing: { visible_code: 'cd' }, llm: { flow: 'crew' } });   // the rest of the repository file kept
    expect((await call('PUT', '/api/tuning', { cookie: c, body: { changes: { 'habits.min_products': 3 } } })).data.saved).toBe(false);
  });

  it('a GitHub refusal keeps the proposal and says so', async () => {
    fakeGitHub('/pulls');
    const c = cookieFor(await addUser('admin'));
    const r = await call('POST', '/api/tuning/proposals', { cookie: c, body: { changes: { 'habits.min_products': 3 }, reason: 'trial: habits need 3 products' } });
    expect(r.status).toBe(502);
    expect(r.data.error).toMatch(/proposal was saved/);
    const list = (await call('GET', '/api/tuning', { cookie: c })).data.proposals;
    expect(list[0]).toMatchObject({ status: 'failed' });
  });

  it('refuses out-of-range values, no reason, no real change; only admin and engine owner may tune', async () => {
    const c = cookieFor(await addUser('admin'));
    const post = (body: object) => call('POST', '/api/tuning/proposals', { cookie: c, body });
    expect((await post({ changes: { 'reconcile.closure_block_min_mm': 5000 }, reason: 'a long enough reason' })).data.error).toMatch(/outside the safe range 0 to 1000/);
    expect((await post({ changes: { 'habits.min_products': 3 }, reason: 'short' })).status).toBe(400);
    expect((await post({ changes: { 'habits.min_products': 2 }, reason: 'a long enough reason' })).data.error).toMatch(/Nothing changes/);
    expect((await call('GET', '/api/tuning', { cookie: cookieFor(await addUser('engineer')) })).status).toBe(403);
  });
});
