// Engine runs (docs/SPEC.md 7.3). Rules (tests in tests/api/runs.test.ts):
//  - a run needs the product's current drawing (DWG) and parts file; stages 3-4 also need the views file
//    (only "stop after stage 0" runs on the drawing alone, to list the notes for the reader), EXCEPT a run with Claude
//    (use_llm) on a drawing alone: the agents draft the parts and views (D-20) and the result is a draft to accept
//  - a run records exactly which files it used (input_files), so a later upload never changes an earlier result
//  - one product has at most one queued or running run at a time
//  - a queued or running run can be cancelled; a finished run cannot be changed
import { audit } from './audit.js';
import { db, tx } from './db.js';
import { dispatchRun } from './dispatch.js';
import { HttpError } from './http.js';
import type { User } from './auth.js';

const COLS = `id::int, product_id::int, status, stop_requested, until_stage, blind, use_llm, kind, source_run_id::int, progress, input_files, dispatch_note, worker, github_run_url, summary, blocked_reason,
  error, started_at, finished_at, created_at, created_by::int, draft_edits`;

export async function listRuns(productId: number) {
  const r = await db().query(
    `SELECT r.id::int, r.status, r.until_stage, r.blind, r.use_llm, r.blocked_reason, r.error, r.created_at, r.finished_at, u.name AS started_by,
            r.summary->'stages'->'5 cost'->'totals'->>'selling' AS selling
       FROM run r LEFT JOIN app_user u ON u.id = r.created_by
      WHERE r.product_id = $1 AND r.deleted_at IS NULL ORDER BY r.id DESC LIMIT 50`, [productId]);
  return r.rows;
}

export async function getRun(id: number) {
  const r = await db().query(`SELECT ${COLS}, log FROM run WHERE id = $1 AND deleted_at IS NULL`, [id]);
  if (!r.rows[0]) throw new HttpError(404, 'This run does not exist.');
  const outputs = await db().query(
    `SELECT id::int, file_name, content_type, size_bytes::int, part_count, status FROM product_file
      WHERE run_id = $1 AND deleted_at IS NULL AND status = 'ready' ORDER BY file_name`, [id]);
  const product = await db().query('SELECT id::int, code, name, rnd_sizing, supplier FROM product WHERE id = $1', [r.rows[0].product_id]);
  const llm = await db().query(
    `SELECT stage, task, model, status, cache_hit, batch, input_tokens, cache_read_tokens, cache_write_tokens, output_tokens, cost_usd::float, duration_ms, note
       FROM llm_call WHERE run_id = $1 AND deleted_at IS NULL ORDER BY id`, [id]);
  return { run: r.rows[0], outputs: outputs.rows, product: product.rows[0], llm_calls: llm.rows };
}

export async function startRun(actor: User, productId: number, body: Record<string, unknown>) {
  const until = body.until === undefined ? 5 : Number(body.until);
  if (![0, 2, 4, 5].includes(until)) throw new HttpError(400, 'Stop after stage 0, 2, 4 or 5.');
  if (body.use_llm !== undefined && typeof body.use_llm !== 'boolean') throw new HttpError(400, 'use_llm must be true or false.');
  let useLlm = body.use_llm === true;
  const run = await tx(async (c) => {
    const p = (await c.query('SELECT id::int FROM product WHERE id = $1 AND deleted_at IS NULL FOR UPDATE', [productId])).rows[0];
    if (!p) throw new HttpError(404, 'This product does not exist or was deleted.');
    const busy = await c.query("SELECT id::int FROM run WHERE product_id = $1 AND status IN ('queued', 'running') AND deleted_at IS NULL", [productId]);
    if (busy.rowCount) throw new HttpError(409, `Run ${busy.rows[0].id} for this product is still waiting or running.`);
    const cur = await c.query(
      `SELECT DISTINCT ON (kind) kind, id::int FROM product_file
        WHERE product_id = $1 AND deleted_at IS NULL AND status = 'ready' AND kind NOT IN ('other', 'output')
        ORDER BY kind, id DESC`, [productId]);
    const files: Record<string, number | number[]> = Object.fromEntries(cur.rows.map((x) => [x.kind, x.id]));
    if (files.pdf) {   // D-68: a drawing can come as several PDFs dropped together (one per page): every PDF uploaded within 30 minutes of the newest
      const set = (await c.query(
        `SELECT id::int FROM product_file WHERE product_id = $1 AND kind = 'pdf' AND status = 'ready' AND deleted_at IS NULL
            AND created_at >= (SELECT max(created_at) FROM product_file WHERE product_id = $1 AND kind = 'pdf' AND status = 'ready' AND deleted_at IS NULL) - interval '30 minutes'
          ORDER BY file_name, id`, [productId])).rows.map((x) => x.id);
      if (set.length > 1) files.pdf_set = set;
    }
    // D-67 / D-68: a PDF gives the parts by code (an R&D sheet set: no AI is used, the engine decides), or is a drawing the AI
    // reads like a DWG (a mock-up or buyer drawing): no parts or views file is needed either way
    const drafted = useLlm && !files.parts && !files.key_numbers;           // D-20: Claude drafts the parts and the views
    const fromPdf = !!files.pdf && !files.parts && !files.key_numbers;
    // a PDF costing has no views file: parts edited on screen and costed again (a parts file now) still need none (owner, 23 Dec 2026:
    // 'when I revise the part sizing it is not saved' - the run was refused for a missing views file)
    let pdfParts = !!files.pdf && !!files.parts;
    if (!pdfParts && files.parts && files.dwg) {
      // D-78: parts read from an R&D DWG sheet set (its layouts, by code) and edited on screen: no views file either. The parts file
      // says so itself ('from_pdf': the sheet-set marker the reader writes for PDF and DWG sheets alike)
      const raw = await c.query('SELECT content FROM file_part WHERE file_id = $1 ORDER BY idx', [files.parts]);
      try { pdfParts = !!JSON.parse(Buffer.concat(raw.rows.map((x) => x.content as Buffer)).toString('utf8')).from_pdf; } catch { /* not JSON: the usual checks */ }
    }
    const missing = [!files.dwg && !files.pdf && 'the drawing (DWG or PDF)',
                     until > 0 && !files.parts && !files.key_numbers && !drafted && !fromPdf && 'the parts file (or key numbers)',
                     until >= 4 && !files.views && !drafted && !fromPdf && !pdfParts && 'the views file'].filter(Boolean);
    if (missing.length) throw new HttpError(409, `Upload ${missing.join(' and ')} first.`);
    const rndIsPdf = files.rnd_workbook
      ? /\.pdf$/i.test((await c.query('SELECT file_name FROM product_file WHERE id = $1', [files.rnd_workbook])).rows[0]?.file_name || '') : false;
    if (files.rnd_workbook && until === 5 && !rndIsPdf) {          // R&D's PDF (D-67) has no sheet to name
      const sheet = (await c.query('SELECT rnd_sheet FROM product WHERE id = $1', [productId])).rows[0].rnd_sheet;
      if (!sheet) throw new HttpError(409, "Enter the R&D sheet name on the product (which sheet of R&D's workbook holds this product), or delete the workbook.");
    }
    const r = await c.query(
      `INSERT INTO run (product_id, until_stage, input_files, use_llm, created_by, updated_by) VALUES ($1, $2, $3, $4, $5, $5) RETURNING ${COLS}`,
      [productId, until, JSON.stringify(files), useLlm, actor.id]);
    await audit(c, { actor: actor.id, action: 'run.start', entity: 'run', entityId: r.rows[0].id, after: { product_id: productId, until, files, use_llm: useLlm } });
    return r.rows[0];
  });
  const d = await dispatchRun(run.id);
  await db().query('UPDATE run SET dispatch_note = $2 WHERE id = $1', [run.id, d.note]);
  return { ...run, dispatch_note: d.note };
}

export async function cancelRun(actor: User, id: number) {
  return tx(async (c) => {
    const r = (await c.query('SELECT id::int, status FROM run WHERE id = $1 AND deleted_at IS NULL FOR UPDATE', [id])).rows[0];
    if (!r) throw new HttpError(404, 'This run does not exist.');
    if (!['queued', 'running', 'paused'].includes(r.status)) throw new HttpError(409, 'This run has already finished.');
    // stop_requested tells a working engine to stop after its current step (it no longer spends on a cancelled run)
    await c.query("UPDATE run SET status = 'failed', stop_requested = 'cancel', error = $2, finished_at = now(), updated_by = $3 WHERE id = $1",
      [id, `Cancelled by ${actor.name}.`, actor.id]);
    await audit(c, { actor: actor.id, action: 'run.cancel', entity: 'run', entityId: id, before: { status: r.status } });
    return { cancelled: id };
  });
}


/** Pause (owner, 10 Dec 2026): a queued run waits; a running run stops after its current step (the AI call under way finishes,
 *  so its answer is not wasted). */
export async function pauseRun(actor: User, id: number) {
  return tx(async (c) => {
    const r = (await c.query('SELECT id::int, status FROM run WHERE id = $1 AND deleted_at IS NULL FOR UPDATE', [id])).rows[0];
    if (!r) throw new HttpError(404, 'This run does not exist.');
    if (r.status === 'queued') await c.query("UPDATE run SET status = 'paused', updated_by = $2 WHERE id = $1", [id, actor.id]);
    else if (r.status === 'running') await c.query("UPDATE run SET stop_requested = 'pause', updated_by = $2 WHERE id = $1", [id, actor.id]);
    else throw new HttpError(409, 'Only a waiting or running costing can be paused.');
    await audit(c, { actor: actor.id, action: 'run.pause', entity: 'run', entityId: id, before: { status: r.status } });
    return { paused: id, now: r.status === 'queued' };
  });
}

/** Resume: the run is queued again; the steps already done are answered from the AI answer cache, at no AI cost. */
export async function resumeRun(actor: User, id: number) {
  const run = await tx(async (c) => {
    const r = (await c.query('SELECT id::int, status, product_id::int FROM run WHERE id = $1 AND deleted_at IS NULL FOR UPDATE', [id])).rows[0];
    if (!r) throw new HttpError(404, 'This run does not exist.');
    if (r.status !== 'paused') throw new HttpError(409, 'Only a paused costing can be resumed.');
    const busy = await c.query("SELECT id::int FROM run WHERE product_id = $1 AND status IN ('queued', 'running') AND deleted_at IS NULL", [r.product_id]);
    if (busy.rowCount) throw new HttpError(409, `Run ${busy.rows[0].id} for this product is waiting or running: let it finish (or cancel it) first.`);
    await c.query("UPDATE run SET status = 'queued', stop_requested = NULL, updated_by = $2 WHERE id = $1", [id, actor.id]);
    await audit(c, { actor: actor.id, action: 'run.resume', entity: 'run', entityId: id, before: { status: r.status } });
    return { id };
  });
  const d = await dispatchRun(run.id);
  await db().query('UPDATE run SET dispatch_note = $2 WHERE id = $1', [run.id, d.note]);
  return { resumed: id };
}
