// Costing studio (owner's request 9 Dec 2026): start a costing straight from dropped files, no form to fill.
// Rules (tests in tests/api/studio.test.ts):
//  - the product is named after the drawing's file name (extension removed): the buyer's own item code and name are in
//    it, so nothing is invented (CLAUDE.md section 6); it can be renamed on the product page
//  - a name already in use gets " (2)", " (3)" ... so every drop is its own product
//  - the buyer table and price book are detected from the file name (e.g. "BJS - ..."), or chosen on the drop screen
//    ("none" = no buyer table: Tier 2 rules only flag). They change the price, so the screen always shows them.
import { audit } from './audit.js';
import { db, tx, jnum } from './db.js';
import { checkJson, storeBytes } from './files.js';
import { HttpError } from './http.js';
import { createProduct } from './products.js';
import { buyerFromName, standardChoices } from './standards.js';
import type { User } from './auth.js';

export function nameFromFile(fileName: unknown): string {
  const base = typeof fileName === 'string' ? fileName.split(/[\\/]/).pop()! : '';
  const name = base.replace(/\.(dwg|dxf|pdf)$/i, '').replace(/[_\s]+/g, ' ').trim().slice(0, 56).trim();
  if (!name) throw new HttpError(400, 'Drop a DWG or a working-drawing PDF to start (the costing is named after it).');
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
  const ch = await standardChoices();
  // one general costing standard (owner, 16 Dec 2026): no buyer table or buyer price book from the file name any more; only an
  // explicit choice sent by another client is kept. Prices come from Master data.
  const buyer_table = body.buyer_table === undefined ? null : pick(body.buyer_table, ch.buyer_tables, null);
  const price_book = body.price_book === undefined ? null : pick(body.price_book, ch.price_books, null);
  return createProduct(actor, { code, name: base, buyer: hint && buyer_table === hint.buyer_table ? hint.buyer : '', buyer_table, price_book,
                                rnd_sizing: body.rnd_sizing !== false, supplier: body.supplier ?? null,
                                notes: 'Started from the Costing studio (named after the drawing file).' });
}

/** The newest run of each product, newest first; products without a run are listed too. */
export async function recent(limit = 500) {   // every product (the home page's list; S3)
  const r = await db().query(
    `SELECT p.id::int AS product_id, p.code, p.created_at AS product_created,
            r.id::int AS run_id, r.status, r.blocked_reason, r.created_at, r.finished_at,
            ${jnum("r.summary->'stages'->'5 cost'->'totals'->'selling'")} AS selling,
            ${jnum("r.summary->'vs_drawing'->'score'")} AS vs_drawing, p.rnd_sizing, p.supplier,
            ${jnum("r.summary->'stages'->'5 cost'->'totals'->'dm'")} AS dm,
            (SELECT round(sum(c.cost_usd)::numeric, 2)::float FROM llm_call c WHERE c.run_id = r.id) AS ai_usd
       FROM product p
       LEFT JOIN LATERAL (SELECT * FROM run WHERE product_id = p.id AND deleted_at IS NULL AND kind = 'cost' ORDER BY id DESC LIMIT 1) r ON true
      WHERE p.deleted_at IS NULL
      ORDER BY coalesce(r.created_at, p.created_at) DESC LIMIT $1`, [limit]);
  return r.rows;
}

/** What the drop screen shows before starting: the name it will use and the buyer it detected. */
export async function preview(fileName: unknown) {
  const name = nameFromFile(fileName);
  const hint = buyerFromName(name);
  return { name, buyer: hint?.buyer ?? null, buyer_table: hint?.buyer_table ?? null, price_book: hint?.price_book ?? null, ...(await standardChoices()) };
}

/** Accept a Claude draft (D-20): its parts file and views file become the product's own current files (new versions),
 *  so the next run uses them without Claude. Claude's proposals are accepted by a person (CLAUDE.md, This app). */
export async function acceptDraft(actor: User, runId: number) {
  return tx(async (c) => {
    const r = (await c.query('SELECT id::int, product_id::int, status, summary FROM run WHERE id = $1 AND deleted_at IS NULL FOR UPDATE', [runId])).rows[0];
    if (!r) throw new HttpError(404, 'This run does not exist.');
    const draft = r.summary?.draft;
    if (!draft) throw new HttpError(409, 'This run is not a Claude draft: its parts file is already the product\'s own.');
    if (draft.accepted) throw new HttpError(409, 'This draft was already accepted.');
    if (!['done', 'blocked'].includes(r.status)) throw new HttpError(409, 'Wait for the run to finish before accepting its draft.');
    const read = async (name: string) => {
      const f = (await c.query("SELECT id::int FROM product_file WHERE run_id = $1 AND file_name = $2 AND deleted_at IS NULL AND status = 'ready' ORDER BY id DESC LIMIT 1", [runId, name])).rows[0];
      if (!f) return null;
      const parts = await c.query('SELECT content FROM file_part WHERE file_id = $1 ORDER BY idx', [f.id]);
      return Buffer.concat(parts.rows.map((x) => x.content as Buffer));
    };
    const partsBytes = await read('parts_resolved.json');
    const viewsBytes = await read('views_draft.json');
    if (!partsBytes) throw new HttpError(409, 'The draft parts file is missing from this run (it may have been cleared): run the draft again.');
    const bad = checkJson('parts', partsBytes.toString('utf8')) || (viewsBytes && checkJson('views', viewsBytes.toString('utf8')));
    if (bad) throw new HttpError(409, `The draft cannot be used as it is: ${bad}`);
    const code = (await c.query('SELECT code FROM product WHERE id = $1', [r.product_id])).rows[0].code;
    const why = `accepted Claude draft of run ${runId}`;
    const pf = await storeBytes(c, actor, r.product_id, 'parts', `${code} parts (Claude draft, run ${runId}).json`, partsBytes, why);
    const vf = viewsBytes ? await storeBytes(c, actor, r.product_id, 'views', `${code} views (Claude draft, run ${runId}).json`, viewsBytes, why) : null;
    await c.query(
      `UPDATE run SET summary = jsonb_set(summary, '{draft}', (summary->'draft') || jsonb_build_object('accepted', true, 'accepted_by', $2::text, 'accepted_at', now())),
              updated_at = now(), updated_by = $3 WHERE id = $1`, [runId, actor.name, actor.id]);
    await audit(c, { actor: actor.id, action: 'draft.accept', entity: 'run', entityId: runId, after: { parts_file: pf.id, views_file: vf?.id ?? null } });
    return { parts_file_id: pf.id, views_file_id: vf?.id ?? null };
  });
}

/** Accuracy tracker (owner, 10 Dec 2026), oldest first so the dashboard can draw the trend:
 *  - runs: every costing that reached the drawing check, with its "vs drawing" score (drawn lines the parts explain and
 *    parts whose outline is drawn, 0-100)
 *  - compares: every finished comparison with R&D's manual costing: breakdown = R&D lines the engine found, sizing =
 *    T, W, L agree, material, part = all five fields agree, all 0-100; price difference in %.
 *  Nothing is stored for it: it reads the runs' own summaries, so old runs are in it too. */
export async function accuracy(limit = 300) {
  const pct = (path: string) => `round((${jnum(path)} * 100)::numeric, 1)::float`;
  const runs = (await db().query(
    `SELECT r.id::int AS run_id, p.id::int AS product_id, p.code, r.created_at, r.use_llm, p.rnd_sizing,
            ${jnum("r.summary->'vs_drawing'->'score'")} AS vs_drawing,
            ${jnum("r.summary->'vs_drawing'->'lines_explained'")} AS lines_explained,
            ${jnum("r.summary->'vs_drawing'->'parts_backed'")} AS parts_backed
       FROM run r JOIN product p ON p.id = r.product_id
      WHERE r.kind = 'cost' AND r.deleted_at IS NULL AND p.deleted_at IS NULL AND ${jnum("r.summary->'vs_drawing'->'score'")} IS NOT NULL
      ORDER BY r.id DESC LIMIT $1`, [limit])).rows.reverse();
  const compares = (await db().query(
    `SELECT r.id::int AS compare_id, r.source_run_id::int AS run_id, p.id::int AS product_id, p.code, r.created_at,
            ${pct("r.summary->'score'->'identified'")} AS breakdown, ${pct("r.summary->'score'->'size'")} AS sizing,
            ${pct("r.summary->'score'->'mat'")} AS material, ${pct("r.summary->'score'->'part'")} AS part,
            ${jnum("r.summary->'totals'->'selling'->'diff_pct'")} AS price_diff_pct
       FROM run r JOIN product p ON p.id = r.product_id
      WHERE r.kind = 'compare' AND r.status = 'done' AND r.deleted_at IS NULL AND p.deleted_at IS NULL
        AND ${jnum("r.summary->'score'->'identified'")} IS NOT NULL
      ORDER BY r.id DESC LIMIT $1`, [limit])).rows.reverse();
  return { runs, compares, target: 90 };
}

/** One product's page (S3, owner 16 Dec 2026: "1 page for each product with a dashboard"): every run of the product, costings
 *  and comparisons with R&D, with the numbers the dashboard shows. Newest first. */
export async function productOverview(productId: number) {
  const pct = (path: string) => `round((${jnum(path)} * 100)::numeric, 1)::float`;
  const p = (await db().query('SELECT id::int, code, name FROM product WHERE id = $1 AND deleted_at IS NULL', [productId])).rows[0];
  if (!p) throw new HttpError(404, 'This product does not exist or was deleted.');
  const runs = (await db().query(
    `SELECT r.id::int, r.kind, r.status, r.created_at, r.use_llm, r.source_run_id::int, r.blocked_reason, u.name AS started_by,
            CASE WHEN r.started_at IS NOT NULL AND r.finished_at IS NOT NULL
                 THEN round(extract(epoch FROM r.finished_at - r.started_at))::int END AS secs,
            ${jnum("r.summary->'stages'->'5 cost'->'totals'->'selling'")} AS selling,
            ${jnum("r.summary->'stages'->'5 cost'->'totals'->'dm'")} AS dm,
            ${jnum("r.summary->'vs_drawing'->'score'")} AS vs_drawing,
            ${jnum("r.summary->'vs_drawing'->'lines_explained'")} AS lines_explained,
            (SELECT round(sum(c.cost_usd)::numeric, 2)::float FROM llm_call c WHERE c.run_id = r.id) AS ai_usd,
            ${pct("r.summary->'score'->'identified'")} AS breakdown, ${pct("r.summary->'score'->'size'")} AS sizing,
            ${pct("r.summary->'score'->'part'")} AS part, ${jnum("r.summary->'totals'->'selling'->'diff_pct'")} AS price_diff_pct
       FROM run r LEFT JOIN app_user u ON u.id = r.created_by
      WHERE r.product_id = $1 AND r.deleted_at IS NULL ORDER BY r.id DESC LIMIT 200`, [productId])).rows;
  return { product: p, runs };
}
