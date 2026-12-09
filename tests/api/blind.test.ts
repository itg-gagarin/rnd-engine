// Blind tests (SPEC 7.5 P-10; test protocol steps 2 and 6; rules in server/prediction.ts).
import { afterAll, beforeEach, describe, expect, it } from 'vitest';
import { db } from '../../server/db.js';
import { addUser, call, closeDb, cookieFor, resetDb, upload } from '../helpers.js';

beforeEach(resetDb);
afterAll(closeDb);

const PRED = { identified: 90, mat: 90, size: 70, part: 75, price_pct: 10 };
async function setup() {
  const c = cookieFor(await addUser('admin'));
  const id = (await call('POST', '/api/products', { cookie: c, body: { code: 'BT-1', name: 'Blind test' } })).data.product.id;
  return { c, id };
}
const xlsx = Buffer.alloc(100, 5);

describe('blind test', () => {
  it("R&D's workbook without a forecast makes the product in-sample: a comparison, never a blind test (D-24)", async () => {
    const { c, id } = await setup();
    const r = await upload(c, id, 'rnd_workbook', 'rnd.xlsx', xlsx);
    expect(r.status).toBe(200);
    expect((await call('GET', `/api/products/${id}`, { cookie: c })).data.product.in_sample).toBe(true);
  });

  it("uploading R&D's workbook locks the prediction for good (P-10)", async () => {
    const { c, id } = await setup();
    expect((await call('PUT', `/api/products/${id}/prediction`, { cookie: c, body: PRED })).status).toBe(200);
    expect((await call('PUT', `/api/products/${id}/prediction`, { cookie: c, body: { ...PRED, size: 65 } })).data.prediction.size).toBe(65);
    expect((await upload(c, id, 'rnd_workbook', 'rnd.xlsx', xlsx)).status).toBe(200);
    const pred = (await call('GET', `/api/products/${id}/prediction`, { cookie: c })).data.prediction;
    expect(pred.locked_at).toBeTruthy();
    const r = await call('PUT', `/api/products/${id}/prediction`, { cookie: c, body: { ...PRED, size: 80 } });
    expect(r.status).toBe(409);
    expect(r.data.error).toMatch(/locked/);
    // deleting the workbook does not unlock it
    const wb = (await call('GET', `/api/products/${id}`, { cookie: c })).data.files.find((f: any) => f.kind === 'rnd_workbook');
    await call('DELETE', `/api/files/${wb.id}`, { cookie: c });
    expect((await call('PUT', `/api/products/${id}/prediction`, { cookie: c, body: PRED })).status).toBe(409);
  });

  it('an in-sample product may take a workbook without a prediction', async () => {
    const { c, id } = await setup();
    await call('PATCH', `/api/products/${id}`, { cookie: c, body: { in_sample: true } });
    expect((await upload(c, id, 'rnd_workbook', 'rnd.xlsx', xlsx)).status).toBe(200);
  });

  it('refuses scores outside 0-100 or missing', async () => {
    const { c, id } = await setup();
    expect((await call('PUT', `/api/products/${id}/prediction`, { cookie: c, body: { ...PRED, part: 120 } })).status).toBe(400);
    expect((await call('PUT', `/api/products/${id}/prediction`, { cookie: c, body: { ...PRED, mat: undefined } })).status).toBe(400);
    expect((await call('PUT', `/api/products/${id}/prediction`, { cookie: c, body: { ...PRED, size: 'high' } })).status).toBe(400);
  });

  it("a full run with R&D's workbook needs the sheet name, and the run uses the workbook", async () => {
    const { c, id } = await setup();
    await call('PUT', `/api/products/${id}/prediction`, { cookie: c, body: PRED });
    await upload(c, id, 'dwg', 'a.dwg', Buffer.alloc(10, 1));
    await upload(c, id, 'parts', 'p.json', Buffer.from(JSON.stringify({ parts: [{ id: 'P1', name: 'TOP', role: 'panel' }] })));
    await upload(c, id, 'views', 'v.json', Buffer.from('{}'));
    const wb = (await upload(c, id, 'rnd_workbook', 'rnd.xlsx', xlsx)).data.file.id;
    expect((await call('POST', `/api/products/${id}/runs`, { cookie: c, body: {} })).status).toBe(409);
    await call('PATCH', `/api/products/${id}`, { cookie: c, body: { rnd_sheet: 'NIGHT STAND' } });
    const run = (await call('POST', `/api/products/${id}/runs`, { cookie: c, body: {} })).data.run;
    expect(run.input_files.rnd_workbook).toBe(wb);
  });

  it('after a scored run the product stays in-sample (protocol step 6)', async () => {
    const { c, id } = await setup();
    await call('PATCH', `/api/products/${id}`, { cookie: c, body: { in_sample: true } });
    await upload(c, id, 'dwg', 'a.dwg', Buffer.alloc(10, 1));
    const run = (await call('POST', `/api/products/${id}/runs`, { cookie: c, body: { until: 0 } })).data.run;
    await db().query("UPDATE run SET status = 'done', blind = true WHERE id = $1", [run.id]);
    const r = await call('PATCH', `/api/products/${id}`, { cookie: c, body: { in_sample: false } });
    expect(r.status).toBe(409);
  });

  it('an engineer cannot upload the R&D workbook even with a prediction', async () => {
    const { c: admin, id } = await setup();
    const eng = cookieFor(await addUser('engineer'));
    await call('PUT', `/api/products/${id}/prediction`, { cookie: eng, body: PRED });
    expect((await upload(eng, id, 'rnd_workbook', 'rnd.xlsx', xlsx)).status).toBe(403);
    expect((await call('GET', `/api/products/${id}/prediction`, { cookie: admin })).data.prediction.locked_at).toBeNull();
  });

  it('the blind test log lists scored runs, blind ones first, with the prediction', async () => {
    const { c, id } = await setup();
    await call('PUT', `/api/products/${id}/prediction`, { cookie: c, body: PRED });
    await upload(c, id, 'dwg', 'a.dwg', Buffer.alloc(10, 1));
    const a = (await call('POST', `/api/products/${id}/runs`, { cookie: c, body: { until: 0 } })).data.run;
    await db().query("UPDATE run SET status = 'done', blind = true, summary = $2 WHERE id = $1", [a.id, JSON.stringify({ score: { agg: { part: 0.7 } } })]);
    const b = (await call('POST', `/api/products/${id}/runs`, { cookie: c, body: { until: 0 } })).data.run;
    await db().query("UPDATE run SET status = 'done', blind = false WHERE id = $1", [b.id]);
    await call('POST', `/api/products/${id}/runs`, { cookie: c, body: { until: 0 } });          // not scored: not listed
    const t = (await call('GET', '/api/tests', { cookie: c })).data.tests;
    expect(t.map((x: any) => [x.run_id, x.blind])).toEqual([[a.id, true], [b.id, false]]);
    expect(t[0].prediction.part).toBe(75);
    expect(t[0].score.agg.part).toBe(0.7);
  });
});
