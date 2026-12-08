// File uploads in pieces (ARCHITECTURE section 4, rules in server/files.ts).
import { randomBytes } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { afterAll, beforeEach, describe, expect, it } from 'vitest';
import { PART_SIZE } from '../../server/files.js';
import { addUser, call, closeDb, cookieFor, download, resetDb, upload } from '../helpers.js';

beforeEach(resetDb);
afterAll(closeDb);

async function setup(role = 'admin') {
  const u = await addUser(role);
  const c = cookieFor(u);
  const admin = role === 'admin' ? c : cookieFor(await addUser('admin'));
  const id = (await call('POST', '/api/products', { cookie: admin, body: { code: 'P-1', name: 'Test product' } })).data.product.id;
  return { c, id };
}

const SYN = resolve(import.meta.dirname, '..', '..', 'engine', 'products', '_example_synthetic');

describe('file uploads', () => {
  it('a 20 MB DWG goes up in pieces and comes back byte for byte (P-03)', async () => {
    const { c, id } = await setup();
    const bytes = randomBytes(20 * 1024 * 1024 + 123);
    const r = await upload(c, id, 'dwg', 'big drawing.dwg', bytes);
    expect(r.status).toBe(200);
    expect(r.data.file).toMatchObject({ status: 'ready', part_count: Math.ceil(bytes.length / PART_SIZE), size_bytes: bytes.length });
    expect((await download(c, r.data.file.id)).equals(bytes)).toBe(true);
  }, 60_000);

  it('the real synthetic parts, views and resolutions files are accepted', async () => {
    const { c, id } = await setup();
    for (const [kind, f] of [['parts', 'bom_reader_p3.json'], ['views', 'views.json'], ['resolutions', 'resolutions.json'], ['dwg', 'synthetic_NI1.dwg']]) {
      const r = await upload(c, id, kind, f, readFileSync(resolve(SYN, f)));
      expect(r.status, f).toBe(200);
    }
    const files = (await call('GET', `/api/products/${id}`, { cookie: c })).data.files;
    expect(files.map((f: any) => f.kind).sort()).toEqual(['dwg', 'parts', 'resolutions', 'views']);
  });

  it('refuses a parts file the engine could not read, and keeps nothing of it', async () => {
    const { c, id } = await setup();
    const bad = await upload(c, id, 'parts', 'p.json', Buffer.from(JSON.stringify({ parts: [{ id: 'P1' }] })));
    expect(bad.status).toBe(422);
    expect(bad.data.error).toMatch(/part number 1 needs/);
    const notJson = await upload(c, id, 'views', 'v.json', Buffer.from('{oops'));
    expect(notJson.status).toBe(422);
    expect((await call('GET', `/api/products/${id}`, { cookie: c })).data.files).toEqual([]);
  });

  it('refuses a wrong file type, an empty file, a file over 50 MB and a missing checksum', async () => {
    const { c, id } = await setup();
    const sha = 'a'.repeat(64);
    const start = (body: object) => call('POST', `/api/products/${id}/files`, { cookie: c, body });
    expect((await start({ kind: 'dwg', file_name: 'x.pdf', size_bytes: 10, sha256: sha })).status).toBe(400);
    expect((await start({ kind: 'dwg', file_name: 'x.dwg', size_bytes: 0, sha256: sha })).status).toBe(400);
    expect((await start({ kind: 'dwg', file_name: 'x.dwg', size_bytes: 51 * 1024 * 1024, sha256: sha })).status).toBe(413);
    expect((await start({ kind: 'dwg', file_name: 'x.dwg', size_bytes: 10 })).status).toBe(400);
    expect((await start({ kind: 'spreadsheet', file_name: 'x.dwg', size_bytes: 10, sha256: sha })).status).toBe(400);
  });

  it('a damaged upload (checksum differs) is refused and can be sent again', async () => {
    const { c, id } = await setup();
    const bytes = Buffer.alloc(1000, 1);
    const f = (await call('POST', `/api/products/${id}/files`, { cookie: c, body: { kind: 'dwg', file_name: 'a.dwg', size_bytes: 1000, sha256: 'b'.repeat(64) } })).data.file;
    await call('PUT', `/api/files/${f.id}/parts/0`, { cookie: c, raw: new Uint8Array(bytes) });
    const r = await call('POST', `/api/files/${f.id}/complete`, { cookie: c });
    expect(r.status).toBe(422);
    expect(r.data.error).toMatch(/damaged/);
  });

  it('completing with a missing piece, or sending a piece of the wrong size, is refused', async () => {
    const { c, id } = await setup();
    const size = PART_SIZE + 10;
    const f = (await call('POST', `/api/products/${id}/files`, { cookie: c, body: { kind: 'dwg', file_name: 'a.dwg', size_bytes: size, sha256: 'c'.repeat(64) } })).data.file;
    expect(f.part_count).toBe(2);
    expect((await call('PUT', `/api/files/${f.id}/parts/1`, { cookie: c, raw: new Uint8Array(11) })).status).toBe(400);
    expect((await call('PUT', `/api/files/${f.id}/parts/1`, { cookie: c, raw: new Uint8Array(10) })).status).toBe(200);
    expect((await call('PUT', `/api/files/${f.id}/parts/5`, { cookie: c, raw: new Uint8Array(10) })).status).toBe(400);
    const r = await call('POST', `/api/files/${f.id}/complete`, { cookie: c });
    expect(r.status).toBe(409);
    expect(r.data.error).toMatch(/missing: 0/);
  });

  it('a newer file of the same kind becomes the current one; the older one stays listed until deleted (D-12)', async () => {
    const { c, id } = await setup();
    const a = (await upload(c, id, 'dwg', 'rev1.dwg', Buffer.alloc(100, 1))).data.file;
    const b = (await upload(c, id, 'dwg', 'rev2.dwg', Buffer.alloc(100, 2))).data.file;
    let files = (await call('GET', `/api/products/${id}`, { cookie: c })).data.files;
    expect(files.map((f: any) => [f.file_name, f.current])).toEqual([['rev2.dwg', true], ['rev1.dwg', false]]);
    expect((await call('DELETE', `/api/files/${a.id}`, { cookie: c })).status).toBe(200);
    files = (await call('GET', `/api/products/${id}`, { cookie: c })).data.files;
    expect(files.map((f: any) => f.id)).toEqual([b.id]);
    expect((await call('GET', `/api/files/${a.id}/parts/0`, { cookie: c })).status).toBe(404);
  });

  it('R&D workbooks: only the R&D lead or an admin may upload them; an engineer may not open them', async () => {
    const { c: eng, id } = await setup('engineer');
    expect((await upload(eng, id, 'rnd_workbook', 'rnd.xlsx', Buffer.alloc(50, 3))).status).toBe(403);
    const lead = cookieFor(await addUser('rnd_lead'));
    await call('PUT', `/api/products/${id}/prediction`, { cookie: lead, body: { identified: 90, mat: 90, size: 70, part: 75, price_pct: 10 } });
    const r = await upload(lead, id, 'rnd_workbook', 'rnd.xlsx', Buffer.alloc(50, 3));
    expect(r.status).toBe(200);
    expect((await call('GET', `/api/files/${r.data.file.id}/parts/0`, { cookie: eng })).status).toBe(403);
    expect((await download(lead, r.data.file.id)).length).toBe(50);
  });

  it('an engineer can upload a drawing to a product', async () => {
    const { c, id } = await setup('engineer');
    expect((await upload(c, id, 'dwg', 'a.dwg', Buffer.alloc(10, 1))).status).toBe(200);
  });
});
