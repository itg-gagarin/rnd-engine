// GET  /api/products - list (products.view)
// POST /api/products {code, name, buyer?, buyer_table?, price_book?, in_sample?, notes?} - create (products.edit)
import { requireUser } from '../../auth.js';
import { handle, json, readJson } from '../../http.js';
import { createProduct, listProducts } from '../../products.js';
import { standardChoices } from '../../standards.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'products.view');
  return json({ products: await listProducts(), ...(await standardChoices()) });
});

export const POST = handle(async (request) => {
  const actor = await requireUser(request, 'products.edit');
  return json({ product: await createProduct(actor, await readJson(request)) }, 201);
});
