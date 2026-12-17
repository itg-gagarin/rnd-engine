// Search box over the parts list (owner, 17 Dec 2026: 'add search feature on parts').
// Every word typed must appear somewhere in the part's text: its name, id, assembly, role, material name or sizes.
// So 'klos 15' finds the 15 x 15 klos, '341' finds every part 341 long or wide, 'mixwood laci' the drawer's mixwood parts.

export interface SearchablePart { id: string; name: string; asm?: string | null; role?: string | null; T?: number | null; W?: number | null; L?: number | null; qty?: number | null }

export function partText(p: SearchablePart, material = ''): string {
  return [p.id, p.name, p.asm || 'Loose parts', p.role, material, `${p.T ?? ''} x ${p.W ?? ''} x ${p.L ?? ''}`, p.qty != null ? `qty ${p.qty}` : '']
    .filter(Boolean).join(' ').toLowerCase().replace(/_/g, ' ');
}

export function partMatches(text: string, query: string): boolean {
  const words = query.toLowerCase().replace(/[×*]/g, ' ').split(/\s+/).filter(Boolean);
  return words.every((w) => text.includes(w));
}
