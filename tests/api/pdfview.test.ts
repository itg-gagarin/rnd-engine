import { describe, expect, it } from 'vitest';
import { pagePicture, pdfLines, pdfSummaryLine } from '../../web/src/pdfView.js';
import { plan, type Dropped } from '../../web/src/detect.js';

const f = (kind: Dropped['kind']): Dropped => ({ file: {} as File, kind, why: '' });

describe('PDF drawing set on screen (D-67)', () => {
  it('names the stored page picture', () => {
    expect(pagePicture(8)).toBe('pdf_pages/page_08.png');
    expect(pagePicture(112)).toBe('pdf_pages/page_112.png');
  });
  it('says where a part came from and which sizes agree with their dimension line', () => {
    const lines = pdfLines({ page: 8, sheet: '7', qty: '2', material: 'MDF', drawn: { '15': 'drawn', '640': 'not to scale (its line reads 651)' },
                             yield: { sheets: 1, pieces: 8 }, flags: [] });
    expect(lines[0]).toBe('Sheet 7 (PDF page 8): name, quantity "2" and material "MDF" from its title block');
    expect(lines).toContain('15: read as written, and its drawn dimension line agrees');
    expect(lines).toContain('640: read as written; drawn shortened, so its line cannot confirm it');
    expect(lines).toContain('Sheet yield: 1 board gives 8 pieces');
  });
  it('sums up what was read', () => {
    expect(pdfSummaryLine({ pages: 4, component_sheets: 3, assembly_sheets: 1, pieces: 7, unclear: 1, sizes_drawn: 6, sizes_not_checked: 2 }))
      .toBe('3 component sheets · 7 pieces · 1 assemblies · every size read as written; 6 of 8 also confirmed by their drawn dimension line (the others are drawn shortened or with arrows outside, not wrong) · 1 sheet unclear');
  });
  it('a PDF alone is a full costing without the AI; a DWG alone still needs the parts or the AI', () => {
    expect(plan([f('pdf')], true)).toMatchObject({ ok: true, until: 5 });
    expect(plan([f('pdf')], true).text).toContain('no AI');
    expect(plan([f('dwg')], false)).toMatchObject({ ok: true, until: 0 });
    expect(plan([])).toMatchObject({ ok: false });
  });
});
