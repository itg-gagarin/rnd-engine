// GET /api/gate-runs - holdout gate results, newest first (products.view). Sealed-set runs are labelled as milestones.
import { requireUser } from '../server/auth.js';
import { db } from '../server/db.js';
import { handle, json } from '../server/http.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'products.view');
  const r = await db().query(
    `SELECT id::int, holdout_set, label, git_ref, status, baseline_id::int, mean_part::float, mean_size::float, median_cost_usd::float,
            results->'verdict' AS verdict, results->'products' AS products, created_at
       FROM gate_run WHERE deleted_at IS NULL ORDER BY id DESC LIMIT 50`);
  const sets = await db().query(`SELECT holdout, count(*)::int AS n FROM product WHERE deleted_at IS NULL AND holdout <> 'none' GROUP BY holdout`);
  return json({ gate_runs: r.rows, set_sizes: Object.fromEntries(sets.rows.map((x) => [x.holdout, x.n])) });
});
