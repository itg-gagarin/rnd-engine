// The cost summary as the MBF form computes it (rows 278-288 of 'Tgl - Ket'), so a % typed in the cost summary shows its
// effect at once. The saved costing is still the one LibreOffice recalculates ("Save and cost again"); this is a preview.
//   each of DLC, FOH, MARGIN, DEFECT = f / (1 - their sum) x TOTAL DM;  PRICE = TOTAL DM + those four
//   TOTAL PRICE = PRICE + ADDED COST;  PROGRAM, AGENT = f / (1 - program - agent) x TOTAL PRICE;  SELLING = TOTAL PRICE + both
export type Factor = 'DLC' | 'FOH' | 'MARGIN' | 'DEFECT';
export interface SumLine { key: string; usd: number | null; factor?: number | null }
const KEY: Record<Factor, string> = { DLC: 'dlc', FOH: 'foh', MARGIN: 'margin', DEFECT: 'defect' };

/** USD per summary key with the typed factors (fractions, 0.17 = 17 %); null when the summary cannot be recomputed. */
export function previewSummary(summary: SumLine[], factors: Partial<Record<Factor, number>>,
                               opts: { dmDelta?: number; noFinishing?: boolean } = {}): Record<string, number> | null {
  const by = Object.fromEntries(summary.map((s) => [s.key, s]));
  // TOTAL DM is not one of the lines the costing lists: it is the price less the four lines it carries (= direct material)
  const four = ['dlc', 'foh', 'margin', 'defect'].map((k) => by[k]?.usd ?? 0).reduce((x, y) => x + y, 0);
  const totalDm0 = by.total_dm?.usd ?? (by.price?.usd != null ? by.price.usd - four : null);
  if (totalDm0 == null) return null;
  // edited part lines (their material and finishing change) and "No finishing" move direct material itself (23 Dec 2026)
  const finNow = by.finishing?.usd ?? 0;
  const totalDm = totalDm0 + (opts.dmDelta ?? 0) - (opts.noFinishing ? finNow : 0);
  const f = (k: Factor) => factors[k] ?? by[KEY[k]]?.factor ?? 0;
  const rest = 1 - f('DLC') - f('FOH') - f('MARGIN') - f('DEFECT');
  if (!(rest > 0)) return null;
  const out: Record<string, number> = { total_dm: totalDm, dm: (by.dm?.usd ?? totalDm0) + (opts.dmDelta ?? 0) - (opts.noFinishing ? finNow : 0) };
  if (opts.noFinishing) out.finishing = 0;
  for (const k of ['DLC', 'FOH', 'MARGIN', 'DEFECT'] as Factor[]) out[KEY[k]] = (f(k) / rest) * totalDm;
  out.price = totalDm / rest;
  const added = by.added?.usd ?? 0;
  out.total_price = out.price + added;
  const prog = by.program?.factor ?? 0, agent = by.agent?.factor ?? 0;
  const keep = 1 - prog - agent;
  if (!(keep > 0)) return null;
  out.program = (prog / keep) * out.total_price;
  out.agent = (agent / keep) * out.total_price;
  out.selling = out.total_price + out.program + out.agent;
  return out;
}

// ---------------- an edited part priced at once (owner, 23 Dec 2026: "we need dynamic one, so even the price on the left can move
// if the sizing changes"). The same formulas as the MBF form's part rows; "Save and cost again" still makes the exact costing.
export interface PriceLine {
  T: number | null; W: number | null; L: number | null; qty: number | null; wood?: string | null; board?: string | null;
  material_usd: number | null; finishing_usd: number | null; sheet_usd?: number | null; per_sheet?: number | null; fin_rate?: number | null;
}
export interface Sizes { T: number; W: number; L: number; qty: number; mat: string }
const BOARDS = ['m', 'm1', 'p', 'p1', 'l', 'y', 'y1'];
const rd = (x: number) => Math.floor(x + 1e-9);
const up = (x: number, d: number) => Math.ceil(x * 10 ** d - 1e-7) / 10 ** d;

/** pieces of W x L from one 1225 x 2445 sheet, as column O of the form (MDF and PB: the better of two layouts; LVL, ply: one) */
export function piecesPerSheet(code: string, W: number, L: number): number {
  const c = code.toLowerCase();
  if (c === 'l' || c === 'y' || c === 'y1') return rd(2445 / (L + 4)) * rd(1225 / (W + 4));
  const a = rd(1225 / (W + 4)) * rd(2445 / (L + 4)) + rd(1225 / (4 + L)) * rd((2445 - rd(2445 / (4 + L)) * (L + 4)) / (W + 4));
  const b = rd(2445 / (W + 4)) * rd(1225 / (L + 4)) + rd((1225 - rd(1225 / (L + 4)) * (L + 4)) / (4 + W)) * rd(2445 / (4 + L));
  return Math.max(a, b);
}

export const isBoard = (mat: string) => BOARDS.includes(mat);

/** material USD of one part line at new sizes; null when it cannot be priced on screen (a wood or thickness the costing has no price for) */
export function lineMaterialUsd(line: PriceLine, s: Sizes, species: Record<string, { usd_per_m3?: number | null }> | undefined,
                                boardPrices: Record<string, Record<string, number>> | undefined): number | null {
  if (!(s.T > 0 && s.W > 0 && s.L > 0 && s.qty >= 0)) return null;
  if (!isBoard(s.mat)) {                                    // solid wood: m3 (rounded up to 5 decimals, as the form) x USD per m3
    const rate = species?.[s.mat.toUpperCase()]?.usd_per_m3;
    return rate ? up((s.T / 1000) * (s.W / 1000) * (s.L / 1000) * s.qty, 5) * rate : null;
  }
  const sameBoard = (line.board || '').toLowerCase() === s.mat.toLowerCase() && line.T === s.T;
  const sheet = sameBoard && line.sheet_usd ? line.sheet_usd : boardPrices?.[s.mat.toLowerCase()]?.[String(s.T)];
  if (!sheet) return null;
  const per = piecesPerSheet(s.mat, s.W, s.L);
  return per > 0 ? up((sheet / per) * s.qty, 2) : null;
}

/** finishing USD of a part line finished on its own (a loose member): surface 2 x (T + W) x L x rate x qty, as column Z */
export function lineFinishingUsd(line: PriceLine, s: Sizes): number | null {
  if (line.finishing_usd == null || !line.fin_rate) return line.finishing_usd ?? null;
  return 2 * ((s.T / 1000) + (s.W / 1000)) * (s.L / 1000) * line.fin_rate * s.qty;
}

/** m3 of a part: T x W x L x qty */
export const volumeM3 = (s: { T: number | null; W: number | null; L: number | null; qty: number | null }) =>
  s.T && s.W && s.L && s.qty ? (s.T * s.W * s.L * s.qty) / 1e9 : 0;
