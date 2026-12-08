// The Tuning screen (slice P7, D-13). Rules (tests in tests/api/tuning.test.ts):
//  - only settings listed in engine_settings.schema.json (exported from the engine's ladder/settings.py) can change
//  - numbers stay inside the safe range, with the same message as `python -m ladder.tune check`
//  - a change needs a reason of at least 10 characters, and at least one value must really change
//  - nothing changes the engine directly: a pull request is opened for review (or, without GitHub, the new file is
//    saved for a person to commit). The reviewer runs `ladder.regress` before merging (docs/engine/TUNING.md).
import schema from './engine_settings.schema.json' with { type: 'json' };
import { audit } from './audit.js';
import { db, tx } from './db.js';
import { openSettingsPR, readSettings, tuningConfig } from './github.js';
import { HttpError } from './http.js';
import type { User } from './auth.js';

type Spec = { type: 'number' | 'boolean' | 'text'; default: unknown; min: number | null; max: number | null; meaning: string };
export const SCHEMA = schema as unknown as Record<string, Record<string, Spec>>;

/** The current values: from GitHub (the master copy) when connected, else the engine defaults. */
export async function currentSettings(f: typeof fetch = fetch) {
  const cfg = tuningConfig();
  const defaults = Object.fromEntries(Object.entries(SCHEMA).map(([s, keys]) => [s, Object.fromEntries(Object.entries(keys).map(([k, v]) => [k, v.default]))]));
  if (!cfg) return { values: defaults, file: null as any, source: 'engine defaults (GitHub is not connected: GITHUB_TUNING_TOKEN / GITHUB_REPOSITORY not set)' };
  const { text } = await readSettings(cfg, f);
  const file = JSON.parse(text);
  const values = Object.fromEntries(Object.entries(SCHEMA).map(([s, keys]) =>
    [s, Object.fromEntries(Object.keys(keys).map((k) => [k, file?.[s]?.[k] ?? defaults[s][k]]))]));
  return { values, file, source: `${cfg.repo} branch ${cfg.base}` };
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
    `SELECT t.id::int, t.changes, t.reason, t.status, t.pr_url, t.note, t.created_at, u.name AS by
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
