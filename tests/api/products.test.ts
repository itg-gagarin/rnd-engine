// Products (SPEC 7.2, rules in server/products.ts).
import { readdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { afterAll, beforeEach, describe, expect, it } from 'vitest';
import { BUYER_TABLES, PRICE_BOOKS } from '../../server/standards.js';
import { addUser, auditActions, call, closeDb, cookieFor, resetDb, upload } from '../helpers.js';

beforeEach(resetDb);
afterAll(closeDb);

const NI1 = { code: 'NI1-06261-2', name: 'Nightstand', buyer: 'BJS', buyer_table: 'buyer_BJS.json', price_book: 'price_books/april_2025_bjs.json' };

describe('products', () => {
  it('the buyer tables and price books offered are exactly the files in engine/standards', () => {
    const std = resolve(import.meta.dirname, '..', '..', 'engine', 'standards');
    const tables = readdirSync(std).filter((f) => /^(buyer|collection)_.*\.json$/.test(f)).sort();
    const books = readdirSync(resolve(std, 'price_books')).filter((f) => f.endsWith('.json')).map((f) => `price_books/${f}`).sort();
    expect([...BUYER_TABLES].sort()).toEqual(tables);
    expect([...PRICE_BOOKS].sort()).toEqual(books);
  });

  it('an admin creates, lists, changes and reads a product; every change is in the audit log', async () => {
    const c = cookieFor(await addUser('admin'));
    const r = await call('POST', '/api/products', { cookie: c, body: NI1 });
    expect(r.status).toBe(201);
    const id = r.data.product.id;
    expect((await call('GET', '/api/products', { cookie: c })).data.products).toHaveLength(1);
    const u = await call('PATCH', `/api/products/${id}`, { cookie: c, body: { name: 'Nightstand 2 drawers', in_sample: true } });
    expect(u.data.product).toMatchObject({ name: 'Nightstand 2 drawers', in_sample: true, code: NI1.code });
    const g = await call('GET', `/api/products/${id}`, { cookie: c });
    expect(g.data.product.buyer_table).toBe('buyer_BJS.json');
    expect(g.data.files).toEqual([]);
    expect(await auditActions()).toEqual(['product.create', 'product.update']);
  });

  it('refuses a duplicate code (any letter case), a missing name and an unknown buyer table', async () => {
    const c = cookieFor(await addUser('admin'));
    await call('POST', '/api/products', { cookie: c, body: NI1 });
    expect((await call('POST', '/api/products', { cookie: c, body: { ...NI1, code: 'ni1-06261-2' } })).status).toBe(409);
    expect((await call('POST', '/api/products', { cookie: c, body: { ...NI1, code: 'X1', name: ' ' } })).status).toBe(400);
    expect((await call('POST', '/api/products', { cookie: c, body: { ...NI1, code: 'X2', buyer_table: 'buyer_NOPE.json' } })).status).toBe(400);
    expect((await call('POST', '/api/products', { cookie: c, body: { ...NI1, code: 'X3', in_sample: 'yes' } })).status).toBe(400);
  });

  it('a viewer can see products but not create, change or delete them (P-04)', async () => {
    const a = cookieFor(await addUser('admin'));
    const v = cookieFor(await addUser('viewer'));
    const id = (await call('POST', '/api/products', { cookie: a, body: NI1 })).data.product.id;
    expect((await call('GET', `/api/products/${id}`, { cookie: v })).status).toBe(200);
    expect((await call('POST', '/api/products', { cookie: v, body: { ...NI1, code: 'V1' } })).status).toBe(403);
    expect((await call('PATCH', `/api/products/${id}`, { cookie: v, body: { name: 'x' } })).status).toBe(403);
    expect((await call('DELETE', `/api/products/${id}`, { cookie: v })).status).toBe(403);
    expect((await call('POST', `/api/products/${id}/files`, { cookie: v, body: {} })).status).toBe(403);
  });

  it('deleting a product hides it, clears its file contents, keeps the records, and frees its code', async () => {
    const c = cookieFor(await addUser('admin'));
    const id = (await call('POST', '/api/products', { cookie: c, body: NI1 })).data.product.id;
    expect((await upload(c, id, 'dwg', 'a.dwg', Buffer.alloc(5000, 7))).status).toBe(200);
    const d = await call('DELETE', `/api/products/${id}`, { cookie: c });
    expect(d.data).toEqual({ deleted: id, files_cleared: 1 });
    expect((await call('GET', `/api/products/${id}`, { cookie: c })).status).toBe(404);
    const { db } = await import('../../server/db.js');
    expect((await db().query('SELECT count(*)::int n FROM file_part')).rows[0].n).toBe(0);
    expect((await db().query("SELECT status FROM product_file")).rows).toEqual([{ status: 'purged' }]);
    expect((await call('POST', '/api/products', { cookie: c, body: NI1 })).status).toBe(201);
  });
});
