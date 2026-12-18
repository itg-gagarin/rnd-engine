import { describe, expect, it } from 'vitest';
import { proofLine, toCheck } from '../../web/src/proofView.js';

describe('proof on screen', () => {
  it('lists only the sizes the drawing does not prove', () => {
    expect(toCheck({ T: { status: 'dimension' }, W: { status: 'two views' }, L: { status: 'jointed?' } })).toEqual(['L jointed?']);
    expect(toCheck(undefined)).toEqual([]);
  });
  it('says why in plain words, with the dimension that proves it', () => {
    expect(proofLine('W', { status: 'dimension', by: ['D010 450'], size: 450 })).toBe('W 450: proven - a written dimension lands on both edges (D010 450)');
    expect(proofLine('L', { status: 'one view' })).toContain('to check');
  });
});
