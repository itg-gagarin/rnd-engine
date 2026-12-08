// GET  /api/products - list (products.view)
// POST /api/products {code, name, buyer?, buyer_table?, price_book?, in_sample?, notes?} - create (products.edit)
import { requireUser } from '../../server/auth.js';
import { handle, json, readJson } from '../../server/http.js';
import { createProduct, listProducts } from '../../server/products.js';
import { BUYER_TABLES, PRICE_BOOKS } from '../../server/standards.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'products.view');
  return json({ products: await listProducts(), buyer_tables: BUYER_TABLES, price_books: PRICE_BOOKS });
});

export const POST = handle(async (request) => {
  const actor = await requireUser(request, 'products.edit');
  return json({ product: await createProduct(actor, await readJson(request)) }, 201);
});
