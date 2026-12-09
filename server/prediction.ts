// Predictions for blind tests (protocol step 2). Rules (tests in tests/api/blind.test.ts):
//  - every score is a number from 0 to 100 (price_pct = expected price difference, plus or minus)
//  - a prediction can be written or changed only until R&D's workbook is uploaded; then it is locked for good
//  - R&D's workbook can be uploaded only when a prediction exists, or the product is marked in-sample
import type pg from 'pg';
import { audit } from './audit.js';
import { db, tx } from './db.js';
import { HttpError } from './http.js';
import type { User } from './auth.js';

const FIELDS = ['identified', 'mat', 'size', 'part', 'price_pct'] as const;
const COLS = 'id::int, product_id::int, identified::float, mat::float, size::float, part::float, price_pct::float, locked_at, created_at, updated_at';

export async function getPrediction(c: pg.Pool | pg.PoolClient, productId: number) {
  return (await c.query(`SELECT ${COLS} FROM prediction WHERE product_id = $1 AND deleted_at IS NULL`, [productId])).rows[0] || null;
}

export async function savePrediction(actor: User, productId: number, body: Record<string, unknown>) {
  const v: Record<string, number> = {};
  for (const f of FIELDS) {
    const n = Number(body[f]);
    if (body[f] === undefined || body[f] === '' || !Number.isFinite(n) || n < 0 || n > 100) throw new HttpError(400, `${f} must be a number from 0 to 100.`);
    v[f] = n;
  }
  return tx(async (c) => {
    const p = (await c.query('SELECT id FROM product WHERE id = $1 AND deleted_at IS NULL FOR UPDATE', [productId])).rows[0];
    if (!p) throw new HttpError(404, 'This product does not exist or was deleted.');
    const cur = await getPrediction(c, productId);
    if (cur?.locked_at) throw new HttpError(409, `The prediction was locked on ${new Date(cur.locked_at).toISOString().slice(0, 10)}, when R&D's workbook was uploaded. It cannot change.`);
    const r = cur
      ? await c.query(`UPDATE prediction SET identified = $2, mat = $3, size = $4, part = $5, price_pct = $6, updated_by = $7 WHERE id = $1 RETURNING ${COLS}`,
          [cur.id, v.identified, v.mat, v.size, v.part, v.price_pct, actor.id])
      : await c.query(`INSERT INTO prediction (product_id, identified, mat, size, part, price_pct, created_by, updated_by) VALUES ($1, $2, $3, $4, $5, $6, $7, $7) RETURNING ${COLS}`,
          [productId, v.identified, v.mat, v.size, v.part, v.price_pct, actor.id]);
    await audit(c, { actor: actor.id, action: cur ? 'prediction.update' : 'prediction.create', entity: 'prediction', entityId: r.rows[0].id, before: cur && Object.fromEntries(FIELDS.map((f) => [f, cur[f]])), after: v });
    return r.rows[0];
  });
}

/** Called when an R&D workbook upload starts: refuse without a prediction (unless in-sample), otherwise lock it. */
export async function lockForRnd(c: pg.PoolClient, actor: User, productId: number) {
  const prod = (await c.query('SELECT in_sample FROM product WHERE id = $1', [productId])).rows[0];
  const pred = await getPrediction(c, productId);
  if (!pred && !prod?.in_sample) {
    // No forecast was written (owner, 9 Dec 2026: forecasts are not used): the manual costing is a comparison, not a blind
    // test, so the product becomes in-sample and its results are never reported as a test (test protocol, D-24).
    await c.query('UPDATE product SET in_sample = true, updated_by = $2 WHERE id = $1', [productId, actor.id]);
    await audit(c, { actor: actor.id, action: 'product.in_sample', entity: 'product', entityId: productId, after: { reason: 'manual costing uploaded without a forecast: a comparison, not a blind test' } });
  }
  if (pred && !pred.locked_at) {
    await c.query('UPDATE prediction SET locked_at = now(), updated_by = $2 WHERE id = $1', [pred.id, actor.id]);
    await audit(c, { actor: actor.id, action: 'prediction.lock', entity: 'prediction', entityId: pred.id, after: { reason: "R&D workbook uploaded" } });
  }
}

