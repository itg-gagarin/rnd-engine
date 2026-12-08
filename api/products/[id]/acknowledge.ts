// POST /api/products/:id/acknowledge {notes: {N001: "what was done with it", ...}} - new parts file version with notes_ack (products.edit)
import { requireUser } from '../../../server/auth.js';
import { handle, json, param, readJson } from '../../../server/http.js';
import { getProduct } from '../../../server/products.js';
import { acknowledgeNotes } from '../../../server/review.js';

export const POST = handle(async (request) => {
  const actor = await requireUser(request, 'products.edit');
  const id = param(request, 'products');
  await getProduct(id);
  return json(await acknowledgeNotes(actor, id, await readJson(request)), 201);
});
