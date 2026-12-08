// GET /api/tests - every run scored against R&D's sheet, with the prediction: the blind test log (products.view)
import { requireUser } from '../server/auth.js';
import { db } from '../server/db.js';
import { handle, json } from '../server/http.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'products.view');
  const r = await db().query(
    `SELECT r.id::int AS run_id, r.blind, r.finished_at, p.id::int AS product_id, p.code, p.name, p.buyer,
            r.summary->'score' AS score, r.summary->'rulebook'->>'version' AS rulebook,
            json_build_object('identified', pr.identified, 'mat', pr.mat, 'size', pr.size, 'part', pr.part, 'price_pct', pr.price_pct, 'locked_at', pr.locked_at) AS prediction
       FROM run r JOIN product p ON p.id = r.product_id
       LEFT JOIN prediction pr ON pr.product_id = p.id AND pr.deleted_at IS NULL
      WHERE r.deleted_at IS NULL AND r.blind IS NOT NULL ORDER BY r.blind DESC, r.id DESC`);
  return json({ tests: r.rows });
});
