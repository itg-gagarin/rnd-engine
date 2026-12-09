// Clearing a blocked run on screen (slice P4). Each save writes a NEW version of the parts or resolutions file;
// the older version stays listed (D-12). Rules (tests in tests/api/review.test.ts):
//  - acknowledging a note needs a sentence saying what was done with it (docs/engine/HOW_TO_RUN.md section 4)
//  - a resolution needs a view, a position and a reason of at least 10 characters
//  - line clusters go to the resolutions file  {view, at: {axis: number}, kind, note}
//  - hatched sections / X-boxes go to conv_resolutions {view, at: {axis: [lo, hi]}, reason}
//  - the screen reminds the person: a real missing part is added to the parts file, never resolved with a note
import { tx } from './db.js';
import { HttpError } from './http.js';
import { readCurrentJson, storeBytes } from './files.js';
import type { User } from './auth.js';

const CLUSTER_KINDS = ['detail', 'hardware', 'dimension', 'text', 'turned', 'other'] as const;

function reason(x: unknown, what = 'reason'): string {
  const t = typeof x === 'string' ? x.trim() : '';
  if (t.length < 10) throw new HttpError(400, `Write the ${what} in at least 10 characters (what it is, and why it is not a missing part).`);
  if (t.length > 1000) throw new HttpError(400, `The ${what} is too long (1000 characters at most).`);
  return t;
}

function view(x: unknown): string {
  if (typeof x !== 'string' || !/^[\w-]{1,40}$/.test(x)) throw new HttpError(400, 'The view name is missing or not valid.');
  return x;
}

export async function acknowledgeNotes(actor: User, productId: number, body: Record<string, unknown>) {
  const notes = body.notes;
  if (!notes || typeof notes !== 'object' || Array.isArray(notes) || !Object.keys(notes).length) throw new HttpError(400, 'Choose at least one note.');
  const clean: Record<string, string> = {};
  for (const [id, text] of Object.entries(notes as Record<string, unknown>)) {
    if (!/^[A-Za-z0-9_.-]{1,40}$/.test(id)) throw new HttpError(400, `"${id}" is not a note id.`);
    clean[id] = reason(text, `note for ${id}`);
  }
  return tx(async (c) => {
    // Acknowledgements live in the parts file; a product run from key numbers (D-14) keeps them in the key-numbers file.
    let kind: 'parts' | 'key_numbers' = 'parts';
    let cur = await readCurrentJson(c, productId, 'parts');
    if (!cur) { kind = 'key_numbers'; cur = await readCurrentJson(c, productId, 'key_numbers'); }
    if (!cur) throw new HttpError(409, 'Upload the parts file (or save key numbers) first: acknowledgements are kept in it (notes_ack).');
    const json = { ...cur.json, notes_ack: { ...(cur.json.notes_ack || {}), ...clean } };
    const f = await storeBytes(c, actor, productId, kind, cur.file_name, Buffer.from(JSON.stringify(json, null, 1)),
      `acknowledged ${Object.keys(clean).join(', ')}`);
    return { file: f, acknowledged: Object.keys(clean) };
  });
}

export async function addResolution(actor: User, productId: number, body: Record<string, unknown>) {
  const at = body.at;
  if (!at || typeof at !== 'object' || Array.isArray(at)) throw new HttpError(400, 'The position (at) is missing.');
  const axes = Object.entries(at as Record<string, unknown>);
  if (axes.length < 1 || axes.length > 3 || axes.some(([k]) => !/^[XYZ]$/.test(k))) throw new HttpError(400, 'The position must use the axes X, Y or Z.');
  return tx(async (c) => {
    if (body.type === 'cluster') {
      if (axes.some(([, v]) => typeof v !== 'number' || !Number.isFinite(v))) throw new HttpError(400, 'A line cluster position is one number per axis.');
      const kind = String(body.kind || '');
      if (!(CLUSTER_KINDS as readonly string[]).includes(kind)) throw new HttpError(400, `Choose what the lines are: ${CLUSTER_KINDS.join(', ')}.`);
      const entry = { view: view(body.view), at, kind, note: reason(body.note), by: actor.name };
      const cur = await readCurrentJson(c, productId, 'resolutions');
      const list = Array.isArray(cur?.json) ? cur!.json : [];
      const f = await storeBytes(c, actor, productId, 'resolutions', cur?.file_name || 'resolutions.json',
        Buffer.from(JSON.stringify([...list, entry], null, 1)), `resolution for ${entry.view} ${JSON.stringify(at)}`);
      return { file: f, entry };
    }
    if (body.type === 'section') {
      if (axes.some(([, v]) => !Array.isArray(v) || v.length !== 2 || !v.every((n) => typeof n === 'number' && Number.isFinite(n)))) {
        throw new HttpError(400, 'A section position is a [from, to] pair per axis.');
      }
      const entry = { view: view(body.view), at, reason: reason(body.note), by: actor.name };
      const cur = await readCurrentJson(c, productId, 'conv_resolutions');
      const list = Array.isArray(cur?.json) ? cur!.json : [];
      const f = await storeBytes(c, actor, productId, 'conv_resolutions', cur?.file_name || 'conv_resolutions.json',
        Buffer.from(JSON.stringify([...list, entry], null, 1)), `section resolution for ${entry.view} ${JSON.stringify(at)}`);
      return { file: f, entry };
    }
    throw new HttpError(400, 'type must be "cluster" or "section".');
  });
}
