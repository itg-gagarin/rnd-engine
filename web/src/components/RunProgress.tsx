// How far a costing is, as the agent flow (owner's request 9 Dec 2026): extract -> reader agents -> planner -> drafter ->
// redraw and reconcile (resolver agent) -> re-breakdown with R&D's rules -> costing. A run with a person's parts file skips
// the three drafting agents. While it works: a progress bar, a stepper, and words that change so the wait is not dull.
import { useEffect, useMemo, useState } from 'react';
import { Bot, Check, Code2, Loader2, X } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Card } from '@/components/ui/card';
import { cn } from '@/lib/utils';
import { CREW_FLOW, isCrew, keyOf, type Key } from './runSteps';
export { keyOf, isCrew, CREW_FLOW } from './runSteps';

export interface EngineStep { step: string; status: string; at: string; t?: number; secs?: number; info?: Record<string, unknown> }

/** 75 s -> '1 min 15 s'; under 10 s keeps one decimal. */
export const fmtSecs = (x: number | null | undefined) => (x == null ? '' : x < 10 ? `${x.toFixed(1)} s` : x < 60 ? `${Math.round(x)} s`
  : `${Math.floor(x / 60)} min ${String(Math.round(x % 60)).padStart(2, '0')} s`);
type State = 'pending' | 'running' | 'done' | 'stopped' | 'failed' | 'skipped';

const STEP: Record<Key, { label: string; sub: string; kind: 'agent' | 'code' }> = {
  extract: { label: 'Extract', sub: 'lines, dimensions and texts from the DWG', kind: 'code' },
  readers: { label: 'Reader agents', sub: 'one per sheet; every fact quotes the drawing', kind: 'agent' },
  planner: { label: 'Planner agent', sub: 'views, size and key numbers, tied to dimensions', kind: 'agent' },
  drafter: { label: 'Drafter agent', sub: 'the first breakdown, patterned on known products', kind: 'agent' },
  reconcile: { label: 'Redraw & reconcile', sub: 'the draft drawn over the DWG; drawing compared with drawing', kind: 'code' },
  rebreakdown: { label: 'Re-breakdown', sub: "the drafter revises with every mismatch (kept only if the drawing check improves), then R&D's rules", kind: 'agent' },
  breakdown: { label: 'Breakdown', sub: "R&D's rules on the parts file", kind: 'code' },
  costing: { label: 'Costing', sub: 'price book, MBF recalculated in LibreOffice', kind: 'code' },
  // the crew flow (D-44, live since 15 Dec 2026)
  measure: { label: 'Measure the drawing', sub: 'every cut piece, dimension and text, in product mm', kind: 'code' },
  builder: { label: 'Builder agent', sub: 'names and assembles the measured pieces; every size cites the drawing', kind: 'agent' },
  inspect: { label: 'Check & inspector agent', sub: 'redraw over the DWG; the inspector works what is missing (kept only if the check improves)', kind: 'agent' },
  rules: { label: "Finishing & R&D's rules", sub: "finishing codes, R&D's general sizes, the rules ladder, redraw", kind: 'code' },
};
export const AGENT_FLOW: Key[] = ['extract', 'readers', 'planner', 'drafter', 'reconcile', 'rebreakdown', 'costing'];
const PARTS_FLOW: Key[] = ['extract', 'readers', 'planner', 'drafter', 'breakdown', 'reconcile', 'costing'];

const WORDS: Record<Key, string[]> = {
  extract: ['Unrolling the drawing…', 'Counting every line…', 'Reading the dimensions…', 'Finding the views on the sheet…'],
  readers: ['Reading the notes…', 'Squinting at the title block…', 'Quoting the material list…', 'Checking the hardware list…'],
  planner: ['Finding the front view…', 'Measuring width, depth and height…', 'Lining up the side and plan views…', 'Tying each number to a dimension…'],
  drafter: ['Sketching the carcass…', 'Cutting the panels, on paper…', 'Counting drawer parts…', 'Choosing mahogany, mixwood or MDF…', 'Borrowing tricks from known products…'],
  reconcile: ['Laying the parts over the drawing…', 'Hunting for lines no part explains…', 'Trying a fix, keeping it only if it fits…', 'Undoing what made it worse…'],
  rebreakdown: ["Applying R&D's rules…", 'Adding the spares…', "Checking the buyer's habits…", 'One last look at the drawing…'],
  breakdown: ["Applying R&D's rules…", 'Adding the spares…', "Checking the buyer's habits…"],
  costing: ['Pricing the wood…', 'Recalculating the MBF…', 'Adding finishing and packing…', 'Rounding up the selling price…'],
  measure: ['Measuring every hatched cut…', 'Reading lengths from the other views…', 'Lining up the views…'],
  builder: ['Naming the measured pieces…', 'Measuring what was never cut…', 'Citing a source for every size…', 'Counting the copies…'],
  inspect: ['Laying the parts over the drawing…', 'Working what no part explains…', 'Placing missing copies…', 'Keeping a fix only if it fits…'],
  rules: ['Setting finishing codes…', "Adding R&D's spares…", 'Running the rules ladder…', 'Redrawing the breakdown…'],
};


export function stepStates(events: EngineStep[], runStatus: string, agent: boolean, crew = false) {
  const flow = agent ? (crew ? CREW_FLOW : AGENT_FLOW) : PARTS_FLOW;
  const st: Record<string, State> = Object.fromEntries(flow.map((k) => [k, 'pending']));
  const at: Record<string, string> = {};
  const secs: Record<string, number> = {};     // seconds each flow step took (engine steps that share a flow step add up)
  const since: Record<string, number> = {};    // when a running step started (epoch s), for a live timer
  for (const e of events) {
    const k = keyOf(e.step, agent, crew); if (!k) continue;
    const s = e.status as State;
    if (s === 'stopped' || (s as string) === 'paused') st[k] = 'stopped';
    else if (s === 'running' && st[k] !== 'stopped') st[k] = 'running';
    else if (s === 'done' && st[k] !== 'stopped' && st[k] !== 'running') st[k] = 'done';
    at[k] = e.at;
    if (typeof e.secs === 'number') secs[k] = (secs[k] || 0) + e.secs;
    if (s === 'running' && typeof e.t === 'number') since[k] = e.t;
  }
  if (events.some((e) => e.step === 'stopped')) { const k = flow.find((x) => st[x] !== 'done'); if (k) st[k] = 'stopped'; }
  if (!agent) for (const k of ['readers', 'planner', 'drafter'] as const) st[k] = 'skipped';
  if (runStatus === 'failed') { const k = flow.find((x) => st[x] === 'running' || st[x] === 'pending'); if (k) st[k] = 'failed'; }
  if (runStatus === 'done') for (const k of flow) if (st[k] === 'running' || st[k] === 'pending') st[k] = 'done';
  if (runStatus === 'running' && !flow.some((k) => st[k] === 'running')) { const k = flow.find((x) => st[x] === 'pending'); if (k) st[k] = 'running'; }
  return { flow, st, at, secs, since };
}

const STUCK = (sec: number) => `Nobody has taken this costing for ${Math.floor(sec / 60)} min: the engine worker is probably off. `
  + 'An admin starts it in GitHub > Actions > engine-poller > Run workflow; this costing then starts within about 2 minutes (no need to upload again).';

export function RunProgress({ events, runStatus, agent, startedAt, note, calls, pausing }: {
  events: EngineStep[]; runStatus: string; agent: boolean; startedAt?: string | null; note?: string | null; pausing?: boolean;
  calls?: { stage: string; cost_usd: number | null }[];   // AI calls so far: each one is written the moment it finishes
}) {
  const crew = useMemo(() => agent && isCrew([...events.map((e) => e.step), ...(calls || []).map((c) => c.stage || '')]), [events, calls, agent]);
  const spend = useMemo(() => {
    const m: Record<string, number> = {};
    for (const c of calls || []) { const k = keyOf(c.stage || '', agent, crew); if (k) m[k] = (m[k] || 0) + (c.cost_usd || 0); }
    return m;
  }, [calls, agent, crew]);
  // the total counts EVERY AI call, matched to a step or not (17 Dec 2026: the builder and inspector were left out: 0.63 shown, ~3 spent)
  const spendTotal = (calls || []).reduce((n, c) => n + (c.cost_usd || 0), 0);
  const active = runStatus === 'queued' || runStatus === 'running';
  const { flow, st, at, secs, since } = useMemo(() => stepStates(events, runStatus, agent, crew), [events, runStatus, agent, crew]);
  const counted = flow.filter((k) => st[k] !== 'skipped');
  const doneN = counted.filter((k) => st[k] === 'done').length + 0.5 * counted.filter((k) => st[k] === 'running').length;
  const pct = runStatus === 'done' ? 100 : Math.round((100 * doneN) / Math.max(1, counted.length));
  const current = flow.find((k) => st[k] === 'running') || flow.find((k) => st[k] === 'stopped' || st[k] === 'failed') || null;
  const [tick, setTick] = useState(0);
  const [now, setNow] = useState(Date.now());
  const [open, setOpen] = useState(false);
  useEffect(() => { if (!active) return; const t = setInterval(() => { setTick((x) => x + 1); setNow(Date.now()); }, 2600); return () => clearInterval(t); }, [active]);
  const words = current ? WORDS[current] : ['Waiting for the engine worker…', 'Warming up the DWG reader…', 'Fetching the drawing…'];
  const elapsed = startedAt ? Math.max(0, Math.round((now - new Date(startedAt).getTime()) / 1000)) : null;
  // queued for more than 2 minutes: no worker is taking runs (owner, 10 Dec 2026: 15 minutes at 0 % with no explanation)
  const stuck = runStatus === 'queued' && elapsed != null && elapsed > 120;
  const heading = runStatus === 'queued' ? (stuck ? 'No engine worker is running' : 'Waiting for the engine') : active ? STEP[current || 'extract'].label
    : runStatus === 'done' ? 'Costing finished' : runStatus === 'paused' ? `Paused at ${current ? STEP[current].label : 'a step'}` : runStatus === 'blocked' ? `Stopped at ${current ? STEP[current].label : 'a step'}` : `Failed at ${current ? STEP[current].label : 'a step'}`;
  const tag = runStatus === 'paused' ? 'Paused' : pausing ? 'Pausing' : runStatus === 'done' ? 'Done' : runStatus === 'blocked' ? 'Needs a person' : runStatus === 'failed' ? 'Failed' : 'Hold on';

  // one design in every state (owner, 9 Dec 2026): the loader card; neutral circles, no green or red bullets
  const icon = (s: State, i: number) => (
    <span className={cn('relative z-10 grid size-9 shrink-0 place-items-center rounded-full bg-card ring-1',
      s === 'done' ? 'text-ink ring-ink/25' : s === 'running' ? 'text-ink ring-ink/40' : (s === 'stopped' || s === 'failed') ? 'bg-ink text-white ring-ink' : 'text-muted-foreground/60 ring-border')}>
      {s === 'done' ? <Check className="size-4" strokeWidth={2.5} /> : s === 'running' ? <Loader2 className="size-4 animate-spin" />
        : s === 'stopped' || s === 'failed' ? <X className="size-4" strokeWidth={2.5} /> : s === 'skipped' ? <span className="text-xs">–</span> : <span className="text-[11px] font-semibold">{i + 1}</span>}
    </span>
  );
  const showList = active || open;
  return (
    <Card className="overflow-hidden rounded-[28px] border-0 shadow-[0_24px_60px_-30px_rgba(28,36,32,.45)]">
      <div className={cn('bg-[#f3f5f4] px-7 pt-6', showList ? 'pb-9' : 'pb-6')}>
        <div className="flex flex-wrap items-baseline gap-3">
          <span className="text-[19px] font-medium text-[#56605b]">{heading}</span>
          <span className="font-mono text-[19px] text-[#a9b0ac]">{pct}%</span>
          {spendTotal > 0 && <span className="ml-auto rounded-full bg-[#f7ecd6] px-2.5 py-0.5 font-mono text-xs text-[#94650f]" title="AI spend so far, updated after each AI call">AI ${spendTotal.toFixed(2)}</span>}
          <span className={cn('font-mono text-sm text-[#a9b0ac]', !(spendTotal > 0) && 'ml-auto')}>[ {tag} ]</span>
        </div>
        <div className="mt-5 h-3 overflow-hidden rounded-full bg-[#e1e6e3]">
          <div className={cn('h-full rounded-full transition-[width] duration-700', active ? 'progress-glow' : 'progress-still')} style={{ width: `${Math.max(5, pct)}%` }} />
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-3 text-sm text-[#7b847f]">
          {pausing && active ? <span>Pausing after this step: the AI call under way finishes first, so its answer is kept.</span>
            : active ? <span key={tick} className="[animation:fadein_.5s_ease]">{words[tick % words.length]}
            {elapsed != null && <span className="ml-2 font-mono text-xs opacity-70">{Math.floor(elapsed / 60)}:{String(elapsed % 60).padStart(2, '0')}{agent ? ' · usually 5-10 min' : ' · usually about 1 min'}</span>}</span>
            : <span>{counted.filter((k) => st[k] === 'done').length} of {counted.length} steps{agent ? ' · AI agent flow' : ' · a parts file was given'}{note && runStatus !== 'done' ? ` · ${note}` : ''}</span>}
          {!active && <button type="button" data-shell onClick={() => setOpen(!open)} className="!m-0 ml-auto !rounded-full !bg-transparent !px-0 !py-0 text-sm font-medium !text-ink underline-offset-4 hover:underline">{open ? 'Hide steps' : 'Show steps'}</button>}
        </div>
      </div>
      {showList && (
        <div className="-mt-5 rounded-t-[28px] bg-card px-7 pt-6 pb-6">
          <StepList flow={flow} st={st} at={at} secs={secs} since={since} now={now} agent={agent} spend={spend} icon={icon} note={runStatus === 'queued' ? (stuck ? STUCK(elapsed!) : note) : null} />
        </div>
      )}
    </Card>
  );
}

function StepList({ flow, st, at, secs, since, now, agent, spend, icon, note }: { flow: Key[]; agent: boolean; spend: Record<string, number>; st: Record<string, State>; at: Record<string, string>; secs: Record<string, number>;
  since: Record<string, number>; now: number; icon: (s: State, i: number) => React.ReactNode; note?: string | null }) {
  // time per step (owner, 9 Dec 2026: see which step takes the time); a running step counts up from its start
  const took = (k: Key) => (secs[k] != null ? secs[k] : st[k] === 'running' && since[k] ? Math.max(0, now / 1000 - since[k]) : null);
  const total = flow.reduce((n, k) => n + (took(k) || 0), 0);
  const slowest = flow.reduce<Key | null>((b, k) => ((took(k) || 0) > (b ? took(b) || 0 : 0) ? k : b), null);
  return (
    <div className="px-1 pb-1">
      <ol className="relative !m-0 grid !list-none gap-3.5 !p-0">
        <span className="absolute top-4 bottom-4 left-[17px] w-px bg-border" />
        {flow.map((k, i) => {
          const s = st[k], x = took(k);
          // with a person's parts file the reconcile step is code only (no resolver agent)
          const m = !agent && k === 'reconcile' ? { ...STEP[k], kind: 'code' as const, sub: 'parts over the drawing; what does not fit is flagged' } : STEP[k];
          return (
            <li key={k} className={cn('relative flex items-center gap-4', (s === 'pending' || s === 'skipped') && 'opacity-55')}>
              {icon(s, i)}
              <span className="min-w-0 flex-1">
                <span className={cn('block text-[15px] font-semibold leading-tight', s === 'running' && 'text-ink', s === 'skipped' && 'line-through decoration-1')}>{m.label}</span>
                <span className="block text-xs text-muted-foreground">{s === 'skipped' ? 'skipped: a parts file was given' : s === 'stopped' || s === 'failed' ? `stopped here · ${m.sub}` : m.sub}</span>
              </span>
              <Badge variant={m.kind === 'agent' ? 'warning' : 'success'} className="!px-2 text-[10.5px]">{m.kind === 'agent' ? <><Bot className="size-3" />AI agent</> : <><Code2 className="size-3" />code</>}</Badge>
              <span className="grid w-[112px] justify-items-end gap-1 text-right">
                <span className={cn('font-mono text-[12px]', k === slowest && total > 0 ? 'font-semibold text-ink' : 'text-muted-foreground')}>
                  {x != null ? fmtSecs(x) : at[k] || ''}{k === slowest && total > 0 && s !== 'running' ? ' · slowest' : ''}</span>
                {spend[k] ? <span className="font-mono text-[11px] text-[#94650f]">AI ${spend[k].toFixed(spend[k] < 0.1 ? 3 : 2)}</span> : null}
                {x != null && total > 0 && <span className="h-1 w-full overflow-hidden rounded-full bg-secondary"><span className="block h-full rounded-full bg-ink/45" style={{ width: `${Math.max(3, (100 * x) / total)}%` }} /></span>}
              </span>
            </li>
          );
        })}
      </ol>
      {total > 0 && <p className="!mt-4 !mb-0 text-right font-mono text-xs text-muted-foreground">total {fmtSecs(total)}</p>}
      {note && <p className="!mt-4 !mb-0 rounded-xl bg-secondary px-3 py-2 text-sm text-muted-foreground">{note}</p>}
    </div>
  );
}
