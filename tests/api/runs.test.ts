// Engine runs from the platform (SPEC 7.3, rules in server/runs.ts, dispatch in server/dispatch.ts).
import { afterAll, beforeEach, describe, expect, it } from 'vitest';
import { dispatchRun } from '../../server/dispatch.js';
import { db } from '../../server/db.js';
import { addUser, call, closeDb, cookieFor, resetDb, upload } from '../helpers.js';

beforeEach(resetDb);
afterAll(closeDb);

async function product(c: string) {
  return (await call('POST', '/api/products', { cookie: c, body: { code: 'R-1', name: 'Run test' } })).data.product.id as number;
}
const parts = Buffer.from(JSON.stringify({ parts: [{ id: 'P1', name: 'TOP', role: 'panel' }] }));

describe('runs', () => {
  it('needs the drawing and the parts file (and views for stages 3-4); stage 0 needs only the drawing', async () => {
    const c = cookieFor(await addUser('admin'));
    const id = await product(c);
    let r = await call('POST', `/api/products/${id}/runs`, { cookie: c, body: {} });
    expect(r.status).toBe(409);
    expect(r.data.error).toBe('Upload the drawing (DWG or PDF) and the parts file (or key numbers) and the views file first.');
    await upload(c, id, 'dwg', 'a.dwg', Buffer.alloc(10, 1));
    r = await call('POST', `/api/products/${id}/runs`, { cookie: c, body: { until: 0 } });
    expect(r.status).toBe(201);
    expect(r.data.run).toMatchObject({ status: 'queued', until_stage: 0 });
    expect(r.data.run.dispatch_note).toMatch(/engine worker picks it up/);
  });

  it('a PDF alone is a full costing; PDFs dropped together go to the engine as one drawing (D-67, D-68)', async () => {
    const c = cookieFor(await addUser('admin'));
    const id = await product(c);
    const f = (await upload(c, id, 'pdf', 'set.pdf', Buffer.from('%PDF-1.4 made-up'))).data.file.id;
    let r = await call('POST', `/api/products/${id}/runs`, { cookie: c, body: { until: 5, use_llm: true } });
    expect(r.status).toBe(201);
    expect(r.data.run.input_files).toEqual({ pdf: f });
    expect(r.data.run.use_llm).toBe(true);          // the engine uses the AI only if the PDF is a drawing, never for a sheet set
    const g = (await upload(c, id, 'pdf', 'a page 2.pdf', Buffer.from('%PDF-1.4 made-up 2'))).data.file.id;
    await call('POST', `/api/runs/${r.data.run.id}/cancel`, { cookie: c });
    r = await call('POST', `/api/products/${id}/runs`, { cookie: c, body: { until: 5 } });
    expect(r.status).toBe(201);
    expect(r.data.run.input_files.pdf_set).toEqual([g, f]);   // by file name
  });

  it('a PDF costing edited on screen (PDF + parts file) is costed again without a views file (owner, 23 Dec 2026)', async () => {
    const c = cookieFor(await addUser('admin'));
    const id = await product(c);
    await upload(c, id, 'pdf', 'set.pdf', Buffer.from('%PDF-1.4 made-up'));
    await upload(c, id, 'parts', 'p.json', parts);
    const r = await call('POST', `/api/products/${id}/runs`, { cookie: c, body: { until: 5 } });
    expect(r.status).toBe(201);
  });

  it('parts read from an R&D DWG sheet set and edited (DWG + parts file marked from_pdf) are costed without a views file (D-78)', async () => {
    const c = cookieFor(await addUser('admin'));
    const id = await product(c);
    await upload(c, id, 'dwg', 'set.dwg', Buffer.alloc(10, 1));
    await upload(c, id, 'parts', 'p.json', Buffer.from(JSON.stringify({ from_pdf: { sheets: 3 }, parts: [{ id: 'S04', name: 'PANEL', role: 'part', T: 16, W: 532, L: 782, qty: 1, mat: 'm' }] })));
    expect((await call('POST', `/api/products/${id}/runs`, { cookie: c, body: { until: 5 } })).status).toBe(201);
  });

  it('records the exact files used; a later upload does not change an earlier run', async () => {
    const c = cookieFor(await addUser('admin'));
    const id = await product(c);
    const d1 = (await upload(c, id, 'dwg', 'rev1.dwg', Buffer.alloc(10, 1))).data.file.id;
    const p = (await upload(c, id, 'parts', 'p.json', parts)).data.file.id;
    const v = (await upload(c, id, 'views', 'v.json', Buffer.from('{"views":{}}'))).data.file.id;
    const run = (await call('POST', `/api/products/${id}/runs`, { cookie: c, body: {} })).data.run;
    expect(run.input_files).toEqual({ dwg: d1, parts: p, views: v });
    await upload(c, id, 'dwg', 'rev2.dwg', Buffer.alloc(10, 2));
    expect((await call('GET', `/api/runs/${run.id}`, { cookie: c })).data.run.input_files.dwg).toBe(d1);
  });

  it('one product has at most one waiting or running run; cancel frees it; a finished run cannot be cancelled', async () => {
    const c = cookieFor(await addUser('admin'));
    const id = await product(c);
    await upload(c, id, 'dwg', 'a.dwg', Buffer.alloc(10, 1));
    const a = (await call('POST', `/api/products/${id}/runs`, { cookie: c, body: { until: 0 } })).data.run;
    expect((await call('POST', `/api/products/${id}/runs`, { cookie: c, body: { until: 0 } })).status).toBe(409);
    expect((await call('POST', `/api/runs/${a.id}/cancel`, { cookie: c })).status).toBe(200);
    const after = (await call('GET', `/api/runs/${a.id}`, { cookie: c })).data.run;
    expect(after.status).toBe('failed');
    expect(after.error).toMatch(/Cancelled by/);
    expect((await call('POST', `/api/runs/${a.id}/cancel`, { cookie: c })).status).toBe(409);
    expect((await call('POST', `/api/products/${id}/runs`, { cookie: c, body: { until: 0 } })).status).toBe(201);
  });

  it('pause: a waiting run waits, a running one is asked to stop after its step; resume queues it again, never beside another run', async () => {
    const c = cookieFor(await addUser('admin'));
    const id = await product(c);
    await upload(c, id, 'dwg', 'a.dwg', Buffer.alloc(10, 1));
    const a = (await call('POST', `/api/products/${id}/runs`, { cookie: c, body: { until: 0 } })).data.run;
    expect((await call('POST', `/api/runs/${a.id}/pause`, { cookie: c })).data).toEqual({ paused: a.id, now: true });
    expect((await call('GET', `/api/runs/${a.id}`, { cookie: c })).data.run.status).toBe('paused');
    const b = (await call('POST', `/api/products/${id}/runs`, { cookie: c, body: { until: 0 } })).data.run;   // a paused run does not block a new one
    expect((await call('POST', `/api/runs/${a.id}/resume`, { cookie: c })).status).toBe(409);               // but resuming beside it is refused
    await db().query("UPDATE run SET status = 'running' WHERE id = $1", [b.id]);
    expect((await call('POST', `/api/runs/${b.id}/pause`, { cookie: c })).data.now).toBe(false);
    const rb = (await call('GET', `/api/runs/${b.id}`, { cookie: c })).data.run;
    expect([rb.status, rb.stop_requested]).toEqual(['running', 'pause']);                                     // the worker stops it after its step
    await db().query("UPDATE run SET status = 'done', stop_requested = NULL WHERE id = $1", [b.id]);
    expect((await call('POST', `/api/runs/${a.id}/resume`, { cookie: c })).status).toBe(200);
    expect((await call('GET', `/api/runs/${a.id}`, { cookie: c })).data.run.status).toBe('queued');
    expect((await call('POST', `/api/runs/${a.id}/resume`, { cookie: c })).status).toBe(409);
  });

  it('a viewer sees runs but cannot start or cancel one; a bad stage number is refused', async () => {
    const a = cookieFor(await addUser('admin'));
    const v = cookieFor(await addUser('viewer'));
    const id = await product(a);
    await upload(a, id, 'dwg', 'a.dwg', Buffer.alloc(10, 1));
    expect((await call('POST', `/api/products/${id}/runs`, { cookie: a, body: { until: 3 } })).status).toBe(400);
    const run = (await call('POST', `/api/products/${id}/runs`, { cookie: a, body: { until: 0 } })).data.run;
    expect((await call('POST', `/api/products/${id}/runs`, { cookie: v, body: {} })).status).toBe(403);
    expect((await call('POST', `/api/runs/${run.id}/cancel`, { cookie: v })).status).toBe(403);
    expect((await call('GET', `/api/products/${id}/runs`, { cookie: v })).data.runs).toHaveLength(1);
  });

  it('shows the summary and the output files written by the worker', async () => {
    const c = cookieFor(await addUser('admin'));
    const id = await product(c);
    await upload(c, id, 'dwg', 'a.dwg', Buffer.alloc(10, 1));
    const run = (await call('POST', `/api/products/${id}/runs`, { cookie: c, body: { until: 0 } })).data.run;
    await db().query(`UPDATE run SET status = 'done', summary = $2 WHERE id = $1`, [run.id, JSON.stringify({ stages: { '5 cost': { totals: { selling: 88.08 } } } })]);
    await db().query(`INSERT INTO product_file (product_id, run_id, kind, file_name, size_bytes, sha256, part_size, part_count, status)
                      VALUES ($1, $2, 'output', 'MBF_costing.xlsx', 1, $3, 3145728, 1, 'ready')`, [id, run.id, 'a'.repeat(64)]);
    const g = (await call('GET', `/api/runs/${run.id}`, { cookie: c })).data;
    expect(g.outputs.map((o: any) => o.file_name)).toEqual(['MBF_costing.xlsx']);
    expect((await call('GET', `/api/products/${id}/runs`, { cookie: c })).data.runs[0].selling).toBe('88.08');
  });
});

describe('dispatch to GitHub Actions', () => {
  it('sends only the run id, with the token, to the engine-run workflow', async () => {
    process.env.GITHUB_DISPATCH_TOKEN = 'test-token'; process.env.GITHUB_REPOSITORY = 'owner/repo'; process.env.ENGINE_WORKFLOW_REF = 'main';
    try {
      let seen: any = null;
      const fake = (async (url: string, init: RequestInit) => { seen = { url, init }; return new Response(null, { status: 204 }); }) as unknown as typeof fetch;
      const r = await dispatchRun(42, fake);
      expect(r.started).toBe(true);
      expect(seen.url).toBe('https://api.github.com/repos/owner/repo/actions/workflows/engine-run.yml/dispatches');
      expect(JSON.parse(seen.init.body)).toEqual({ ref: 'main', inputs: { run_id: '42' } });
      expect(seen.init.headers.authorization).toBe('Bearer test-token');
      const refused = await dispatchRun(43, (async () => new Response('Bad credentials', { status: 401 })) as unknown as typeof fetch);
      expect(refused).toMatchObject({ started: false });
      expect(refused.note).toMatch(/stays queued/);
    } finally {
      delete process.env.GITHUB_DISPATCH_TOKEN; delete process.env.GITHUB_REPOSITORY; delete process.env.ENGINE_WORKFLOW_REF;
    }
  });
});

describe('Ask Claude (D-14)', () => {
  it('a run records whether it asks Claude; the run page lists its Claude calls; admin shows the cost', async () => {
    const c = cookieFor(await addUser('admin'));
    const id = (await call('POST', '/api/products', { cookie: c, body: { code: 'L-1', name: 'x' } })).data.product.id;
    await upload(c, id, 'dwg', 'a.dwg', Buffer.alloc(10, 1));
    expect((await call('POST', `/api/products/${id}/runs`, { cookie: c, body: { until: 0, use_llm: 'yes' } })).status).toBe(400);
    const run = (await call('POST', `/api/products/${id}/runs`, { cookie: c, body: { until: 0, use_llm: true } })).data.run;
    expect(run.use_llm).toBe(true);
    await db().query(`INSERT INTO llm_call (run_id, stage, task, model, status, cache_hit, input_tokens, output_tokens, cost_usd)
                      VALUES ($1, '0b notes', 'notes', 'claude-opus-5-5', 'answered', false, 9000, 800, 0.052),
                             ($1, '0b notes', 'notes', 'claude-opus-5-5', 'cached', true, 0, 0, null)`, [run.id]);
    const g = (await call('GET', `/api/runs/${run.id}`, { cookie: c })).data;
    expect(g.llm_calls.map((x: any) => [x.status, x.cache_hit])).toEqual([['answered', false], ['cached', true]]);
    const a = (await call('GET', '/api/admin/overview', { cookie: c })).data.claude;
    expect(a).toMatchObject({ calls: 2, cache_hits: 1, runs: 1, tokens: 9800, problems: 0 });
    expect(a.cost_usd).toBeCloseTo(0.052);
    expect(a.median_cost_usd_per_run).toBeCloseTo(0.052);
    expect(a.all_time).toMatchObject({ calls: 2, tokens: 9800 });                        // money and tokens since the start
    expect(a.by_stage).toEqual([expect.objectContaining({ stage: '0b notes', calls: 2, tokens: 9800 })]);
  });
});
