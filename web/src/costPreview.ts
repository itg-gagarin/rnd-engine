// The cost summary as the MBF form computes it (rows 278-288 of 'Tgl - Ket'), so a % typed in the cost summary shows its
// effect at once. The saved costing is still the one LibreOffice recalculates ("Save and cost again"); this is a preview.
//   each of DLC, FOH, MARGIN, DEFECT = f / (1 - their sum) x TOTAL DM;  PRICE = TOTAL DM + those four
//   TOTAL PRICE = PRICE + ADDED COST;  PROGRAM, AGENT = f / (1 - program - agent) x TOTAL PRICE;  SELLING = TOTAL PRICE + both
export type Factor = 'DLC' | 'FOH' | 'MARGIN' | 'DEFECT';
export interface SumLine { key: string; usd: number | null; factor?: number | null }
const KEY: Record<Factor, string> = { DLC: 'dlc', FOH: 'foh', MARGIN: 'margin', DEFECT: 'defect' };

/** USD per summary key with the typed factors (fractions, 0.17 = 17 %); null when the summary cannot be recomputed. */
export function previewSummary(summary: SumLine[], factors: Partial<Record<Factor, number>>): Record<string, number> | null {
  const by = Object.fromEntries(summary.map((s) => [s.key, s]));
  // TOTAL DM is not one of the lines the costing lists: it is the price less the four lines it carries (= direct material)
  const four = ['dlc', 'foh', 'margin', 'defect'].map((k) => by[k]?.usd ?? 0).reduce((x, y) => x + y, 0);
  const totalDm = by.total_dm?.usd ?? (by.price?.usd != null ? by.price.usd - four : null);
  if (totalDm == null) return null;
  const f = (k: Factor) => factors[k] ?? by[KEY[k]]?.factor ?? 0;
  const rest = 1 - f('DLC') - f('FOH') - f('MARGIN') - f('DEFECT');
  if (!(rest > 0)) return null;
  const out: Record<string, number> = { total_dm: totalDm };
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
