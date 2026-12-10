import { CollapsibleCard } from '@/components/ui/collapsible-card';
import { useCallback, useEffect, useState } from 'react';
import { Bot, Clock, Code2, Download, ExternalLink, Image as ImageIcon } from 'lucide-react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { DataTable } from '@/components/ui/data-table';
import { cn } from '@/lib/utils';
import { fmtSecs, type EngineStep } from '../components/RunProgress';
import { STATUS_BADGE } from './StudioHome';
import { Link, useParams } from 'react-router-dom';
import { api, type Me } from '../api';
import { downloadFile, fetchBlob, size, type StoredFile } from '../files';
import { Review } from './Review';
import { ScoreTable } from './Score';

interface RunRow {
  id: number; product_id: number; status: string; until_stage: number; dispatch_note: string | null; worker: string | null;
  github_run_url: string | null; summary: any; blind: boolean | null; use_llm: boolean; blocked_reason: string | null; error: string | null; log: string | null;
  started_at: string | null; finished_at: string | null; created_at: string; progress: EngineStep[] | null; kind?: string; input_files?: Record<string, number> | null;
}
interface Output extends StoredFile { size_bytes: number }
interface LlmCall { stage: string; task: string; model: string; status: string; cache_hit: boolean; batch: boolean; input_tokens: number; cache_read_tokens: number;
  cache_write_tokens: number; output_tokens: number; cost_usd: number | null; duration_ms: number | null; note: string | null }
interface Detail { run: RunRow; outputs: Output[]; product: { id: number; code: string; name: string }; llm_calls: LlmCall[] }

export const STATUS_TEXT: Record<string, string> = {
  paused: 'Paused',
  queued: 'Waiting for the engine', running: 'Engine running', blocked: 'Blocked: needs a person', done: 'Done', failed: 'Failed',
};

function Picture({ file }: { file: Output }) {
  const [url, setUrl] = useState('');
  useEffect(() => {
    let u = '';
    fetchBlob(file).then((b) => { u = URL.createObjectURL(b); setUrl(u); }).catch(() => {});
    return () => { if (u) URL.revokeObjectURL(u); };
  }, [file]);
  return (
    <figure className="pic">
      {url ? <a href={url} target="_blank" rel="noreferrer"><img src={url} alt={file.file_name} /></a> : <div className="muted">Loading picture…</div>}
      <figcaption>{file.file_name}</figcaption>
    </figure>
  );
}


// plain names for what the engine writes about each step
const LABEL: Record<string, string> = {
  passes: 'Rule passes', fixes: 'Fixes made', flags: 'Flags raised', parts: 'Parts', missing_geo: 'Parts without a shape',
  explained: 'Drawing lines explained', clusters: 'Unexplained clusters', unresolved: 'Unresolved items', sections: 'Sections',
  sections_uncovered: 'Sections not covered', bolts_drawn: 'Bolts drawn', recalc: 'Excel recalculation', formula_errors: 'Formula errors',
  totals: 'Totals (USD)', rule_changes: 'Rule changes', notes: 'Notes found', must_read: 'Must-read notes', pictures: 'Pictures',
  segments: 'Drawing segments', facts: 'Facts read', dropped_unquoted: 'Dropped (no quote)', sheets: 'Sheets', status: 'Result',
  checked: 'Key numbers checked', patterns: 'Patterned on', rounds: 'Resolve rounds', kept: 'Fixes kept', undone: 'Fixes undone',
  unexplained_before: 'Unexplained before', unexplained_after: 'Unexplained after', skipped: 'Skipped', dm: 'Direct material',
  price: 'Price', added: 'Added', selling: 'Selling price', fx: 'IDR per USD', note: 'Note', dims: 'Dimensions', texts: 'Texts',
  lines: 'Lines', groups: 'View groups', views: 'Views',
};
const label = (k: string) => LABEL[k] || k.replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase());
const num = (x: number) => (Number.isInteger(x) ? x.toLocaleString() : x.toLocaleString(undefined, { maximumFractionDigits: 3 }));

function Val({ k, v }: { k: string; v: unknown }) {
  if (v == null || v === '') return <span className="text-muted-foreground">-</span>;
  if (typeof v === 'boolean') return <>{v ? 'yes' : 'no'}</>;
  if (typeof v === 'number') return <>{num(v)}</>;
  if (typeof v === 'string') return <span className="break-words">{v}</span>;
  if (Array.isArray(v)) return v.length ? <span className="break-words">{v.map((x) => (typeof x === 'object' ? JSON.stringify(x) : String(x))).join(', ')}</span> : <span className="text-muted-foreground">none</span>;
  // an object: small inner list; shares (0-1) under "explained" read as percentages
  return (
    <span className="grid gap-0.5">
      {Object.entries(v as Record<string, unknown>).map(([kk, x]) => (
        <span key={kk} className="flex justify-between gap-3"><span className="text-muted-foreground">{label(kk)}</span>
          <span className="font-mono">{k === 'explained' && typeof x === 'number' ? `${Math.round(x * 100)} %` : typeof x === 'number' ? num(x) : String(x)}</span></span>
      ))}
    </span>
  );
}

function StepCard({ name, v, secs, share, slowest }: { name: string; v: Record<string, unknown>; secs: number | null; share: number; slowest: boolean }) {
  const m = name.match(/^([\d-]+[a-z]?)\s+(.*)$/);
  const no = m ? m[1] : '', title = (m ? m[2] : name).replace(/\s*\((.*)\)$/, '');
  const agent = /claude/i.test(name);
  const skipped = typeof v.skipped === 'string';
  const entries = Object.entries(v).filter(([k]) => k !== 'skipped');
  return (
    <Card className={cn('gap-3 p-5', skipped && 'bg-secondary/40')}>
      <div className="flex items-start gap-3">
        <span className="grid size-9 shrink-0 place-items-center rounded-full bg-secondary font-mono text-xs font-semibold">{no || '•'}</span>
        <div className="min-w-0 flex-1">
          <div className="text-[15px] leading-tight font-semibold">{title.replace(/^./, (c) => c.toUpperCase())}</div>
          <div className="mt-1 flex flex-wrap items-center gap-1.5">
            <Badge variant={agent ? 'warning' : 'success'} className="!px-2 text-[10.5px]">{agent ? <><Bot className="size-3" />AI agent</> : <><Code2 className="size-3" />code</>}</Badge>
            {skipped && <Badge variant="secondary">skipped</Badge>}
            {typeof v.status === 'string' && <Badge variant={v.status === 'ok' ? 'success' : 'secondary'}>{String(v.status)}</Badge>}
          </div>
        </div>
        {secs != null && <span className="grid justify-items-end gap-1 text-right">
          <span className={cn('inline-flex items-center gap-1 font-mono text-xs', slowest ? 'font-semibold text-foreground' : 'text-muted-foreground')}><Clock className="size-3" />{fmtSecs(secs)}</span>
          <span className="h-1 w-20 overflow-hidden rounded-full bg-secondary"><span className="block h-full rounded-full bg-ink/45" style={{ width: `${Math.max(3, share * 100)}%` }} /></span>
          {slowest && <span className="text-[10.5px] text-muted-foreground">slowest step</span>}
        </span>}
      </div>
      {skipped ? <p className="!m-0 text-sm text-muted-foreground">{String(v.skipped)}</p> : (
        <div className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-sm">
          {entries.filter(([k]) => k !== 'status').map(([k, x]) => (
            <span key={k} className="contents"><span className="text-muted-foreground">{label(k)}</span><span className="text-right font-mono text-[13px]"><Val k={k} v={x} /></span></span>
          ))}
          {!entries.length && <span className="col-span-2 text-muted-foreground">Nothing to report.</span>}
        </div>
      )}
    </Card>
  );
}

function Stat({ label: l, value, sub, accent }: { label: string; value: React.ReactNode; sub?: React.ReactNode; accent?: boolean }) {
  return (
    <Card className={cn('gap-1 p-5', accent && 'border-transparent bg-gradient-to-br from-[#87a493] to-[#5d8169] text-white')}>
      <div className={cn('text-[13px]', accent ? 'text-white/85' : 'text-muted-foreground')}>{l}</div>
      <div className="text-[24px] font-bold tracking-tight">{value}</div>
      {sub && <div className={cn('text-xs', accent ? 'text-white/75' : 'text-muted-foreground')}>{sub}</div>}
    </Card>
  );
}

export function Run({ me }: { me: Me }) {
  const { id } = useParams();
  const [d, setD] = useState<Detail | null>(null);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    try { setD(await api<Detail>(`/runs/${id}`)); } catch (e) { setError((e as Error).message); }
  }, [id]);
  useEffect(() => { load(); }, [load]);
  const active = d && ['queued', 'running'].includes(d.run.status);
  useEffect(() => {
    if (!active) return;
    const t = setInterval(load, 4000);               // ask again every 4 s while the engine works
    return () => clearInterval(t);
  }, [active, load]);

  if (!d) return <section>{error ? <p className="error">{error}</p> : <p className="muted">Loading…</p>}</section>;
  const { run, outputs, product, llm_calls } = d;
  const S = run.summary || {};
  const cost = S.stages?.['5 cost'];
  const pics = outputs.filter((o) => o.file_name.toLowerCase().endsWith('.png'));
  const mbf = outputs.find((o) => o.file_name === 'MBF_costing.xlsx');
  const cancel = async () => { try { await api(`/runs/${run.id}/cancel`, { method: 'POST' }); load(); } catch (e) { setError((e as Error).message); } };
  const dl = (o: Output) => downloadFile(o).catch((e) => setError(e.message));

  // seconds per step: from the summary, or from the live progress while running
  const timing: Record<string, number> = { ...(S.timing || {}) };
  for (const e of run.progress || []) if (typeof e.secs === 'number' && timing[e.step] == null) timing[e.step] = e.secs;
  const totalSecs = Object.values(timing).reduce((n, x) => n + x, 0);
  const slowest = Object.entries(timing).sort((a, b) => b[1] - a[1])[0]?.[0];
  const wall = run.started_at && run.finished_at ? (new Date(run.finished_at).getTime() - new Date(run.started_at).getTime()) / 1000 : S.seconds ?? null;
  const steps = Object.entries((S.stages || {}) as Record<string, Record<string, unknown>>).sort(([a], [b]) => parseFloat(a) - parseFloat(b) || a.localeCompare(b));
  // agent steps first in time: they run before the rules (1-2) even though their numbers overlap
  steps.sort(([a], [b]) => { const ia = (run.progress || []).findIndex((e) => e.step === a), ib = (run.progress || []).findIndex((e) => e.step === b);
    return ia >= 0 && ib >= 0 ? ia - ib : 0; });
  const spend = llm_calls.reduce((n, c) => n + (c.cost_usd || 0), 0);
  const tok = llm_calls.reduce((n, c) => n + c.input_tokens + c.cache_read_tokens + c.cache_write_tokens + c.output_tokens, 0);

  return (
    <div className="grid gap-5">
      {/* header */}
      <Card className="flex flex-wrap items-center gap-3 p-5">
        <div className="min-w-0 flex-1">
          <div className="text-xs text-muted-foreground"><Link to={`/products/${product.id}`} className="!text-muted-foreground hover:!text-primary">{product.code} · {product.name}</Link></div>
          <div className="mt-0.5 flex flex-wrap items-center gap-2"><b className="text-lg tracking-tight">Run {run.id}</b>
            <Badge variant={STATUS_BADGE[run.status] || 'secondary'}>{STATUS_TEXT[run.status] || run.status}</Badge>
            {run.use_llm && <Badge variant="warning"><Bot className="size-3" />AI agents</Badge>}
            {run.kind === 'compare' && <Badge variant="info">comparison</Badge>}</div>
        </div>
        {mbf && <Button onClick={() => dl(mbf)}><Download />Costing (MBF .xlsx)</Button>}
        {run.kind !== 'compare' && <Button asChild variant="outline"><Link to={`/studio/${run.id}`} className="!text-foreground">Open in the studio</Link></Button>}
        {active && me.permissions.includes('runs.start') && <Button variant="ghost" onClick={cancel}>Cancel</Button>}
      </Card>
      {error && <div className="blockbar failed !mb-0"><span>{error}</span></div>}
      {run.status === 'queued' && <div className="blockbar !mb-0"><span>{run.dispatch_note}</span></div>}
      {run.status === 'running' && <div className="blockbar !mb-0"><span>The engine is working; this page refreshes by itself.</span></div>}
      {run.blocked_reason && <div className="blockbar !mb-0"><span><b>Blocked.</b> {run.blocked_reason}</span></div>}
      {run.error && <div className="blockbar failed !mb-0"><span><b>Failed.</b> {run.error}</span></div>}

      {/* key numbers */}
      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Factory selling price" accent value={cost?.totals?.selling != null ? `$${Number(cost.totals.selling).toFixed(2)}` : '-'} sub="USD per piece · unvalidated" />
        <Stat label="Direct material" value={cost?.totals?.dm != null ? `$${Number(cost.totals.dm).toFixed(2)}` : '-'} sub={cost ? `${cost.formula_errors ?? 0} formula errors in the MBF · ${num(Number(cost.totals?.fx || 0))} IDR/USD` : 'no costing in this run'} />
        <Stat label="Time taken" value={wall != null ? fmtSecs(wall) : active ? 'running…' : '-'} sub={slowest ? `slowest: ${slowest.replace(/^[\d-]+[a-z]?\s+/, '').replace(/\s*\(.*\)$/, '')} (${fmtSecs(timing[slowest])})` : 'step times are recorded from this version on'} />
        <Stat label="AI spend" value={spend ? `$${spend.toFixed(3)}` : '-'} sub={tok ? `${tok.toLocaleString()} tokens · ${llm_calls.length} calls` : run.use_llm ? 'no call recorded' : 'AI agents not used'} />
      </div>

      {/* about this run */}
      <Card className="p-5">
        <div className="grid gap-x-8 gap-y-3 text-sm sm:grid-cols-2 xl:grid-cols-4">
          {[
            ['Stop after', `stage ${run.until_stage}`],
            ['Queued', new Date(run.created_at).toLocaleString()],
            ['Started', run.started_at ? new Date(run.started_at).toLocaleString() : '-'],
            ['Finished', run.finished_at ? new Date(run.finished_at).toLocaleString() : '-'],
            ['Buyer table', S.buyer_table || 'none'],
            ['Price book', S.price_book || 'the form month'],
            ['Rulebook', S.rulebook ? `${S.rulebook.version} (${S.rulebook.sha})` : '-'],
            ['Worker', run.worker || '-'],
          ].map(([k, v]) => <div key={k}><div className="text-xs text-muted-foreground">{k}</div><div className="font-medium break-words">{v}</div></div>)}
        </div>
        {run.github_run_url && <a className="mt-3 inline-flex items-center gap-1 text-sm" href={run.github_run_url} target="_blank" rel="noreferrer">Worker log on GitHub <ExternalLink className="size-3.5" /></a>}
        <p className="!mt-3 !mb-0 text-xs text-muted-foreground">Unvalidated: the engine's costing is a draft for R&amp;D to check.</p>
      </Card>

      {(run.status === 'blocked' || (run.status === 'done' && run.until_stage === 0)) && (
        <Review productId={product.id} runId={run.id} until={run.until_stage} useLlm={run.use_llm} outputs={outputs} canEdit={me.permissions.includes('products.edit')}
          reason={run.blocked_reason} aiRun={run.use_llm && !run.input_files?.parts && !run.input_files?.key_numbers} />
      )}

      {/* each step as a card, with its time */}
      {steps.length > 0 && (
        <div className="grid gap-3">
          <div className="flex flex-wrap items-baseline gap-2"><b className="text-base">What each step found</b>
            <span className="text-sm text-muted-foreground">in the order they ran{totalSecs ? ` · steps took ${fmtSecs(totalSecs)} in all` : ''}</span></div>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {steps.map(([k, v]) => <StepCard key={k} name={k} v={v || {}} secs={timing[k] ?? null} share={totalSecs ? (timing[k] || 0) / totalSecs : 0} slowest={k === slowest && Object.keys(timing).length > 1} />)}
          </div>
        </div>
      )}

      {S.score && <ScoreTable score={S.score} prediction={S.prediction} blind={run.blind} />}

      {(run.use_llm || llm_calls.length > 0) && <ClaudeCard calls={llm_calls} usage={S.llm_usage} />}

      {pics.length > 0 && (
        <CollapsibleCard title={<span className="inline-flex items-center gap-2"><ImageIcon className="size-4" />Pictures</span>} description="The redraw over the drawing, sections and clusters: click one to open it full size" meta={`${pics.length}`}>
          <div className="pics">{pics.map((p) => <Picture key={p.id} file={p} />)}</div>
        </CollapsibleCard>
      )}

      {outputs.length > 0 && (
        <CollapsibleCard title="Files" description="Everything the run kept, to download" meta={`${outputs.length} files`}>
          <DataTable rows={outputs} rowKey={(o) => o.id} initialSort={{ key: 'name', dir: 'asc' }} maxHeight={420} filterPlaceholder="Filter files" cols={[
            { key: 'name', header: 'File', sort: (o) => o.file_name, cell: (o) => <span className="font-medium">{o.file_name}</span> },
            { key: 'type', header: 'Type', sort: (o) => o.file_name.split('.').pop() || '', cell: (o) => <span className="font-mono text-xs uppercase">{o.file_name.split('.').pop()}</span> },
            { key: 'size', header: 'Size', align: 'right', sort: (o) => o.size_bytes, text: () => '', cell: (o) => size(o.size_bytes) },
            { key: 'dl', header: '', align: 'right', cell: (o) => <Button size="sm" variant="ghost" onClick={() => dl(o)}><Download />Download</Button> },
          ]} />
        </CollapsibleCard>
      )}
      {run.log && <CollapsibleCard title="Engine messages" description="The worker's log of this run" defaultOpen={false}><pre className="!m-0 max-h-[480px] overflow-auto">{run.log}</pre></CollapsibleCard>}
    </div>
  );
}

function ClaudeCard({ calls, usage }: { calls: LlmCall[]; usage?: { tokens: number; cost_usd: number; cache_hits: number; answered: number } }) {
  const tokens = calls.reduce((n, c) => n + c.input_tokens + c.cache_read_tokens + c.cache_write_tokens + c.output_tokens, 0);
  const cost = calls.reduce((n, c) => n + (c.cost_usd || 0), 0);
  const notSent = !calls.length;
  return (
    <Card className="gap-3 p-5">
      <b className="text-base">AI tokens, cost and time per call</b>
      {notSent ? (
        <p className="muted">No call was made. Either nothing needed asking, the API key is not set, or sending drawing content is off
          (setting <code>llm.send_drawing_content</code>, D-02). The stages table says which.</p>
      ) : (
        <>
          <p>{calls.length} {calls.length === 1 ? 'question' : 'questions'} · {calls.filter((c) => c.cache_hit).length} answered from the cache · {tokens.toLocaleString()} tokens · <b>{cost.toFixed(4)} USD</b>
            {usage && usage.tokens !== undefined && <span className="muted"> (engine count: {usage.tokens.toLocaleString()} tokens)</span>}</p>
          <DataTable rows={calls} rowKey={(_, i) => i} maxHeight={420} filterPlaceholder="Filter calls" cols={[
            { key: 'stage', header: 'Step', sort: (c) => c.stage, cell: (c) => c.stage },
            { key: 'task', header: 'Agent', sort: (c) => c.task, cell: (c) => c.task },
            { key: 'status', header: 'Result', sort: (c) => c.status, text: (c) => `${c.status} ${c.note || ''}`, cell: (c) => <>{c.status}{c.cache_hit ? ' (cache)' : ''}{c.note ? <span className="text-muted-foreground"> · {c.note}</span> : ''}</> },
            { key: 'ms', header: 'Time', align: 'right', sort: (c) => c.duration_ms, text: () => '', cell: (c) => <span className="font-mono">{c.duration_ms ? fmtSecs(c.duration_ms / 1000) : '-'}</span> },
            { key: 'tok', header: 'Tokens in / cached / out', align: 'right', sort: (c) => c.input_tokens + c.output_tokens, text: () => '',
              cell: (c) => <span className="font-mono">{c.input_tokens.toLocaleString()} / {c.cache_read_tokens.toLocaleString()} / {c.output_tokens.toLocaleString()}</span> },
            { key: 'usd', header: 'USD', align: 'right', sort: (c) => c.cost_usd, text: () => '', cell: (c) => <span className="font-mono">{c.cost_usd == null ? '' : c.cost_usd.toFixed(4)}</span> },
          ]} />
        </>
      )}
      <p className="!m-0 text-xs text-muted-foreground">The AI agents' answers are suggestions: they never acknowledge a note or resolve a drawing item by themselves.</p>
    </Card>
  );
}
