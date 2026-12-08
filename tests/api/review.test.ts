// Clearing a blocked run on screen (SPEC 7.5 P-07, rules in server/review.ts).
import { afterAll, beforeEach, describe, expect, it } from 'vitest';
import { addUser, call, closeDb, cookieFor, download, resetDb, upload } from '../helpers.js';

beforeEach(resetDb);
afterAll(closeDb);

async function setup() {
  const c = cookieFor(await addUser('admin'));
  const id = (await call('POST', '/api/products', { cookie: c, body: { code: 'B-1', name: 'Blocked product' } })).data.product.id;
  return { c, id };
}
const current = async (c: string, id: number, kind: string) => {
  const f = (await call('GET', `/api/products/${id}`, { cookie: c })).data.files.find((x: any) => x.kind === kind && x.current);
  return f ? { f, json: JSON.parse((await download(c, f.id)).toString()) } : null;
};

describe('acknowledge notes', () => {
  it('adds to notes_ack in a new parts file version; the old version stays', async () => {
    const { c, id } = await setup();
    await upload(c, id, 'parts', 'parts.json', Buffer.from(JSON.stringify({ parts: [{ id: 'P1', name: 'TOP', role: 'panel' }], notes_ack: { N001: 'material list applied' } })));
    const r = await call('POST', `/api/products/${id}/acknowledge`, { cookie: c, body: { notes: { N002: 'hardware list applied to the hardware lines' } } });
    expect(r.status).toBe(201);
    const cur = await current(c, id, 'parts');
    expect(cur!.json.notes_ack).toEqual({ N001: 'material list applied', N002: 'hardware list applied to the hardware lines' });
    expect(cur!.json.parts).toHaveLength(1);
    const files = (await call('GET', `/api/products/${id}`, { cookie: c })).data.files.filter((f: any) => f.kind === 'parts');
    expect(files.map((f: any) => f.current)).toEqual([true, false]);
  });

  it('needs a real sentence, a parts file and a valid note id', async () => {
    const { c, id } = await setup();
    expect((await call('POST', `/api/products/${id}/acknowledge`, { cookie: c, body: { notes: { N1: 'a long enough sentence' } } })).status).toBe(409);
    await upload(c, id, 'parts', 'parts.json', Buffer.from(JSON.stringify({ parts: [{ id: 'P1', name: 'TOP', role: 'panel' }] })));
    expect((await call('POST', `/api/products/${id}/acknowledge`, { cookie: c, body: { notes: { N1: 'ok' } } })).status).toBe(400);
    expect((await call('POST', `/api/products/${id}/acknowledge`, { cookie: c, body: { notes: { 'N1; drop': 'a long enough sentence' } } })).status).toBe(400);
    expect((await call('POST', `/api/products/${id}/acknowledge`, { cookie: c, body: { notes: {} } })).status).toBe(400);
  });
});

describe('resolutions', () => {
  it('a line cluster resolution is added to resolutions.json in the engine format', async () => {
    const { c, id } = await setup();
    const body = { type: 'cluster', view: 'front', at: { X: 259, Z: 99 }, kind: 'detail', note: 'label box drawn beside the view, not a part' };
    expect((await call('POST', `/api/products/${id}/resolutions`, { cookie: c, body })).status).toBe(201);
    expect((await call('POST', `/api/products/${id}/resolutions`, { cookie: c, body: { ...body, at: { X: 300, Z: 10 } } })).status).toBe(201);
    const cur = await current(c, id, 'resolutions');
    expect(cur!.f.file_name).toBe('resolutions.json');
    expect(cur!.json).toHaveLength(2);
    expect(cur!.json[0]).toMatchObject({ view: 'front', at: { X: 259, Z: 99 }, kind: 'detail', note: body.note });
  });

  it('a section resolution goes to conv_resolutions.json with [from, to] positions', async () => {
    const { c, id } = await setup();
    const r = await call('POST', `/api/products/${id}/resolutions`, { cookie: c, body: { type: 'section', view: 'plan_base', at: { X: [66.5, 780], Y: [-9.7, -5.7] }, note: 'drawer-bottom detail drawn below the plan' } });
    expect(r.status).toBe(201);
    expect((await current(c, id, 'conv_resolutions'))!.json[0]).toMatchObject({ view: 'plan_base', at: { X: [66.5, 780] }, reason: 'drawer-bottom detail drawn below the plan' });
  });

  it('refuses a short reason, a bad position, an unknown kind and an unknown type', async () => {
    const { c, id } = await setup();
    const post = (body: object) => call('POST', `/api/products/${id}/resolutions`, { cookie: c, body });
    const ok = { type: 'cluster', view: 'front', at: { X: 1, Z: 2 }, kind: 'detail', note: 'a long enough reason' };
    expect((await post({ ...ok, note: 'short' })).status).toBe(400);
    expect((await post({ ...ok, at: { X: 'a' } })).status).toBe(400);
    expect((await post({ ...ok, at: { Q: 1 } })).status).toBe(400);
    expect((await post({ ...ok, kind: 'missing part' })).status).toBe(400);
    expect((await post({ ...ok, type: 'other' })).status).toBe(400);
    expect((await post({ ...ok, type: 'section' })).status).toBe(400);
    expect((await post({ ...ok, view: '../x' })).status).toBe(400);
  });

  it('a viewer cannot write resolutions or acknowledgements', async () => {
    const { id } = await setup();
    const v = cookieFor(await addUser('viewer'));
    expect((await call('POST', `/api/products/${id}/resolutions`, { cookie: v, body: {} })).status).toBe(403);
    expect((await call('POST', `/api/products/${id}/acknowledge`, { cookie: v, body: {} })).status).toBe(403);
  });
});
