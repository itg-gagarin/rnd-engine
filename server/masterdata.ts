// Supplier master data (owner, 10 Dec 2026): a list uploaded on the Standards page, read into {code, name} rows for the supplier
// dropdown. Codes come from ITG's master data (CLAUDE.md section 6): a row without a code keeps code = null, nothing is invented.
// Reads Excel (.xlsx: the first sheet), CSV and JSON without an extra library: an .xlsx file is a zip of XML parts, and Node's
// built-in zlib inflates them.
import { inflateRawSync } from 'node:zlib';
import { HttpError } from './http.js';

export interface Supplier { code: string | null; name: string }

/** Rows of strings from a zip-packed .xlsx (first worksheet), using its shared strings. */
function xlsxRows(buf: Buffer): string[][] {
  const files: Record<string, Buffer> = {};
  // central directory: the end record is in the last 64 KB
  let eocd = -1;
  for (let i = buf.length - 22; i >= Math.max(0, buf.length - 65557); i--) if (buf.readUInt32LE(i) === 0x06054b50) { eocd = i; break; }
  if (eocd < 0) throw new HttpError(400, 'This Excel file could not be read (not an .xlsx file?). Save it as .xlsx or CSV.');
  let p = buf.readUInt32LE(eocd + 16);
  const n = buf.readUInt16LE(eocd + 10);
  for (let k = 0; k < n; k++) {
    if (buf.readUInt32LE(p) !== 0x02014b50) break;
    const method = buf.readUInt16LE(p + 10), csize = buf.readUInt32LE(p + 20), nameLen = buf.readUInt16LE(p + 28);
    const extraLen = buf.readUInt16LE(p + 30), commentLen = buf.readUInt16LE(p + 32), local = buf.readUInt32LE(p + 42);
    const name = buf.toString('utf8', p + 46, p + 46 + nameLen);
    if (name === 'xl/sharedStrings.xml' || /^xl\/worksheets\/sheet1\.xml$/.test(name)) {
      const start = local + 30 + buf.readUInt16LE(local + 26) + buf.readUInt16LE(local + 28);
      const data = buf.subarray(start, start + csize);
      files[name] = method === 8 ? inflateRawSync(data) : Buffer.from(data);
    }
    p += 46 + nameLen + extraLen + commentLen;
  }
  const sheet = files['xl/worksheets/sheet1.xml']?.toString('utf8');
  if (!sheet) throw new HttpError(400, 'The Excel file has no first sheet that could be read. Save it as .xlsx or CSV.');
  const unxml = (s: string) => s.replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&apos;/g, "'").replace(/&amp;/g, '&');
  const shared = [...(files['xl/sharedStrings.xml']?.toString('utf8') || '').matchAll(/<si>([\s\S]*?)<\/si>/g)]
    .map((m) => unxml([...m[1].matchAll(/<t[^>]*>([\s\S]*?)<\/t>/g)].map((t) => t[1]).join('')));
  const col = (ref: string) => ref.replace(/\d+/g, '').split('').reduce((a, c) => a * 26 + c.charCodeAt(0) - 64, 0) - 1;
  const rows: string[][] = [];
  for (const r of sheet.matchAll(/<row[^>]*>([\s\S]*?)<\/row>/g)) {
    const row: string[] = [];
    for (const c of r[1].matchAll(/<c ([^>]*?)(?:\/>|>([\s\S]*?)<\/c>)/g)) {
      const ref = /r="([A-Z]+\d+)"/.exec(c[1])?.[1]; if (!ref) continue;
      const t = /t="(\w+)"/.exec(c[1])?.[1];
      const v = /<v>([\s\S]*?)<\/v>/.exec(c[2] || '')?.[1] ?? /<t[^>]*>([\s\S]*?)<\/t>/.exec(c[2] || '')?.[1] ?? '';
      row[col(ref)] = t === 's' ? shared[Number(v)] ?? '' : unxml(v);
    }
    rows.push(Array.from(row, (x) => (x ?? '').trim()));
  }
  return rows;
}

function csvRows(text: string): string[][] {
  const sep = (text.split('\n')[0].match(/;/g) || []).length > (text.split('\n')[0].match(/,/g) || []).length ? ';' : ',';
  return text.split(/\r?\n/).filter((l) => l.trim()).map((l) => {
    const out: string[] = []; let cur = '', q = false;
    for (const ch of l) {
      if (ch === '"') q = !q; else if (ch === sep && !q) { out.push(cur.trim()); cur = ''; } else cur += ch;
    }
    out.push(cur.trim()); return out;
  });
}

/** {code, name} rows from a supplier list. A header row naming the code and name columns is used when present
 *  (code / kode / supplier code; name / nama / supplier); otherwise column 1 = code and column 2 = name. */
/** Rows of strings from an Excel (.xlsx: the first sheet) or CSV file, empty rows dropped (price lists, S2). */
export function tableRows(bytes: Buffer, fileName: string): string[][] {
  const lower = fileName.toLowerCase();
  let rows: string[][];
  if (lower.endsWith('.xlsx')) rows = xlsxRows(bytes);
  else if (lower.endsWith('.csv') || lower.endsWith('.txt')) rows = csvRows(bytes.toString('utf8').replace(/^\uFEFF/, ''));
  else throw new HttpError(400, 'Upload the price list as Excel (.xlsx) or CSV.');
  return rows.filter((r) => r.some((x) => x));
}

export function parseSuppliers(bytes: Buffer, fileName: string): Supplier[] {
  const lower = fileName.toLowerCase();
  let rows: string[][];
  if (lower.endsWith('.json')) {
    let j: unknown;
    try { j = JSON.parse(bytes.toString('utf8')); } catch (e) { throw new HttpError(400, `This is not valid JSON (${(e as Error).message}).`); }
    const list = Array.isArray(j) ? j : (j as any)?.suppliers;
    if (!Array.isArray(list)) throw new HttpError(400, 'A supplier JSON file is a list, or an object with a "suppliers" list.');
    const out = list.map((x: any) => (typeof x === 'string' ? { code: null, name: x.trim() }
      : { code: x?.code != null ? String(x.code).trim() || null : null, name: String(x?.name ?? '').trim() })).filter((x: Supplier) => x.name);
    if (!out.length) throw new HttpError(400, 'No supplier found in the file.');
    return out;
  }
  if (lower.endsWith('.xlsx')) rows = xlsxRows(bytes);
  else if (lower.endsWith('.csv') || lower.endsWith('.txt')) rows = csvRows(bytes.toString('utf8'));
  else throw new HttpError(400, 'Upload the supplier list as Excel (.xlsx), CSV or JSON.');
  rows = rows.filter((r) => r.some((x) => x));
  if (!rows.length) throw new HttpError(400, 'No supplier found in the file.');
  const h = rows[0].map((x) => x.toLowerCase());
  let ci = h.findIndex((x) => /\b(code|kode)\b/.test(x)), ni = h.findIndex((x) => /\b(name|nama)\b/.test(x));
  if (ni < 0) ni = h.findIndex((x) => /supplier|vendor|pemasok/.test(x) && !/code|kode/.test(x));
  const header = ci >= 0 || ni >= 0;
  if (!header) { ci = rows[0].length > 1 ? 0 : -1; ni = rows[0].length > 1 ? 1 : 0; }
  const out = rows.slice(header ? 1 : 0).map((r) => ({ code: ci >= 0 ? r[ci] || null : null, name: r[ni >= 0 ? ni : 0] || '' })).filter((x) => x.name);
  if (!out.length) throw new HttpError(400, 'No supplier found in the file (expected a column with the supplier names).');
  return out.slice(0, 5000);
}
