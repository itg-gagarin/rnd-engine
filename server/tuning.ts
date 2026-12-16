// The Tuning screen (slice P7, D-13). Rules (tests in tests/api/tuning.test.ts):
//  - only settings listed in engine_settings.schema.ts (exported from the engine's ladder/settings.py) can change
//  - numbers stay inside the safe range, with the same message as `python -m ladder.tune check`
//  - a change needs a reason of at least 10 characters, and at least one value must really change
//  - nothing changes the engine directly: a pull request is opened for review (or, without GitHub, the new file is
//    saved for a person to commit). The reviewer runs `ladder.regress` before merging (docs/engine/TUNING.md).
// S4 (owner, 16 Dec 2026; D-46): the page saves as you change a value (no pull request). The live file = the repository's
// engine_settings.json (REPO_SETTINGS, exported with the schema) with the newest saved file on top; it is kept as an uploaded
// standard (kind 'settings'), which the worker writes into engine/standards before every run. Each save is a row in
// tuning_proposal (status 'applied') and the worker then runs the regression check on it (regress_status / regress_result).
import { createHash } from 'node:crypto';
import schema, { REPO_SETTINGS } from './engine_settings.schema.js';
import { audit } from './audit.js';
import { db, tx } from './db.js';
import { openSettingsPR, readSettings, tuningConfig } from './github.js';
import { HttpError } from './http.js';
import type { User } from './auth.js';

type Spec = { type: 'number' | 'boolean' | 'text'; default: unknown; min: number | null; max: number | null; meaning: string };
export const SCHEMA = schema as unknown as Record<string, Record<string, Spec>>;

/** The live values: the repository file with the newest save from this page on top (S4); every setting has a value. */
export async function currentSettings(_f: typeof fetch = fetch) {
  const defaults = Object.fromEntries(Object.entries(SCHEMA).map(([s, keys]) => [s, Object.fromEntries(Object.entries(keys).map(([k, v]) => [k, v.default]))]));
  const live = (await db().query(
    `SELECT s.content, s.created_at, u.name AS by FROM standard_file s LEFT JOIN app_user u ON u.id = s.created_by
      WHERE s.kind = 'settings' AND s.deleted_at IS NULL ORDER BY s.id DESC LIMIT 1`)).rows[0];
  const file = live ? JSON.parse((live.content as Buffer).toString('utf8')) : structuredClone(REPO_SETTINGS);
  const values = Object.fromEntries(Object.entries(SCHEMA).map(([s, keys]) =>
    [s, Object.fromEntries(Object.keys(keys).map((k) => [k, file?.[s]?.[k] ?? defaults[s][k]]))]));
  return { values, file, source: live ? `saved on this page ${new Date(live.created_at).toLocaleString('en-GB')} by ${live.by || 'someone'}` : 'the repository file (nothing saved on this page yet)' };
}

/** Save changed values now (S4). Each value is checked like `ladder.tune check`; the reason is optional (logged when given).
 *  The new file is used from the next costing on; the worker runs the regression check on it and the page shows the result. */
export async function saveSettings(actor: User, body: Record<string, unknown>) {
  const wanted = body.changes;
  if (!wanted || typeof wanted !== 'object' || Array.isArray(wanted) || !Object.keys(wanted).length) throw new HttpError(400, 'No changes were sent.');
  const errors = Object.entries(wanted as Record<string, unknown>).map(([n, v]) => checkValue(n, v)).filter(Boolean);
  if (errors.length) throw new HttpError(400, errors.join('; ') + '.');
  if (body.changes && (wanted as any)['llm.flow'] !== undefined && !['revise', 'resolve', 'crew'].includes(String((wanted as any)['llm.flow']))) throw new HttpError(400, '"llm.flow" must be revise, resolve or crew.');
  if ((wanted as any)['llm.draft_mode'] !== undefined && !['as_drawn', 'costing'].includes(String((wanted as any)['llm.draft_mode']))) throw new HttpError(400, '"llm.draft_mode" must be as_drawn or costing.');
  const reason = typeof body.reason === 'string' && body.reason.trim() ? body.reason.trim().slice(0, 500) : 'changed on the Engine settings page';
  const cur = await currentSettings();
  const changes: Record<string, { old: unknown; new: unknown }> = {};
  for (const [n, v] of Object.entries(wanted as Record<string, unknown>)) {
    const [s, k] = n.split('.');
    if (cur.values[s][k] !== v) changes[n] = { old: cur.values[s][k], new: v };
  }
  if (!Object.keys(changes).length) return { id: null, changes, saved: false };
  const file = structuredClone(cur.file);
  for (const [n, c] of Object.entries(changes)) { const [s, k] = n.split('.'); file[s] = file[s] || {}; file[s][k] = c.new; }
  const text = JSON.stringify(file, null, 2) + '\n';
  const bytes = Buffer.from(text);
  return tx(async (c) => {
    await c.query(
      `INSERT INTO standard_file (kind, file_name, target_path, meta, content, size_bytes, sha256, note, created_by, updated_by)
       VALUES ('settings', 'engine_settings.json', 'engine_settings.json', $1, $2, $3, $4, $5, $6, $6)`,
      [JSON.stringify({ changed: Object.keys(changes).join(', ') }), bytes, bytes.length, createHash('sha256').update(bytes).digest('hex'), reason, actor.id]);
    const r = (await c.query(
      `INSERT INTO tuning_proposal (changes, reason, status, file_text, regress_status, created_by, updated_by) VALUES ($1, $2, 'applied', $3, 'queued', $4, $4) RETURNING id::int`,
      [JSON.stringify(changes), reason, text, actor.id])).rows[0];
    await audit(c, { actor: actor.id, action: 'tuning.save', entity: 'tuning_proposal', entityId: r.id, after: { changes, reason } });
    return { id: r.id as number, changes, saved: true };
  });
}

/** Problems with one value, worded like ladder/settings.py validate(). */
export function checkValue(name: string, v: unknown): string | null {
  const [sec, key] = name.split('.');
  const spec = SCHEMA[sec]?.[key];
  if (!spec) return `Unknown setting "${name}"`;
  if (spec.type === 'boolean') return typeof v === 'boolean' ? null : `"${name}" must be true or false (got ${JSON.stringify(v)})`;
  if (spec.type === 'text') return typeof v === 'string' && v.trim() ? null : `"${name}" must be text (got ${JSON.stringify(v)})`;
  if (typeof v !== 'number' || !Number.isFinite(v)) return `"${name}" must be a number (got ${JSON.stringify(v)})`;
  if ((spec.min !== null && v < spec.min) || (spec.max !== null && v > spec.max)) return `"${name}" = ${v} is outside the safe range ${spec.min} to ${spec.max}`;
  return null;
}

export async function listProposals() {
  return (await db().query(
    `SELECT t.id::int, t.changes, t.reason, t.status, t.pr_url, t.note, t.created_at, u.name AS by, t.regress_status, t.regress_result, t.regress_at
       FROM tuning_proposal t LEFT JOIN app_user u ON u.id = t.created_by WHERE t.deleted_at IS NULL ORDER BY t.id DESC LIMIT 50`)).rows;
}

export async function getProposalFile(id: number) {
  const r = (await db().query('SELECT file_text FROM tuning_proposal WHERE id = $1 AND deleted_at IS NULL', [id])).rows[0];
  if (!r) throw new HttpError(404, 'No such proposal.');
  return r.file_text as string;
}

export async function propose(actor: User, body: Record<string, unknown>, f: typeof fetch = fetch) {
  const reason = typeof body.reason === 'string' ? body.reason.trim() : '';
  if (reason.length < 10) throw new HttpError(400, 'Write why you change these settings (at least 10 characters). It goes into the pull request and docs/DECISIONS.md.');
  const wanted = body.changes;
  if (!wanted || typeof wanted !== 'object' || Array.isArray(wanted)) throw new HttpError(400, 'No changes were sent.');
  const errors = Object.entries(wanted as Record<string, unknown>).map(([n, v]) => checkValue(n, v)).filter(Boolean);
  if (errors.length) throw new HttpError(400, errors.join('; ') + '.');
  const cur = await currentSettings(f);
  const changes: Record<string, { old: unknown; new: unknown }> = {};
  for (const [n, v] of Object.entries(wanted as Record<string, unknown>)) {
    const [s, k] = n.split('.');
    if (cur.values[s][k] !== v) changes[n] = { old: cur.values[s][k], new: v };
  }
  if (!Object.keys(changes).length) throw new HttpError(400, 'Nothing changes: every value is the same as now.');
  // The new file: the current file (comments and all) with only the changed values replaced.
  const file = cur.file ? structuredClone(cur.file) : structuredClone(cur.values);
  for (const [n, c] of Object.entries(changes)) { const [s, k] = n.split('.'); file[s] = file[s] || {}; file[s][k] = c.new; }
  const text = JSON.stringify(file, null, 2) + '\n';
  const p = await tx(async (c) => {
    const r = (await c.query(
      `INSERT INTO tuning_proposal (changes, reason, status, file_text, created_by, updated_by) VALUES ($1, $2, 'saved', $3, $4, $4) RETURNING id::int`,
      [JSON.stringify(changes), reason, text, actor.id])).rows[0];
    await audit(c, { actor: actor.id, action: 'tuning.propose', entity: 'tuning_proposal', entityId: r.id, after: { changes, reason } });
    return r;
  });
  const cfg = tuningConfig();
  if (!cfg) {
    await db().query('UPDATE tuning_proposal SET note = $2 WHERE id = $1', [p.id, 'GitHub is not connected: download the new file and commit it on a branch, then open a pull request.']);
    return { id: p.id, status: 'saved', changes, pr_url: null };
  }
  const lines = Object.entries(changes).map(([n, c]) => `| \`${n}\` | ${c.old} | **${c.new}** | ${SCHEMA[n.split('.')[0]][n.split('.')[1]].meaning} |`);
  const prBody = [`Proposed on the Tuning screen by ${actor.name} (proposal ${p.id}).`, '', `**Why:** ${reason}`, '',
    '| Setting | Now | New | Meaning |', '|---|---|---|---|', ...lines, '',
    'Before merging (docs/engine/TUNING.md): run `python -m ladder.tune check-all` and `python -m ladder.regress`, and add the change to `docs/DECISIONS.md` and `CHANGELOG.md`.',].join('\n');
  try {
    const url = await openSettingsPR(cfg, `tuning/proposal-${p.id}`, text, `Tuning: ${Object.keys(changes).join(', ')}`.slice(0, 120), prBody, f);
    await db().query("UPDATE tuning_proposal SET status = 'pr_opened', pr_url = $2, base_ref = $3 WHERE id = $1", [p.id, url, cfg.base]);
    return { id: p.id, status: 'pr_opened', changes, pr_url: url };
  } catch (e) {
    await db().query("UPDATE tuning_proposal SET status = 'failed', note = $2 WHERE id = $1", [p.id, (e as Error).message.slice(0, 500)]);
    throw new HttpError(502, `The proposal was saved (number ${p.id}), but the pull request could not be opened: ${(e as Error).message}`);
  }
}
