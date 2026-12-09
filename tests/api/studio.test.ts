// Costing studio API (server/studio.ts): start from a dropped drawing, recent costings.
import { afterAll, beforeEach, describe, expect, it } from 'vitest';
import { nameFromFile } from '../../server/studio.js';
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
