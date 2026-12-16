// GET /api/products/:id/overview - the product page's dashboard: every run (costings and comparisons) with its numbers (products.view)
import { requireUser } from '../../../auth.js';
import { handle, json, param } from '../../../http.js';
import { productOverview } from '../../../studio.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'products.view');
  return json(await productOverview(param(request, 'products')));
});
