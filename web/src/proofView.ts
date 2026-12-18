// "Proven 1:1" (D-62): which of a part's sizes the drawing itself proves, in words for the screen.
export type ProofStatus = 'dimension' | 'dimension line' | 'two views' | 'edge to edge' | 'own outline' | 'jointed?' | 'one view' | 'not proven' | 'contradicted';
export interface SizeProof { status: ProofStatus | string; by?: string[]; size?: number }
export type PartProof = Partial<Record<'T' | 'W' | 'L', SizeProof>>;

export const PROVEN: string[] = ['dimension', 'dimension line', 'two views', 'edge to edge', 'own outline'];

const WHY: Record<string, string> = {
  dimension: 'a written dimension lands on both edges',
  'dimension line': "both edges are drawn and lie on a dimension's reference lines",
  'two views': 'both edges are drawn in two views',
  'edge to edge': 'a line is drawn exactly from one edge to the other',
  'own outline': "the part's whole outline is drawn in one view",
  'jointed?': 'a longer dimension covers it by a joint\u2019s width: the cut length may be the dimension',
  'one view': 'drawn in one view only: may sit on another part\u2019s lines',
  'not proven': 'no dimension or drawn edges state it',
  contradicted: 'a dimension on both edges states another number',
};

export function proofLine(f: string, s: SizeProof): string {
  return `${f}${s.size != null ? ` ${s.size}` : ''}: ${PROVEN.includes(s.status) ? 'proven' : 'to check'} - ${WHY[s.status] || s.status}${s.by?.length ? ` (${s.by.join(', ')})` : ''}`;
}

/** sizes of a part the drawing does not prove, e.g. ['L jointed?'] */
export function toCheck(p: PartProof | undefined): string[] {
  return Object.entries(p || {}).filter(([, s]) => s && !PROVEN.includes(s.status)).map(([f, s]) => `${f} ${s!.status}`);
}
