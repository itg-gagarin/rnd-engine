// Costing studio API (server/studio.ts): start from a dropped drawing, recent costings.
import { afterAll, beforeEach, describe, expect, it } from 'vitest';
import { nameFromFile } from '../../server/studio.js';
import { db } from '../../server/db.js';
import { addUser, call, closeDb, cookieFor, resetDb, upload } from '../helpers.js';

beforeEach(resetDb);
afterAll(closeDb);

describe('studio', () => {
  it('names the costing after the drawing file; a repeat gets (2), (3)', async () => {
    const c = cookieFor(await addUser('admin'));
    const a = await call('POST', '/api/studio/start', { cookie: c, body: { file_name: 'C:\\drawings\\BJS - DR1-06261-1 WIDE_DRESSER.dwg' } });
    expect(a.status).toBe(201);
    expect(a.data.product).toMatchObject({ code: 'BJS - DR1-06261-1 WIDE DRESSER', name: 'BJS - DR1-06261-1 WIDE DRESSER', buyer: 'BJS', buyer_table: 'buyer_BJS.json' });
    const b = await call('POST', '/api/studio/start', { cookie: c, body: { file_name: 'BJS - DR1-06261-1 WIDE DRESSER.DWG' } });
    expect(b.data.product.code).toBe('BJS - DR1-06261-1 WIDE DRESSER (2)');
    const d = await call('POST', '/api/studio/start', { cookie: c, body: { file_name: 'bjs - dr1-06261-1 wide dresser.dwg' } });
    expect(d.data.product.code).toBe('bjs - dr1-06261-1 wide dresser (3)');
  });

  it('refuses a drop without a drawing name; a viewer cannot start', async () => {
    expect(() => nameFromFile('.dwg')).toThrow();
    const c = cookieFor(await addUser('admin'));
    expect((await call('POST', '/api/studio/start', { cookie: c, body: {} })).status).toBe(400);
    expect((await call('POST', '/api/studio/start', { cookie: cookieFor(await addUser('viewer')), body: { file_name: 'x.dwg' } })).status).toBe(403);
  });

  it('recent lists each product with its newest run', async () => {
    const c = cookieFor(await addUser('admin'));
    const p = (await call('POST', '/api/studio/start', { cookie: c, body: { file_name: 'NI1.dwg' } })).data.product;
    await call('POST', '/api/studio/start', { cookie: c, body: { file_name: 'empty.dwg' } });
    await upload(c, p.id, 'dwg', 'NI1.dwg', Buffer.alloc(10, 1));
    const run = (await call('POST', `/api/products/${p.id}/runs`, { cookie: c, body: { until: 0 } })).data.run;
    const r = (await call('GET', '/api/studio/recent', { cookie: c })).data.costings;
    expect(r.map((x: any) => [x.code, x.run_id])).toEqual([['NI1', run.id], ['empty', null]]);
  });
});

describe('studio buyer detection', () => {
  it('detects the buyer table and price book from the file name; can be overridden or switched off', async () => {
    const c = cookieFor(await addUser('admin'));
    const pv = (await call('POST', '/api/studio/preview', { cookie: c, body: { file_name: 'BJS - NI1-06261-2 NIGHT STAND.dwg' } })).data;
    expect(pv).toMatchObject({ name: 'BJS - NI1-06261-2 NIGHT STAND', buyer: 'BJS', buyer_table: 'buyer_BJS.json', price_book: 'price_books/april_2025_bjs.json' });
    const a = (await call('POST', '/api/studio/start', { cookie: c, body: { file_name: 'BJS - NI1.dwg' } })).data.product;
    expect(a).toMatchObject({ buyer: 'BJS', buyer_table: 'buyer_BJS.json', price_book: 'price_books/april_2025_bjs.json' });
    const off = (await call('POST', '/api/studio/start', { cookie: c, body: { file_name: 'BJS - NI1.dwg', buyer_table: 'none', price_book: 'none' } })).data.product;
    expect(off).toMatchObject({ buyer: '', buyer_table: null, price_book: null });
    const unknown = (await call('POST', '/api/studio/start', { cookie: c, body: { file_name: 'HOLLAN NS.dwg' } })).data.product;
    expect(unknown).toMatchObject({ buyer_table: null });
    expect((await call('POST', '/api/studio/preview', { cookie: c, body: { file_name: 'subjsx.dwg' } })).data.buyer).toBeNull();   // word boundary
  });
});

describe('studio with Claude drafting (D-20)', () => {
  it('a drawing alone starts a full run only when Claude drafts it', async () => {
    const c = cookieFor(await addUser('admin'));
    const p = (await call('POST', '/api/studio/start', { cookie: c, body: { file_name: 'BJS - NI1.dwg' } })).data.product;
    await upload(c, p.id, 'dwg', 'BJS - NI1.dwg', Buffer.alloc(10, 1));
    const no = await call('POST', `/api/products/${p.id}/runs`, { cookie: c, body: { until: 5 } });
    expect(no.status).toBe(409);
    expect(no.data.error).toMatch(/parts file/);
    const yes = await call('POST', `/api/products/${p.id}/runs`, { cookie: c, body: { until: 5, use_llm: true } });
    expect(yes.status).toBe(201);
    expect(yes.data.run).toMatchObject({ until_stage: 5, use_llm: true });
  });

  it('a person accepts a draft once; its parts and views become the product files; a viewer cannot', async () => {
    const c = cookieFor(await addUser('admin'));
    const p = (await call('POST', '/api/studio/start', { cookie: c, body: { file_name: 'BJS - NI1.dwg' } })).data.product;
    await upload(c, p.id, 'dwg', 'BJS - NI1.dwg', Buffer.alloc(10, 1));
    const run = (await call('POST', `/api/products/${p.id}/runs`, { cookie: c, body: { until: 5, use_llm: true } })).data.run;
    const put = async (name: string, obj: unknown) => {
      const bytes = Buffer.from(JSON.stringify(obj));
      const f = (await db().query(`INSERT INTO product_file (product_id, run_id, kind, file_name, size_bytes, sha256, part_size, part_count, status)
                      VALUES ($1, $2, 'output', $3, $4, $5, 3145728, 1, 'ready') RETURNING id::int`, [p.id, run.id, name, bytes.length, 'a'.repeat(64)])).rows[0];
      await db().query('INSERT INTO file_part (file_id, idx, content) VALUES ($1, 0, $2)', [f.id, bytes]);
    };
    // not finished yet, and not a draft: refused
    expect((await call('POST', `/api/runs/${run.id}/accept-draft`, { cookie: c })).status).toBe(409);
    await db().query(`UPDATE run SET status = 'done', summary = $2 WHERE id = $1`, [run.id, JSON.stringify({ draft: { by: 'claude', accepted: false, parts: 1 } })]);
    expect((await call('POST', `/api/runs/${run.id}/accept-draft`, { cookie: c })).data.error).toMatch(/parts file is missing/);
    await put('parts_resolved.json', { parts: [{ id: 'P1', name: 'top', role: 'top_skin' }] });
    await put('views_draft.json', { views: { front: { axes: ['X', 'Z'], origin: [0, 0], sign: [1, 1], box: [0, 0, 1, 1] } } });
    expect((await call('POST', `/api/runs/${run.id}/accept-draft`, { cookie: cookieFor(await addUser('viewer')) })).status).toBe(403);
    const ok = await call('POST', `/api/runs/${run.id}/accept-draft`, { cookie: c });
    expect(ok.status).toBe(200);
    const files = (await db().query("SELECT kind, file_name FROM product_file WHERE product_id = $1 AND run_id IS NULL AND kind IN ('parts', 'views') ORDER BY kind", [p.id])).rows;
    expect(files.map((f) => f.kind)).toEqual(['parts', 'views']);
    expect(files[0].file_name).toMatch(/Claude draft, run \d+/);
    expect((await call('GET', `/api/runs/${run.id}`, { cookie: c })).data.run.summary.draft).toMatchObject({ accepted: true, accepted_by: 'Test admin' });
    expect((await call('POST', `/api/runs/${run.id}/accept-draft`, { cookie: c })).data.error).toMatch(/already accepted/);
    // the next run uses the accepted files, so it no longer needs Claude
    expect((await call('POST', `/api/products/${p.id}/runs`, { cookie: c, body: { until: 5 } })).status).toBe(201);
  });
});
