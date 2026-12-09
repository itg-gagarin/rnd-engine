// Works out what each dropped file is, so nobody has to choose a kind: the DWG, the parts file (reader output),
// the views file, resolutions, or key numbers. Anything else is listed but not uploaded.
export type Kind = 'dwg' | 'parts' | 'views' | 'resolutions' | 'conv_resolutions' | 'key_numbers' | 'skip';
export interface Dropped { file: File; kind: Kind; why: string }

export const KIND_LABEL: Record<Kind, string> = {
  dwg: 'drawing', parts: 'parts file', views: 'views file', resolutions: 'resolutions', conv_resolutions: 'section resolutions',
  key_numbers: 'key numbers', skip: 'not used',
};

export async function detect(file: File): Promise<Dropped> {
  const n = file.name.toLowerCase();
  if (n.endsWith('.dwg')) return { file, kind: 'dwg', why: 'buyer drawing' };
  if (!n.endsWith('.json')) return { file, kind: 'skip', why: 'only .dwg and the engine\'s .json files are used here' };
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
  if (!has('dwg')) return { ok: false, until: 0, text: 'Add the buyer drawing (.dwg).' };
  if (!has('parts') && !has('key_numbers') && useLlm) return { ok: true, until: 5, text: 'Drawing only, with Claude: the agents read the drawing, plan it and draft the breakdown; the engine redraws it over the DWG, keeps only the fixes that the drawing confirms, and builds the costing. The result is a draft for you to accept.' };
  if (!has('parts') && !has('key_numbers')) return { ok: true, until: 0, text: 'Drawing only: the engine reads the notes, lists and pictures and stops there. Tick "Use Claude" to draft the breakdown and the costing from the drawing alone, or add the parts file.' };
  if (!has('views')) return { ok: true, until: 2, text: 'No views file: parts and materials only, without the redraw check and the costing. Add the views file for the full run.' };
  return { ok: true, until: 5, text: 'Full run: read the drawing, size the parts, redraw them over the DWG, check, and build the MBF costing.' };
}
