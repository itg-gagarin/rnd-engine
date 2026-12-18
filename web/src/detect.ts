// Works out what each dropped file is, so nobody has to choose a kind: the DWG, an R&D working-drawing PDF (D-67), the parts file (reader output),
// the views file, resolutions, or key numbers. Anything else is listed but not uploaded.
export type Kind = 'dwg' | 'pdf' | 'parts' | 'views' | 'resolutions' | 'conv_resolutions' | 'key_numbers' | 'skip';
export interface Dropped { file: File; kind: Kind; why: string }

export const KIND_LABEL: Record<Kind, string> = {
  dwg: 'drawing', pdf: 'working-drawing PDF', parts: 'parts file', views: 'views file', resolutions: 'resolutions', conv_resolutions: 'section resolutions',
  key_numbers: 'key numbers', skip: 'not used',
};

export async function detect(file: File): Promise<Dropped> {
  const n = file.name.toLowerCase();
  if (n.endsWith('.dwg')) return { file, kind: 'dwg', why: 'buyer drawing' };
  if (n.endsWith('.pdf')) return { file, kind: 'pdf', why: 'PDF drawing (several PDFs dropped together are one drawing)' };
  if (!n.endsWith('.json')) return { file, kind: 'skip', why: 'only .dwg, .pdf and the engine\'s .json files are used here' };
  let j: any;
  try { j = JSON.parse(await file.text()); } catch { return { file, kind: 'skip', why: 'not valid JSON' }; }
  if (j && Array.isArray(j.parts)) return { file, kind: 'parts', why: `${j.parts.length} parts` };
  if (j && j.product_type && j.size) return { file, kind: 'key_numbers', why: `${j.product_type}` };
  const hasAxes = (o: any) => o && typeof o === 'object' && !Array.isArray(o) && Object.values(o).some((v: any) => v && typeof v === 'object' && Array.isArray(v.axes));
  if (j && typeof j === 'object' && !Array.isArray(j) && (hasAxes(j.views) || hasAxes(j))) return { file, kind: 'views', why: 'view positions' };
  if (j && typeof j === 'object' && typeof j.bom === 'string' && typeof j.dwg === 'string') return { file, kind: 'skip', why: "the engine's own job file: not needed here" };
  if (Array.isArray(j) && j.every((r: any) => r && r.view && r.at)) return { file, kind: j.some((r: any) => r.reason) ? 'conv_resolutions' : 'resolutions', why: `${j.length} written reasons` };
  return { file, kind: 'skip', why: 'not a file the engine reads' };
}

/** How far the engine can go with these files. */
export function plan(files: Dropped[], useLlm = false) {
  const has = (k: Kind) => files.some((f) => f.kind === k);
  // D-67: R&D's working-drawing PDF gives every part from its sheets' title blocks, by code: no AI, no parts or views file
  if (has('pdf') && !has('parts') && !has('key_numbers'))
    return { ok: true, until: 5, text: "PDF: an R&D sheet set is read by code (no AI); a mock-up or buyer drawing is made into a drawing and read by the AI agents" + (useLlm ? '.' : ' (tick Use the AI agents for that).') };
  if (!has('dwg')) return { ok: false, until: 0, text: 'Add the buyer drawing (.dwg), or R&D\'s working-drawing set (.pdf).' };
  if (!has('parts') && !has('key_numbers') && useLlm) return { ok: true, until: 5, text: 'AI flow: the agents draft the breakdown from the drawing, then it is costed.' };
  if (!has('parts') && !has('key_numbers')) return { ok: true, until: 0, text: 'Drawing only: tick Use the AI agents, or add the parts file.' };
  if (!has('views')) return { ok: true, until: 2, text: 'Parts only: add the views file for the full costing.' };
  return { ok: true, until: 5, text: 'Full costing with your parts file.' };
}
