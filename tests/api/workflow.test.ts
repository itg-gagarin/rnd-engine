// Run again, edit and recost, compare with a manual costing, Claude usage, uploaded standards (server/workflow.ts,
// server/standards.ts; D-24).
import { afterAll, beforeEach, describe, expect, it } from 'vitest';
import { readFileSync } from 'node:fs';
import { db } from '../../server/db.js';
import { parseSuppliers } from '../../server/masterdata.js';
import { categoryOf, priceNumber } from '../../server/pricing.js';
import { addUser, call, closeDb, cookieFor, resetDb, upload } from '../helpers.js';

beforeEach(resetDb);
afterAll(closeDb);

const partsFile = { parts: [{ id: 'P1', name: 'top', role: 'top_skin', T: 6, W: 400, L: 500, qty: 1, mat: 'm' }, { id: 'P2', name: 'side', role: 'side_skin', T: 6, W: 400, L: 600, qty: 2, mat: 'm' }],
                    hardware: [['Drawer handle A4238', 1, null, 'drawn']], price_factors: { DLC: 0.16, FOH: 0.09, MARGIN: 0.125, DEFECT: 0 } };

async function finishedRun(c: string, opts: { draft?: boolean } = {}) {
  const p = (await call('POST', '/api/studio/start', { cookie: c, body: { file_name: 'BJS - NI1.dwg' } })).data.product;
  await upload(c, p.id, 'dwg', 'BJS - NI1.dwg', Buffer.alloc(10, 1));
  if (!opts.draft) {
    await upload(c, p.id, 'parts', 'parts.json', Buffer.from(JSON.stringify(partsFile)));
    await upload(c, p.id, 'views', 'views.json', Buffer.from('{"views":{}}'));
  }
  const run = (await call('POST', `/api/products/${p.id}/runs`, { cookie: c, body: { until: 5, use_llm: !!opts.draft } })).data.run;
  await db().query(`UPDATE run SET status = 'done', summary = $2 WHERE id = $1`, [run.id, JSON.stringify(opts.draft ? { draft: { by: 'claude', accepted: false } } : { stages: {} })]);
  const put = async (name: string, bytes: Buffer) => {
    const f = (await db().query(`INSERT INTO product_file (product_id, run_id, kind, file_name, size_bytes, sha256, part_size, part_count, status)
                    VALUES ($1, $2, 'output', $3, $4, $5, 3145728, 1, 'ready') RETURNING id::int`, [p.id, run.id, name, bytes.length, 'a'.repeat(64)])).rows[0];
    await db().query('INSERT INTO file_part (file_id, idx, content) VALUES ($1, 0, $2)', [f.id, bytes]);
  };
  if (opts.draft) { await put('parts_resolved.json', Buffer.from(JSON.stringify(partsFile))); await put('views_draft.json', Buffer.from('{"views":{}}')); }
  return { p, run, put };
}

describe('run again and edit', () => {
  it('runs a finished run again with the same choices; not while it is still running', async () => {
    const c = cookieFor(await addUser('admin'));
    const { run } = await finishedRun(c);
    const again = await call('POST', `/api/runs/${run.id}/rerun`, { cookie: c });
    expect(again.status).toBe(201);
    expect(again.data.run).toMatchObject({ until_stage: 5, use_llm: false, status: 'queued' });
    expect((await call('POST', `/api/runs/${again.data.run.id}/rerun`, { cookie: c })).status).toBe(409);
  });

  it('saves edits as a new parts file with the edited fields locked, and costs it without Claude', async () => {
    const c = cookieFor(await addUser('admin'));
    const { p, run } = await finishedRun(c, { draft: true });
    expect((await call('POST', `/api/runs/${run.id}/recost`, { cookie: c, body: { edits: [{ id: 'X99', L: 1 }] } })).data.error).toMatch(/added by a rule/);
    expect((await call('POST', `/api/runs/${run.id}/recost`, { cookie: c, body: { edits: [{ id: 'P1', mat: 'gold' }] } })).status).toBe(400);
    const r = await call('POST', `/api/runs/${run.id}/recost`, { cookie: c, body: { edits: [{ id: 'P1', L: 520, qty: 2 }] } });
    expect(r.status).toBe(201);
    expect(r.data.run).toMatchObject({ use_llm: false, until_stage: 5 });
    const f = (await db().query("SELECT id::int, file_name FROM product_file WHERE product_id = $1 AND kind = 'parts' AND run_id IS NULL ORDER BY id DESC LIMIT 1", [p.id])).rows[0];
    expect(f.file_name).toMatch(/edited, from run/);
    const bytes = Buffer.concat((await db().query('SELECT content FROM file_part WHERE file_id = $1 ORDER BY idx', [f.id])).rows.map((x) => x.content));
    const top = JSON.parse(bytes.toString()).parts[0];
    expect(top).toMatchObject({ L: 520, qty: 2 });
    expect(Object.keys(top.locked)).toEqual(['L', 'qty']);
  });

  it('a part can be named on screen (an AI proposal for an empty title block, D-77); a bad name is refused', async () => {
    const c = cookieFor(await addUser('admin'));
    const { p, run } = await finishedRun(c, { draft: true });
    expect((await call('POST', `/api/runs/${run.id}/recost`, { cookie: c, body: { edits: [{ id: 'P1', name: '<script>' }] } })).status).toBe(400);
    expect((await call('POST', `/api/runs/${run.id}/recost`, { cookie: c, body: { edits: [{ id: 'P1', name: '  SUPPORT  KLOS ENGSEL ', qty: 2 }] } })).status).toBe(201);
    const f = (await db().query("SELECT id::int FROM product_file WHERE product_id = $1 AND kind = 'parts' AND run_id IS NULL ORDER BY id DESC LIMIT 1", [p.id])).rows[0];
    const bytes = Buffer.concat((await db().query('SELECT content FROM file_part WHERE file_id = $1 ORDER BY idx', [f.id])).rows.map((x) => x.content));
    expect(JSON.parse(bytes.toString()).parts[0]).toMatchObject({ name: 'SUPPORT KLOS ENGSEL', qty: 2 });
  });
});

describe('cost summary and hardware edits (owner, 16 Dec 2026)', () => {
  it('changes labour, overhead, margin and defect, and a hardware line, then costs again; checks the values', async () => {
    const c = cookieFor(await addUser('admin'));
    const { p, run } = await finishedRun(c, { draft: true });
    expect((await call('POST', `/api/runs/${run.id}/recost`, { cookie: c, body: {} })).data.error).toMatch(/Nothing was changed/);
    expect((await call('POST', `/api/runs/${run.id}/recost`, { cookie: c, body: { price_factors: { DLC: 0.7 } } })).status).toBe(400);
    expect((await call('POST', `/api/runs/${run.id}/recost`, { cookie: c, body: { price_factors: { DLC: 0.4, FOH: 0.3, MARGIN: 0.25 } } })).data.error).toMatch(/below 90 %/);
    expect((await call('POST', `/api/runs/${run.id}/recost`, { cookie: c, body: { hardware: [{ name: 'Gold knob', price: 1 }] } })).status).toBe(409);
    const r = await call('POST', `/api/runs/${run.id}/recost`, { cookie: c, body: { price_factors: { DLC: 0.17, FOH: 0.1 }, hardware: [{ name: 'Drawer handle A4238', price: 20000, qty: 2 }] } });
    expect(r.status).toBe(201);
    const f = (await db().query("SELECT id::int FROM product_file WHERE product_id = $1 AND kind = 'parts' AND run_id IS NULL ORDER BY id DESC LIMIT 1", [p.id])).rows[0];
    const b = JSON.parse(Buffer.concat((await db().query('SELECT content FROM file_part WHERE file_id = $1 ORDER BY idx', [f.id])).rows.map((x) => x.content)).toString());
    expect(b.price_factors).toEqual({ DLC: 0.17, FOH: 0.1, MARGIN: 0.125, DEFECT: 0 });
    expect(b.hardware[0].slice(0, 3)).toEqual(['Drawer handle A4238', 2, 20000]);
    const o = (await call('GET', `/api/products/${p.id}/overview`, { cookie: c })).data;          // the product page's dashboard
    expect(o.product.id).toBe(p.id);
    expect(o.runs.map((x: any) => x.kind)).toEqual(['cost', 'cost']);
  });

  it('the finishing system, or no finishing, is chosen in the cost summary (owner, 18 Dec 2026)', async () => {
    const c = cookieFor(await addUser('admin'));
    const { p, run } = await finishedRun(c, { draft: true });
    expect((await call('POST', `/api/runs/${run.id}/recost`, { cookie: c, body: { finishing: 'gold leaf' } })).status).toBe(400);
    const r = await call('POST', `/api/runs/${run.id}/recost`, { cookie: c, body: { finishing: 'none', price_factors: { MARGIN: 0.07, DEFECT: 0.04 } } });
    expect(r.status).toBe(201);
    const f = (await db().query("SELECT id::int FROM product_file WHERE product_id = $1 AND kind = 'parts' AND run_id IS NULL ORDER BY id DESC LIMIT 1", [p.id])).rows[0];
    const b = JSON.parse(Buffer.concat((await db().query('SELECT content FROM file_part WHERE file_id = $1 ORDER BY idx', [f.id])).rows.map((x) => x.content)).toString());
    expect(b.finishing_system).toBe('none');
    expect(b.price_factors).toMatchObject({ MARGIN: 0.07, DEFECT: 0.04 });
  });
});

describe('edits saved as a draft (owner, 24 Dec 2026: they were lost on a refresh)', () => {
  it('keeps the typed edits on the run, returns them with the run, clears them; checks what may be saved', async () => {
    const admin = await addUser('admin'); const c = cookieFor(admin);
    const run = (await finishedRun(c)).run.id;
    const body = { parts: { P1: { T: '9', mat: 'p' } }, hardware: {}, factors: { MARGIN: '7' }, finishing: 'none' };
    expect((await call('PUT', `/api/runs/${run}/draft`, { cookie: c, body })).status).toBe(200);
    const got = (await call('GET', `/api/runs/${run}`, { cookie: c })).data.run.draft_edits;
    expect([got.parts.P1, got.factors, got.finishing]).toEqual([{ T: '9', mat: 'p' }, { MARGIN: '7' }, 'none']);
    expect((await call('PUT', `/api/runs/${run}/draft`, { cookie: c, body: { parts: { P1: { price: '1' } } } })).status).toBe(400);
    expect((await call('PUT', `/api/runs/${run}/draft`, { cookie: cookieFor(await addUser('viewer')), body })).status).toBe(403);
    expect((await call('PUT', `/api/runs/${run}/draft`, { cookie: c, body: {} })).status).toBe(200);
    expect((await call('GET', `/api/runs/${run}`, { cookie: c })).data.run.draft_edits).toBeNull();
  });
});

describe('compare with a manual costing', () => {
  it('needs the uploaded workbook and a costed run; starts a comparison run; lists it', async () => {
    const c = cookieFor(await addUser('admin'));
    const { p, run, put } = await finishedRun(c);
    expect((await call('POST', `/api/runs/${run.id}/compare`, { cookie: c, body: { file_id: 999 } })).status).toBe(400);
    const wb = (await upload(c, p.id, 'rnd_workbook', 'manual.xlsx', Buffer.alloc(20, 3))).data.file.id;
    expect((await call('POST', `/api/runs/${run.id}/compare`, { cookie: c, body: { file_id: wb } })).data.error).toMatch(/no final parts list/);
    await put('bom_final.json', Buffer.from('{}')); await put('MBF_costing.xlsx', Buffer.alloc(5, 1));
    const r = await call('POST', `/api/runs/${run.id}/compare`, { cookie: c, body: { file_id: wb, sheet: 'Tgl - Ket' } });
    expect(r.status).toBe(201);
    expect(r.data.run).toMatchObject({ kind: 'compare', source_run_id: run.id });
    expect((await call('GET', '/api/compare', { cookie: c })).data.compares).toHaveLength(1);
    expect((await call('POST', `/api/runs/${run.id}/compare`, { cookie: cookieFor(await addUser('engineer')), body: { file_id: wb } })).status).toBe(403);
  });
});

describe('Claude usage', () => {
  it('sums tokens and USD per agent, per run and per day; only admin / engine owner', async () => {
    const c = cookieFor(await addUser('admin'));
    const { run } = await finishedRun(c);
    await db().query(`INSERT INTO llm_call (run_id, stage, task, model, status, cache_hit, input_tokens, output_tokens, cost_usd) VALUES
      ($1, '4 drafter', 'drafter', 'claude-opus-5-5', 'answered', false, 1000, 500, 0.8), ($1, '2 readers', 'reader', 'claude-opus-5-5', 'answered', false, 200, 50, 0.1)`, [run.id]);
    const u = (await call('GET', '/api/usage', { cookie: c })).data;
    expect(u.total).toMatchObject({ calls: 2, tokens: 1750 });
    expect(u.total.cost_usd).toBeCloseTo(0.9);
    expect(u.by_agent[0]).toMatchObject({ task: 'drafter', calls: 1, tokens: 1500 });
    expect(u.by_run[0]).toMatchObject({ run_id: run.id, calls: 2 });
    expect((await call('GET', '/api/usage', { cookie: cookieFor(await addUser('engineer')) })).status).toBe(403);
  });
});

describe('standards and master data', () => {
  const b64 = (x: unknown) => Buffer.from(typeof x === 'string' ? x : JSON.stringify(x)).toString('base64');
  it('checks engine files, keeps references, uses the newest per target, and offers uploaded buyer tables', async () => {
    const c = cookieFor(await addUser('admin'));
    expect((await call('POST', '/api/standards', { cookie: c, body: { kind: 'buyer_table', file_name: 'buyer_XYZ.json', content_base64: b64('not json') } })).status).toBe(400);
    expect((await call('POST', '/api/standards', { cookie: c, body: { kind: 'buyer_table', file_name: 'xyz.json', content_base64: b64({}) } })).status).toBe(400);
    expect((await call('POST', '/api/standards', { cookie: c, body: { kind: 'known_product', file_name: 'K1.json', content_base64: b64({ parts: [] }) } })).status).toBe(400);
    // D-80: the routing knowledge base goes to routing_kb.json; it must have the built shape
    expect((await call('POST', '/api/standards', { cookie: c, body: { kind: 'routing_kb', file_name: 'routing_kb.json', content_base64: b64({ types: [] }) } })).status).toBe(400);
    const rk = await call('POST', '/api/standards', { cookie: c, body: { kind: 'routing_kb', file_name: 'routing_kb.json',
      content_base64: b64({ types: ['PANEL'], steps: [['F-PRS57', 'Multi Bor 1']], families: [{ label: 'x', parts: [[0, 1, [0]]] }], built_from: { families: 1, parts: 1 }, accuracy: { high: { precision: 0.9 } } }) } });
    expect(rk.status).toBe(201);
    expect(rk.data.file).toMatchObject({ target_path: 'routing_kb.json' });
    const a = await call('POST', '/api/standards', { cookie: c, body: { kind: 'buyer_table', file_name: 'buyer_XYZ.json', content_base64: b64({ buyer: 'XYZ' }) } });
    expect(a.data.file).toMatchObject({ target_path: 'buyer_XYZ.json' });
    await call('POST', '/api/standards', { cookie: c, body: { kind: 'buyer_table', file_name: 'buyer_XYZ.json', content_base64: b64({ buyer: 'XYZ', v: 2 }) } });
    const k = await call('POST', '/api/standards', { cookie: c, body: { kind: 'known_product', file_name: 'K1.json', code: 'K1-001', type: 'nightstand', content_base64: b64(partsFile) } });
    expect(k.data.file.target_path).toBe('known_products/K1.json');
    const ref = await call('POST', '/api/standards', { cookie: c, body: { kind: 'reference', file_name: 'Costing standard.pdf', content_base64: b64('%PDF') } });
    expect(ref.data.file.target_path).toBeNull();
    const list = (await call('GET', '/api/standards', { cookie: c })).data.uploads;
    expect(list.filter((x: any) => x.target_path === 'buyer_XYZ.json').map((x: any) => x.in_use)).toEqual([true, false]);
    const pv = (await call('POST', '/api/studio/preview', { cookie: c, body: { file_name: 'x.dwg' } })).data;
    expect(pv.buyer_tables).toContain('buyer_XYZ.json');
    expect((await call('DELETE', `/api/standards/${a.data.file.id}`, { cookie: cookieFor(await addUser('engineer')) })).status).toBe(403);
    expect((await call('GET', `/api/standards/${ref.data.file.id}`, { cookie: c })).data.file_name).toBe('Costing standard.pdf');
  });

  it('prices (S2): a price list from the template becomes the master price book; the exchange rate is one rate by month', async () => {
    expect(priceNumber('26,755')).toBe(26755); expect(priceNumber('26.755,50')).toBe(26755.5); expect(priceNumber('4.5')).toBe(4.5); expect(priceNumber('')).toBeNull();
    const c = cookieFor(await addUser('admin'));
    expect((await call('POST', '/api/standards', { cookie: c, body: { kind: 'fx', fx: '900', month: '2026-12' } })).status).toBe(400);
    expect((await call('POST', '/api/standards', { cookie: c, body: { kind: 'fx', fx: '16,000', month: 'Dec' } })).status).toBe(400);
    const fx = await call('POST', '/api/standards', { cookie: c, body: { kind: 'fx', fx: '16,000', month: '2026-12' } });
    expect(fx.data.file).toMatchObject({ target_path: 'pricing_fx.json' });
    const csv = ['Category,Item,Unit,Currency,Price,Notes', 'Panel,MDF Karet / Local CARB P2 NON FSC T= 6,IDR/lbr,IDR,"81,000",', 'Panel,Not a form item,IDR/lbr,IDR,1,',
                 'Kayu,MAHONI NON FSC,USD/m3,USD,400,', ...'ABCDE'.split('').map((f, i) => `Finishing,NC Stn 4-Stp High - ${f},USD/m2,USD,${5 - i},`),
                 'Finishing,ME - A,USD/m2,USD,3,', 'Hardware,drawer handle,IDR/pc,IDR,26250,', 'Hardware,hanger bolt,IDR/pc,IDR,,', 'Chairs,x,,,1,'].join('\n');
    expect((await call('POST', '/api/standards', { cookie: c, body: { kind: 'price_list', file_name: 'prices.csv', content_base64: b64(csv) } })).status).toBe(400);   // no month
    const up = await call('POST', '/api/standards', { cookie: c, body: { kind: 'price_list', file_name: 'prices.csv', month: '2026-12', content_base64: b64(csv) } });
    expect(up.status).toBe(201); expect(up.data.file.target_path).toBe('price_books/master.json');
    const row = (await call('GET', '/api/standards', { cookie: c })).data.uploads.find((x: any) => x.kind === 'price_list');
    expect(row.meta).toMatchObject({ month: '2026-12', fx: '16000', items: '3', finishing_systems: '1', hardware: '1', without_price: '1' });
    expect(row.meta.warnings).toMatch(/not in the MBF form.*Not a form item/); expect(row.meta.warnings).toMatch(/ME: not every face/); expect(row.meta.warnings).toMatch(/1 rows not read\. Categories not understood: "Chairs" 1/);
    // purchasing's own category names are understood (17 Dec 2026: an upload lost 238 rows without saying which names)
    expect(['HW', 'Aksesoris', 'kayu solid', 'Cat', 'Board', 'Hardware & Accessories'].map((x) => categoryOf(x))).toEqual(['Hardware', 'Hardware', 'Kayu', 'Finishing', 'Panel', 'Hardware']);
    const book = JSON.parse(Buffer.from((await call('GET', `/api/standards/${up.data.file.id}`, { cookie: c })).data.content_base64, 'base64').toString());
    expect(book).toMatchObject({ month: '2026-12-01', fx: 16000, finishing: { 'NC Stn 4-Stp High': [5, 4, 3, 2, 1] }, hardware: { 'drawer handle': { value: 26250 } } });
    expect(book.items['MDF Karet / Local CARB P2 NON FSC T= 6'].value).toBe(81000);
    const pv = (await call('POST', '/api/studio/preview', { cookie: c, body: { file_name: 'x.dwg' } })).data;
    expect(pv.price_books).not.toContain('price_books/master.json');
  });

  it('supplier master data: Excel, CSV or JSON; the newest list fills the dropdown; a product takes a supplier from it or none', async () => {
    const xl = parseSuppliers(readFileSync(new URL('../fixtures/suppliers_example.xlsx', import.meta.url)), 'suppliers_example.xlsx');
    expect(xl).toEqual([{ code: 'SUP-001', name: 'PT Contoh Kayu' }, { code: 'SUP-002', name: 'CV Contoh Papan & Co' }]);
    expect(parseSuppliers(Buffer.from('Nama\nPT Tanpa Kode\n'), 'a.csv')).toEqual([{ code: null, name: 'PT Tanpa Kode' }]);   // no code: none invented
    const c = cookieFor(await addUser('admin'));
    expect((await call('POST', '/api/standards', { cookie: c, body: { kind: 'supplier', file_name: 's.pdf', content_base64: b64('%PDF') } })).status).toBe(400);
    const up = await call('POST', '/api/standards', { cookie: c, body: { kind: 'supplier', file_name: 'suppliers.csv', content_base64: b64('Code;Name\nS-1;PT Satu\nS-2;PT Dua\n') } });
    expect(up.status).toBe(201);
    const pv = (await call('POST', '/api/studio/preview', { cookie: c, body: { file_name: 'x.dwg' } })).data;
    expect(pv.suppliers).toEqual([{ code: 'S-1', name: 'PT Satu' }, { code: 'S-2', name: 'PT Dua' }]);
    const list = (await call('GET', '/api/standards', { cookie: c })).data.uploads;
    expect(list[0]).toMatchObject({ kind: 'supplier', in_use: true, meta: { count: '2' } });
    const p = (await call('POST', '/api/studio/start', { cookie: c, body: { file_name: 'Chair A.dwg', supplier: 'S-2', rnd_sizing: false } })).data.product;
    expect(p).toMatchObject({ supplier: 'S-2', rnd_sizing: false });
    expect((await call('PATCH', `/api/products/${p.id}`, { cookie: c, body: { supplier: 'S-9' } })).status).toBe(400);        // not in the master data
    expect((await call('PATCH', `/api/products/${p.id}`, { cookie: c, body: { supplier: null, rnd_sizing: true } })).data.product).toMatchObject({ supplier: null, rnd_sizing: true });
  });
});
