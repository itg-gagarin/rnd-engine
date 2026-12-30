// One page per product (S3, owner 16 Dec 2026: "so many pages for one product ... can we just have 1 page for each product with a
// dashboard"). A top bar switches between:
//   Dashboard        the numbers that were on the Costing studio result page, for the latest costing, and every run
//   Costing          the breakdown, the redraw and the costing of one run (the former /studio/:id page)
//   Compare with R&D upload R&D's costing and see where the engine differs (the former Compare pages)
//   Runs & files     the product's details, input files and runs
// The tab, the run and the comparison are in the address (?tab=costing&run=31), so a link opens the same view.
import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { FileUp, LayoutDashboard, Calculator, GitCompareArrows, FolderOpen, Factory } from 'lucide-react';
import { api, type Me } from '../api';
import { uploadFile } from '../files';
import { cn } from '@/lib/utils';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { DataTable } from '@/components/ui/data-table';
import { fmtSecs } from '@/components/RunProgress';
import { STATUS_TEXT } from './Run';
import { Studio } from './Studio';
import { Compare } from './Compare';
import { Product } from './Product';
import { WorkCenters } from './WorkCenters';

interface R {
  id: number; kind: 'cost' | 'compare'; status: string; created_at: string; use_llm: boolean; source_run_id: number | null; blocked_reason: string | null; started_by: string | null;
  selling: number | null; dm: number | null; vs_drawing: number | null; lines_explained: number | null; ai_usd: number | null; secs?: number | null;
  breakdown: number | null; sizing: number | null; part: number | null; price_diff_pct: number | null;
}
interface O { product: { id: number; code: string; name: string }; runs: R[] }

const TABS = [
  ['dashboard', 'Dashboard', LayoutDashboard], ['costing', 'Costing', Calculator], ['compare', 'Compare with R&D', GitCompareArrows], ['workcenter', 'Work centers', Factory], ['runs', 'Runs & files', FolderOpen],
] as const;
type Tab = (typeof TABS)[number][0];
const money = (v: number | null | undefined) => (v == null ? '-' : `$${Number(v).toFixed(2)}`);
const pct = (v: number | null | undefined) => (v == null ? '-' : `${Math.round(Number(v))} %`);

export function ProductHub({ me }: { me: Me }) {
  const { id } = useParams();
  const pid = Number(id);
  const [q, setQ] = useSearchParams();
  const tab = (TABS.find((t) => t[0] === q.get('tab'))?.[0] || 'dashboard') as Tab;
  const [o, setO] = useState<O | null>(null);
  const [error, setError] = useState('');
  const load = useCallback(() => api<O>(`/products/${pid}/overview`).then(setO).catch((e) => setError(e.message)), [pid]);
  useEffect(() => { load(); }, [load, q]);
  const go = (t: Tab, extra: Record<string, string> = {}) => setQ({ tab: t, ...extra });

  if (!o) return <section style={{ padding: '2rem' }}>{error ? <p className="error">{error}</p> : <p className="muted">Loading…</p>}</section>;
  const costs = o.runs.filter((r) => r.kind === 'cost');
  const compares = o.runs.filter((r) => r.kind === 'compare');
  const latest = costs.find((r) => r.status === 'done') || costs[0];
  const runId = Number(q.get('run')) || latest?.id;
  const cmpId = Number(q.get('cmp')) || undefined;

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center gap-3">
        <div className="min-w-0"><div className="text-xs text-muted-foreground"><Link to="/">Costing studio</Link> / product</div>
          <h2 className="!m-0 truncate text-[20px] font-bold">{o.product.code}{o.product.name !== o.product.code ? <span className="font-normal text-muted-foreground"> · {o.product.name}</span> : null}</h2></div>
        <nav className="ml-auto flex flex-wrap gap-1 rounded-full bg-card p-1 shadow-[0_1px_2px_rgba(28,36,32,.05)]" aria-label="Product views">
          {TABS.map(([k, label, Icon]) => (
            <button data-shell key={k} onClick={() => go(k)} aria-current={tab === k ? 'page' : undefined}
              className={cn('flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-sm', tab === k ? 'bg-ink text-white' : 'text-muted-foreground hover:text-foreground')}>
              <Icon className="size-4" />{label}</button>
          ))}
        </nav>
      </div>

      {tab === 'dashboard' && <Dashboard costs={costs} compares={compares} latest={latest} open={(r) => go('costing', { run: String(r) })} openCmp={(c) => go('compare', { cmp: String(c) })} />}
      {tab === 'costing' && (runId ? <Studio key={runId} me={me} runId={runId} /> : <Card className="p-6 text-sm text-muted-foreground">No costing yet: drop the drawing on the Costing studio page.</Card>)}
      {tab === 'compare' && <CompareTab me={me} pid={pid} costs={costs} compares={compares} cmpId={cmpId} open={(c) => go('compare', { cmp: String(c) })} reload={load} />}
      {tab === 'workcenter' && <WorkCenters runId={runId} />}
      {tab === 'runs' && <Product me={me} pid={pid} embedded />}
    </div>
  );
}

function Stat({ label, value, sub, accent }: { label: string; value: string; sub?: string; accent?: boolean }) {
  return (
    <Card className={cn('p-5', accent && 'bg-gradient-to-br from-[#6f9a78] to-[#4c7a58] text-white')}>
      <div className={cn('text-[13px]', accent ? 'text-white/80' : 'text-muted-foreground')}>{label}</div>
      <div className="text-[24px] font-bold tracking-tight">{value}</div>
      {sub && <div className={cn('text-xs', accent ? 'text-white/75' : 'text-muted-foreground')}>{sub}</div>}
    </Card>
  );
}

function Dashboard({ costs, compares, latest, open, openCmp }: { costs: R[]; compares: R[]; latest?: R; open: (run: number) => void; openCmp: (c: number) => void }) {
  const cmp = compares.find((c) => c.status === 'done' && c.part != null);
  const ai = costs.reduce((n, r) => n + (r.ai_usd || 0), 0);
  return (
    <div className="grid gap-4">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        <Stat label="Latest costing" value={latest ? `Run ${latest.id}` : '-'} sub={latest ? `${STATUS_TEXT[latest.status] || latest.status} · ${new Date(latest.created_at).toLocaleDateString()}` : 'none yet'} />
        <Stat label="Direct material" value={money(latest?.dm)} sub="per piece" />
        <Stat label="vs drawing" value={pct(latest?.vs_drawing)} sub={latest?.lines_explained != null ? `${Math.round(latest.lines_explained)} % of drawn lines explained` : undefined} />
        <Stat label="vs R&D" value={pct(cmp?.part)} sub={cmp ? `price ${cmp.price_diff_pct != null ? `${cmp.price_diff_pct > 0 ? '+' : ''}${cmp.price_diff_pct} %` : 'not readable'} · comparison ${cmp.id}` : 'no R&D sheet compared yet'} />
        <Stat accent label="Factory selling price" value={money(latest?.selling)} sub={`USD per piece · AI spent ${money(ai)} in ${costs.length} costing${costs.length === 1 ? '' : 's'}`} />
      </div>
      <Card className="p-5">
        <div className="mb-3"><div className="text-[15px] font-semibold">Costings</div>
          <div className="text-xs text-muted-foreground">Every costing of this product; open one to see its breakdown and redraw.</div></div>
        <DataTable rows={costs} rowKey={(r) => r.id} initialSort={{ key: 'run', dir: 'desc' }} maxHeight={420} onRowClick={(r) => open(r.id)} filterPlaceholder="Filter costings"
          empty="No costing yet." cols={[
            { key: 'run', header: 'Costing', sort: (r) => r.id, text: (r) => `Run ${r.id}`, cell: (r) => <b>Run {r.id}</b> },
            { key: 'status', header: 'Status', sort: (r) => STATUS_TEXT[r.status] || r.status, cell: (r) => <span className={`pill ${r.status}`} title={r.blocked_reason || ''}>{STATUS_TEXT[r.status] || r.status}</span> },
            { key: 'sell', header: 'Selling', align: 'right', sort: (r) => r.selling, text: () => '', cell: (r) => <span className="font-mono">{money(r.selling)}</span> },
            { key: 'vsd', header: 'vs drawing', align: 'right', sort: (r) => r.vs_drawing, text: () => '', cell: (r) => <span className="font-mono">{pct(r.vs_drawing)}</span> },
            { key: 'ai', header: 'AI spent', align: 'right', sort: (r) => r.ai_usd, text: () => '', cell: (r) => <span className="font-mono">{r.ai_usd != null ? money(r.ai_usd) : ''}</span> },
            { key: 'took', header: 'Took', align: 'right', sort: (r) => r.secs ?? null, text: () => '', cell: (r) => <span className="font-mono">{r.secs != null ? fmtSecs(r.secs) : ''}</span> },
            { key: 'when', header: 'When', sort: (r) => r.created_at, text: (r) => r.started_by || '', cell: (r) => <span className="whitespace-nowrap text-xs text-muted-foreground">{new Date(r.created_at).toLocaleString()}{r.started_by ? ` · ${r.started_by}` : ''}</span> },
          ]} />
      </Card>
      {!!compares.length && <Card className="p-5">
        <div className="mb-3"><div className="text-[15px] font-semibold">Comparisons with R&amp;D</div>
          <div className="text-xs text-muted-foreground">Each one compares a costing with R&amp;D's own workbook.</div></div>
        <DataTable rows={compares} rowKey={(r) => r.id} initialSort={{ key: 'run', dir: 'desc' }} maxHeight={300} onRowClick={(r) => openCmp(r.id)} empty="" cols={[
          { key: 'run', header: 'Comparison with R&D', sort: (r) => r.id, text: (r) => `Comparison ${r.id}`, cell: (r) => <b>Comparison {r.id} <span className="font-normal text-muted-foreground">of run {r.source_run_id}</span></b> },
          { key: 'part', header: 'Parts match', align: 'right', sort: (r) => r.part, text: () => '', cell: (r) => <span className="font-mono">{pct(r.part)}</span> },
          { key: 'found', header: 'R&D lines found', align: 'right', sort: (r) => r.breakdown, text: () => '', cell: (r) => <span className="font-mono">{pct(r.breakdown)}</span> },
          { key: 'price', header: 'Price vs R&D', align: 'right', sort: (r) => r.price_diff_pct, text: () => '', cell: (r) => <span className="font-mono">{r.price_diff_pct != null ? `${r.price_diff_pct > 0 ? '+' : ''}${r.price_diff_pct} %` : '-'}</span> },
          { key: 'when', header: 'When', sort: (r) => r.created_at, text: () => '', cell: (r) => <span className="whitespace-nowrap text-xs text-muted-foreground">{new Date(r.created_at).toLocaleString()}</span> },
        ]} />
      </Card>}
    </div>
  );
}

function CompareTab({ me, pid, costs, compares, cmpId, open, reload }: { me: Me; pid: number; costs: R[]; compares: R[]; cmpId?: number; open: (c: number) => void; reload: () => void }) {
  const done = costs.filter((r) => r.status === 'done');
  const [src, setSrc] = useState<number | undefined>(done[0]?.id);
  const [sheet, setSheet] = useState('');
  const [busy, setBusy] = useState(''); const [error, setError] = useState('');
  const input = useRef<HTMLInputElement>(null);
  const nav = useNavigate();
  const can = me.permissions.includes('rnd.upload');
  const shown = cmpId || compares[0]?.id;
  const send = async (f: File | undefined) => {
    if (!f || !src) return;
    setError(''); setBusy(`Uploading ${f.name}…`);
    try {
      const up = await uploadFile(pid, 'rnd_workbook', f, (s) => setBusy(`Uploading ${f.name} ${Math.round(s * 100)}%`));
      setBusy('Starting the comparison…');
      const r = await api<{ run: { id: number } }>(`/runs/${src}/compare`, { method: 'POST', body: { file_id: up.file.id, sheet: sheet || undefined } });
      reload(); nav(`/products/${pid}?tab=compare&cmp=${r.run.id}`);
    } catch (e) { setError((e as Error).message); } finally { setBusy(''); }
  };
  return (
    <div className="grid gap-4">
      <Card className="flex flex-wrap items-end gap-3 p-4">
        <div className="grid gap-1 text-xs text-muted-foreground">Compare costing
          <select className="h-9 rounded-md border border-border bg-card px-2 text-sm text-foreground" value={src ?? ''} onChange={(e) => setSrc(Number(e.target.value))}>
            {done.map((r) => <option key={r.id} value={r.id}>Run {r.id} · {money(r.selling)} · {new Date(r.created_at).toLocaleDateString()}</option>)}</select></div>
        <label className="grid gap-1 !text-xs">R&amp;D sheet name (optional)<Input value={sheet} onChange={(e) => setSheet(e.target.value)} placeholder="e.g. Sheet1" /></label>
        {can ? <Button disabled={!src || !!busy} onClick={() => input.current?.click()}><FileUp />Upload R&amp;D's costing (.xlsx) or drawing set (.pdf)</Button>
          : <span className="text-sm text-muted-foreground">Your role cannot upload R&amp;D's sheets.</span>}
        <input ref={input} type="file" hidden accept=".xlsx,.xlsm,.pdf" onChange={(e) => { send(e.target.files?.[0]); e.target.value = ''; }} />
        {compares.length > 1 && <div className="ml-auto grid gap-1 text-xs text-muted-foreground">Comparison
          <select className="h-9 rounded-md border border-border bg-card px-2 text-sm text-foreground" value={shown ?? ''} onChange={(e) => open(Number(e.target.value))}>
            {compares.map((c) => <option key={c.id} value={c.id}>{c.id} · run {c.source_run_id} · {new Date(c.created_at).toLocaleDateString()}</option>)}</select></div>}
        {busy && <span className="text-sm text-muted-foreground">{busy}</span>}{error && <span className="text-sm text-destructive">{error}</span>}
        {!done.length && <span className="text-sm text-muted-foreground">No finished costing to compare yet.</span>}
      </Card>
      {shown ? <Compare key={shown} cmpId={shown} /> : <Card className="p-6 text-sm text-muted-foreground">No comparison yet: upload R&amp;D's costing workbook for this product above.</Card>}
    </div>
  );
}

/** Old addresses (/studio/:run, /compare/:id): open the product page on the right tab. */
export function RunRedirect({ tab }: { tab: 'costing' | 'compare' }) {
  const { id } = useParams();
  const nav = useNavigate();
  const [error, setError] = useState('');
  useEffect(() => {
    api<{ run: { product_id: number } }>(`/runs/${id}`)
      .then((d) => nav(`/products/${d.run.product_id}?tab=${tab}&${tab === 'compare' ? 'cmp' : 'run'}=${id}`, { replace: true }))
      .catch((e) => setError(e.message));
  }, [id, tab, nav]);
  return <section style={{ padding: '2rem' }}>{error ? <p className="error">{error}</p> : <p className="muted">Opening…</p>}</section>;
}
