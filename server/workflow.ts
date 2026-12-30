// Owner's requests of 9 Dec 2026 (D-24), rules (tests in tests/api/workflow.test.ts):
//  - run again: a finished, blocked or failed run can be started again with the product's current files and the same choices
//  - edit and recost: a person edits part sizes, quantity or material on the result page; the edits become a new version of
//    the product's parts file (each edited field is "locked": the rules may flag it but never change it) and a new run
//    costs it without Claude. A part added by a rule cannot be edited this way (change the rule instead).
//  - compare: a manual costing (R&D's MBF workbook) is compared with a finished run's parts and MBF in a run of its own
//  - usage: Claude's tokens and USD per agent (task), per run and per day, from the usage log (no prompt text, D-15)
import { audit } from './audit.js';
import { db, tx, jnum } from './db.js';
import { dispatchRun } from './dispatch.js';
import { checkJson, storeBytes } from './files.js';
import { HttpError } from './http.js';
import { startRun } from './runs.js';
import type { User } from './auth.js';
import type pg from 'pg';

async function runRow(c: pg.PoolClient | pg.Pool, id: number) {
  const r = (await c.query('SELECT id::int, product_id::int, status, kind, until_stage, use_llm, input_files, summary FROM run WHERE id = $1 AND deleted_at IS NULL', [id])).rows[0];
  if (!r) throw new HttpError(404, 'This run does not exist.');
  return r;
}

async function fileBytes(c: pg.PoolClient | pg.Pool, fileId: number): Promise<Buffer> {
  const parts = await c.query('SELECT content FROM file_part WHERE file_id = $1 ORDER BY idx', [fileId]);
  return Buffer.concat(parts.rows.map((x) => x.content as Buffer));
}

async function outputOf(c: pg.PoolClient | pg.Pool, runId: number, name: string) {
  const f = (await c.query("SELECT id::int FROM product_file WHERE run_id = $1 AND file_name = $2 AND status = 'ready' AND deleted_at IS NULL ORDER BY id DESC LIMIT 1", [runId, name])).rows[0];
  return f ? fileBytes(c, f.id) : null;
}

/** Start the run again with the product's current files and the same choices (stop stage, Claude or not). */
export async function rerun(actor: User, runId: number) {
  const r = await runRow(db(), runId);
  if (r.kind !== 'cost') throw new HttpError(409, 'A comparison is started from the costing it compares.');
  if (['queued', 'running'].includes(r.status)) throw new HttpError(409, 'This run is still waiting or running.');
  return startRun(actor, r.product_id, { until: r.until_stage, use_llm: r.use_llm });
}

const EDITABLE = ['T', 'W', 'L', 'qty', 'mat', 'name'] as const;     // name: a sheet with an empty title block, named on screen (D-77)
// boards (m MDF, p PB, l LVL, y ply) and every solid wood the MBF form prices (engine/ladder/woods.py, D-69)
// the finishing systems the MBF form prices (engine/ladder/finish.py SYSTEMS), or 'none'
const FINISHING = ['none', 'ME', 'NC Solid High', 'NC Solid Low', 'NC Stn 3-Stp High', 'NC Stn 3-Stp Low', 'NC Stn 4-Stp High', 'NC Stn 4-Stp Low', 'Solid lead content'];
const MATS = ['m', 'p', 'l', 'y', 'M', 'MX', 'P', 'K', 'R', 'RO', 'SU', 'J', 'MI', 'TP', 'A', 'MA', 'G', 'MF', 'PF', 'RF', 'W', 'WA', 'B', 'S', 'MXF', 'PIF', 'PI', 'PC', 'OE'];

/** Apply a person's edits to the run's parts file, save it as a new version, and cost it again (no Claude). */
export async function recost(actor: User, runId: number, body: Record<string, unknown>) {
  const edits = body.edits ?? [];
  const factors = body.price_factors as Record<string, unknown> | undefined;      // owner, 16 Dec 2026: labour, overhead, margin, defect %
  // the finishing system, or 'none' for no finishing (owner, 18 Dec 2026: R&D's sheet had none, the engine added its default)
  const finishing = body.finishing === undefined || body.finishing === null || body.finishing === '' ? undefined : String(body.finishing);
  if (finishing !== undefined && !FINISHING.includes(finishing)) throw new HttpError(400, `Finishing must be one of: ${FINISHING.join(', ')}.`);
  const hwEdits = (body.hardware ?? []) as Record<string, unknown>[];             // and the hardware lines (qty, price per piece in IDR)
  if (!Array.isArray(edits) || edits.length > 200 || !Array.isArray(hwEdits) || hwEdits.length > 100)
    throw new HttpError(400, 'Send the edits as lists: edits [{id, T, W, L, qty, mat}], hardware [{name, qty, price}].');
  if (!edits.length && !hwEdits.length && !factors && finishing === undefined) throw new HttpError(400, 'Nothing was changed.');
  const r = await runRow(db(), runId);
  if (r.kind !== 'cost' || ['queued', 'running'].includes(r.status)) throw new HttpError(409, 'Wait for the run to finish before editing its parts.');
  await tx(async (c) => {
    const draft = r.summary?.draft;
    let parts: any, views: Buffer | null = null;
    if (draft) {                                     // a Claude draft: edit the draft (before the rules)
      const b = await outputOf(c, runId, 'parts_resolved.json');
      if (!b) throw new HttpError(409, 'The draft parts file of this run is missing (cleared?): run it again.');
      parts = JSON.parse(b.toString('utf8'));
      views = await outputOf(c, runId, 'views_draft.json');
    } else if (r.summary?.pdf && !r.input_files?.parts) {   // D-67: a costing read from a PDF sheet set: edit the parts read from it
      const b = await outputOf(c, runId, 'parts_from_pdf.json');
      if (!b) throw new HttpError(409, 'The parts read from the PDF are missing from this run (cleared?): run it again.');
      parts = JSON.parse(b.toString('utf8'));
    } else {
      const fid = r.input_files?.parts;
      if (!fid) throw new HttpError(409, 'This run had no parts file to edit.');
      parts = JSON.parse((await fileBytes(c, fid)).toString('utf8'));
    }
    const byId = new Map<string, any>(parts.parts.map((p: any) => [p.id, p]));
    const changed: string[] = [];
    for (const e of edits as Record<string, unknown>[]) {
      const p = byId.get(String(e.id));
      if (!p) throw new HttpError(409, `Part ${e.id} was added by a rule, not by the parts file: change the rule (Standards) instead of the part.`);
      for (const k of EDITABLE) {
        if (e[k] === undefined || e[k] === null || e[k] === '') continue;
        if (k === 'mat') { if (!MATS.includes(String(e[k]))) throw new HttpError(400, `Material must be one of ${MATS.join(', ')}.`); p.mat = String(e[k]); }
        else if (k === 'name') {
          const nm = String(e[k]).trim().replace(/\s+/g, ' ');
          if (!/^[\p{L}\p{N} .,()/'"+#&-]{1,80}$/u.test(nm)) throw new HttpError(400, `The name of ${p.name} must be 1 to 80 letters, digits, spaces or . , ( ) / ' " + # & -`);
          p.name = nm;
        }
        else {
          const n = Number(e[k]);
          if (!Number.isFinite(n) || n < 0 || n > 10000) throw new HttpError(400, `${k} of ${p.name} must be a number from 0 to 10000.`);
          p[k] = k === 'qty' ? Math.round(n) : n;
        }
        p.locked = { ...(p.locked || {}), [k]: `edited on screen by ${actor.name} (from run ${runId})` };
        changed.push(`${p.name} ${k}`);
      }
    }
    if (factors) {                                    // DLC, FOH, MARGIN, DEFECT as shares of the price (0.16 = 16 %)
      const pf = { ...(parts.price_factors || {}) };
      for (const k of ['DLC', 'FOH', 'MARGIN', 'DEFECT'] as const) {
        if (factors[k] === undefined || factors[k] === null || factors[k] === '') continue;
        const n = Number(factors[k]);
        if (!Number.isFinite(n) || n < 0 || n > 0.6) throw new HttpError(400, `${k} must be a share from 0 to 0.6 (60 %).`);
        if (pf[k] !== n) { pf[k] = n; changed.push(`${k} ${Math.round(n * 1000) / 10} %`); }
      }
      if (['DLC', 'FOH', 'MARGIN', 'DEFECT'].reduce((t, k) => t + (Number(pf[k]) || 0), 0) >= 0.9)
        throw new HttpError(400, 'Labour, overhead, margin and defect together must stay below 90 % of the price.');
      parts.price_factors = pf;
    }
    if (finishing !== undefined && parts.finishing_system !== finishing) {
      parts.finishing_system = finishing;
      changed.push(finishing === 'none' ? 'no finishing' : `finishing ${finishing}`);
    }
    for (const e of hwEdits) {                        // a hardware line by its name: [name, qty, price IDR, source]
      const h = (parts.hardware || []).find((x: any) => Array.isArray(x) && x[0] === e.name);
      if (!h) throw new HttpError(409, `Hardware line "${e.name}" is not in the parts file (added by a rule?).`);
      for (const [k, i] of [['qty', 1], ['price', 2]] as const) {
        if (e[k] === undefined || e[k] === null || e[k] === '') continue;
        const n = Number(e[k]);
        if (!Number.isFinite(n) || n < 0 || n > (k === 'qty' ? 10000 : 100000000)) throw new HttpError(400, `${k} of ${h[0]} must be a number from 0 to ${k === 'qty' ? '10,000' : '100,000,000 IDR'}.`);
        h[i] = k === 'qty' ? Math.round(n) : n;
        changed.push(`${h[0]} ${k}`);
      }
      h[3] = `${h[3] || ''}; edited on screen by ${actor.name} (from run ${runId})`.replace(/^; /, '');
    }
    if (!changed.length) throw new HttpError(400, 'Nothing was changed.');
    parts.source_pass = `${parts.source_pass || 'parts file'} + edits by ${actor.name} (run ${runId})`;
    const text = JSON.stringify(parts, null, 1);
    const bad = checkJson('parts', text);
    if (bad) throw new HttpError(409, bad);
    const code = (await c.query('SELECT code FROM product WHERE id = $1', [r.product_id])).rows[0].code;
    await storeBytes(c, actor, r.product_id, 'parts', `${code} parts (edited, from run ${runId}).json`, Buffer.from(text), `edited on the result page: ${changed.join(', ')}`.slice(0, 500));
    if (views) await storeBytes(c, actor, r.product_id, 'views', `${code} views (from run ${runId}).json`, views, 'views of the edited draft');
    await audit(c, { actor: actor.id, action: 'parts.edit', entity: 'run', entityId: runId, after: { changed } });
  });
  return startRun(actor, r.product_id, { until: 5, use_llm: false });
}

/** Compare a finished run with a manual costing workbook already uploaded to the product (kind rnd_workbook). */
export async function startCompare(actor: User, runId: number, body: Record<string, unknown>) {
  const fileId = Number(body.file_id);
  const sheet = typeof body.sheet === 'string' && body.sheet.trim() ? body.sheet.trim().slice(0, 100) : 'Tgl - Ket';
  const r = await runRow(db(), runId);
  if (r.kind !== 'cost' || !['done', 'blocked'].includes(r.status)) throw new HttpError(409, 'Compare a costing that has finished.');
  const run = await tx(async (c) => {
    const f = (await c.query("SELECT id::int FROM product_file WHERE id = $1 AND product_id = $2 AND kind = 'rnd_workbook' AND status = 'ready' AND deleted_at IS NULL", [fileId, r.product_id])).rows[0];
    if (!f) throw new HttpError(400, 'Upload the manual costing (Excel) first.');
    const has = (await c.query("SELECT count(*)::int n FROM product_file WHERE run_id = $1 AND file_name IN ('bom_final.json', 'MBF_costing.xlsx') AND status = 'ready' AND deleted_at IS NULL", [runId])).rows[0].n;
    if (has < 2) throw new HttpError(409, 'This run has no final parts list and MBF to compare (it stopped before costing, or its files were cleared).');
    const busy = await c.query("SELECT id::int FROM run WHERE product_id = $1 AND status IN ('queued', 'running') AND deleted_at IS NULL", [r.product_id]);
    if (busy.rowCount) throw new HttpError(409, `Run ${busy.rows[0].id} for this product is still waiting or running.`);
    await c.query('UPDATE product SET rnd_sheet = $2, updated_by = $3 WHERE id = $1', [r.product_id, sheet, actor.id]);
    const x = (await c.query(
      `INSERT INTO run (product_id, until_stage, input_files, use_llm, kind, source_run_id, created_by, updated_by)
       VALUES ($1, 5, $2, false, 'compare', $3, $4, $4) RETURNING id::int, status, kind, source_run_id::int`,
      [r.product_id, JSON.stringify({ rnd_workbook: fileId }), runId, actor.id])).rows[0];
    await audit(c, { actor: actor.id, action: 'compare.start', entity: 'run', entityId: x.id, after: { source_run: runId, file: fileId, sheet } });
    return x;
  });
  const d = await dispatchRun(run.id);
  await db().query('UPDATE run SET dispatch_note = $2 WHERE id = $1', [run.id, d.note]);
  return { ...run, dispatch_note: d.note };
}

/** Every comparison, newest first: price difference and part agreement over time (is the engine getting better?). */
export async function listCompares() {
  const r = await db().query(
    `SELECT r.id::int, r.status, r.created_at, r.source_run_id::int, p.code, p.id::int AS product_id, r.error,
            ${jnum("r.summary->'totals'->'selling'->'engine'")} AS engine_selling, ${jnum("r.summary->'totals'->'selling'->'manual'")} AS manual_selling,
            ${jnum("r.summary->'totals'->'selling'->'diff_pct'")} AS diff_pct, ${jnum("r.summary->'score'->'part'")} AS part_score,
            ${jnum("r.summary->'score'->'identified'")} AS identified, s.use_llm AS source_used_claude
       FROM run r JOIN product p ON p.id = r.product_id LEFT JOIN run s ON s.id = r.source_run_id
      WHERE r.kind = 'compare' AND r.deleted_at IS NULL ORDER BY r.id DESC LIMIT 100`);
  return r.rows;
}

/** Claude usage per agent, per run and per day (D-15 usage log). */
export async function usage() {
  const q = async (sql: string) => (await db().query(sql)).rows;
  const tok = 'input_tokens + cache_read_tokens + cache_write_tokens + output_tokens';
  const byAgent = await q(
    `SELECT task, count(*)::int AS calls, count(*) FILTER (WHERE cache_hit)::int AS cache_hits,
            sum(input_tokens)::bigint AS input, sum(cache_read_tokens)::bigint AS cache_read, sum(cache_write_tokens)::bigint AS cache_write,
            sum(output_tokens)::bigint AS output, sum(${tok})::bigint AS tokens, coalesce(sum(cost_usd), 0)::float AS cost_usd,
            coalesce(avg(duration_ms) FILTER (WHERE NOT cache_hit), 0)::int AS avg_ms,
            count(*) FILTER (WHERE status IN ('refused', 'invalid', 'error'))::int AS problems
       FROM llm_call GROUP BY task ORDER BY cost_usd DESC`);
  const byRun = await q(
    `SELECT l.run_id::int, p.code, min(l.created_at) AS at, count(*)::int AS calls, sum(${tok})::bigint AS tokens, coalesce(sum(l.cost_usd), 0)::float AS cost_usd,
            jsonb_object_agg(l.task, l.t) AS by_agent
       FROM (SELECT run_id, task, created_at, input_tokens, cache_read_tokens, cache_write_tokens, output_tokens, cost_usd,
                    sum(cost_usd) OVER (PARTITION BY run_id, task) AS t FROM llm_call WHERE run_id IS NOT NULL) l
       JOIN run r ON r.id = l.run_id JOIN product p ON p.id = r.product_id
      GROUP BY l.run_id, p.code ORDER BY l.run_id DESC LIMIT 50`);
  const byDay = await q(
    `SELECT to_char(date_trunc('day', created_at), 'YYYY-MM-DD') AS day, count(*)::int AS calls, sum(${tok})::bigint AS tokens, coalesce(sum(cost_usd), 0)::float AS cost_usd
       FROM llm_call WHERE created_at > now() - interval '30 days' GROUP BY 1 ORDER BY 1`);
  const trials = (await q(`SELECT count(*)::int AS calls, coalesce(sum(${tok}), 0)::bigint AS tokens, coalesce(sum(cost_usd), 0)::float AS cost_usd
       FROM llm_call WHERE run_id IS NULL AND note LIKE 'live trial%'`))[0];
  const n = (rows: any[]): any[] => rows.map((x) => Object.fromEntries(Object.entries(x).map(([k, v]) => [k, typeof v === 'string' && /^\d+$/.test(v) && k !== 'day' && k !== 'code' ? Number(v) : v])));
  const agents = n(byAgent);
  return {
    total: { calls: agents.reduce((s, a) => s + a.calls, 0), tokens: agents.reduce((s, a) => s + a.tokens, 0), cost_usd: agents.reduce((s, a) => s + a.cost_usd, 0) },
    by_agent: agents, by_run: n(byRun), by_day: n(byDay), trials: n([trials])[0],   // live trials outside costings (included in total)
  };
}

/** Keep the edits typed on the Costing page as a draft on the run (D-73: they were lost on a page refresh). Nothing is costed;
 *  an empty draft clears it. Values stay as typed (text): "Save and cost again" checks them as it always did. */
export async function saveDraft(actor: User, runId: number, body: Record<string, unknown>) {
  const obj = (v: unknown) => v !== null && typeof v === 'object' && !Array.isArray(v);
  const parts = body.parts ?? {}, hardware = body.hardware ?? {}, factors = body.factors ?? {};
  if (!obj(parts) || !obj(hardware) || !obj(factors)) throw new HttpError(400, 'Send the draft as {parts: {id: {T, W, L, qty, mat}}, hardware: {...}, factors: {...}}.');
  const P = parts as Record<string, unknown>;
  if (Object.keys(P).length > 300 || Object.values(P).some((e) => !obj(e) || Object.entries(e as object).some(([k, v]) => !['T', 'W', 'L', 'qty', 'mat', 'name'].includes(k) || (v != null && String(v).length > (k === 'name' ? 80 : 20)))))
    throw new HttpError(400, 'Each part edit holds only T, W, L, qty, mat (each at most 20 characters) and name (at most 80).');
  if (JSON.stringify(body).length > 100_000) throw new HttpError(400, 'The draft is too large.');
  if (body.finishing !== undefined && body.finishing !== null && typeof body.finishing !== 'string') throw new HttpError(400, 'finishing must be text.');
  const empty = !Object.keys(P).length && !Object.keys(hardware as object).length && !Object.keys(factors as object).length && body.finishing == null;
  const draft = empty ? null : { parts: P, hardware, factors, finishing: body.finishing ?? null, saved_by: actor.id, saved_at: new Date().toISOString() };
  await tx(async (c) => {
    const r = await c.query('UPDATE run SET draft_edits = $2, updated_at = now(), updated_by = $3 WHERE id = $1 AND deleted_at IS NULL RETURNING id',
      [runId, draft ? JSON.stringify(draft) : null, actor.id]);
    if (!r.rowCount) throw new HttpError(404, 'This run does not exist.');
    await audit(c, { actor: actor.id, action: 'parts.draft', entity: 'run', entityId: runId, after: { parts: Object.keys(P).length, cleared: empty } });
  });
  return draft;
}
