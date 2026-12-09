// POST /api/products/:id/resolutions {type: "cluster"|"section", view, at, kind?, note} - new resolutions file version (products.edit)
import { requireUser } from '../../../auth.js';
import { handle, json, param, readJson } from '../../../http.js';
import { getProduct } from '../../../products.js';
import { addResolution } from '../../../review.js';

export const POST = handle(async (request) => {
  const actor = await requireUser(request, 'products.edit');
  const id = param(request, 'products');
  await getProduct(id);
  return json(await addResolution(actor, id, await readJson(request)), 201);
});
