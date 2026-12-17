// The progress view places every engine step and AI call of the crew flow (17 Dec 2026: the builder and inspector had no
// step, so their time and AI cost were not shown and the total said 0.63 USD where about 3 was spent).
import { describe, expect, it } from 'vitest';
import { CREW_FLOW, isCrew, keyOf } from '../../web/src/components/runSteps.js';

describe('run progress for the crew flow', () => {
  const steps = ['1 extract', '2 readers (Claude)', '3 planner (Claude)', '3b measure the drawing (code)', '4 builder (crew)', '4b register views (code)',
    '5 verify and inspect (crew)', '5 inspector round 1 (crew)', '5c check the draft (code)', '5d finishing (code)', '5e R&D general sizes (code)', '1-2 rules', '3 redraw', '5 cost'];
  it('is recognised and every step has a place', () => {
    expect(isCrew(steps)).toBe(true);
    expect(isCrew(['4 drafter', '5a reconcile'])).toBe(false);
    for (const s of steps) expect(keyOf(s, true, true), s).not.toBeNull();
    expect(keyOf('4 builder (crew)', true, true)).toBe('builder');
    expect(keyOf('5 inspector round 1 (crew)', true, true)).toBe('inspect');
    expect(CREW_FLOW).toContain('measure');
  });
  it('keeps the old flow for old runs', () => {
    expect(keyOf('4 drafter', true)).toBe('drafter');
    expect(keyOf('5b revise round 1', true)).toBe('rebreakdown');
  });
});
