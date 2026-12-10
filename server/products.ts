// Products (docs/SPEC.md 7.2). Rules (tests in tests/api/products.test.ts):
//  - the code comes from the buyer / ITG master data and is unique among active products
//  - buyer table and price book must be ones that exist in engine/standards (server/standards.ts)
//  - deleting a product is a soft delete, and the content of all its files is cleared (D-12)
import type pg from 'pg';
import { supplierKey } from './standards.js';
import type { Supplier } from './masterdata.js';
import { audit } from './audit.js';
import { db, tx } from './db.js';
import { HttpError } from './http.js';
import { purgeFile } from './files.js';
import { standardChoices } from './standards.js';
import type { User } from './auth.js';

const COLS = 'id::int, code, name, buyer, buyer_table, price_book, rnd_sizing, supplier, in_sample, notes, rnd_sheet, holdout, created_at, updated_at';
const EDITABLE = ['code', 'name', 'buyer', 'buyer_table', 'price_book', 'rnd_sizing', 'supplier', 'in_sample', 'notes', 'rnd_sheet'] as const;

function text(x: unknown, what: string, max: number, required: boolean): string {
  const v = typeof x === 'string' ? x.trim() : x == null ? '' : null;
  if (v === null) throw new HttpError(400, `${what} must be text.`);
  if (required && !v) throw new HttpError(400, `Enter the ${what.toLowerCase()}.`);
  if (v.length > max) throw new HttpError(400, `${what} is too long (${max} characters at most).`);
  return v;
}

function oneOf(x: unknown, list: readonly string[], what: string): string | null {
  if (x == null || x === '') return null;
  if (typeof x !== 'string' || !list.includes(x)) throw new HttpError(400, `${what} must be one of: ${list.join(', ')}.`);
  return x;
}

function clean(body: Record<string, unknown>, ch: { buyer_tables: readonly string[]; price_books: readonly string[]; suppliers: Supplier[] }) {
  if (body.in_sample !== undefined && typeof body.in_sample !== 'boolean') throw new HttpError(400, 'in_sample must be true or false.');
  if (body.rnd_sizing !== undefined && typeof body.rnd_sizing !== 'boolean') throw new HttpError(400, 'rnd_sizing must be true or false.');
  // a supplier from the uploaded master data (its code), or none; never a value typed in (CLAUDE.md section 6)
  const sup = body.supplier == null || body.supplier === '' || body.supplier === 'none' ? null : String(body.supplier);
  if (sup !== null && !ch.suppliers.some((x) => supplierKey(x) === sup))
    throw new HttpError(400, 'Choose the supplier from the supplier master data (Standards page), or none.');
  return {
    code: text(body.code, 'Product code', 60, true),
    name: text(body.name, 'Name', 200, true),
    buyer: text(body.buyer, 'Buyer', 120, false),
    buyer_table: oneOf(body.buyer_table, ch.buyer_tables, 'Buyer table'),
    price_book: oneOf(body.price_book, ch.price_books, 'Price book'),
    in_sample: body.in_sample === true,
    notes: text(body.notes, 'Notes', 4000, false),
    rnd_sheet: text(body.rnd_sheet, 'R&D sheet name', 100, false),
    rnd_sizing: body.rnd_sizing !== false,
    supplier: sup,
  };
}

export async function listProducts() {
  const r = await db().query(
    `SELECT ${COLS}, (SELECT count(*)::int FROM product_file f WHERE f.product_id = p.id AND f.deleted_at IS NULL AND f.status = 'ready') AS files
       FROM product p WHERE deleted_at IS NULL ORDER BY updated_at DESC`);
  return r.rows;
}

export async function getProduct(id: number) {
  const r = await db().query(`SELECT ${COLS} FROM product WHERE id = $1 AND deleted_at IS NULL`, [id]);
  if (!r.rows[0]) throw new HttpError(404, 'This product does not exist or was deleted.');
  return r.rows[0];
}

async function codeTaken(c: pg.PoolClient, code: string, exceptId = 0) {
  const r = await c.query('SELECT 1 FROM product WHERE lower(code) = lower($1) AND id <> $2 AND deleted_at IS NULL', [code, exceptId]);
  return !!r.rowCount;
}

export async function createProduct(actor: User, body: Record<string, unknown>) {
  const v = clean(body, await standardChoices());
  return tx(async (c) => {
    if (await codeTaken(c, v.code)) throw new HttpError(409, `A product with code ${v.code} already exists.`);
    const r = await c.query(
      `INSERT INTO product (code, name, buyer, buyer_table, price_book, in_sample, notes, rnd_sheet, rnd_sizing, supplier, created_by, updated_by)
       VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $10, $11, $9, $9) RETURNING ${COLS}`,
      [v.code, v.name, v.buyer, v.buyer_table, v.price_book, v.in_sample, v.notes, v.rnd_sheet, actor.id, v.rnd_sizing, v.supplier]);
    await audit(c, { actor: actor.id, action: 'product.create', entity: 'product', entityId: r.rows[0].id, after: v });
    return r.rows[0];
  });
}

export async function updateProduct(actor: User, id: number, body: Record<string, unknown>) {
  const ch = await standardChoices();
  return tx(async (c) => {
    const cur = (await c.query(`SELECT ${COLS} FROM product WHERE id = $1 AND deleted_at IS NULL FOR UPDATE`, [id])).rows[0];
    if (!cur) throw new HttpError(404, 'This product does not exist or was deleted.');
    const merged: Record<string, unknown> = {};
    for (const k of EDITABLE) merged[k] = body[k] === undefined ? cur[k] : body[k];
    const v = clean(merged, ch);
    if (cur.in_sample && !v.in_sample) {
      const scored = await c.query('SELECT 1 FROM run WHERE product_id = $1 AND blind IS NOT NULL AND deleted_at IS NULL', [id]);
      if (scored.rowCount) throw new HttpError(409, "This product was already scored against R&D's sheet: it stays in-sample (test protocol step 6).");
    }
    if (await codeTaken(c, v.code, id)) throw new HttpError(409, `A product with code ${v.code} already exists.`);
    const r = await c.query(
      `UPDATE product SET code = $2, name = $3, buyer = $4, buyer_table = $5, price_book = $6, in_sample = $7, notes = $8, rnd_sheet = $9, updated_by = $10,
              rnd_sizing = $11, supplier = $12
        WHERE id = $1 RETURNING ${COLS}`,
      [id, v.code, v.name, v.buyer, v.buyer_table, v.price_book, v.in_sample, v.notes, v.rnd_sheet, actor.id, v.rnd_sizing, v.supplier]);
    const before = Object.fromEntries(EDITABLE.map((k) => [k, cur[k]]));
    await audit(c, { actor: actor.id, action: 'product.update', entity: 'product', entityId: id, before, after: v });
    return r.rows[0];
  });
}

export async function deleteProduct(actor: User, id: number) {
  return tx(async (c) => {
    const cur = (await c.query('SELECT id::int, code FROM product WHERE id = $1 AND deleted_at IS NULL FOR UPDATE', [id])).rows[0];
    if (!cur) throw new HttpError(404, 'This product does not exist or was deleted.');
    const files = (await c.query('SELECT id::int FROM product_file WHERE product_id = $1 AND deleted_at IS NULL', [id])).rows;
    for (const f of files) await purgeFile(c, actor, f.id, `product ${cur.code} deleted`);
    await c.query('UPDATE product SET deleted_at = now(), updated_by = $2 WHERE id = $1', [id, actor.id]);
    await audit(c, { actor: actor.id, action: 'product.delete', entity: 'product', entityId: id, before: { code: cur.code }, after: { files_cleared: files.length } });
    return { deleted: id, files_cleared: files.length };
  });
}
