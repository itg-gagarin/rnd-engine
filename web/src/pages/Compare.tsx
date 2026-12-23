// Compare (owner's request 9 Dec 2026, D-24): an engine costing against a manual costing. The list shows whether the
// engine is getting better over time; one comparison shows where it went wrong, costliest difference first.
import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowRight, Download, FileSpreadsheet, Loader2 } from 'lucide-react';
import { api, type Me } from '../api';
import { fetchBlob, uploadFile, type StoredFile } from '../files';
import { STATUS_BADGE } from './StudioHome';
import { STATUS_TEXT } from './Run';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { CollapsibleCard } from '@/components/ui/collapsible-card';
import { DataTable } from '@/components/ui/data-table';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { cn } from '@/lib/utils';
import { downloadWorkbook } from '@/lib/xlsx';

interface Row { id: number; status: string; created_at: string; source_run_id: number; code: string; product_id: number; error: string | null;
  engine_selling: number | null; manual_selling: number | null; diff_pct: number | null; part_score: number | null; identified: number | null; source_used_claude: boolean }
type V = [string | null, number, number, number, number];
interface P { manual: string | null; manual_v: V | null; engine: string | null; engine_v: V | null; differs: string[]; held?: { name: string; v: V; why: string } | null; cost_manual: number | null; cost_engine: number | null; cost_diff: number;
  confidence?: string | null; reasons?: string[] }
// an R&D line the engine has as a part it did not cost (held by the draft check): name the part and why (owner, 18 Dec 2026)
function Held({ p }: { p: P }) {
  if (!p.held) return <Badge variant="danger">missing in the engine</Badge>;
  return (<div title={p.held.why}><Badge variant="warning">in the engine, not costed</Badge>
    <div className="text-xs text-muted-foreground">{p.held.name}: {p.held.why}</div><Dims v={p.held.v} diff={p.differs} /></div>);
}
interface C { totals: Record<string, { label: string; engine: number | null; manual: number | null; diff: number | null; diff_pct: number | null }>; warning?: string | null;
  summary: Record<string, { label: string; engine?: number; manual?: number; diff?: number }>; score: Record<string, number>;
  parts: P[]; missing: P[]; extra: { engine: string; cost_engine: number | null }[]; biggest: P[]; sheet: string;
  by_confidence?: Record<string, { paired: number; exact: number }>;
  volumes?: { material: string; engine_m3: number; manual_m3: number; diff_m3: number; diff_pct: number | null; engine_lines: number; manual_lines: number }[] }

const isNum = (v: unknown): v is number => typeof v === 'number' && Number.isFinite(v);   // stored values can be text ("#VALUE!")
const money = (v: unknown, d = 2) => (isNum(v) ? `$${v.toFixed(d)}` : '-');
const pct = (v: number | null | undefined) => (v == null ? '-' : `${Math.round(v * 100)} %`);
const signed = (v: unknown) => (isNum(v) ? `${v > 0 ? '+' : ''}${v.toFixed(2)}` : '-');

interface Costing { product_id: number; code: string; run_id: number | null; status: string | null; selling: number | null; created_at: string | null }

// Upload a manual costing (R&D's MBF Excel) for a finished engine costing and start the comparison.
function UploadManual({ me }: { me: Me }) {
  const nav = useNavigate();
  const [costings, setCostings] = useState<Costing[]>([]);
  const [pick, setPick] = useState('');
  const [sheet, setSheet] = useState('Tgl - Ket');
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  useEffect(() => {
    api<{ costings: Costing[] }>('/studio/recent')
      .then((d) => setCostings(d.costings.filter((c) => c.run_id && ['done', 'blocked'].includes(c.status || ''))))
      .catch((e) => setError(e.message));
  }, []);
  const can = me.permissions.includes('rnd.upload');
  const chosen = costings.find((c) => String(c.run_id) === pick);

  const start = async (f: File | undefined) => {
    if (!f || !chosen) return;
    setError('');
    try {
      const up = await uploadFile(chosen.product_id, 'rnd_workbook', f, (share) => setBusy(`Uploading ${f.name} ${Math.round(share * 100)} %`));
      setBusy('Starting the comparison…');
      const r = await api<{ run: { id: number } }>(`/runs/${chosen.run_id}/compare`, { method: 'POST', body: { file_id: up.file.id, sheet } });
      nav(`/compare/${r.run.id}`);
    } catch (e) { setError((e as Error).message); setBusy(''); }
  };

  return (
    <Card>
      <CardHeader><CardTitle>Upload a manual costing</CardTitle>
        <CardDescription>Pick a costing, then upload R&amp;D's Excel.</CardDescription></CardHeader>
      <CardContent className="pt-0">
        {!can ? <p className="!m-0 text-sm text-muted-foreground">Your role can view comparisons but not upload a manual costing (R&amp;D lead or admin).</p> : (
          <div className="grid items-end gap-3 md:grid-cols-[minmax(220px,2fr)_minmax(140px,1fr)_auto]">
            <label className="grid gap-1 text-xs font-medium text-muted-foreground">1. Engine costing
              <Select value={pick} onValueChange={setPick} disabled={!!busy}>
                <SelectTrigger className="h-10 w-full"><SelectValue placeholder={costings.length ? 'Choose a finished costing' : 'No finished costing yet'} /></SelectTrigger>
                <SelectContent>
                  {costings.map((c) => <SelectItem key={c.run_id!} value={String(c.run_id)}>{c.code} · run {c.run_id}{c.selling != null ? ` · $${Number(c.selling).toFixed(2)}` : ''}</SelectItem>)}
                </SelectContent>
              </Select>
            </label>
            <label className="grid gap-1 text-xs font-medium text-muted-foreground">2. Sheet with the costing
              <Input className="h-10" value={sheet} onChange={(e) => setSheet(e.target.value)} disabled={!!busy} />
            </label>
            <label className={cn('inline-flex h-10 cursor-pointer items-center gap-2 rounded-xl bg-primary px-4 text-sm font-medium text-primary-foreground hover:bg-primary/90',
              (!chosen || busy) && 'pointer-events-none opacity-50')}>
              {busy ? <Loader2 className="size-4 animate-spin" /> : <FileSpreadsheet className="size-4" />}3. Upload R&amp;D's costing (.xlsx) or drawing set (.pdf)
              <input type="file" accept=".xlsx,.xlsm,.pdf" hidden onChange={(e) => { start(e.target.files?.[0]); e.target.value = ''; }} />
            </label>
          </div>
        )}
        {busy && <p className="!mb-0 text-sm text-muted-foreground">{busy}</p>}
        {error && <p className="!mb-0 text-sm text-destructive">{error}</p>}
      </CardContent>
    </Card>
  );
}

export function CompareList({ me }: { me: Me }) {
  const nav = useNavigate();
  const [rows, setRows] = useState<Row[] | null>(null);
  useEffect(() => { api<{ compares: Row[] }>('/compare').then((d) => setRows(d.compares)).catch(() => setRows([])); }, []);
  return (
    <div className="grid gap-5">
      <UploadManual me={me} />
      <Card>
        <CardHeader><CardTitle>Comparisons</CardTitle>
          <CardDescription>Engine vs R&amp;D, newest first.</CardDescription></CardHeader>
        <CardContent className="pt-0">
          <DataTable rows={rows || []} rowKey={(r) => r.id} initialSort={{ key: 'when', dir: 'desc' }} filterPlaceholder="Filter products" onRowClick={(r) => nav(`/compare/${r.id}`)}
            empty={rows ? 'No comparison yet. Upload a manual costing above.' : 'Loading…'} cols={[
              { key: 'code', header: 'Product', sort: (r) => r.code, text: (r) => `${r.code} run ${r.source_run_id}`, cell: (r) => <>
                <Link to={`/compare/${r.id}`} onClick={(e) => e.stopPropagation()} className="!text-foreground hover:!text-primary font-medium">{r.code}</Link>
                <div className="text-xs text-muted-foreground">costing run {r.source_run_id}{r.source_used_claude ? ' · AI draft' : ' · parts file'}</div></> },
              { key: 'status', header: 'Status', sort: (r) => STATUS_TEXT[r.status] || r.status, cell: (r) => <Badge variant={STATUS_BADGE[r.status] || 'secondary'}>{STATUS_TEXT[r.status] || r.status}</Badge> },
              { key: 'eng', header: 'Engine price', align: 'right', sort: (r) => r.engine_selling, text: () => '', cell: (r) => <span className="font-mono">{money(r.engine_selling)}</span> },
              { key: 'man', header: 'Manual price', align: 'right', sort: (r) => r.manual_selling, text: () => '', cell: (r) => <span className="font-mono">{money(r.manual_selling)}</span> },
              { key: 'diff', header: 'Difference', align: 'right', sort: (r) => r.diff_pct, text: () => '',
                cell: (r) => <span className={cn('font-mono', r.diff_pct != null && Math.abs(r.diff_pct) > 10 && 'text-destructive')}>{r.diff_pct == null ? '-' : `${r.diff_pct > 0 ? '+' : ''}${r.diff_pct} %`}</span> },
              { key: 'found', header: 'Parts found', align: 'right', sort: (r) => r.identified, text: () => '', cell: (r) => <span className="font-mono">{pct(r.identified)}</span> },
              { key: 'agree', header: 'Part agreement', align: 'right', sort: (r) => r.part_score, text: () => '', cell: (r) => <span className="font-mono">{pct(r.part_score)}</span> },
              { key: 'when', header: 'When', sort: (r) => r.created_at, text: () => '', cell: (r) => <span className="whitespace-nowrap text-xs text-muted-foreground">{new Date(r.created_at).toLocaleString()}</span> },
            ]} />
        </CardContent>
      </Card>
    </div>
  );
}

function Dims({ v, diff }: { v: V | null; diff?: string[] }) {
  if (!v) return <span className="text-muted-foreground">-</span>;
  const f = ['material', 'T', 'W', 'L', 'qty'];
  return <span className="font-mono text-xs">{v.map((x, i) => <span key={i} className={cn('mr-1.5', diff?.includes(f[i]) && 'rounded bg-[#f8e1dd] px-1 text-[#a8392d]')}>{i === 4 ? `×${x}` : String(x ?? '-')}</span>)}</span>;
}

// Comparisons made before 10 Dec 2026 have no compare.xlsx from the engine: the same lines as an Excel workbook, built here
// from compare.json, differing sizes in red (owner, 10 Dec 2026: downloads are Excel on every menu).
function downloadLocal(c: C, name: string) {
  const F = ['material', 'T', 'W', 'L', 'qty'];
  const head = ['Manual line', 'Mat', 'T', 'W', 'L', 'Qty', 'Engine part', 'Mat', 'T', 'W', 'L', 'Qty', 'What differs', 'Cost manual', 'Cost engine', 'Cost effect', 'Engine confidence'];
  const red: [number, number][] = [];
  const rows = c.parts.map((p, i) => {
    p.differs.forEach((f) => { const k = F.indexOf(f); if (k >= 0) { red.push([i + 1, 1 + k]); if (p.engine) red.push([i + 1, 7 + k]); } });
    return [p.manual, ...(p.manual_v || Array(5).fill('')), p.engine || (p.held ? `NOT COSTED in the engine: ${p.held.name} (${p.held.why})` : 'MISSING in the engine'), ...(p.engine_v || p.held?.v || Array(5).fill('')),
      p.differs.join(', ') || 'same', p.cost_manual, p.cost_engine, p.cost_diff, p.confidence || ''];
  });
  downloadWorkbook(name, [
    { name: 'All lines', rows: [head, ...rows], red, widths: [34, 7, 6, 6, 6, 5, 34, 7, 6, 6, 6, 5, 24, 11, 11, 11, 12] },
    { name: 'Only in the engine', rows: [['Engine part', 'Cost engine (USD)'], ...c.extra.map((x) => [x.engine, x.cost_engine])], widths: [40, 16] },
  ]);
}

export function Compare({ cmpId }: { cmpId?: number } = {}) {
  const params = useParams();
  const id = cmpId ?? params.id;                           // S3: shown inside the product page's Compare tab
  const [run, setRun] = useState<any>(null);
  const [c, setC] = useState<C | null>(null);
  const [xlsx, setXlsx] = useState<StoredFile | null>(null);
  const [error, setError] = useState('');
  const load = useCallback(async () => {
    try {
      const d = await api<{ run: any; outputs: StoredFile[] }>(`/runs/${id}`);
      setRun(d.run);
      const f = d.outputs.find((o) => o.file_name === 'compare.json');
      if (f) setC(JSON.parse(await (await fetchBlob(f)).text()));
      setXlsx(d.outputs.find((o) => o.file_name === 'compare.xlsx') || null);
    } catch (e) { setError((e as Error).message); }
  }, [id]);
  useEffect(() => { load(); }, [load]);
  const active = run && ['queued', 'running'].includes(run.status);
  useEffect(() => { if (!active) return; const t = setInterval(load, 4000); return () => clearInterval(t); }, [active, load]);
  if (error) return <p className="error">{error}</p>;
  if (!run) return <p className="muted">Loading…</p>;
  if (active) return <Card className="flex items-center gap-3 p-6"><Loader2 className="size-5 animate-spin text-primary" /><div><b>Comparing…</b><div className="text-sm text-muted-foreground">Usually under a minute. This page updates by itself.</div></div></Card>;
  if (run.status === 'failed') return <div className="blockbar failed"><span><b>The comparison failed.</b> {run.error}</span></div>;
  if (!c) return <p className="muted">No comparison file.</p>;
  const s = c.totals.selling;
  const base = `compare ${run.source_run_id} vs R&D`;
  const download = async () => {
    if (!xlsx) return downloadLocal(c, `${base}.xlsx`);
    const url = URL.createObjectURL(await fetchBlob(xlsx));
    const a = document.createElement('a'); a.href = url; a.download = `${base}.xlsx`; a.click(); URL.revokeObjectURL(url);
  };
  return (
    <div className="grid gap-5">
      <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground"><Link to={`/products/${run.product_id}?tab=costing&run=${run.source_run_id}`}>costing run {run.source_run_id}</Link> <ArrowRight className="size-3.5" /> manual costing (sheet {c.sheet})
        <Button className="ml-auto" variant="outline" size="sm" onClick={() => download().catch((e) => setError(e.message))}><Download />Download Excel</Button></div>
      {c.warning && <div className="blockbar failed"><span><b>No price difference shown.</b> {c.warning}</span></div>}
      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
        <Card className="p-5"><div className="text-[13px] text-muted-foreground">Engine selling price</div><div className="text-[24px] font-bold">{money(s?.engine)}</div></Card>
        <Card className="p-5"><div className="text-[13px] text-muted-foreground">Manual selling price</div><div className="text-[24px] font-bold">{money(s?.manual)}</div></Card>
        <Card className={cn('p-5', s?.diff_pct != null && Math.abs(s.diff_pct) > 10 && 'border-[#ecc4bd] bg-[#fbefec]')}><div className="text-[13px] text-muted-foreground">Difference</div>
          <div className="text-[24px] font-bold">{s?.diff_pct == null ? '-' : `${s.diff_pct > 0 ? '+' : ''}${s.diff_pct} %`}</div><div className="text-xs text-muted-foreground">{signed(s?.diff)} USD per piece</div></Card>
        <Card className="border-transparent bg-gradient-to-br from-[#87a493] to-[#5d8169] p-5 text-white"><div className="text-[13px] text-white/85">Parts found · agreement</div>
          <div className="text-[24px] font-bold">{pct(c.score.identified)} · {pct(c.score.part)}</div><div className="text-xs text-white/75">{c.score.n_rd} manual lines, {c.score.n_mine} engine parts</div></Card>
      </div>

      <Card className="p-5">
        <div className="text-[15px] font-semibold">Breakdown and sizes vs R&amp;D</div>
        <div className="text-xs text-muted-foreground">One costing, scored two ways: the sizes it costed, and the sizes as drawn before R&amp;D's sizing conventions. If "as drawn" scores higher, R&amp;D sizing is hurting.</div>
        <div className="mt-3 grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
          {([['identified', 'R&D lines found', 'the breakdown'], ['part', 'All five fields agree', 'material, T, W, L, qty'], ['size', 'Sizes agree, as costed', 'with R&D sizing when it is on'],
             ['size_as_drawn', 'Sizes agree, as drawn', 'the drawing alone'], ['size_off_by_spare_only', "Differ by R&D's spare only", 'R&D = drawn + 0 to 25 mm']] as const).map(([k, l, sub]) => (
            <div key={k} className="rounded-xl border p-3"><div className="text-xs text-muted-foreground">{l}</div>
              <div className="text-[20px] font-bold">{c.score[k] != null ? pct(c.score[k]) : '-'}</div><div className="text-[11px] text-muted-foreground">{sub}</div></div>))}
        </div>
      </Card>

      {!!c.volumes?.length && (
        <Card className="p-5">
          <div className="text-[15px] font-semibold">Volume by material (m³)</div>
          <div className="text-xs text-muted-foreground">Every line's T × W × L × qty, both sides: a material whose volume differs is where the price comes from (owner, 23 Dec 2026).</div>
          <table className="mt-3 w-full text-sm"><thead><tr className="text-left text-xs text-muted-foreground">
            <th className="py-1">Material</th><th className="text-right">Engine</th><th className="text-right">Manual</th><th className="text-right">Difference</th><th className="text-right">%</th></tr></thead>
            <tbody>{c.volumes.map((v) => (
              <tr key={v.material} className="border-t">
                <td className="py-1">{v.material}</td><td className="text-right font-mono">{v.engine_m3.toFixed(5)}</td><td className="text-right font-mono">{v.manual_m3.toFixed(5)}</td>
                <td className={cn('text-right font-mono', Math.abs(v.diff_m3) > 0.0005 ? (v.diff_m3 < 0 ? 'text-[#a8392d]' : 'text-[#2f6b45]') : 'text-muted-foreground')}>{v.diff_m3 > 0 ? '+' : ''}{v.diff_m3.toFixed(5)}</td>
                <td className="text-right font-mono text-xs">{v.diff_pct == null ? '-' : `${v.diff_pct > 0 ? '+' : ''}${v.diff_pct} %`}</td></tr>))}
            </tbody></table>
        </Card>
      )}

      <CollapsibleCard title="Where it went wrong, costliest first" description="Red = the field that differs. Cost = material + finishing USD of the line in each MBF." meta={`${c.biggest.length} differences`}>
        <DataTable rows={c.biggest} rowKey={(_, i) => i} initialSort={{ key: 'cost', dir: 'asc' }} filterPlaceholder="Filter parts" empty="No difference." cols={[
          { key: 'part', header: 'Part', sort: (p) => p.manual || p.engine, cell: (p) => <span className="font-medium">{p.manual || p.engine}</span> },
          { key: 'man', header: 'Manual (mat T W L qty)', text: (p) => String(p.manual_v?.[0] ?? ''), cell: (p) => <Dims v={p.manual_v} diff={p.differs} /> },
          { key: 'eng', header: 'Engine', text: (p) => p.engine || (p.held ? 'not costed' : 'missing'), cell: (p) => (p.engine ? <><div className="text-xs text-muted-foreground">{p.engine}</div><Dims v={p.engine_v} diff={p.differs} /></> : <Held p={p} />) },
          { key: 'what', header: 'What differs', sort: (p) => p.differs.join(', '), cell: (p) => <span className="text-xs">{p.differs.join(', ')}</span> },
          { key: 'cost', header: 'Cost effect', align: 'right', sort: (p) => -Math.abs(p.cost_diff || 0), text: () => '',
            cell: (p) => <span className={cn('font-mono', (p.cost_diff || 0) < 0 ? 'text-[#a8392d]' : 'text-[#2f6b45]')}>{signed(p.cost_diff)}</span> },
        ]} />
      </CollapsibleCard>

      <div className="grid gap-5 lg:grid-cols-3 items-start">
        <CollapsibleCard className="lg:col-span-2" title="All manual lines" description="Every line of the manual costing with the engine part paired to it" meta={`${c.parts.length} lines · ${c.missing.length} missing`} defaultOpen={false}>
          <DataTable rows={c.parts} rowKey={(_, i) => i} filterPlaceholder="Filter lines" rowClassName={(p) => (p.differs.length ? undefined : 'opacity-70')} cols={[
            { key: 'man', header: 'Manual line', sort: (p) => p.manual, cell: (p) => <span className="text-sm">{p.manual}</span> },
            { key: 'mv', header: 'Manual', text: (p) => String(p.manual_v?.[0] ?? ''), cell: (p) => <Dims v={p.manual_v} diff={p.differs} /> },
            { key: 'eng', header: 'Engine part', sort: (p) => p.engine || p.held?.name || '', text: (p) => p.engine || (p.held ? 'not costed' : 'missing'), cell: (p) => <span className="text-sm">{p.engine || <Held p={p} />}</span> },
            { key: 'ev', header: 'Engine', text: (p) => String(p.engine_v?.[0] ?? ''), cell: (p) => <Dims v={p.engine_v} diff={p.differs} /> },
            { key: 'conf', header: 'Confidence', sort: (p) => ['high', 'medium', 'low'].indexOf(p.confidence || ''), text: (p) => p.confidence || '',
              cell: (p) => <span className="text-xs text-muted-foreground" title={(p.reasons || []).join('\n')}>{p.confidence || ''}</span> },
            { key: 'ok', header: 'Matches', sort: (p) => p.differs.length, text: (p) => (p.differs.length ? p.differs.join(' ') : 'same'),
              cell: (p) => (p.differs.length ? <span className="text-xs text-[#a8392d]">{p.differs.join(', ')}</span> : <span className="text-xs text-muted-foreground">same</span>) },
          ]} />
        </CollapsibleCard>
        <div className="grid content-start gap-5">
          <CollapsibleCard title="Cost lines" description="Engine / manual, USD">
            <div className="grid gap-1.5 text-sm">
              {Object.entries(c.summary).filter(([, v]) => v.engine || v.manual).map(([k, v]) => (
                <div key={k} className="grid grid-cols-[1fr_auto_auto] gap-3"><span className="truncate text-muted-foreground">{v.label}</span>
                  <span className="font-mono">{isNum(v.engine) ? v.engine.toFixed(2) : '-'} / {isNum(v.manual) ? v.manual.toFixed(2) : '-'}</span>
                  <span className={cn('w-14 text-right font-mono', (v.diff || 0) < 0 ? 'text-[#a8392d]' : 'text-[#2f6b45]')}>{signed(v.diff)}</span></div>
              ))}
            </div>
          </CollapsibleCard>
          {c.by_confidence && Object.keys(c.by_confidence).length > 0 && (
            <CollapsibleCard title="Confidence vs R&D" description="Engine parts paired with R&D, by confidence: how many were exactly right">
              <div className="grid gap-1.5 text-sm">
                {['high', 'medium', 'low', 'not checked'].filter((k) => c.by_confidence![k]).map((k) => { const b = c.by_confidence![k]; return (
                  <div key={k} className="grid grid-cols-[1fr_auto_auto] gap-3"><span className="text-muted-foreground">{k}</span>
                    <span className="font-mono">{b.exact} / {b.paired}</span><span className="w-12 text-right font-mono">{Math.round((100 * b.exact) / b.paired)} %</span></div>); })}
              </div>
            </CollapsibleCard>
          )}
          <CollapsibleCard title="Only in the engine" description="Parts the manual costing does not have" meta={String(c.extra.length)} defaultOpen={c.extra.length > 0}>
            <div className="grid gap-1 text-sm">{c.extra.length ? c.extra.map((x, i) => <div key={i}>{x.engine}</div>) : <span className="text-muted-foreground">none</span>}</div>
          </CollapsibleCard>
        </div>
      </div>
    </div>
  );
}
