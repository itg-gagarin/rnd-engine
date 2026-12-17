import { describe, expect, it } from 'vitest';
import { partMatches, partText } from '../../web/src/partSearch.js';

const klos = { id: 'P24', name: 'klos 15 x 15 depan / belakang (plint)', asm: 'plinth', role: 'klos_small', T: 15, W: 15, L: 431, qty: 4 };
const side = { id: 'P32', name: 'papan samp laci', asm: 'drawer', role: 'drawer_side', T: 12, W: 147, L: 325, qty: 8 };

describe('parts search', () => {
  it('finds by every word typed, in any field', () => {
    expect(partMatches(partText(klos, 'Mixwood'), 'klos plinth')).toBe(true);
    expect(partMatches(partText(klos, 'Mixwood'), 'mixwood 431')).toBe(true);
    expect(partMatches(partText(side, 'LVL'), 'drawer side')).toBe(true);
    expect(partMatches(partText(side, 'LVL'), 'p32')).toBe(true);
  });
  it('drops a part when any word is missing', () => {
    expect(partMatches(partText(klos, 'Mixwood'), 'klos drawer')).toBe(false);
  });
  it('reads a size typed with x or ×', () => {
    expect(partMatches(partText(side, 'LVL'), '147 × 325')).toBe(true);
  });
  it('an empty search keeps every part', () => {
    expect(partMatches(partText(side), '   ')).toBe(true);
  });
});
