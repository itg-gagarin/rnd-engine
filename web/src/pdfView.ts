// A part read from R&D's working-drawing PDF (D-67): where it came from and what was checked, in words for the screen.
export interface PartPdf {
  page: number; sheet?: string | null; drawn?: Record<string, string> | null; premilling?: number[] | null; size_from?: string;
  flags?: string[] | null; yield?: { sheets: number; pieces: number } | null; material?: string | null; qty?: string | null;
  mark?: string | null; colour_options?: Record<string, string> | null; ai_note?: string | null;
}
/** Claude's proposal for a sheet code could not complete (D-77): a person accepts it */
export interface PartAi {
  name: string | null; qty: number | null; mat: string | null; qty_evidence: string; material_evidence: string;
  confidence: 'high' | 'medium' | 'low'; applied?: boolean; dropped?: string[];
  sizes?: number[] | null; size_evidence?: string;          // D-79: T, W, L picked from the numbers written on the sheet
}
export interface PdfSummary {
  pages: number; component_sheets: number; assembly_sheets: number; pieces: number; unclear: number;
  sizes_drawn: number; sizes_not_checked: number; file?: string; product?: { code?: string | null; name?: string | null };
}

/** the stored picture of a PDF page (the worker keeps them as pdf_pages/page_08.png) */
export function pagePicture(page: number): string {
  return `pdf_pages/page_${String(page).padStart(2, '0')}.png`;
}

/** one line per fact about a part from its sheet */
export function pdfLines(p: PartPdf): string[] {
  const out = [`Sheet ${p.sheet ?? '?'} (PDF page ${p.page}): name, quantity${p.qty ? ` "${p.qty}"` : ''} and material${p.material ? ` "${p.material}"` : ''} from its title block`];
  out.push(`Sizes: the sheet's bold numbers${p.size_from === 'premilling' ? ', with the premilling (cut) size where written' : ' (finished size)'}`);
  const d = Object.entries(p.drawn || {});
  for (const [v, s] of d) out.push(s === 'drawn' ? `${v}: read as written, and its drawn dimension line agrees` : `${v}: read as written; ${s.startsWith('not to scale') ? 'drawn shortened, so its line cannot confirm it' : 'no dimension line to confirm it'}`);
  if (p.premilling?.length) out.push(`Premilling (cut) size written: ${p.premilling.join(', ')}`);
  if (p.yield) out.push(`Sheet yield: ${p.yield.sheets} board gives ${p.yield.pieces} pieces`);
  for (const f of p.flags || []) out.push(`Unclear: ${f}`);
  return out;
}

/** the card line: what was read from the PDF */
export function pdfSummaryLine(s: PdfSummary): string {
  const checked = s.sizes_drawn + s.sizes_not_checked;
  return `${s.component_sheets} component sheets · ${s.pieces} pieces · ${s.assembly_sheets} assemblies · ` +
    `every size read as written${checked ? `; ${s.sizes_drawn} of ${checked} also confirmed by their drawn dimension line (the others are drawn shortened or with arrows outside, not wrong)` : ''}` +
    `${s.unclear ? ` · ${s.unclear} sheet${s.unclear === 1 ? '' : 's'} unclear` : ''}`;
}
