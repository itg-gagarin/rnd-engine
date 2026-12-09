// PUT /api/products/:id/holdout {holdout: "none" | "development" | "sealed"} - put a product in a holdout set (D-14).
// Engine owner, R&D lead or admin. A sealed product can only leave the sealed set with a reason (it is the final test).
import { audit } from '../../../server/audit.js';
import { requireUser } from '../../../server/auth.js';
import { tx } from '../../../server/db.js';
import { HttpError, handle, json, param, readJson } from '../../../server/http.js';
import { can } from '../../../server/roles.js';

const SETS = ['none', 'development', 'sealed'];

export const PUT = handle(async (request) => {
  const actor = await requireUser(request, 'products.view');
  if (!can(actor.role, 'tuning.edit') && !can(actor.role, 'rnd.upload')) throw new HttpError(403, 'Only the engine owner, the R&D lead or an admin choose holdout products.');
  const id = param(request, 'products');
  const body = await readJson(request);
  const set = String(body.holdout || '');
  if (!SETS.includes(set)) throw new HttpError(400, `holdout must be one of: ${SETS.join(', ')}.`);
  const reason = typeof body.reason === 'string' ? body.reason.trim() : '';
  return json(await tx(async (c) => {
    const p = (await c.query('SELECT id::int, holdout FROM product WHERE id = $1 AND deleted_at IS NULL FOR UPDATE', [id])).rows[0];
    if (!p) throw new HttpError(404, 'This product does not exist or was deleted.');
    if (p.holdout === 'sealed' && set !== 'sealed' && reason.length < 10) {
      throw new HttpError(409, 'This product is in the sealed test set. Give a reason (at least 10 characters) to take it out.');
    }
    await c.query('UPDATE product SET holdout = $2, updated_by = $3 WHERE id = $1', [id, set, actor.id]);
    await audit(c, { actor: actor.id, action: 'product.holdout', entity: 'product', entityId: id, before: { holdout: p.holdout }, after: { holdout: set, reason: reason || undefined } });
    return { holdout: set };
  }));
});
