// GET    /api/products/:id - product with its files (products.view)
// PATCH  /api/products/:id - change fields (products.edit)
// DELETE /api/products/:id - soft delete; file contents are cleared (products.edit, D-12)
import { requireUser } from '../../../server/auth.js';
import { KINDS, listFiles, MAX_FILE_BYTES, PART_SIZE } from '../../../server/files.js';
import { handle, json, param, readJson } from '../../../server/http.js';
import { deleteProduct, getProduct, updateProduct } from '../../../server/products.js';
import { BUYER_TABLES, PRICE_BOOKS } from '../../../server/standards.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'products.view');
  const id = param(request, 'products');
  const product = await getProduct(id);
  const kinds = Object.entries(KINDS).map(([value, k]) => ({ value, label: k.label, ext: k.ext }));
  return json({ product, files: await listFiles(id), kinds, part_size: PART_SIZE, max_file_bytes: MAX_FILE_BYTES,
                buyer_tables: BUYER_TABLES, price_books: PRICE_BOOKS });
});

export const PATCH = handle(async (request) => {
  const actor = await requireUser(request, 'products.edit');
  return json({ product: await updateProduct(actor, param(request, 'products'), await readJson(request)) });
});

export const DELETE = handle(async (request) => {
  const actor = await requireUser(request, 'products.edit');
  return json(await deleteProduct(actor, param(request, 'products')));
});
