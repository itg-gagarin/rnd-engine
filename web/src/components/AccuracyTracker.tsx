// Accuracy tracker on the Costing studio dashboard (owner, 10 Dec 2026). Every costing's "vs drawing" score and every
// comparison with R&D's manual costing, over time, against the 90 % target; then one row per drawing (also the table view
// of the chart). Download: every score as an Excel workbook, to keep a record outside the platform.
import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Download } from 'lucide-react';
import { api } from '../api';
import { downloadWorkbook } from '@/lib/xlsx';
import { AccuracyTrend, type TrendSeries } from './AccuracyTrend';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { DataTable } from '@/components/ui/data-table';
import { cn } from '@/lib/utils';

interface RunScore { run_id: number; product_id: number; code: string; created_at: string; use_llm: boolean; rnd_sizing: boolean;
  vs_drawing: number; lines_explained: number | null; parts_backed: number | null }
interface CmpScore { compare_id: number; run_id: number; product_id: number; code: string; created_at: string;
  breakdown: number; sizing: number; material: number | null; part: number | null; price_diff_pct: number | null }
interface Data { runs: RunScore[]; compares: CmpScore[]; target: number }

interface Row { product_id: number; code: string; costings: number; first: number | null; latest: number | null; latest_run: number;
  breakdown: number | null; sizing: number | null; price: number | null; compare_id: number | null; when: string }

const pctText = (v: number | null) => (v == null ? '' : `${Math.round(v)} %`);

// "Download record": every score as an Excel workbook (owner, 10 Dec 2026: downloads are Excel on every menu)
function record(d: Data) {
  downloadWorkbook(`accuracy_tracker_${new Date().toISOString().slice(0, 10)}.xlsx`, [
    { name: 'Costings vs drawing', widths: [20, 40, 12, 20, 13, 16, 15],
      rows: [['Date', 'Drawing', 'Costing run', 'Kind', 'vs drawing %', 'Lines explained %', 'Parts backed %'],
             ...d.runs.map((r) => [new Date(r.created_at).toLocaleString(), r.code, r.run_id, r.use_llm ? 'AI draft' : 'parts file', r.vs_drawing, r.lines_explained, r.parts_backed])] },
    { name: 'Comparisons vs R&D', widths: [20, 40, 12, 16, 14, 14, 18, 15],
      rows: [['Date', 'Drawing', 'Costing run', 'R&D breakdown %', 'R&D sizing %', 'R&D material %', 'Part agreement %', 'Price vs R&D %'],
             ...d.compares.map((c) => [new Date(c.created_at).toLocaleString(), c.code, c.run_id, c.breakdown, c.sizing, c.material, c.part, c.price_diff_pct])] },
  ]);
}

export function AccuracyTracker() {
  const nav = useNavigate();
  const [d, setD] = useState<Data | null>(null);
  const [error, setError] = useState('');
  useEffect(() => { api<Data>('/studio/accuracy').then(setD).catch((e) => setError(e.message)); }, []);

  const series = useMemo<TrendSeries[]>(() => !d ? [] : [
    { key: 'draw', name: 'vs drawing', color: '#257de0', shape: 'circle',
      points: d.runs.map((r) => ({ t: r.created_at, v: r.vs_drawing, label: r.code, sub: `run ${r.run_id}`, href: `/studio/${r.run_id}` })) },
    { key: 'brk', name: 'R&D breakdown', color: '#f47230', shape: 'square',
      points: d.compares.map((c) => ({ t: c.created_at, v: c.breakdown, label: c.code, sub: `run ${c.run_id} vs R&D`, href: `/compare/${c.compare_id}` })) },
    { key: 'size', name: 'R&D sizing', color: '#00b894', shape: 'triangle',
      points: d.compares.map((c) => ({ t: c.created_at, v: c.sizing, label: c.code, sub: `run ${c.run_id} vs R&D`, href: `/compare/${c.compare_id}` })) },
  ], [d]);

  // one row per drawing: how many costings, the first and latest vs drawing, the latest comparison with R&D
  const rows = useMemo<Row[]>(() => {
    if (!d) return [];
    const by = new Map<number, Row>();
    for (const r of d.runs) {
      const x = by.get(r.product_id) || { product_id: r.product_id, code: r.code, costings: 0, first: r.vs_drawing, latest: null, latest_run: r.run_id,
        breakdown: null, sizing: null, price: null, compare_id: null, when: r.created_at };
      x.costings += 1; x.latest = r.vs_drawing; x.latest_run = r.run_id; x.when = r.created_at; by.set(r.product_id, x);
    }
    for (const c of d.compares) {
      const x = by.get(c.product_id) || { product_id: c.product_id, code: c.code, costings: 0, first: null, latest: null, latest_run: c.run_id,
        breakdown: null, sizing: null, price: null, compare_id: null, when: c.created_at };
      Object.assign(x, { breakdown: c.breakdown, sizing: c.sizing, price: c.price_diff_pct, compare_id: c.compare_id });
      if (c.created_at > x.when) x.when = c.created_at;
      by.set(c.product_id, x);
    }
    return [...by.values()];
  }, [d]);

  const avg = (xs: number[]) => (xs.length ? Math.round(xs.reduce((a, b) => a + b, 0) / xs.length) : null);
  const target = d?.target ?? 90;
  const good = (v: number | null) => v != null && v >= target;

  return (
    <Card>
      <CardHeader className="flex-row items-start justify-between gap-3">
        <div><CardTitle>Accuracy tracker</CardTitle>
          <CardDescription>Every costing vs its drawing, and every R&amp;D comparison, against the {target} % target.</CardDescription></div>
        <Button variant="outline" size="sm" disabled={!d || (!d.runs.length && !d.compares.length)} onClick={() => d && record(d)}><Download />Download record</Button>
      </CardHeader>
      <CardContent className="grid gap-5 pt-0">
        {error && <p className="!m-0 text-sm text-destructive">{error}</p>}
        {d && (
          <div className="grid gap-3 text-sm sm:grid-cols-3">
            {[['vs drawing', avg(d.runs.slice(-10).map((r) => r.vs_drawing)), `last ${Math.min(10, d.runs.length)} costings`],
              ['R&D breakdown', avg(d.compares.slice(-10).map((c) => c.breakdown)), `last ${Math.min(10, d.compares.length)} comparisons`],
              ['R&D sizing', avg(d.compares.slice(-10).map((c) => c.sizing)), `last ${Math.min(10, d.compares.length)} comparisons`]].map(([k, v, sub]) => (
              <div key={k as string} className="rounded-xl bg-secondary px-4 py-3">
                <div className="text-xs text-muted-foreground">{k}</div>
                <div className={cn('text-xl font-bold', good(v as number | null) && 'text-primary')}>{v == null ? '-' : `${v} %`}</div>
                <div className="text-xs text-muted-foreground">{sub}</div>
              </div>
            ))}
          </div>
        )}
        <AccuracyTrend series={series} target={target} onOpen={(h) => nav(h)} />
        <DataTable rows={rows} rowKey={(r) => r.product_id} initialSort={{ key: 'when', dir: 'desc' }} filterPlaceholder="Filter drawings" pageSizes={[10, 20, 50, 100]}
          onRowClick={(r) => nav(`/studio/${r.latest_run}`)} empty={d ? 'No scores yet. A costing gets its vs drawing score at the drawing check.' : 'Loading…'} cols={[
            { key: 'code', header: 'Drawing', sort: (r) => r.code, cell: (r) => <span className="block max-w-[260px] truncate font-medium">{r.code}</span> },
            { key: 'n', header: 'Costings', align: 'right', sort: (r) => r.costings, text: () => '', cell: (r) => <span className="font-mono">{r.costings}</span> },
            { key: 'draw', header: 'vs drawing', align: 'right', sort: (r) => r.latest, text: () => '',
              cell: (r) => <span className="whitespace-nowrap font-mono">{r.costings > 1 && r.first != null ? <span className="text-muted-foreground">{Math.round(r.first)} → </span> : null}
                <span className={cn(good(r.latest) && 'text-primary font-semibold')}>{pctText(r.latest)}</span></span> },
            { key: 'brk', header: 'R&D breakdown', align: 'right', sort: (r) => r.breakdown, text: () => '',
              cell: (r) => <span className={cn('font-mono', good(r.breakdown) && 'text-primary font-semibold')}>{r.breakdown == null ? <span className="font-sans text-xs text-muted-foreground">no R&amp;D file</span> : pctText(r.breakdown)}</span> },
            { key: 'size', header: 'R&D sizing', align: 'right', sort: (r) => r.sizing, text: () => '',
              cell: (r) => <span className={cn('font-mono', good(r.sizing) && 'text-primary font-semibold')}>{pctText(r.sizing)}</span> },
            { key: 'price', header: 'Price vs R&D', align: 'right', sort: (r) => r.price, text: () => '',
              cell: (r) => <span className="font-mono">{r.price == null ? '' : `${r.price > 0 ? '+' : ''}${r.price} %`}</span> },
            { key: 'when', header: 'Last', sort: (r) => r.when, text: () => '', cell: (r) => <span className="whitespace-nowrap text-xs text-muted-foreground">{new Date(r.when).toLocaleDateString()}</span> },
          ]} />
      </CardContent>
    </Card>
  );
}
