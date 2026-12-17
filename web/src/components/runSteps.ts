// Which progress step each engine step and AI call belongs to (kept apart from the screen so it can be tested).
export type Key = 'extract' | 'readers' | 'planner' | 'drafter' | 'reconcile' | 'rebreakdown' | 'breakdown' | 'costing' | 'measure' | 'builder' | 'inspect' | 'rules';
export const CREW_FLOW: Key[] = ['extract', 'readers', 'planner', 'measure', 'builder', 'inspect', 'rules', 'costing'];

/** the crew flow is recognised by its own steps */
export const isCrew = (names: string[]) => names.some((n) => n.startsWith('4 builder') || n.startsWith('3b measure') || n.includes('(crew)'));

export function keyOf(step: string, agent: boolean, crew = false): Key | null {
  if (crew) {                                                      // every engine step and AI call of the crew flow has a place
    if (step.startsWith('0 read') || step.startsWith('1 extract')) return 'extract';
    if (step.startsWith('2 readers') || step.startsWith('0b notes')) return 'readers';
    if (step.startsWith('3 planner')) return 'planner';
    if (step.startsWith('3b measure')) return 'measure';
    if (step.startsWith('4 builder') || step.startsWith('4b register')) return 'builder';
    if (step.startsWith('5 verify') || step.startsWith('5 inspector')) return 'inspect';
    if (step.startsWith('5 cost') || step.startsWith('5 reviser')) return 'costing';
    if (/^(5c|5d|5e|1-2|3 redraw|3-4|4 reconcile|6 exceptions)/.test(step)) return 'rules';
    return null;
  }
  if (step.startsWith('5a ')) return 'reconcile';                  // the owner's flow (D-28): redraw + reconcile the draft (code)
  if (step.startsWith('5b ') || step.startsWith('5c ')) return 'rebreakdown';   // one revision by the drafter, then the draft check (code)
  if (step.startsWith('0 read') || step.startsWith('1 extract')) return 'extract';
  if (step.startsWith('2 readers') || (agent && step.startsWith('0b notes'))) return 'readers';
  if (step.startsWith('3 planner')) return 'planner';
  if (step.startsWith('4 drafter') || step.startsWith('4b measure')) return 'drafter';
  if (step.startsWith('5 resolve') || step.startsWith('6 exceptions')) return 'reconcile';
  if (step.startsWith('1-2')) return agent ? 'rebreakdown' : 'breakdown';
  if (step.startsWith('3 redraw') || step.startsWith('4 reconcile') || step.startsWith('3-4')) return agent ? 'rebreakdown' : 'reconcile';
  if (step.startsWith('5 cost') || step.startsWith('5 reviser')) return 'costing';
  return null;
}

