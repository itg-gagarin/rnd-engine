import { CollapsibleCard } from '@/components/ui/collapsible-card';
import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { api, type Me } from '../api';
import { downloadFile, fetchBlob, size, type StoredFile } from '../files';
import { Review } from './Review';
import { ScoreTable } from './Score';

interface RunRow {
  id: number; product_id: number; status: string; until_stage: number; dispatch_note: string | null; worker: string | null;
  github_run_url: string | null; summary: any; blind: boolean | null; use_llm: boolean; blocked_reason: string | null; error: string | null; log: string | null;
  started_at: string | null; finished_at: string | null; created_at: string;
}
interface Output extends StoredFile { size_bytes: number }
interface LlmCall { stage: string; task: string; model: string; status: string; cache_hit: boolean; batch: boolean; input_tokens: number; cache_read_tokens: number;
  cache_write_tokens: number; output_tokens: number; cost_usd: number | null; duration_ms: number | null; note: string | null }
interface Detail { run: RunRow; outputs: Output[]; product: { id: number; code: string; name: string }; llm_calls: LlmCall[] }

export const STATUS_TEXT: Record<string, string> = {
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

const fmt = (v: unknown) => (typeof v === 'object' && v !== null ? Object.entries(v).map(([k, x]) => `${k}: ${typeof x === 'object' ? JSON.stringify(x) : x}`).join(' · ') : String(v));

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

  return (
    <section>
      <p><Link to={`/products/${product.id}`}>← {product.code} · {product.name}</Link></p>
      <div className="headline">
        <h2>Run {run.id} <span className={`pill ${run.status}`}>{STATUS_TEXT[run.status] || run.status}</span></h2>
        {active && me.permissions.includes('runs.start') && <button className="link danger" onClick={cancel}>Cancel</button>}
      </div>
      <div className="banner inline">Unvalidated: the engine's costing is a draft for R&amp;D to check. Accuracy rests on 2 blind tests so far (about ±10 points).</div>
      {error && <p className="error">{error}</p>}

      <div className="card facts">
        <span>Stop after stage <b>{run.until_stage}</b></span>
        <span>Queued <b>{new Date(run.created_at).toLocaleString()}</b></span>
        {run.finished_at && <span>Finished <b>{new Date(run.finished_at).toLocaleString()}</b></span>}
        {run.worker && <span>Worker <b>{run.worker}</b>{run.github_run_url && <> (<a href={run.github_run_url} target="_blank" rel="noreferrer">GitHub</a>)</>}</span>}
        {S.rulebook && <span>Rulebook <b>{S.rulebook.version}</b> ({S.rulebook.sha})</span>}
      </div>

      {run.status === 'queued' && <p className="muted">{run.dispatch_note}</p>}
      {run.status === 'running' && <p className="muted">The engine is working; this page refreshes by itself (usually 1-3 minutes).</p>}
      {run.blocked_reason && <div className="card alert"><b>Blocked.</b> {run.blocked_reason}</div>}
      {run.error && <div className="card alert"><b>Failed.</b> {run.error}</div>}
      {(run.status === 'blocked' || (run.status === 'done' && run.until_stage === 0)) && (
        <Review productId={product.id} runId={run.id} until={run.until_stage} useLlm={run.use_llm} outputs={outputs} canEdit={me.permissions.includes('products.edit')} />
      )}

      {(run.use_llm || llm_calls.length > 0) && <ClaudeCard calls={llm_calls} usage={S.llm_usage} />}

      {cost?.totals && (
        <div className="card totals">
          <div><span className="muted">Selling price</span><b>{cost.totals.selling?.toFixed?.(2) ?? cost.totals.selling} USD</b></div>
          <div><span className="muted">Direct material</span><b>{cost.totals.dm?.toFixed?.(2) ?? cost.totals.dm} USD</b></div>
          <div><span className="muted">Exchange rate</span><b>{cost.totals.fx}</b></div>
          <div><span className="muted">Formula errors in the MBF</span><b>{cost.formula_errors}</b></div>
          {mbf && <button onClick={() => downloadFile(mbf).catch((e) => setError(e.message))}>Download MBF</button>}
        </div>
      )}

      {S.score && <ScoreTable score={S.score} prediction={S.prediction} blind={run.blind} />}

      {S.stages && (
        <CollapsibleCard title="What each step found" description="The engine's own record of every step" meta={`${Object.keys(S.stages).length} steps`} defaultOpen={false}>
          <table>
            <tbody>{Object.entries(S.stages).sort(([a], [b]) => parseFloat(a) - parseFloat(b) || a.localeCompare(b)).map(([k, v]) => <tr key={k}><th className="nowrap">{k}</th><td>{fmt(v)}</td></tr>)}</tbody>
          </table>
        </CollapsibleCard>
      )}

      {pics.length > 0 && (<CollapsibleCard title="Pictures" description="The redraw over the drawing, sections and clusters" meta={`${pics.length}`} defaultOpen={false}><div className="pics">{pics.map((p) => <Picture key={p.id} file={p} />)}</div></CollapsibleCard>)}

      {outputs.length > 0 && (
        <CollapsibleCard title="Files" description="Everything the run kept, to download" meta={`${outputs.length} files`} defaultOpen={false}>
          <table>
            <tbody>{outputs.map((o) => (
              <tr key={o.id}><td>{o.file_name}</td><td>{size(o.size_bytes)}</td>
                <td><button className="link" onClick={() => downloadFile(o).catch((e) => setError(e.message))}>Download</button></td></tr>
            ))}</tbody>
          </table>
        </CollapsibleCard>
      )}
      {run.log && <CollapsibleCard title="Engine messages" description="The worker's log of this run" defaultOpen={false}><pre className="!m-0">{run.log}</pre></CollapsibleCard>}
    </section>
  );
}

function ClaudeCard({ calls, usage }: { calls: LlmCall[]; usage?: { tokens: number; cost_usd: number; cache_hits: number; answered: number } }) {
  const tokens = calls.reduce((n, c) => n + c.input_tokens + c.cache_read_tokens + c.cache_write_tokens + c.output_tokens, 0);
  const cost = calls.reduce((n, c) => n + (c.cost_usd || 0), 0);
  const notSent = !calls.length;
  return (
    <div className="card">
      <h3 style={{ marginTop: 0 }}>AI tokens and cost</h3>
      {notSent ? (
        <p className="muted">No call was made. Either nothing needed asking, the API key is not set, or sending drawing content is off
          (setting <code>llm.send_drawing_content</code>, D-02). The stages table says which.</p>
      ) : (
        <>
          <p>{calls.length} {calls.length === 1 ? 'question' : 'questions'} · {calls.filter((c) => c.cache_hit).length} answered from the cache · {tokens.toLocaleString()} tokens · <b>{cost.toFixed(4)} USD</b>
            {usage && usage.tokens !== undefined && <span className="muted"> (engine count: {usage.tokens.toLocaleString()} tokens)</span>}</p>
          <details><summary>Each call</summary>
            <table>
              <thead><tr><th>Stage</th><th>Task</th><th>Model</th><th>Result</th><th>Tokens in / cached / out</th><th>USD</th></tr></thead>
              <tbody>{calls.map((c, i) => (
                <tr key={i}><td>{c.stage}</td><td>{c.task}</td><td>{c.model}</td><td>{c.status}{c.cache_hit ? ' (cache)' : ''}{c.note ? ` - ${c.note}` : ''}</td>
                  <td>{c.input_tokens} / {c.cache_read_tokens} / {c.output_tokens}</td><td>{c.cost_usd == null ? '' : c.cost_usd.toFixed(4)}</td></tr>
              ))}</tbody>
            </table>
          </details>
        </>
      )}
      <p className="muted">The AI agents' answers are suggestions: they never acknowledge a note or resolve a drawing item by themselves.</p>
    </div>
  );
}
