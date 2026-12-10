// Studio home (reference design 9 Dec 2026: icon sidebar, white rounded cards, sage accent; shadcn/ui components).
// Drop the drawing and the costing starts at once: no name, code or buyer to type (named after the drawing).
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Bot, Cpu, FileUp, ShieldCheck, Sparkles, Target } from 'lucide-react';
import { api, type Me } from '../api';
import { detect, KIND_LABEL, plan, type Dropped } from '../detect';
import { uploadFile } from '../files';
import { STATUS_TEXT } from './Run';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Checkbox } from '@/components/ui/checkbox';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { DataTable } from '@/components/ui/data-table';
import { cn } from '@/lib/utils';

interface Supplier { code: string | null; name: string }
interface Preview { name: string; buyer: string | null; buyer_table: string | null; price_book: string | null; buyer_tables: string[]; price_books: string[]; suppliers: Supplier[] }
interface Recent { product_id: number; code: string; run_id: number | null; status: string | null; blocked_reason: string | null; created_at: string | null; selling: number | null; product_created: string; vs_drawing: number | null; rnd_sizing: boolean }
interface Spend { cost_usd: number; tokens: number; calls: number; all_time: { cost_usd: number; tokens: number } }

export const STATUS_BADGE: Record<string, 'success' | 'warning' | 'danger' | 'info' | 'secondary'> = { done: 'success', blocked: 'warning', failed: 'danger', queued: 'info', running: 'info', paused: 'secondary' };

// The engine's flow (owner's diagram, D-20): code steps in sage, Claude steps in amber. step: how far a run is.
const STEPS: [string, string, string, 'code' | 'agent'][] = [
  ['extract', 'Extract', 'lines, dimensions and texts from the DWG', 'code'],
  ['readers', 'Reader agents', 'one per sheet; every fact quotes the drawing', 'agent'],
  ['planner', 'Planner agent', 'views, size and key numbers, tied to dimensions', 'agent'],
  ['draft', 'Drafter agent', 'the first breakdown, patterned on known products', 'agent'],
  ['resolve', 'Redraw & reconcile', 'the draft drawn over the DWG; drawing compared with drawing', 'code'],
  ['rebreak', 'Re-breakdown', "the drafter revises with every mismatch; then R&D's rules (switchable)", 'agent'],
  ['cost', 'Costing', 'price book, MBF recalculated in LibreOffice', 'code'],
];
export function Flow({ step, compact }: { step?: 'queued' | 'running' | 'done' | 'idle'; compact?: boolean }) {
  return (
    <ol className={cn('!m-0 grid !list-none gap-2.5 !p-0', compact && 'sm:grid-cols-3 lg:grid-cols-6')}>
      {STEPS.map(([k, t, d, kind], i) => {
        const state = !step || step === 'idle' ? '' : step === 'done' ? 'done' : step === 'queued' ? (i === 0 ? 'now' : '') : 'now';
        return (
          <li key={k} className={cn('flex items-start gap-3 rounded-xl px-1 py-0.5', state === 'now' && 'animate-pulse')}>
            <span className={cn('mt-0.5 h-9 w-1 shrink-0 rounded-full', kind === 'agent' ? 'bg-[#d9a441]' : 'bg-sage-2', state === '' && step && step !== 'idle' && 'opacity-30')} />
            <span className="min-w-0">
              <span className="flex items-center gap-2 text-[13.5px] font-semibold">{t}
                <Badge variant={kind === 'agent' ? 'warning' : 'success'} className="!px-1.5 !py-0 text-[10px]">{kind === 'agent' ? 'AI agent' : 'code'}</Badge></span>
              <span className="block text-xs text-muted-foreground">{d}</span>
            </span>
          </li>
        );
      })}
    </ol>
  );
}

// a small on/off switch (no extra library): the owner's R&D sizing rules toggle
export function Switch({ checked, onChange, disabled }: { checked: boolean; onChange: (v: boolean) => void; disabled?: boolean }) {
  return (
    <button type="button" data-shell role="switch" aria-checked={checked} disabled={disabled} onClick={(e) => { e.preventDefault(); onChange(!checked); }}
      className={cn('relative mt-0.5 inline-flex h-6 w-11 shrink-0 items-center rounded-full !p-0 transition-colors disabled:opacity-50', checked ? '!bg-primary' : '!bg-[#cfd6d1]')}>
      <span className={cn('inline-block size-5 rounded-full bg-white shadow transition-transform', checked ? 'translate-x-[22px]' : 'translate-x-[2px]')} />
    </button>
  );
}

function Bars({ values }: { values: number[] }) {
  const max = Math.max(...values, 1);
  return (
    <div className="flex h-10 items-end gap-1.5">
      {values.map((v, i) => <span key={i} className="w-2 rounded-full bg-sage-2" style={{ height: `${Math.max(12, (v / max) * 100)}%`, opacity: 0.45 + (0.55 * (i + 1)) / values.length }} />)}
    </div>
  );
}

const Wave = ({ light }: { light?: boolean }) => (
  <svg viewBox="0 0 90 36" className="h-9 w-24" fill="none"><path d="M2 30 C 16 30, 18 6, 32 8 S 46 30, 58 24 S 74 4, 88 6" stroke={light ? 'rgba(255,255,255,.85)' : '#8fa99a'} strokeWidth="2.4" strokeLinecap="round" /></svg>
);

function Stat({ label, value, sub, icon, side, tone }: { label: string; value: string; sub?: string; icon?: React.ReactNode; side?: React.ReactNode; tone?: 'sage' }) {
  return (
    <Card className={cn('flex items-center gap-4 p-5', tone === 'sage' && 'border-transparent bg-gradient-to-br from-[#87a493] to-[#5d8169] text-white')}>
      {icon && <span className="grid size-12 shrink-0 place-items-center rounded-full bg-accent text-accent-foreground">{icon}</span>}
      <div className="min-w-0 flex-1">
        <div className={cn('text-[13px]', tone === 'sage' ? 'text-white/85' : 'text-muted-foreground')}>{label}</div>
        <div className="truncate text-[22px] font-bold tracking-tight">{value}</div>
        {sub && <div className={cn('truncate text-xs', tone === 'sage' ? 'text-white/75' : 'text-muted-foreground')}>{sub}</div>}
      </div>
      {side}
    </Card>
  );
}

export function StudioHome({ me }: { me: Me }) {
  const nav = useNavigate();
  const input = useRef<HTMLInputElement>(null);
  const [files, setFiles] = useState<Dropped[]>([]);
  const [over, setOver] = useState(false);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [useLlm, setUseLlm] = useState(true);
  const [recent, setRecent] = useState<Recent[]>([]);
  const [spend, setSpend] = useState<Spend | null>(null);
  const [pv, setPv] = useState<Preview | null>(null);
  const [bt, setBt] = useState('none');
  const [pb, setPb] = useState('none');
  const [sup, setSup] = useState('none');
  const [rndSizing, setRndSizing] = useState(true);   // the owner's switch: R&D's sizing rules, or the sizes as read from the drawing
  const [compares, setCompares] = useState<{ part_score: number | null; status: string }[]>([]);
  const dwgName = files.find((f) => f.kind === 'dwg')?.file.name;
  useEffect(() => {          // the name and buyer the studio will use, shown before starting
    if (!dwgName) { setPv(null); return; }
    api<Preview>('/studio/preview', { method: 'POST', body: { file_name: dwgName } })
      .then((x) => { setPv(x); setBt(x.buyer_table || 'none'); setPb(x.price_book || 'none'); }).catch(() => setPv(null));
  }, [dwgName]);
  const canRun = me.permissions.includes('runs.start');

  useEffect(() => {
    api<{ costings: Recent[] }>('/studio/recent').then((d) => setRecent(d.costings)).catch(() => {});
    api<{ compares: { part_score: number | null; status: string }[] }>('/compare').then((d) => setCompares(d.compares)).catch(() => {});
    if (me.permissions.includes('admin.view')) api<{ claude: Spend }>('/admin/overview').then((d) => setSpend(d.claude)).catch(() => {});
  }, [me]);

  const add = useCallback(async (list: FileList | null) => {
    if (!list) return;
    const found = await Promise.all([...list].map(detect));
    setFiles((cur) => {
      const merged = [...cur];
      for (const f of found) {
        const i = merged.findIndex((x) => x.kind === f.kind && f.kind !== 'skip');
        if (i >= 0) merged[i] = f; else merged.push(f);          // a second file of the same kind replaces the first
      }
      return merged;
    });
  }, []);

  const p = plan(files, useLlm);
  const start = async () => {
    setError('');
    try {
      const dwg = files.find((f) => f.kind === 'dwg')!;
      setBusy('Creating the costing…');
      const { product } = await api<{ product: { id: number } }>('/studio/start', { method: 'POST', body: { file_name: dwg.file.name, buyer_table: bt, price_book: pb, supplier: sup, rnd_sizing: rndSizing } });
      for (const f of files.filter((x) => x.kind !== 'skip')) {
        await uploadFile(product.id, f.kind, f.file, (share) => setBusy(`Uploading ${f.file.name} ${Math.round(share * 100)}%`));
      }
      setBusy('Starting the engine…');
      const { run } = await api<{ run: { id: number } }>(`/products/${product.id}/runs`, { method: 'POST', body: { until: p.until, use_llm: useLlm } });
      nav(`/studio/${run.id}`);
    } catch (e) { setError((e as Error).message); setBusy(''); }
  };

  const stats = useMemo(() => {
    const month = new Date(); month.setDate(1); month.setHours(0, 0, 0, 0);
    const thisMonth = recent.filter((r) => r.created_at && new Date(r.created_at) >= month).length;
    const done = recent.filter((r) => r.status === 'done' && r.selling != null);
    const active = recent.filter((r) => r.status === 'queued' || r.status === 'running').length;
    const needs = recent.filter((r) => r.status === 'blocked').length;
    // accuracy (owner, 10 Dec 2026): vs drawing from the drawing itself; vs R&D from the comparisons with uploaded manual costings
    const withD = recent.filter((r) => r.vs_drawing != null);
    const vsD = withD.slice(0, 10);
    const cmp = compares.filter((c) => c.part_score != null).slice(0, 10);
    return { thisMonth, active, needs, vsDrawing: vsD.length ? Math.round(vsD.reduce((n, r) => n + r.vs_drawing!, 0) / vsD.length) : null, nD: vsD.length,
             vsRnd: cmp.length ? Math.round((100 * cmp.reduce((n, c) => n + c.part_score!, 0)) / cmp.length) : null, nR: cmp.length,
             bars: withD.slice(0, 6).map((r) => r.vs_drawing!).reverse(), last: done[0] };
  }, [recent, compares]);

  return (
    <div className="grid gap-5">
      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Costings this month" value={String(stats.thisMonth)} sub={`${recent.length} in the library`} />
        <Card className="flex items-center gap-4 p-5">
          <span className="grid size-12 shrink-0 place-items-center rounded-full bg-accent text-accent-foreground"><Target className="size-5" /></span>
          <div className="grid min-w-0 flex-1 grid-cols-2 gap-3">
            <div className="min-w-0" title={`average of the last ${stats.nD} costings with a drawing check`}><div className="text-[13px] text-muted-foreground">vs drawing</div>
              <div className="text-[22px] font-bold tracking-tight">{stats.vsDrawing != null ? `${stats.vsDrawing} %` : '-'}</div><div className="truncate text-xs text-muted-foreground">last {stats.nD}</div></div>
            <div className="min-w-0" title={`average part agreement of the last ${stats.nR} comparisons with R&D's Excel`}><div className="text-[13px] text-muted-foreground">vs R&amp;D</div>
              <div className="text-[22px] font-bold tracking-tight">{stats.vsRnd != null ? `${stats.vsRnd} %` : '-'}</div><div className="truncate text-xs text-muted-foreground">{stats.nR} comparison{stats.nR === 1 ? '' : 's'}</div></div>
          </div>
        </Card>
        {spend ? <Stat label="AI spend, 30 days" value={`$${spend.cost_usd.toFixed(2)}`} sub={`${spend.tokens.toLocaleString()} tokens · $${spend.all_time.cost_usd.toFixed(2)} since start`} icon={<Bot className="size-5" />} />
               : <Stat label="Needs a person" value={String(stats.needs)} sub="blocked costings" icon={<Bot className="size-5" />} />}
        <Stat tone="sage" label="Engine" value={stats.active ? `${stats.active} working` : 'Ready'} sub={stats.needs ? `${stats.needs} waiting for a person` : 'GitHub Actions worker'} side={<Wave light />} />
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader className="flex-row items-center justify-between">
            <div><CardTitle>New costing</CardTitle><CardDescription>Drop the buyer drawing. Nothing to type: the costing is named after the file.</CardDescription></div>
            <Badge variant="success">DWG → breakdown → MBF</Badge>
          </CardHeader>
          <CardContent className="grid gap-4">
            {canRun ? (
              <>
                <div onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
                  onDrop={(e) => { e.preventDefault(); setOver(false); add(e.dataTransfer.files); }}
                  className={cn('grid place-items-center gap-2 rounded-2xl border-2 border-dashed border-[#c9d6cd] bg-[#f6f8f6] px-6 py-8 text-center transition-colors', over && 'border-primary bg-accent')}>
                  <span className="grid size-12 place-items-center rounded-full bg-card text-primary shadow-sm"><FileUp className="size-5" /></span>
                  <div className="text-[15px] font-semibold">Drop the buyer DWG here</div>
                  <div className="text-xs text-muted-foreground">.dwg, plus the engine's parts and views .json files if you have them</div>
                  <div className="mt-1 flex gap-2">
                    <Button variant="outline" onClick={() => input.current?.click()} disabled={!!busy}>Choose files</Button>
                    {files.length > 0 && <Button onClick={start} disabled={!p.ok || !!busy}><Sparkles />Start costing</Button>}
                    {files.length > 0 && !busy && <Button variant="ghost" onClick={() => setFiles([])}>Clear</Button>}
                  </div>
                  <input ref={input} type="file" multiple accept=".dwg,.json" hidden onChange={(e) => { add(e.target.files); e.target.value = ''; }} />
                </div>
                <label className="!flex !cursor-pointer items-start gap-3 rounded-xl bg-secondary p-3 !text-sm !text-foreground">
                  <Checkbox checked={useLlm} onCheckedChange={(v) => setUseLlm(v === true)} className="mt-0.5" />
                  <span><b>Use the AI agents</b>: draft the breakdown from the drawing alone (or answer open items when you add a parts file). Tokens and USD are shown on the result.</span>
                </label>
                {files.length > 0 && <p className={cn('!m-0 text-sm', p.ok ? 'text-muted-foreground' : 'text-destructive')}>{busy || p.text}</p>}
                {pv && (
                  <div className="grid gap-3 sm:grid-cols-3 [&>*]:min-w-0">
                    <div className="grid gap-1 text-xs text-muted-foreground sm:col-span-3">Named<span className="truncate text-sm font-medium text-foreground">{pv.name}</span>
                      <span>{pv.buyer ? `${pv.buyer} detected from the file name` : 'no buyer found in the file name'}</span></div>
                    <div className="grid gap-1 text-xs text-muted-foreground">Buyer table
                      <Select value={bt} onValueChange={setBt}><SelectTrigger className="w-full min-w-0 [&>span]:truncate"><SelectValue /></SelectTrigger>
                        <SelectContent><SelectItem value="none">none (Tier 2 rules only flag)</SelectItem>{pv.buyer_tables.map((t) => <SelectItem key={t} value={t}>{t}</SelectItem>)}</SelectContent></Select></div>
                    <div className="grid gap-1 text-xs text-muted-foreground">Price book
                      <Select value={pb} onValueChange={setPb}><SelectTrigger className="w-full min-w-0 [&>span]:truncate"><SelectValue /></SelectTrigger>
                        <SelectContent><SelectItem value="none">the form's own month</SelectItem>{pv.price_books.map((t) => <SelectItem key={t} value={t}>{t}</SelectItem>)}</SelectContent></Select></div>
                    <div className="grid min-w-0 gap-1 text-xs text-muted-foreground">Supplier
                      <Select value={sup} onValueChange={setSup}><SelectTrigger className="w-full min-w-0 [&>span]:truncate"><SelectValue /></SelectTrigger>
                        <SelectContent><SelectItem value="none">None</SelectItem>
                          {(pv.suppliers || []).map((x) => <SelectItem key={x.code || x.name} value={x.code || x.name}>{x.code ? `${x.code} · ${x.name}` : x.name}</SelectItem>)}</SelectContent></Select>
                      {!(pv.suppliers || []).length && <span>No supplier list yet: upload the supplier master data on the Standards page.</span>}</div>
                    <label className="!flex !cursor-pointer items-start gap-3 rounded-xl border border-border p-3 !text-sm !text-foreground sm:col-span-3">
                      <Switch checked={rndSizing} onChange={setRndSizing} />
                      <span><b>R&amp;D sizing rules</b> {rndSizing ? 'on' : 'off'}<br /><span className="text-xs text-muted-foreground">{rndSizing
                        ? "R&D's rules and buyer habits may resize parts (spares, strips, drawer box). Switch off to cost the sizes exactly as read from the drawing."
                        : 'Sizes stay as read from the drawing; the rules only flag what they would change.'}</span></span>
                    </label>
                  </div>
                )}
                {files.length > 0 && (
                  <div className="grid gap-1.5">
                    {files.map((f, i) => (
                      <div key={i} className="flex items-center gap-3 rounded-xl border border-border px-3 py-2 text-sm">
                        <span className="min-w-0 flex-1 truncate">{f.file.name}</span><span className="text-xs text-muted-foreground">{f.why}</span>
                        <Badge variant={f.kind === 'skip' ? 'secondary' : 'success'}>{KIND_LABEL[f.kind]}</Badge>
                      </div>
                    ))}
                  </div>
                )}
                {error && <p className="!m-0 text-sm text-destructive">{error}</p>}
              </>
            ) : <p className="text-sm text-muted-foreground">Your role can view costings but not start them.</p>}
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>How a costing is made</CardTitle><CardDescription>Code measures and checks; AI agents read, plan, draft and reconcile.</CardDescription></CardHeader>
          <CardContent><Flow /></CardContent>
        </Card>
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader><CardTitle>Recent costings</CardTitle></CardHeader>
          <CardContent className="pt-0">
            <DataTable rows={recent} rowKey={(r) => r.product_id} initialSort={{ key: 'when', dir: 'desc' }} maxHeight={460} filterPlaceholder="Filter drawings"
              onRowClick={(r) => nav(r.run_id ? `/studio/${r.run_id}` : `/products/${r.product_id}`)} empty="No costings yet. Drop a drawing above." cols={[
                { key: 'code', header: 'Drawing', sort: (r) => r.code, cell: (r) => <span className="block max-w-[280px] truncate font-medium">{r.code}</span> },
                { key: 'status', header: 'Status', sort: (r) => (r.status ? STATUS_TEXT[r.status] || r.status : 'no run yet'),
                  cell: (r) => (r.status ? <Badge variant={STATUS_BADGE[r.status] || 'secondary'}>{STATUS_TEXT[r.status] || r.status}</Badge> : <span className="text-muted-foreground">no run yet</span>) },
                { key: 'vsd', header: 'vs drawing', align: 'right', sort: (r) => r.vs_drawing, text: () => '',
                  cell: (r) => <span className="font-mono">{r.vs_drawing != null ? `${Math.round(r.vs_drawing)} %` : ''}{r.rnd_sizing === false ? <span className="ml-1 whitespace-nowrap text-[10px] text-muted-foreground" title="R&amp;D sizing rules off">drawn</span> : null}</span> },
                { key: 'selling', header: 'Selling price', align: 'right', sort: (r) => r.selling, text: () => '', cell: (r) => <span className="font-mono">{r.selling != null ? `$${r.selling.toFixed(2)}` : ''}</span> },
                { key: 'when', header: 'When', sort: (r) => r.created_at || r.product_created, text: () => '', cell: (r) => <span className="whitespace-nowrap text-muted-foreground">{new Date(r.created_at || r.product_created).toLocaleString()}</span> },
              ]} />
          </CardContent>
        </Card>

        <Card className="flex flex-col items-center justify-center gap-3 p-6 text-center">
          <span className="grid size-16 place-items-center rounded-full bg-accent text-primary"><ShieldCheck className="size-8" strokeWidth={1.5} /></span>
          <div className="text-lg font-bold">Checked, not trusted</div>
          <p className="!m-0 max-w-[260px] text-sm text-muted-foreground">Every costing is a draft for R&amp;D. Compare it with a manual costing to see where the engine went wrong, and accept or edit the AI agents' drafts.</p>
          <Button asChild variant="default"><Link to="/compare" className="!text-white"><Cpu />Compare with manual costings</Link></Button>
        </Card>
      </div>
    </div>
  );
}
