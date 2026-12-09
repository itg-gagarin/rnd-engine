// GET /api/products/:id/key-numbers - the current key numbers, or null (products.view)
// PUT /api/products/:id/key-numbers {product_type, size, layout, source} - save a new version (products.edit)
import { requireUser } from '../../../server/auth.js';
import { tx } from '../../../server/db.js';
import { readCurrentJson } from '../../../server/files.js';
import { handle, json, param, readJson } from '../../../server/http.js';
import { PRODUCT_TYPES, saveKeyNumbers } from '../../../server/keynumbers.js';
import { getProduct } from '../../../server/products.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'products.view');
  const id = param(request, 'products');
  await getProduct(id);
  const cur = await tx((c) => readCurrentJson(c, id, 'key_numbers'));
  return json({ key_numbers: cur?.json || null, product_types: PRODUCT_TYPES });
});

export const PUT = handle(async (request) => {
  const actor = await requireUser(request, 'products.edit');
  const id = param(request, 'products');
  await getProduct(id);
  return json({ file: await saveKeyNumbers(actor, id, await readJson(request)) });
});
