// The buyer tables and price books a product may point to. They are files in engine/standards/ (git is the master
// copy, D-13). This list is kept in step with that folder by a test (tests/api/products.test.ts).
export const BUYER_TABLES = ['buyer_BJS.json', 'collection_AW_LaurelHills.json'] as const;
export const PRICE_BOOKS = ['price_books/april_2025.json', 'price_books/april_2025_bjs.json'] as const;

// Buyer detected from a drawing's file name (Costing studio): the buyer's short name at a word boundary picks its table
// and price book. Only buyers that have a table are listed; anything else runs without a buyer table (Tier 2 rules flag).
export const BUYER_HINTS: { match: RegExp; buyer: string; buyer_table: (typeof BUYER_TABLES)[number]; price_book: (typeof PRICE_BOOKS)[number] | null }[] = [
  { match: /(^|[^a-z])bjs([^a-z]|$)|twigs road/i, buyer: 'BJS', buyer_table: 'buyer_BJS.json', price_book: 'price_books/april_2025_bjs.json' },
  { match: /(^|[^a-z])aw([^a-z]|$)|laurel hills/i, buyer: 'AW', buyer_table: 'collection_AW_LaurelHills.json', price_book: null },
];

export function buyerFromName(name: string) {
  return BUYER_HINTS.find((h) => h.match.test(name)) || null;
}

// ---------------------------------------------------------------- uploaded standards and master data (D-24)
// Rules (tests in tests/api/standards.test.ts):
//  - engine files (house rules, buyer tables, price books, rulebook versions, known products) must be JSON; the newest
//    upload per target path replaces the repository's copy from the next run on (the worker writes it before it starts)
//  - a known product is a parts file of a product R&D has already costed: the drafter (Claude) may use it as a pattern
//  - reference files (costing standards, master-data sheets: PDF, Excel, CSV, text) are kept for people only
//  - deleting an upload is a soft delete: the repository's copy (or the previous upload) is used again
import { createHash } from 'node:crypto';
import { audit } from './audit.js';
import { db, tx } from './db.js';
import { HttpError } from './http.js';
import type { User } from './auth.js';
import { parseSuppliers, type Supplier } from './masterdata.js';
import { parsePriceList, validFx, validMonth } from './pricing.js';

export const STANDARD_KINDS = {
  price_list: 'Price list (boards, veneer, solid wood, finishing, hardware; Excel or CSV from the template): used by every costing',
  fx: 'Exchange rate (IDR per 1 USD for a month): used by every costing',
  house_rules: 'House rules (construction values: spares, offsets, klos)',
  buyer_table: "Buyer table (a buyer's habits and prices)",
  price_book: 'Price book (material and labour prices)',
  rulebook: 'Rulebook version (the rules and their tiers)',
  known_product: 'Known product (a parts file R&D has costed; a pattern for Claude)',
  supplier: 'Supplier master data (ITG supplier list: code and name; Excel, CSV or JSON)',
  routing_kb: 'Routing knowledge base (routing_kb.json, built from SAP routings with python -m ladder.routing_kb build): the workcenters each part goes through',
  reference: 'Reference document (costing standard, master data; for people)',
} as const;
type StdKind = keyof typeof STANDARD_KINDS;
const MAX_BYTES = 3 * 1024 * 1024;
const SAFE = /^[A-Za-z0-9][A-Za-z0-9_. ()-]{0,100}$/;

function targetFor(kind: StdKind, fileName: string): string | null {
  const base = fileName.replace(/\s+/g, '_');
  switch (kind) {
    case 'price_list': return 'price_books/master.json';
    case 'fx': return 'pricing_fx.json';
    case 'house_rules': return 'house_rules.json';
    case 'buyer_table':
      if (!/^(buyer|collection)_[A-Za-z0-9_-]+\.json$/.test(base)) throw new HttpError(400, 'Name a buyer table buyer_<NAME>.json or collection_<NAME>.json.');
      return base;
    case 'price_book': if (!/^[A-Za-z0-9_-]+\.json$/.test(base)) throw new HttpError(400, 'Name a price book <name>.json.'); return `price_books/${base}`;
    case 'rulebook': if (!/^rulebook_v\d+\.json$/.test(base)) throw new HttpError(400, 'Name a rulebook version rulebook_v<number>.json (the highest number is used).'); return base;
    case 'routing_kb': if (!/\.json$/i.test(base)) throw new HttpError(400, 'Upload the routing knowledge base as routing_kb.json.'); return 'routing_kb.json';
    case 'known_product': if (!/^[A-Za-z0-9_-]+\.json$/.test(base)) throw new HttpError(400, 'Name a known product <code>.json.'); return `known_products/${base}`;
    default: return null;
  }
}

export async function standardChoices() {
  const r = await db().query("SELECT DISTINCT target_path FROM standard_file WHERE deleted_at IS NULL AND kind IN ('buyer_table', 'price_book')");
  const up = r.rows.map((x) => x.target_path as string);
  return {
    buyer_tables: [...new Set([...BUYER_TABLES, ...up.filter((t) => !t.startsWith('price_books/'))])],
    price_books: [...new Set([...PRICE_BOOKS, ...up.filter((t) => t.startsWith('price_books/') && t !== 'price_books/master.json')])],   // the master list applies by itself
    suppliers: await suppliers(),
  };
}

/** The newest supplier master data upload (the list the supplier dropdown offers; "none" is always allowed too). */
export async function suppliers(): Promise<Supplier[]> {
  const r = await db().query("SELECT meta FROM standard_file WHERE kind = 'supplier' AND deleted_at IS NULL ORDER BY id DESC LIMIT 1");
  return (r.rows[0]?.meta?.suppliers as Supplier[]) || [];
}

/** The value stored for a supplier choice: its master-data code (or its name when the list has no codes); null = none. */
export const supplierKey = (s: Supplier) => s.code || s.name;

export async function listStandards() {
  const r = await db().query(
    `SELECT s.id::int, s.kind, s.file_name, s.target_path, s.meta, s.size_bytes, s.note, s.created_at, u.name AS uploaded_by,
            CASE WHEN s.kind = 'supplier' THEN s.id = (SELECT max(x.id) FROM standard_file x WHERE x.deleted_at IS NULL AND x.kind = 'supplier')
                 ELSE s.id = (SELECT max(x.id) FROM standard_file x WHERE x.deleted_at IS NULL AND x.target_path IS NOT DISTINCT FROM s.target_path) END AS in_use
       FROM standard_file s LEFT JOIN app_user u ON u.id = s.created_by WHERE s.deleted_at IS NULL ORDER BY s.id DESC`);
  return { uploads: r.rows.map((x) => ({ ...x, meta: x.kind === 'supplier' ? { count: String(x.meta?.suppliers?.length ?? 0) } : x.meta, in_use: x.target_path || x.kind === 'supplier' ? x.in_use : null })), kinds: STANDARD_KINDS,
           built_in: { buyer_tables: BUYER_TABLES, price_books: PRICE_BOOKS, other: ['house_rules.json', 'rulebook_v1.json (newest version used)', 'engine_settings.json (Engine settings screen)', '4 known products (NI1, NI2, DR1, AW 4050)'] } };
}

export async function uploadStandard(actor: User, body: Record<string, unknown>) {
  const kind = body.kind as StdKind;
  if (!(kind in STANDARD_KINDS)) throw new HttpError(400, `Kind must be one of: ${Object.keys(STANDARD_KINDS).join(', ')}.`);
  let fileName = typeof body.file_name === 'string' ? body.file_name.split(/[\\/]/).pop()!.trim() : '';
  if (kind === 'fx') {                                    // no file: the rate and its month, kept as a small JSON file
    const fx = validFx(body.fx), month = validMonth(body.month);
    fileName = `IDR per USD ${month}`;
    body.content_base64 = Buffer.from(JSON.stringify({ fx, month })).toString('base64');
  }
  if (!SAFE.test(fileName)) throw new HttpError(400, 'Give the file a plain name (letters, numbers, - _ . and spaces).');
  if (typeof body.content_base64 !== 'string') throw new HttpError(400, 'The file content is missing.');
  let bytes = Buffer.from(body.content_base64, 'base64');
  if (!bytes.length) throw new HttpError(400, 'The file is empty.');
  if (bytes.length > MAX_BYTES) throw new HttpError(413, 'Files up to 3 MB.');
  const target = targetFor(kind, fileName);
  const meta: Record<string, unknown> = {};
  if (kind === 'fx') {
    const v = JSON.parse(bytes.toString('utf8')); meta.fx = String(v.fx); meta.month = v.month;
  } else if (kind === 'price_list') {                   // the upload becomes the engine's price book (the file kept is that JSON)
    const month = validMonth(body.month);
    const fx = body.fx != null && body.fx !== '' ? validFx(body.fx) : await currentFx();
    const { book, meta: m } = parsePriceList(bytes, fileName, month, fx);
    Object.assign(meta, m);
    bytes = Buffer.from(JSON.stringify(book, null, 1));
  } else if (kind === 'supplier') {
    const list = parseSuppliers(bytes, fileName);
    meta.suppliers = list;
    meta.count = String(list.length);
  } else if (kind !== 'reference') {
    let j: any;
    try { j = JSON.parse(bytes.toString('utf8')); } catch (e) { throw new HttpError(400, `This is not valid JSON (${(e as Error).message}). Engine files are JSON; upload Excel or PDF as a reference document.`); }
    if (!j || typeof j !== 'object' || Array.isArray(j)) throw new HttpError(400, 'An engine file must be a JSON object { ... }.');
    if (kind === 'known_product') {
      if (!Array.isArray(j.parts) || !j.parts.length) throw new HttpError(400, 'A known product is a parts file: it needs a "parts" list.');
      for (const k of ['code', 'type', 'buyer'] as const) {
        const v = typeof body[k] === 'string' ? (body[k] as string).trim().slice(0, 80) : '';
        if (k !== 'buyer' && !v) throw new HttpError(400, `Give the known product's ${k === 'code' ? 'item code' : 'product type (e.g. nightstand)'}.`);
        meta[k] = v;
      }
    }
    if (kind === 'rulebook' && !Array.isArray(j.rules)) throw new HttpError(400, 'A rulebook needs a "rules" list.');
    if (kind === 'routing_kb') {                         // D-80: the knowledge base the engine classifies workcenters with
      if (!Array.isArray(j.families) || !Array.isArray(j.steps) || !Array.isArray(j.types)) throw new HttpError(400, 'A routing knowledge base needs "families", "steps" and "types" (build it with python -m ladder.routing_kb build).');
      const b = j.built_from || {};
      Object.assign(meta, { families: String(b.families ?? j.families.length), parts: String(b.parts ?? ''), high_precision: String(j.accuracy?.high?.precision ?? '') });
    }
  }
  const note = typeof body.note === 'string' ? body.note.slice(0, 500) : null;
  return tx(async (c) => {
    const r = (await c.query(
      `INSERT INTO standard_file (kind, file_name, target_path, meta, content, size_bytes, sha256, note, created_by, updated_by)
       VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $9) RETURNING id::int, kind, file_name, target_path, size_bytes`,
      [kind, fileName, target, JSON.stringify(meta), bytes, bytes.length, createHash('sha256').update(bytes).digest('hex'), note, actor.id])).rows[0];
    await audit(c, { actor: actor.id, action: 'standard.upload', entity: 'standard_file', entityId: r.id, after: { kind, file_name: fileName, target, meta } });
    return r;
  });
}

/** The newest exchange rate set on the Master data page (17,500 = the MBF form's own when none is set). */
export async function currentFx(): Promise<number> {
  const r = await db().query("SELECT meta FROM standard_file WHERE kind = 'fx' AND deleted_at IS NULL ORDER BY id DESC LIMIT 1");
  return Number(r.rows[0]?.meta?.fx) || 17500;
}

export async function deleteStandard(actor: User, id: number) {
  return tx(async (c) => {
    const r = (await c.query('UPDATE standard_file SET deleted_at = now(), updated_by = $2 WHERE id = $1 AND deleted_at IS NULL RETURNING id::int, file_name', [id, actor.id])).rows[0];
    if (!r) throw new HttpError(404, 'This file does not exist or was deleted.');
    await audit(c, { actor: actor.id, action: 'standard.delete', entity: 'standard_file', entityId: id, before: { file_name: r.file_name } });
    return { deleted: id };
  });
}

export async function getStandard(id: number) {
  const r = (await db().query('SELECT file_name, content FROM standard_file WHERE id = $1 AND deleted_at IS NULL', [id])).rows[0];
  if (!r) throw new HttpError(404, 'This file does not exist or was deleted.');
  return { file_name: r.file_name as string, content_base64: (r.content as Buffer).toString('base64') };
}
