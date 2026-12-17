// Prices (S2, owner 16 Dec 2026: "a module where we can upload the pricing source and its USD conversion").
//  - a price list: one sheet, one row per item (Category, Item, Unit, Currency, Price, Notes). The template to start from is
//    web/public/price_list_template.csv (every item the MBF form prices, its finishing rates and hardware rows to fill in).
//    It is turned into the engine's price book (engine/standards/price_books/master.json) at upload: the newest upload is
//    used by every costing whose product names no price book of its own. Rows without a price are left out (the form's
//    own price stays).
//  - the exchange rate: one IDR per USD rate for a month, for every product (owner's answer, 16 Dec 2026); the newest one is
//    written to engine/standards/pricing_fx.json and applied on top of whichever price book a costing uses.
import { HttpError } from './http.js';
import { tableRows } from './masterdata.js';
import { MBF_PRICE_ITEMS } from './mbf_price_items.js';

export interface PriceBook {
  name: string; month: string; costing_date: string; fx: number;
  items: Record<string, { value: number; unit: string; src: string }>;
  finishing: Record<string, (number | null)[]>;
  hardware: Record<string, { value: number; unit: string; src: string }>;
  warnings: string[];
}

const FACES = ['A', 'B', 'C', 'D', 'E'];
type Cat = 'Panel' | 'Veneer' | 'Kayu' | 'Finishing' | 'Hardware';
// the category words accepted (lower case, spaces and '&' / '/' / '-' folded): the template's five plus the usual Indonesian
// and English names purchasing uses (17 Dec 2026: an upload with other names lost 238 rows without saying which names)
const CATEGORY: Record<string, Cat> = {
  panel: 'Panel', panels: 'Panel', board: 'Panel', boards: 'Panel', sheet: 'Panel', papan: 'Panel', mdf: 'Panel', plywood: 'Panel', pb: 'Panel',
  'particle board': 'Panel', lvl: 'Panel', multiplek: 'Panel',
  veneer: 'Veneer', veneers: 'Veneer', venir: 'Veneer',
  kayu: 'Kayu', 'kayu solid': 'Kayu', wood: 'Kayu', 'solid wood': 'Kayu', solid: 'Kayu', timber: 'Kayu', lumber: 'Kayu',
  finishing: 'Finishing', cat: 'Finishing', paint: 'Finishing', coating: 'Finishing',
  hardware: 'Hardware', hw: 'Hardware', fitting: 'Hardware', fittings: 'Hardware', aksesoris: 'Hardware', accessories: 'Hardware',
  'hardware accessories': 'Hardware', 'hardware aksesoris': 'Hardware',
};
export function categoryOf(x: string): Cat | undefined {
  return CATEGORY[String(x || '').toLowerCase().replace(/[&/_-]+/g, ' ').replace(/\s+/g, ' ').trim()];
}

/** a price as written in a sheet: 26755, 26,755, 26.755,00 or 4.5 -> number; '' -> null */
export function priceNumber(x: string): number | null {
  let t = String(x ?? '').replace(/[^0-9.,-]/g, '');
  if (!t) return null;
  if (t.includes('.') && t.includes(',')) t = t.lastIndexOf(',') > t.lastIndexOf('.') ? t.replace(/\./g, '').replace(',', '.') : t.replace(/,/g, '');
  else if (/,\d{3}(,\d{3})*$/.test(t)) t = t.replace(/,/g, '');
  else if (/\.\d{3}(\.\d{3})+$/.test(t)) t = t.replace(/\./g, '');
  else t = t.replace(',', '.');
  const n = Number(t);
  return Number.isFinite(n) && n >= 0 ? n : null;
}

export function validMonth(m: unknown): string {
  if (typeof m !== 'string' || !/^20\d{2}-(0[1-9]|1[0-2])$/.test(m.trim())) throw new HttpError(400, 'Give the month as YYYY-MM, e.g. 2026-12.');
  return m.trim();
}

export function validFx(x: unknown): number {
  const n = typeof x === 'number' ? x : priceNumber(String(x ?? ''));
  if (n == null || n < 1000 || n > 100000) throw new HttpError(400, 'Give the rate in IDR per 1 USD, between 1,000 and 100,000 (e.g. 16000).');
  return n;
}

/** The engine's price book from an uploaded price list, with a summary of what it holds and what it could not use. */
export function parsePriceList(bytes: Buffer, fileName: string, month: string, fx: number) {
  const rows = tableRows(bytes, fileName);
  const head = (rows[0] || []).map((x) => x.toLowerCase().trim());
  const ix = (re: RegExp) => head.findIndex((h) => re.test(h));
  const ci = ix(/^(category|kategori)$/), ii = ix(/^(item|nama|name)$/), pi = ix(/^(price|harga|value)$/), ui = ix(/^(unit|satuan)$/);
  if (ci < 0 || ii < 0 || pi < 0) throw new HttpError(400, 'The first row must name the columns Category, Item and Price (as in the template on this page).');
  const book: PriceBook = { name: fileName, month: `${month}-01`, costing_date: `${month}-01`, fx, items: {}, finishing: {}, hardware: {}, warnings: [] };
  const known = Object.fromEntries(Object.entries(MBF_PRICE_ITEMS).map(([c, l]) => [c, new Set(l.map((x) => x.toUpperCase().replace(/\s+/g, ' ').trim()))]));
  const unknown: string[] = [], bad: string[] = [];
  const refused: Record<string, number> = {};          // category words not understood -> how many rows
  let skipped = 0;
  rows.slice(1).forEach((r, k) => {
    const cat = categoryOf(r[ci] || '');
    const item = (r[ii] || '').trim();
    if (!cat || !item) {
      if (r.some((x) => x)) { bad.push(`row ${k + 2}`); const w = (r[ci] || '').trim() || (item ? '(empty category)' : '(no item name)'); refused[w] = (refused[w] || 0) + 1; }
      return;
    }
    const value = priceNumber(r[pi]);
    if (value == null || value === 0) { skipped++; return; }        // 0 = no price: the form's own price stays (a 0 broke run 40's MBF)
    const unit = ui >= 0 ? r[ui] || '' : '';
    const src = `${fileName} row ${k + 2}`;
    if (cat === 'Hardware') book.hardware[item] = { value, unit: unit || 'IDR/pc', src };
    else if (cat === 'Finishing') {
      const m = /^(.*\S)\s*[-–]\s*([A-E])$/i.exec(item);
      if (!m) { bad.push(`row ${k + 2} (finishing item must be "<system> - <face A to E>")`); return; }
      const f = (book.finishing[m[1]] ||= [null, null, null, null, null]);
      f[FACES.indexOf(m[2].toUpperCase())] = value;
    } else {
      if (!known[cat]?.has(item.toUpperCase().replace(/\s+/g, ' ').trim())) unknown.push(`${cat}: ${item}`);
      book.items[item] = { value, unit, src };
    }
  });
  for (const [sys, f] of Object.entries(book.finishing)) {
    if (f.some((v) => v == null)) { book.warnings.push(`finishing ${sys}: not every face A-E has a rate, so the form's own rates are kept`); delete book.finishing[sys]; }
  }
  if (unknown.length) book.warnings.push(`${unknown.length} items are not in the MBF form and are not used: ${unknown.slice(0, 8).join('; ')}${unknown.length > 8 ? ` and ${unknown.length - 8} more` : ''}`);
  if (bad.length) {
    const by = Object.entries(refused).sort((x, y) => y[1] - x[1]).map(([w, n]) => `"${w}" ${n}`).join(', ');
    book.warnings.push(`${bad.length} rows not read. Categories not understood: ${by}. Use Panel, Veneer, Kayu, Finishing or Hardware (as in the template)`);
  }
  const n = Object.keys(book.items).length + Object.keys(book.finishing).length + Object.keys(book.hardware).length;
  if (!n) throw new HttpError(400, 'No price was found in the file (each row needs a Category, an Item and a Price).');
  const meta = { month, fx: String(fx), items: String(Object.keys(book.items).length), finishing_systems: String(Object.keys(book.finishing).length),
                 hardware: String(Object.keys(book.hardware).length), without_price: String(skipped), warnings: book.warnings.join(' | ').slice(0, 2000) };
  return { book, meta };
}
