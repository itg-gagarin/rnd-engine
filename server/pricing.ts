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
const CATEGORY: Record<string, 'Panel' | 'Veneer' | 'Kayu' | 'Finishing' | 'Hardware'> = {
  panel: 'Panel', board: 'Panel', veneer: 'Veneer', kayu: 'Kayu', wood: 'Kayu', 'solid wood': 'Kayu', finishing: 'Finishing', hardware: 'Hardware',
};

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
  let skipped = 0;
  rows.slice(1).forEach((r, k) => {
    const cat = CATEGORY[(r[ci] || '').toLowerCase().trim()];
    const item = (r[ii] || '').trim();
    if (!cat || !item) { if (r.some((x) => x)) bad.push(`row ${k + 2}`); return; }
    const value = priceNumber(r[pi]);
    if (value == null) { skipped++; return; }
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
  if (unknown.length) book.warnings.push(`${unknown.length} items are not in the MBF form and are not used: ${unknown.slice(0, 15).join('; ')}`);
  if (bad.length) book.warnings.push(`${bad.length} rows could not be read (category must be Panel, Veneer, Kayu, Finishing or Hardware): ${bad.slice(0, 10).join(', ')}`);
  const n = Object.keys(book.items).length + Object.keys(book.finishing).length + Object.keys(book.hardware).length;
  if (!n) throw new HttpError(400, 'No price was found in the file (each row needs a Category, an Item and a Price).');
  const meta = { month, fx: String(fx), items: String(Object.keys(book.items).length), finishing_systems: String(Object.keys(book.finishing).length),
                 hardware: String(Object.keys(book.hardware).length), without_price: String(skipped), warnings: book.warnings.join(' | ').slice(0, 900) };
  return { book, meta };
}
