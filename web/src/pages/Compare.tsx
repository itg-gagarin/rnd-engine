// Compare (owner's request 9 Dec 2026, D-24): an engine costing against a manual costing. The list shows whether the
// engine is getting better over time; one comparison shows where it went wrong, costliest difference first.
import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ArrowRight, Loader2 } from 'lucide-react';
import { api } from '../api';
import { fetchBlob, type StoredFile } from '../files';
import { STATUS_BADGE } from './StudioHome';
import { STATUS_TEXT } from './Run';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { CollapsibleCard } from '@/components/ui/collapsible-card';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { cn } from '@/lib/utils';

interface Row { id: number; status: string; created_at: string; source_run_id: number; code: string; product_id: number; error: string | null;
  engine_selling: number | null; manual_selling: number | null; diff_pct: number | null; part_score: number | null; identified: number | null; source_used_claude: boolean }
type V = [string | null, number, number, number, number];
interface P { manual: string | null; manual_v: V | null; engine: string | null; engine_v: V | null; differs: string[]; cost_manual: number | null; cost_engine: number | null; cost_diff: number }
interface C { totals: Record<string, { label: string; engine: number | null; manual: number | null; diff: number | null; diff_pct: number | null }>;
  summary: Record<string, { label: string; engine?: number; manual?: number; diff?: number }>; score: Record<string, number>;
  parts: P[]; missing: P[]; extra: { engine: string; cost_engine: number | null }[]; biggest: P[]; sheet: string }

const money = (v: number | null | undefined, d = 2) => (v == null ? '-' : `$${v.toFixed(d)}`);
const pct = (v: number | null | undefined) => (v == null ? '-' : `${Math.round(v * 100)} %`);
const signed = (v: number | null | undefined) => (v == null ? '-' : `${v > 0 ? '+' : ''}${v.toFixed(2)}`);

export function CompareList() {
  const [rows, setRows] = useState<Row[] | null>(null);
  useEffect(() => { api<{ compares: Row[] }>('/compare').then((d) => setRows(d.compares)).catch(() => setRows([])); }, []);
  return (
    <div className="grid gap-5">
      <Card>
        <CardHeader><CardTitle>Compare with manual costings</CardTitle>
          <CardDescription>Open a finished costing in the studio and press <b>Compare with a manual costing</b> to upload R&amp;D's MBF for the same product. Each comparison shows where the engine went wrong; this list shows whether it is getting better.</CardDescription></CardHeader>
        <CardContent className="pt-0">
          <Table>
            <TableHeader><TableRow><TableHead>Product</TableHead><TableHead>Status</TableHead><TableHead className="text-right">Engine price</TableHead><TableHead className="text-right">Manual price</TableHead>
              <TableHead className="text-right">Difference</TableHead><TableHead className="text-right">Parts found</TableHead><TableHead className="text-right">Part agreement</TableHead><TableHead>When</TableHead></TableRow></TableHeader>
            <TableBody>
              {(rows || []).map((r) => (
                <TableRow key={r.id}>
                  <TableCell><Link to={`/compare/${r.id}`} className="!text-foreground hover:!text-primary font-medium">{r.code}</Link>
                    <div className="text-xs text-muted-foreground">costing run {r.source_run_id}{r.source_used_claude ? ' · AI draft' : ' · parts file'}</div></TableCell>
                  <TableCell><Badge variant={STATUS_BADGE[r.status] || 'secondary'}>{STATUS_TEXT[r.status] || r.status}</Badge></TableCell>
                  <TableCell className="text-right font-mono">{money(r.engine_selling)}</TableCell>
                  <TableCell className="text-right font-mono">{money(r.manual_selling)}</TableCell>
                  <TableCell className={cn('text-right font-mono', r.diff_pct != null && Math.abs(r.diff_pct) > 10 ? 'text-destructive' : '')}>{r.diff_pct == null ? '-' : `${r.diff_pct > 0 ? '+' : ''}${r.diff_pct} %`}</TableCell>
                  <TableCell className="text-right font-mono">{pct(r.identified)}</TableCell>
                  <TableCell className="text-right font-mono">{pct(r.part_score)}</TableCell>
                  <TableCell className="whitespace-nowrap text-xs text-muted-foreground">{new Date(r.created_at).toLocaleString()}</TableCell>
                </TableRow>
              ))}
              {rows && !rows.length && <TableRow><TableCell colSpan={8} className="text-muted-foreground">No comparison yet.</TableCell></TableRow>}
            </TableBody>
          </Table>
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

export function Compare() {
  const { id } = useParams();
  const [run, setRun] = useState<any>(null);
  const [c, setC] = useState<C | null>(null);
  const [error, setError] = useState('');
  const load = useCallback(async () => {
    try {
      const d = await api<{ run: any; outputs: StoredFile[] }>(`/runs/${id}`);
      setRun(d.run);
      const f = d.outputs.find((o) => o.file_name === 'compare.json');
      if (f) setC(JSON.parse(await (await fetchBlob(f)).text()));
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
  return (
    <div className="grid gap-5">
      <div className="flex items-center gap-2 text-sm text-muted-foreground"><Link to="/compare">Compare</Link> / <Link to={`/studio/${run.source_run_id}`}>costing run {run.source_run_id}</Link> <ArrowRight className="size-3.5" /> manual costing (sheet {c.sheet})</div>
      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
        <Card className="p-5"><div className="text-[13px] text-muted-foreground">Engine selling price</div><div className="text-[24px] font-bold">{money(s?.engine)}</div></Card>
        <Card className="p-5"><div className="text-[13px] text-muted-foreground">Manual selling price</div><div className="text-[24px] font-bold">{money(s?.manual)}</div></Card>
        <Card className={cn('p-5', s?.diff_pct != null && Math.abs(s.diff_pct) > 10 && 'border-[#ecc4bd] bg-[#fbefec]')}><div className="text-[13px] text-muted-foreground">Difference</div>
          <div className="text-[24px] font-bold">{s?.diff_pct == null ? '-' : `${s.diff_pct > 0 ? '+' : ''}${s.diff_pct} %`}</div><div className="text-xs text-muted-foreground">{signed(s?.diff)} USD per piece</div></Card>
        <Card className="border-transparent bg-gradient-to-br from-[#87a493] to-[#5d8169] p-5 text-white"><div className="text-[13px] text-white/85">Parts found · agreement</div>
          <div className="text-[24px] font-bold">{pct(c.score.identified)} · {pct(c.score.part)}</div><div className="text-xs text-white/75">{c.score.n_rd} manual lines, {c.score.n_mine} engine parts</div></Card>
      </div>

      <CollapsibleCard title="Where it went wrong, costliest first" description="Red = the field that differs. Cost = material + finishing USD of the line in each MBF." meta={`${c.biggest.length} differences`}>
        <div>
          <Table>
            <TableHeader><TableRow><TableHead>Part</TableHead><TableHead>Manual (mat T W L qty)</TableHead><TableHead>Engine</TableHead><TableHead>What differs</TableHead><TableHead className="text-right">Cost effect</TableHead></TableRow></TableHeader>
            <TableBody>
              {c.biggest.map((p, i) => (
                <TableRow key={i}>
                  <TableCell className="font-medium">{p.manual || p.engine}</TableCell>
                  <TableCell><Dims v={p.manual_v} diff={p.differs} /></TableCell>
                  <TableCell>{p.engine ? <><div className="text-xs text-muted-foreground">{p.engine}</div><Dims v={p.engine_v} diff={p.differs} /></> : <Badge variant="danger">missing in the engine</Badge>}</TableCell>
                  <TableCell className="text-xs">{p.differs.join(', ')}</TableCell>
                  <TableCell className={cn('text-right font-mono', (p.cost_diff || 0) < 0 ? 'text-[#a8392d]' : 'text-[#2f6b45]')}>{signed(p.cost_diff)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      </CollapsibleCard>

      <div className="grid gap-5 lg:grid-cols-3">
        <CollapsibleCard className="lg:col-span-2" title="All manual lines" description="Every line of the manual costing with the engine part paired to it" meta={`${c.parts.length} lines · ${c.missing.length} missing`} defaultOpen={false}>
          <div>
            <Table>
              <TableHeader><TableRow><TableHead>Manual line</TableHead><TableHead>Manual</TableHead><TableHead>Engine part</TableHead><TableHead>Engine</TableHead></TableRow></TableHeader>
              <TableBody>
                {c.parts.map((p, i) => (
                  <TableRow key={i} className={p.differs.length ? '' : 'opacity-70'}>
                    <TableCell className="text-sm">{p.manual}</TableCell><TableCell><Dims v={p.manual_v} diff={p.differs} /></TableCell>
                    <TableCell className="text-sm">{p.engine || <Badge variant="danger">missing</Badge>}</TableCell><TableCell><Dims v={p.engine_v} diff={p.differs} /></TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        </CollapsibleCard>
        <div className="grid content-start gap-5">
          <CollapsibleCard title="Cost lines" description="Engine / manual, USD">
            <div className="grid gap-1.5 text-sm">
              {Object.entries(c.summary).filter(([, v]) => v.engine || v.manual).map(([k, v]) => (
                <div key={k} className="grid grid-cols-[1fr_auto_auto] gap-3"><span className="truncate text-muted-foreground">{v.label}</span>
                  <span className="font-mono">{v.engine?.toFixed(2) ?? '-'} / {v.manual?.toFixed(2) ?? '-'}</span>
                  <span className={cn('w-14 text-right font-mono', (v.diff || 0) < 0 ? 'text-[#a8392d]' : 'text-[#2f6b45]')}>{signed(v.diff)}</span></div>
              ))}
            </div>
          </CollapsibleCard>
          <CollapsibleCard title="Only in the engine" description="Parts the manual costing does not have" meta={String(c.extra.length)} defaultOpen={c.extra.length > 0}>
            <div className="grid gap-1 text-sm">{c.extra.length ? c.extra.map((x, i) => <div key={i}>{x.engine}</div>) : <span className="text-muted-foreground">none</span>}</div>
          </CollapsibleCard>
        </div>
      </div>
    </div>
  );
}
