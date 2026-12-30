// Work centers (D-80, owner 30 Dec 2026): the workcenters each part of the latest costing goes through, as milestone steps, with
// how sure the assignment is. The routes come from the routing knowledge base (learned from the factory's SAP routings, uploaded on
// the Standards page): each part takes the workcenters most of the most alike products use; the accuracy shown is measured on whole
// products left out of the knowledge base.
import { useEffect, useMemo, useState } from 'react';
import { ChevronDown, Factory } from 'lucide-react';
import { api } from '../api';
import { fetchBlob, type StoredFile } from '../files';
import { Card } from '@/components/ui/card';
import { cn } from '@/lib/utils';

interface Step { code: string; desc: string | null; dept: string; machine: string | null; share: number }
interface Acc { parts: number; precision: number | null; recall: number | null; all_steps_right: number | null }
interface Row {
  id: string; name: string; asm: string | null; role: string; qty: number | null; mat: string | null; type?: string; steps: Step[];
  rare?: { code: string; desc: string | null; share: number }[]; confidence: 'high' | 'medium' | 'low' | 'none'; basis: string; references?: string[]; accuracy?: Acc | null;
}
interface WC { knowledge: { families?: number; parts?: number; customers?: number; accuracy?: Record<string, Acc> | null; departments?: string[]; step_share?: number }; parts: Row[] }

// one colour per department, in the order material moves through the factory
const DEPT_COLOR: Record<string, string> = {
  'Prep A': '#8a6d3b', Veneer: '#b07d2b', 'Prep B': '#a38a55', Proses: '#4a6fa5', Sanding: '#6b8f71', Assembly: '#7a5c99',
  'Final sanding': '#5d8169', Finishing: '#c0504d', Packing: '#6b6b6b',
};
const LEVEL: Record<string, string> = { high: 'bg-[#e3efe7] text-[#2f6b45]', medium: 'bg-[#f6ecd6] text-[#8a6417]', low: 'bg-[#f8e3e0] text-[#9b3b30]', none: 'bg-muted text-muted-foreground' };
const pct = (v: number | null | undefined) => (v == null ? '-' : `${Math.round(v * 100)}%`);

export function WorkCenters({ runId }: { runId?: number }) {
  const [d, setD] = useState<WC | null>(null);
  const [err, setErr] = useState('');
  const [filter, setFilter] = useState<'all' | 'high' | 'medium' | 'low' | 'none'>('all');
  const [open, setOpen] = useState<Record<string, boolean>>({});
  const [missing, setMissing] = useState('');
  useEffect(() => {
    if (!runId) return;
    setD(null); setErr(''); setMissing('');
    api<{ run: { summary: any }; outputs: StoredFile[] }>(`/runs/${runId}`).then(async (x) => {
      const f = x.outputs.find((o) => o.file_name === 'workcenter.json');
      if (!f) { setMissing(x.run.summary?.routing?.missing || x.run.summary?.routing?.error || 'This costing has no workcenter routes: cost it again once the routing knowledge base is uploaded.'); return; }
      setD(JSON.parse(await (await fetchBlob(f)).text()));
    }).catch((e) => setErr(e.message));
  }, [runId]);
  const rows = useMemo(() => (d?.parts || []).filter((r) => filter === 'all' || r.confidence === filter), [d, filter]);
  const counts = useMemo(() => (d?.parts || []).reduce((m, r) => ({ ...m, [r.confidence]: (m[r.confidence] || 0) + 1 }), {} as Record<string, number>), [d]);

  if (!runId) return <Card className="p-6 text-sm text-muted-foreground">No costing yet.</Card>;
  if (err) return <Card className="p-6 text-sm text-red-700">{err}</Card>;
  if (missing) return <Card className="p-6 text-sm text-muted-foreground">{missing}</Card>;
  if (!d) return <Card className="p-6 text-sm text-muted-foreground">Loading…</Card>;
  const acc = d.knowledge.accuracy || {};
  return (
    <div className="grid min-w-0 gap-4">
      <Card className="min-w-0 p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0">
            <div className="flex items-center gap-2 text-[15px] font-semibold"><Factory className="size-4" />Work centers per part</div>
            <p className="!mt-1 !mb-0 max-w-[60ch] text-xs text-muted-foreground">
              From the routing knowledge base ({d.knowledge.families ?? '?'} products, {d.knowledge.parts ?? '?'} routed components, SAP 2024-2025): each part takes the
              workcenters most of the most alike products use. A step shows the share of those products that use it. Not a time study: no run or setup times.
            </p>
          </div>
          <div className="grid shrink-0 grid-cols-3 gap-2 text-center text-xs">
            {(['high', 'medium', 'low'] as const).map((lv) => (
              <div key={lv} className="rounded-lg border px-3 py-2">
                <div className={cn('mx-auto mb-1 w-fit rounded px-1.5 text-[11px] font-semibold', LEVEL[lv])}>{lv}</div>
                <div className="text-[18px] font-bold">{counts[lv] || 0}</div>
                <div className="text-muted-foreground" title="measured on whole products left out of the knowledge base">{pct(acc[lv]?.precision)} of steps right</div>
              </div>
            ))}
          </div>
        </div>
        <div className="mt-3 flex flex-wrap items-center gap-3 text-[11px] text-muted-foreground">
          {(d.knowledge.departments || Object.keys(DEPT_COLOR)).map((dp) => (
            <span key={dp} className="flex items-center gap-1"><span className="inline-block size-2.5 rounded-full" style={{ background: DEPT_COLOR[dp] || '#999' }} />{dp}</span>))}
          <span className="ml-auto flex gap-1">
            {(['all', 'high', 'medium', 'low', 'none'] as const).map((f) => (
              <button data-shell key={f} onClick={() => setFilter(f)} className={cn('rounded-full px-2.5 py-0.5', filter === f ? 'bg-ink text-white' : 'hover:text-foreground')}>
                {f}{f !== 'all' ? ` ${counts[f] || 0}` : ''}</button>))}
          </span>
        </div>
      </Card>
      <Card className="min-w-0 divide-y overflow-hidden p-0">
        {rows.map((r) => (
          <div key={r.id} className="px-4 py-3">
            <button data-shell className="flex w-full min-w-0 items-center gap-2 text-left" onClick={() => setOpen({ ...open, [r.id]: !open[r.id] })}>
              <ChevronDown className={cn('size-4 shrink-0 transition-transform', open[r.id] ? '' : '-rotate-90')} />
              <span className="truncate text-sm font-semibold">{r.name}</span>
              <span className="shrink-0 text-xs text-muted-foreground">{r.role === 'assembly' ? 'assembly' : `×${r.qty ?? '?'} · ${r.mat ?? ''}`}</span>
              <span className="shrink-0 text-xs text-muted-foreground">· {r.steps.length} workcenter{r.steps.length === 1 ? '' : 's'}</span>
              <span className={cn('ml-auto shrink-0 rounded px-1.5 text-[11px] font-semibold', LEVEL[r.confidence])}
                title={r.accuracy ? `Measured on products left out: ${pct(r.accuracy.precision)} of predicted steps right, ${pct(r.accuracy.recall)} of real steps found` : ''}>
                {r.confidence}{r.accuracy?.precision != null ? ` · ${pct(r.accuracy.precision)}` : ''}</span>
            </button>
            {/* the route as milestones: a dot per workcenter in department colour, joined by a line, in factory order */}
            {r.steps.length > 0 && (
              <div className="mt-2 overflow-x-auto pb-1">
                <ol className="flex min-w-max items-start">
                  {r.steps.map((s, i) => (
                    <li key={s.code + i} className="relative flex w-[118px] flex-col items-center text-center">
                      {i > 0 && <span className="absolute left-0 right-1/2 top-[7px] h-[2px] bg-border" />}
                      {i < r.steps.length - 1 && <span className="absolute left-1/2 right-0 top-[7px] h-[2px] bg-border" />}
                      <span className="relative z-10 size-4 rounded-full border-2 border-background" style={{ background: DEPT_COLOR[s.dept] || '#999', opacity: 0.45 + 0.55 * s.share }} title={`${s.code} · ${s.dept}`} />
                      <span className="mt-1 line-clamp-2 px-1 text-[11px] font-medium leading-tight">{s.desc || s.code}</span>
                      <span className="line-clamp-1 px-1 text-[10px] text-muted-foreground">{s.machine && s.machine !== '?' ? s.machine : s.dept}</span>
                      <span className="text-[10px] text-muted-foreground">{pct(s.share)}</span>
                    </li>
                  ))}
                </ol>
              </div>
            )}
            {open[r.id] && (
              <div className="mt-2 grid gap-1 rounded-md bg-muted/40 p-3 text-xs">
                <div>{r.basis}</div>
                {!!r.references?.length && <div className="text-muted-foreground">Most alike products: {r.references.slice(0, 5).join(' · ')}</div>}
                {!!r.rare?.length && <div className="text-muted-foreground">Used by fewer than half of them (not shown above): {r.rare.map((x) => `${x.desc || x.code} ${pct(x.share)}`).join(' · ')}</div>}
                {r.accuracy && <div className="text-muted-foreground">Accuracy at this confidence, on products left out of the knowledge base: {pct(r.accuracy.precision)} of predicted steps right, {pct(r.accuracy.recall)} of the real steps found, the whole route right {pct(r.accuracy.all_steps_right)}.</div>}
              </div>
            )}
          </div>
        ))}
        {!rows.length && <div className="p-4 text-sm text-muted-foreground">No part at this confidence.</div>}
      </Card>
    </div>
  );
}
