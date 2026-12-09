// Key numbers for the parts generator (D-14 steps 3-4; rules in server/keynumbers.ts).
import { readdirSync } from 'node:fs';
import { resolve } from 'node:path';
import { afterAll, beforeEach, describe, expect, it } from 'vitest';
import { PRODUCT_TYPES } from '../../server/keynumbers.js';
import { addUser, call, closeDb, cookieFor, resetDb, upload } from '../helpers.js';

beforeEach(resetDb);
afterAll(closeDb);

const KEY = { product_type: 'nightstand', size: { W: 610, D: 457, H: 610 }, layout: { top_T: 38, Hc: 192, drawers: [{ face_W: 511, face_H: 185, box_depth: 360, n: 1, x0: 49.5, z0: 382.5 }] },
  source: { W: 'label 610 front view' } };

async function setup() {
  const c = cookieFor(await addUser('admin'));
  const id = (await call('POST', '/api/products', { cookie: c, body: { code: 'K-1', name: 'x' } })).data.product.id;
  return { c, id };
}

describe('key numbers', () => {
  it('product types offered = the templates in engine/standards/templates', () => {
    const files = readdirSync(resolve(import.meta.dirname, '..', '..', 'engine', 'standards', 'templates')).filter((f) => f.endsWith('.json')).map((f) => f.slice(0, -5));
    expect([...PRODUCT_TYPES].sort()).toEqual(files.sort());
  });

  it('save and read back; each save is a new version; acknowledgements in the file are kept', async () => {
    const { c, id } = await setup();
    expect((await call('PUT', `/api/products/${id}/key-numbers`, { cookie: c, body: KEY })).status).toBe(200);
    await upload(c, id, 'dwg', 'a.dwg', Buffer.alloc(10, 1));
    // no parts file: acknowledgements go into the key-numbers file
    expect((await call('POST', `/api/products/${id}/acknowledge`, { cookie: c, body: { notes: { N001: 'material list applied to the key numbers' } } })).status).toBe(201);
    await call('PUT', `/api/products/${id}/key-numbers`, { cookie: c, body: { ...KEY, size: { W: 612, D: 457, H: 610 } } });
    const k = (await call('GET', `/api/products/${id}/key-numbers`, { cookie: c })).data.key_numbers;
    expect(k.size.W).toBe(612);
    expect(k.notes_ack).toEqual({ N001: 'material list applied to the key numbers' });
    expect((await call('GET', `/api/products/${id}`, { cookie: c })).data.files.filter((f: any) => f.kind === 'key_numbers')).toHaveLength(3);
  });

  it('refuses an unknown type, a missing or zero size and a bad drawer number', async () => {
    const { c, id } = await setup();
    const put = (body: object) => call('PUT', `/api/products/${id}/key-numbers`, { cookie: c, body });
    expect((await put({ ...KEY, product_type: 'sofa' })).status).toBe(400);
    expect((await put({ ...KEY, size: { W: 610, D: 0, H: 610 } })).status).toBe(400);
    expect((await put({ ...KEY, layout: { drawers: [{ ...KEY.layout.drawers[0], face_H: 'tall' }] } })).data.error).toMatch(/drawer 1 face_H/);
    expect((await put({ ...KEY, layout: { drawers: [{ ...KEY.layout.drawers[0], x0: 0 }] } })).status).toBe(200);     // x0 = 0 is fine
  });

  it('a run may use key numbers instead of a parts file', async () => {
    const { c, id } = await setup();
    await upload(c, id, 'dwg', 'a.dwg', Buffer.alloc(10, 1));
    await upload(c, id, 'views', 'v.json', Buffer.from('{}'));
    expect((await call('POST', `/api/products/${id}/runs`, { cookie: c, body: {} })).data.error).toMatch(/parts file \(or key numbers\)/);
    await call('PUT', `/api/products/${id}/key-numbers`, { cookie: c, body: KEY });
    const r = await call('POST', `/api/products/${id}/runs`, { cookie: c, body: {} });
    expect(r.status).toBe(201);
    expect(Object.keys(r.data.run.input_files).sort()).toEqual(['dwg', 'key_numbers', 'views']);
  });

  it('a viewer cannot save key numbers', async () => {
    const { id } = await setup();
    expect((await call('PUT', `/api/products/${id}/key-numbers`, { cookie: cookieFor(await addUser('viewer')), body: KEY })).status).toBe(403);
  });
});
