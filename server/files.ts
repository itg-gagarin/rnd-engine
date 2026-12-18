// Files of a product, stored in pieces (docs/ARCHITECTURE.md section 4). Rules (tests in tests/api/files.test.ts):
//  - a file is announced first (name, size, sha256), then sent in pieces of PART_SIZE bytes, then completed
//  - it becomes "ready" only when every piece is there and the sha256 of the joined pieces matches
//  - JSON files (parts, views, resolutions) must have the shape the engine reads, or they are refused
//  - files larger than MAX_FILE_BYTES are refused
//  - the newest ready file of a kind is the one the engine uses; older ones stay listed until someone deletes them (D-12)
//  - deleting a file keeps its record and clears its content (frees database space)
import { createHash } from 'node:crypto';
import type pg from 'pg';
import { audit } from './audit.js';
import { db, tx } from './db.js';
import { HttpError } from './http.js';
import type { User } from './auth.js';
import { lockForRnd } from './prediction.js';

export const PART_SIZE = 3 * 1024 * 1024;          // below Vercel's ~4.5 MB request / response limit
export const MAX_FILE_BYTES = 50 * 1024 * 1024;

export const KINDS = {
  dwg: { label: 'Buyer drawing (DWG)', ext: ['.dwg'], json: false },
  pdf: { label: 'R&D working-drawing set (vector PDF)', ext: ['.pdf'], json: false },
  parts: { label: 'Parts file (reader output, JSON)', ext: ['.json'], json: true },
  views: { label: 'Views file (JSON)', ext: ['.json'], json: true },
  resolutions: { label: 'Resolutions for unexplained lines (JSON)', ext: ['.json'], json: true },
  conv_resolutions: { label: 'Resolutions for hatched sections (JSON)', ext: ['.json'], json: true },
  rnd_workbook: { label: 'R&D costing workbook (Excel), or R&D working-drawing PDF as the answer key', ext: ['.xlsx', '.xlsm', '.pdf'], json: false },
  key_numbers: { label: 'Key numbers (JSON, for the parts generator)', ext: ['.json'], json: true },
  other: { label: 'Other', ext: [] as string[], json: false },
} as const;
export type Kind = keyof typeof KINDS;

export function isKind(x: unknown): x is Kind {
  return typeof x === 'string' && Object.prototype.hasOwnProperty.call(KINDS, x);
}

const COLS = `id::int, product_id::int, kind, file_name, content_type, size_bytes::int, sha256, part_size, part_count, status, created_at`;

/** The engine's shape for each JSON kind, checked when the upload completes. Returns a problem or null. */
export function checkJson(kind: Kind, text: string): string | null {
  let j: any;
  try { j = JSON.parse(text); } catch (e) { return `this is not valid JSON (${(e as Error).message})`; }
  if (kind === 'parts') {
    if (!j || typeof j !== 'object' || !Array.isArray(j.parts) || !j.parts.length) return 'a parts file needs a "parts" list with at least one part';
    const bad = j.parts.findIndex((p: any) => !p || typeof p.id !== 'string' || typeof p.name !== 'string' || typeof p.role !== 'string');
    if (bad >= 0) return `part number ${bad + 1} needs "id", "name" and "role"`;
  }
  if (kind === 'views' && (!j || typeof j !== 'object' || Array.isArray(j))) return 'a views file must be a JSON object';
  if ((kind === 'resolutions' || kind === 'conv_resolutions') && !Array.isArray(j)) return 'a resolutions file must be a JSON list [ ... ]';
  if (kind === 'key_numbers' && (!j || typeof j !== 'object' || !j.size || !j.product_type)) return 'a key-numbers file needs "product_type" and "size"';
  return null;
}

async function activeProduct(c: pg.PoolClient | pg.Pool, productId: number) {
  const r = await c.query('SELECT id::int FROM product WHERE id = $1 AND deleted_at IS NULL', [productId]);
  if (!r.rows[0]) throw new HttpError(404, 'This product does not exist or was deleted.');
}

async function fileForUpdate(c: pg.PoolClient, id: number) {
  const r = await c.query(`SELECT ${COLS} FROM product_file WHERE id = $1 AND deleted_at IS NULL FOR UPDATE`, [id]);
  if (!r.rows[0]) throw new HttpError(404, 'This file does not exist or was deleted.');
  return r.rows[0];
}

export async function getFile(id: number) {
  const r = await db().query(`SELECT ${COLS} FROM product_file WHERE id = $1 AND deleted_at IS NULL`, [id]);
  if (!r.rows[0]) throw new HttpError(404, 'This file does not exist or was deleted.');
  return r.rows[0];
}

export async function listFiles(productId: number) {
  const r = await db().query(
    `SELECT ${COLS}, (row_number() OVER (PARTITION BY kind ORDER BY id DESC) = 1 OR kind = 'other') AS current
       FROM product_file WHERE product_id = $1 AND deleted_at IS NULL AND status = 'ready' ORDER BY kind, id DESC`, [productId]);
  return r.rows;
}

export async function startUpload(actor: User, productId: number, body: Record<string, unknown>) {
  const kind = body.kind;
  if (!isKind(kind)) throw new HttpError(400, 'Choose what kind of file this is.');
  const name = typeof body.file_name === 'string' ? body.file_name.trim().split(/[\\/]/).pop()! : '';
  if (!name || name.length > 200) throw new HttpError(400, 'The file needs a name (200 characters at most).');
  const ext = KINDS[kind].ext;
  if (ext.length && !ext.some((e) => name.toLowerCase().endsWith(e))) throw new HttpError(400, `A ${KINDS[kind].label} must end in ${ext.join(' or ')}.`);
  const size = Number(body.size_bytes);
  if (!Number.isInteger(size) || size <= 0) throw new HttpError(400, 'The file is empty.');
  if (size > MAX_FILE_BYTES) throw new HttpError(413, `The file is ${(size / 1048576).toFixed(1)} MB; the most is ${MAX_FILE_BYTES / 1048576} MB.`);
  const sha = typeof body.sha256 === 'string' ? body.sha256.toLowerCase() : '';
  if (!/^[0-9a-f]{64}$/.test(sha)) throw new HttpError(400, 'The file checksum (sha256) is missing.');
  const type = typeof body.content_type === 'string' && body.content_type ? body.content_type.slice(0, 100) : 'application/octet-stream';
  return tx(async (c) => {
    await activeProduct(c, productId);
    if (kind === 'rnd_workbook') await lockForRnd(c, actor, productId);
    const r = await c.query(
      `INSERT INTO product_file (product_id, kind, file_name, content_type, size_bytes, sha256, part_size, part_count, created_by, updated_by)
       VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $9) RETURNING ${COLS}`,
      [productId, kind, name, type, size, sha, PART_SIZE, Math.ceil(size / PART_SIZE), actor.id]);
    return r.rows[0];
  });
}

export async function putPart(actor: User, fileId: number, idx: number, bytes: Buffer) {
  return tx(async (c) => {
    const f = await fileForUpdate(c, fileId);
    if (f.status !== 'uploading') throw new HttpError(409, 'This file is already complete.');
    if (idx >= f.part_count) throw new HttpError(400, `This file has ${f.part_count} pieces (0 to ${f.part_count - 1}).`);
    const want = idx < f.part_count - 1 ? f.part_size : f.size_bytes - f.part_size * (f.part_count - 1);
    if (bytes.length !== want) throw new HttpError(400, `Piece ${idx} should be ${want} bytes, it is ${bytes.length}.`);
    await c.query(
      `INSERT INTO file_part (file_id, idx, content, created_by, updated_by) VALUES ($1, $2, $3, $4, $4)
       ON CONFLICT (file_id, idx) DO UPDATE SET content = EXCLUDED.content, updated_by = EXCLUDED.updated_by`,
      [fileId, idx, bytes, actor.id]);
    return { file_id: fileId, idx, bytes: bytes.length };
  });
}

export async function completeUpload(actor: User, fileId: number) {
  return tx(async (c) => {
    const f = await fileForUpdate(c, fileId);
    if (f.status === 'ready') return f;
    if (f.status !== 'uploading') throw new HttpError(409, 'This file cannot be completed.');
    const parts = (await c.query('SELECT idx, content FROM file_part WHERE file_id = $1 ORDER BY idx', [fileId])).rows;
    const missing = [...Array(f.part_count).keys()].filter((i) => !parts.some((p) => p.idx === i));
    if (missing.length) throw new HttpError(409, `Pieces still missing: ${missing.slice(0, 10).join(', ')}${missing.length > 10 ? ' …' : ''}.`);
    const h = createHash('sha256');
    for (const p of parts) h.update(p.content);
    if (h.digest('hex') !== f.sha256) {
      await c.query('DELETE FROM file_part WHERE file_id = $1', [fileId]);
      throw new HttpError(422, 'The file arrived damaged (checksum differs). Upload it again.');
    }
    if (KINDS[f.kind as Kind].json) {
      const problem = checkJson(f.kind, Buffer.concat(parts.map((p) => p.content)).toString('utf8'));
      if (problem) {
        await c.query("UPDATE product_file SET deleted_at = now(), status = 'purged', updated_by = $2 WHERE id = $1", [fileId, actor.id]);
        await c.query('DELETE FROM file_part WHERE file_id = $1', [fileId]);
        throw new HttpError(422, `${f.file_name} was not saved: ${problem}.`);
      }
    }
    const r = await c.query(`UPDATE product_file SET status = 'ready', updated_by = $2 WHERE id = $1 RETURNING ${COLS}`, [fileId, actor.id]);
    await audit(c, { actor: actor.id, action: 'file.upload', entity: 'product_file', entityId: fileId,
                     after: { product_id: f.product_id, kind: f.kind, file_name: f.file_name, size_bytes: f.size_bytes, sha256: f.sha256 } });
    return r.rows[0];
  });
}

export async function readPart(fileId: number, idx: number): Promise<Buffer> {
  const f = await getFile(fileId);
  if (f.status !== 'ready') throw new HttpError(409, 'This file is not complete yet.');
  const r = await db().query('SELECT content FROM file_part WHERE file_id = $1 AND idx = $2', [fileId, idx]);
  if (!r.rows[0]) throw new HttpError(404, 'No such piece.');
  return r.rows[0].content;
}

/** Soft-delete the file record and clear its content (D-12). */
export async function purgeFile(c: pg.PoolClient, actor: User, fileId: number, reason: string) {
  await c.query('DELETE FROM file_part WHERE file_id = $1', [fileId]);
  await c.query("UPDATE product_file SET status = 'purged', deleted_at = now(), updated_by = $2 WHERE id = $1", [fileId, actor.id]);
  await audit(c, { actor: actor.id, action: 'file.delete', entity: 'product_file', entityId: fileId, after: { reason } });
}

export async function deleteFile(actor: User, fileId: number) {
  return tx(async (c) => {
    await fileForUpdate(c, fileId);
    await purgeFile(c, actor, fileId, 'deleted by a person');
    return { deleted: fileId };
  });
}

/** The newest ready file of a kind for a product, read whole and parsed as JSON (null when there is none). */
export async function readCurrentJson(c: pg.PoolClient, productId: number, kind: Kind): Promise<{ id: number; file_name: string; json: any } | null> {
  const f = (await c.query(
    `SELECT id::int, file_name FROM product_file WHERE product_id = $1 AND kind = $2 AND deleted_at IS NULL AND status = 'ready'
      ORDER BY id DESC LIMIT 1`, [productId, kind])).rows[0];
  if (!f) return null;
  const parts = (await c.query('SELECT content FROM file_part WHERE file_id = $1 ORDER BY idx', [f.id])).rows;
  try {
    return { ...f, json: JSON.parse(Buffer.concat(parts.map((p) => p.content)).toString('utf8')) };
  } catch {
    throw new HttpError(409, `The current ${KINDS[kind].label} (${f.file_name}) is not valid JSON.`);
  }
}

/** Save a new version of a file from bytes made on the server (e.g. a parts file with new acknowledgements). */
export async function storeBytes(c: pg.PoolClient, actor: User, productId: number, kind: Kind, fileName: string, bytes: Buffer, why: string) {
  const sha = createHash('sha256').update(bytes).digest('hex');
  const n = Math.max(1, Math.ceil(bytes.length / PART_SIZE));
  const f = (await c.query(
    `INSERT INTO product_file (product_id, kind, file_name, content_type, size_bytes, sha256, part_size, part_count, status, created_by, updated_by)
     VALUES ($1, $2, $3, 'application/json', $4, $5, $6, $7, 'ready', $8, $8) RETURNING ${COLS}`,
    [productId, kind, fileName, bytes.length, sha, PART_SIZE, n, actor.id])).rows[0];
  for (let i = 0; i < n; i++) {
    await c.query('INSERT INTO file_part (file_id, idx, content, created_by, updated_by) VALUES ($1, $2, $3, $4, $4)',
      [f.id, i, bytes.subarray(i * PART_SIZE, (i + 1) * PART_SIZE), actor.id]);
  }
  await audit(c, { actor: actor.id, action: 'file.version', entity: 'product_file', entityId: f.id, after: { product_id: productId, kind, file_name: fileName, why } });
  return f;
}
