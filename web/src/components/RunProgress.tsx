// How far a costing is, as the agent flow (owner's request 9 Dec 2026): extract -> reader agents -> planner -> drafter ->
// redraw and reconcile (resolver agent) -> re-breakdown with R&D's rules -> costing. A run with a person's parts file skips
// the three drafting agents. While it works: a progress bar, a stepper, and words that change so the wait is not dull.
import { useEffect, useMemo, useState } from 'react';
import { Bot, Check, Code2, Loader2, X } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Card } from '@/components/ui/card';
import { cn } from '@/lib/utils';

export interface EngineStep { step: string; status: string; at: string; info?: Record<string, unknown> }
type Key = 'extract' | 'readers' | 'planner' | 'drafter' | 'reconcile' | 'rebreakdown' | 'breakdown' | 'costing';
type State = 'pending' | 'running' | 'done' | 'stopped' | 'failed' | 'skipped';

const STEP: Record<Key, { label: string; sub: string; kind: 'agent' | 'code' }> = {
  extract: { label: 'Extract', sub: 'lines, dimensions and texts from the DWG', kind: 'code' },
  readers: { label: 'Reader agents', sub: 'one per sheet; every fact quotes the drawing', kind: 'agent' },
  planner: { label: 'Planner agent', sub: 'views, size and key numbers, tied to dimensions', kind: 'agent' },
  drafter: { label: 'Drafter agent', sub: 'the first breakdown, patterned on known products', kind: 'agent' },
  reconcile: { label: 'Redraw & reconcile', sub: 'parts over the drawing; the resolver fixes what does not fit', kind: 'agent' },
  rebreakdown: { label: 'Re-breakdown', sub: "R&D's rules, buyer habits, final check on the drawing", kind: 'code' },
  breakdown: { label: 'Breakdown', sub: "R&D's rules on the parts file", kind: 'code' },
  costing: { label: 'Costing', sub: 'price book, MBF recalculated in LibreOffice', kind: 'code' },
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
};

function keyOf(step: string, agent: boolean): Key | null {
  if (step.startsWith('0 read') || step.startsWith('1 extract')) return 'extract';
  if (step.startsWith('2 readers') || (agent && step.startsWith('0b notes'))) return 'readers';
  if (step.startsWith('3 planner')) return 'planner';
  if (step.startsWith('4 drafter')) return 'drafter';
  if (step.startsWith('5 resolve') || step.startsWith('6 exceptions')) return 'reconcile';
  if (step.startsWith('1-2')) return agent ? 'rebreakdown' : 'breakdown';
  if (step.startsWith('3 redraw') || step.startsWith('4 reconcile') || step.startsWith('3-4')) return agent ? 'rebreakdown' : 'reconcile';
  if (step.startsWith('5 cost') || step.startsWith('5 reviser')) return 'costing';
  return null;
}

export function stepStates(events: EngineStep[], runStatus: string, agent: boolean) {
  const flow = agent ? AGENT_FLOW : PARTS_FLOW;
  const st: Record<string, State> = Object.fromEntries(flow.map((k) => [k, 'pending']));
  const at: Record<string, string> = {};
  for (const e of events) {
    const k = keyOf(e.step, agent); if (!k) continue;
    const s = e.status as State;
    if (s === 'stopped') st[k] = 'stopped';
    else if (s === 'running' && st[k] !== 'stopped') st[k] = 'running';
    else if (s === 'done' && st[k] !== 'stopped' && st[k] !== 'running') st[k] = 'done';
    at[k] = e.at;
  }
  if (events.some((e) => e.step === 'stopped')) { const k = flow.find((x) => st[x] !== 'done'); if (k) st[k] = 'stopped'; }
  if (!agent) for (const k of ['readers', 'planner', 'drafter'] as const) st[k] = 'skipped';
  if (runStatus === 'failed') { const k = flow.find((x) => st[x] === 'running' || st[x] === 'pending'); if (k) st[k] = 'failed'; }
  if (runStatus === 'done') for (const k of flow) if (st[k] === 'running' || st[k] === 'pending') st[k] = 'done';
  if (runStatus === 'running' && !flow.some((k) => st[k] === 'running')) { const k = flow.find((x) => st[x] === 'pending'); if (k) st[k] = 'running'; }
  return { flow, st, at };
}

export function RunProgress({ events, runStatus, agent, startedAt, note, onShow, showLabel }: {
  events: EngineStep[]; runStatus: string; agent: boolean; startedAt?: string | null; note?: string | null; onShow?: () => void; showLabel?: string;
}) {
  const active = runStatus === 'queued' || runStatus === 'running';
  const { flow, st, at } = useMemo(() => stepStates(events, runStatus, agent), [events, runStatus, agent]);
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
  const heading = runStatus === 'queued' ? 'Waiting for the engine' : active ? STEP[current || 'extract'].label
    : runStatus === 'done' ? 'Costing finished' : runStatus === 'blocked' ? `Stopped at ${current ? STEP[current].label : 'a step'}` : `Failed at ${current ? STEP[current].label : 'a step'}`;
  const tag = runStatus === 'done' ? 'Done' : runStatus === 'blocked' ? 'Needs a person' : runStatus === 'failed' ? 'Failed' : 'Hold on';

  const icon = (s: State, i: number, big = false) => (
    <span className={cn('relative z-10 grid shrink-0 place-items-center rounded-full', big ? 'size-9' : 'size-7',
      s === 'done' && 'bg-[#34c77b] text-white', s === 'running' && 'bg-card text-ink ring-1 ring-border', s === 'pending' && 'bg-card text-muted-foreground/50 ring-1 ring-border',
      s === 'skipped' && 'bg-secondary text-muted-foreground', (s === 'stopped' || s === 'failed') && 'bg-[#d4574a] text-white')}>
      {s === 'done' ? <Check className={big ? 'size-4' : 'size-3.5'} strokeWidth={3} /> : s === 'running' ? <Loader2 className="size-4 animate-spin" />
        : s === 'stopped' || s === 'failed' ? <X className="size-4" strokeWidth={3} /> : s === 'skipped' ? <span className="text-xs">–</span> : <span className="text-[11px] font-semibold">{i + 1}</span>}
    </span>
  );

  // finished: the compact dot stepper (reference: progress bar shot); details on demand
  if (!active) return (
    <Card className="overflow-hidden">
      <button type="button" data-shell onClick={() => setOpen(!open)} className="!m-0 flex w-full flex-wrap items-center gap-x-6 gap-y-3 !rounded-none !bg-transparent !px-5 !py-4 text-left !text-foreground hover:!bg-secondary/40">
        <span className="min-w-[180px]"><span className="block text-[15px] font-semibold">{heading}</span>
          <span className="text-xs text-muted-foreground">{counted.filter((k) => st[k] === 'done').length} of {counted.length} steps{agent ? ' · AI agent flow' : ' · parts file given'} · {open ? 'hide' : 'show'} details</span></span>
        <span className="flex min-w-[320px] flex-1 items-center">
          {flow.map((k, i) => (
            <span key={k} className={cn('flex items-center', i > 0 && 'flex-1')} title={`${STEP[k].label}: ${st[k]}`}>
              {i > 0 && <span className={cn('mx-1 h-1 flex-1 rounded-full', st[k] === 'done' ? 'bg-[#34c77b]' : st[k] === 'skipped' ? 'bg-border [background:repeating-linear-gradient(90deg,var(--color-border)_0_6px,transparent_6px_10px)]' : 'bg-border')} />}
              {icon(st[k], i, st[k] === 'stopped' || st[k] === 'failed')}
            </span>
          ))}
        </span>
        {onShow && runStatus !== 'done' && <span className="ml-auto" />}
      </button>
      {open && <div className="border-t border-border px-5 pt-4 pb-5"><StepList flow={flow} st={st} at={at} icon={icon} note={note} /></div>}
    </Card>
  );

  // working: the loader card (reference: progress loader shot) with the vertical stepper (reference: options shot)
  return (
    <Card className="overflow-hidden rounded-[28px] border-0 shadow-[0_24px_60px_-30px_rgba(28,36,32,.45)]">
      <div className="bg-[#f3f5f4] px-7 pt-6 pb-9">
        <div className="flex items-baseline gap-3">
          <span className="text-[19px] font-medium text-[#56605b]">{heading}</span>
          <span className="font-mono text-[19px] text-[#a9b0ac]">{pct}%</span>
          <span className="ml-auto font-mono text-sm text-[#a9b0ac]">[ {tag} ]</span>
        </div>
        <div className="mt-5 h-3 overflow-hidden rounded-full bg-[#e1e6e3]">
          <div className="progress-glow h-full rounded-full transition-[width] duration-700" style={{ width: `${Math.max(5, pct)}%` }} />
        </div>
        <div key={tick} className="mt-3 text-sm text-[#7b847f] [animation:fadein_.5s_ease]">{words[tick % words.length]}
          {elapsed != null && <span className="ml-2 font-mono text-xs opacity-70">{Math.floor(elapsed / 60)}:{String(elapsed % 60).padStart(2, '0')}{agent ? ' · usually 5-10 min' : ' · usually about 1 min'}</span>}</div>
      </div>
      <div className="-mt-5 rounded-t-[28px] bg-card px-7 pt-6 pb-6">
        <StepList flow={flow} st={st} at={at} icon={icon} note={runStatus === 'queued' ? note : null} />
      </div>
    </Card>
  );
}

function StepList({ flow, st, at, icon, note }: { flow: Key[]; st: Record<string, State>; at: Record<string, string>; icon: (s: State, i: number, big?: boolean) => React.ReactNode; note?: string | null }) {
  return (
    <div className="px-1 pb-1">
      <ol className="relative !m-0 grid !list-none gap-3.5 !p-0">
        <span className="absolute top-4 bottom-4 left-[17px] w-px bg-border" />
        {flow.map((k, i) => {
          const s = st[k], m = STEP[k];
          return (
            <li key={k} className={cn('relative flex items-center gap-4', (s === 'pending' || s === 'skipped') && 'opacity-55')}>
              {icon(s, i, true)}
              <span className="min-w-0 flex-1">
                <span className={cn('block text-[15px] font-semibold leading-tight', s === 'running' && 'text-ink', s === 'skipped' && 'line-through decoration-1')}>{m.label}</span>
                <span className="block text-xs text-muted-foreground">{s === 'skipped' ? 'skipped: a parts file was given' : m.sub}</span>
              </span>
              <Badge variant={m.kind === 'agent' ? 'warning' : 'success'} className="!px-2 text-[10.5px]">{m.kind === 'agent' ? <><Bot className="size-3" />AI agent</> : <><Code2 className="size-3" />code</>}</Badge>
              <span className="w-16 text-right font-mono text-[11px] text-muted-foreground">{at[k] || ''}</span>
            </li>
          );
        })}
      </ol>
      {note && <p className="!mt-4 !mb-0 rounded-xl bg-secondary px-3 py-2 text-sm text-muted-foreground">{note}</p>}
    </div>
  );
}
