// The cost summary preview matches the MBF form's own formulas (rows 278-288), so a typed % moves the USD values at once.
import { describe, expect, it } from 'vitest';
import { lineMaterialUsd, piecesPerSheet, previewSummary, volumeM3 } from '../../web/src/costPreview.js';

const summary = [
  { key: 'total_dm', usd: 100, factor: 0.6 }, { key: 'dlc', usd: 25, factor: 0.15 }, { key: 'foh', usd: 15, factor: 0.09 },
  { key: 'margin', usd: 25, factor: 0.15 }, { key: 'defect', usd: 1.67, factor: 0.01 }, { key: 'price', usd: 166.67 },
  { key: 'added', usd: 10 }, { key: 'total_price', usd: 176.67 }, { key: 'program', usd: 0, factor: 0 }, { key: 'agent', usd: 0, factor: 0 },
  { key: 'selling', usd: 176.67 },
];

describe('cost summary preview', () => {
  it('reproduces the saved summary when nothing is changed', () => {
    const p = previewSummary(summary, {})!;
    expect(p.price).toBeCloseTo(100 / 0.6, 6);
    expect(p.dlc).toBeCloseTo(25, 6);
    expect(p.selling).toBeCloseTo(100 / 0.6 + 10, 6);
  });
  it('moves labour, price and selling price when a % is changed', () => {
    const p = previewSummary(summary, { DLC: 0.17 })!;      // 1 - 0.17 - 0.09 - 0.15 - 0.01 = 0.58
    expect(p.dlc).toBeCloseTo(0.17 / 0.58 * 100, 6);
    expect(p.price).toBeCloseTo(100 / 0.58, 6);
    expect(p.selling).toBeCloseTo(100 / 0.58 + 10, 6);
  });
  it('adds program and agent commission on the total price', () => {
    const s = summary.map((x) => x.key === 'agent' ? { ...x, factor: 0.05 } : x);
    const p = previewSummary(s, {})!;
    expect(p.agent).toBeCloseTo(0.05 / 0.95 * p.total_price, 6);
    expect(p.selling).toBeCloseTo(p.total_price / 0.95, 6);
  });
  it('works from the lines the costing lists (no TOTAL DM line): an engine MBF recalculated by LibreOffice', () => {
    const s = [{ key: 'dm', usd: 35.9327169 }, { key: 'dlc', usd: 9.1987755, factor: 0.16 }, { key: 'foh', usd: 5.1743112, factor: 0.09 },
      { key: 'margin', usd: 7.1865434, factor: 0.125 }, { key: 'defect', usd: 0, factor: 0 }, { key: 'price', usd: 57.4923471 },
      { key: 'added', usd: 0, factor: 0.05 }, { key: 'program', usd: 0, factor: 0 }, { key: 'agent', usd: 0, factor: 0 }, { key: 'selling', usd: 57.4923471 }];
    const same = previewSummary(s, {})!;
    expect(same.dlc).toBeCloseTo(9.1987755, 5); expect(same.selling).toBeCloseTo(57.4923471, 5);
    const p = previewSummary(s, { DLC: 0.17 })!;
    expect(p.price).toBeCloseTo(35.9327169 / (1 - 0.17 - 0.09 - 0.125), 5);
  });
  it('gives no preview when the factors leave nothing for material', () => {
    expect(previewSummary(summary, { DLC: 0.8 })).toBeNull();
  });
});

describe('an edited part priced at once (owner, 23 Dec 2026)', () => {
  it('pieces per sheet as the form works them out (values from a costed MBF)', () => {
    expect(piecesPerSheet('m', 452, 570)).toBe(10);     // PANEL SHELF 15 x 452 x 570
    expect(piecesPerSheet('m', 14, 682)).toBe(225);     // LIS TEGAK PINTU 9 x 14 x 682
    expect(piecesPerSheet('m', 216, 341)).toBe(35);     // PAPAN DASAR LACI 6 x 216 x 341
  });
  it('a board line and a solid line at new sizes; unknown prices stay unknown', () => {
    const board = { T: 15, W: 452, L: 570, qty: 2, board: 'm', material_usd: 2.13, finishing_usd: null, sheet_usd: 10.6411, per_sheet: 10 };
    expect(lineMaterialUsd(board, { T: 15, W: 452, L: 570, qty: 2, mat: 'm' }, {}, {})).toBe(2.13);          // unchanged = as costed
    expect(lineMaterialUsd(board, { T: 15, W: 452, L: 570, qty: 4, mat: 'm' }, {}, {})).toBe(4.26);
    expect(lineMaterialUsd(board, { T: 18, W: 452, L: 570, qty: 2, mat: 'm' }, {}, { m: { '18': 12.0 } })).toBe(2.4);
    expect(lineMaterialUsd(board, { T: 21, W: 452, L: 570, qty: 2, mat: 'm' }, {}, {})).toBeNull();          // no price for 21
    const species = { M: { usd_per_m3: 380 } };
    expect(lineMaterialUsd(board, { T: 40, W: 40, L: 858, qty: 1, mat: 'M' }, species, {})).toBeCloseTo(0.00138 * 380, 6);
    expect(lineMaterialUsd(board, { T: 40, W: 40, L: 858, qty: 1, mat: 'SU' }, species, {})).toBeNull();     // a wood the costing has no slot for
    expect(volumeM3({ T: 15, W: 600, L: 600, qty: 2 })).toBeCloseTo(0.0108, 6);
  });
  it('edits and no finishing move direct material and everything priced on it', () => {
    const s = [{ key: 'finishing', usd: 20 }, { key: 'dm', usd: 100 }, { key: 'dlc', usd: 17, factor: 0.17 }, { key: 'foh', usd: 10, factor: 0.1 },
               { key: 'margin', usd: 10, factor: 0.1 }, { key: 'defect', usd: 5, factor: 0.05 }, { key: 'price', usd: 142 }, { key: 'selling', usd: 142 }];
    const p = previewSummary(s, {}, { noFinishing: true, dmDelta: 2 })!;
    expect(p.finishing).toBe(0);
    expect(p.dm).toBe(82);
    expect(p.price).toBeCloseTo((142 - 42 + 2 - 20) / 0.58, 6);
  });
});
