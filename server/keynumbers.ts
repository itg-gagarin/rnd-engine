// Key numbers for the parts generator (D-14 steps 3-4). Rules (tests in tests/api/keynumbers.test.ts):
//  - product_type is one the engine has a template for; W, D, H and every drawer number are numbers above 0 (x0, z0 >= 0)
//  - each save is a new version of the key-numbers file; acknowledgements already in it (notes_ack) are kept
//  - a "source" note per value is optional (which label or note it came from)
import { HttpError } from './http.js';
import { tx } from './db.js';
import { readCurrentJson, storeBytes } from './files.js';
import type { User } from './auth.js';

export const PRODUCT_TYPES = ['nightstand'] as const;       // = engine/standards/templates/*.json (kept in step by a test)
const LAYOUT_NUMBERS = ['top_T', 'feet_H', 'Hc', 'W_in', 'D_in', 'front_frame_T'] as const;
const DRAWER_NUMBERS = ['face_W', 'face_H', 'box_depth', 'n', 'x0', 'z0'] as const;

const num = (x: unknown, what: string, zeroOk = false) => {
  const n = Number(x);
  if (x === '' || x === null || x === undefined || !Number.isFinite(n) || n < 0 || (!zeroOk && n === 0)) {
    throw new HttpError(400, `${what} must be a number ${zeroOk ? '0 or more' : 'above 0'}.`);
  }
  return n;
};

export function cleanKeyNumbers(body: Record<string, any>) {
  if (!(PRODUCT_TYPES as readonly string[]).includes(body.product_type)) throw new HttpError(400, `Product type must be one of: ${PRODUCT_TYPES.join(', ')}.`);
  const size = { W: num(body.size?.W, 'W'), D: num(body.size?.D, 'D'), H: num(body.size?.H, 'H') };
  const layout: Record<string, any> = {};
  for (const k of LAYOUT_NUMBERS) if (body.layout?.[k] !== undefined && body.layout?.[k] !== '') layout[k] = num(body.layout[k], k);
  const drawers = Array.isArray(body.layout?.drawers) ? body.layout.drawers : [];
  if (drawers.length > 12) throw new HttpError(400, 'At most 12 drawer types.');
  layout.drawers = drawers.map((d: any, i: number) => Object.fromEntries(DRAWER_NUMBERS.map((k) => [k, num(d?.[k], `drawer ${i + 1} ${k}`, k === 'x0' || k === 'z0')])));
  const source = body.source && typeof body.source === 'object' && !Array.isArray(body.source)
    ? Object.fromEntries(Object.entries(body.source).filter(([, v]) => typeof v === 'string').map(([k, v]) => [k, String(v).slice(0, 200)])) : {};
  return { product_type: body.product_type, size, layout, source };
}

export async function saveKeyNumbers(actor: User, productId: number, body: Record<string, any>) {
  const clean = cleanKeyNumbers(body);
  return tx(async (c) => {
    const cur = await readCurrentJson(c, productId, 'key_numbers');
    const json = { ...clean, notes_ack: cur?.json?.notes_ack || {} };
    return storeBytes(c, actor, productId, 'key_numbers', 'key_numbers.json', Buffer.from(JSON.stringify(json, null, 1)), 'key numbers saved');
  });
}
