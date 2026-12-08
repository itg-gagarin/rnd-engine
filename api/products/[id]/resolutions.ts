// POST /api/products/:id/resolutions {type: "cluster"|"section", view, at, kind?, note} - new resolutions file version (products.edit)
import { requireUser } from '../../../server/auth.js';
import { handle, json, param, readJson } from '../../../server/http.js';
import { getProduct } from '../../../server/products.js';
import { addResolution } from '../../../server/review.js';

export const POST = handle(async (request) => {
  const actor = await requireUser(request, 'products.edit');
  const id = param(request, 'products');
  await getProduct(id);
  return json(await addResolution(actor, id, await readJson(request)), 201);
});
