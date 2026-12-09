// Costing studio (owner's request 9 Dec 2026): start a costing straight from dropped files, no form to fill.
// Rules (tests in tests/api/studio.test.ts):
//  - the product is named after the drawing's file name (extension removed): the buyer's own item code and name are in
//    it, so nothing is invented (CLAUDE.md section 6); it can be renamed on the product page
//  - a name already in use gets " (2)", " (3)" ... so every drop is its own product
//  - the buyer table and price book are detected from the file name (e.g. "BJS - ..."), or chosen on the drop screen
//    ("none" = no buyer table: Tier 2 rules only flag). They change the price, so the screen always shows them.
import { db } from './db.js';
import { HttpError } from './http.js';
import { createProduct } from './products.js';
import { BUYER_TABLES, PRICE_BOOKS, buyerFromName } from './standards.js';
import type { User } from './auth.js';

export function nameFromFile(fileName: unknown): string {
  const base = typeof fileName === 'string' ? fileName.split(/[\\/]/).pop()! : '';
  const name = base.replace(/\.(dwg|dxf)$/i, '').replace(/[_\s]+/g, ' ').trim().slice(0, 56).trim();
  if (!name) throw new HttpError(400, 'Drop a DWG file to start (the costing is named after it).');
  return name;
}

export async function startFromDrop(actor: User, body: Record<string, unknown>) {
  const base = nameFromFile(body.file_name);
  const taken = new Set((await db().query(
    "SELECT lower(code) AS c FROM product WHERE deleted_at IS NULL AND (lower(code) = lower($1) OR lower(code) LIKE lower($1) || ' (%)')", [base])).rows.map((r) => r.c));
  let code = base;
  for (let i = 2; taken.has(code.toLowerCase()); i++) code = `${base} (${i})`;
  const hint = buyerFromName(base);
  const pick = (v: unknown, list: readonly string[], fallback: string | null) => (v === 'none' ? null : typeof v === 'string' && list.includes(v) ? v : fallback);
  const buyer_table = body.buyer_table === undefined ? hint?.buyer_table ?? null : pick(body.buyer_table, BUYER_TABLES, null);
  const price_book = body.price_book === undefined ? hint?.price_book ?? null : pick(body.price_book, PRICE_BOOKS, null);
  return createProduct(actor, { code, name: base, buyer: hint && buyer_table === hint.buyer_table ? hint.buyer : '', buyer_table, price_book,
                                notes: 'Started from the Costing studio (named after the drawing file).' });
}

/** The newest run of each product, newest first; products without a run are listed too. */
export async function recent(limit = 40) {
  const r = await db().query(
    `SELECT p.id::int AS product_id, p.code, p.created_at AS product_created,
            r.id::int AS run_id, r.status, r.blocked_reason, r.created_at, r.finished_at,
            (r.summary->'stages'->'5 cost'->'totals'->>'selling')::float AS selling,
            (r.summary->'stages'->'5 cost'->'totals'->>'dm')::float AS dm
       FROM product p
       LEFT JOIN LATERAL (SELECT * FROM run WHERE product_id = p.id AND deleted_at IS NULL ORDER BY id DESC LIMIT 1) r ON true
      WHERE p.deleted_at IS NULL
      ORDER BY coalesce(r.created_at, p.created_at) DESC LIMIT $1`, [limit]);
  return r.rows;
}

/** What the drop screen shows before starting: the name it will use and the buyer it detected. */
export function preview(fileName: unknown) {
  const name = nameFromFile(fileName);
  const hint = buyerFromName(name);
  return { name, buyer: hint?.buyer ?? null, buyer_table: hint?.buyer_table ?? null, price_book: hint?.price_book ?? null, buyer_tables: BUYER_TABLES, price_books: PRICE_BOOKS };
}
