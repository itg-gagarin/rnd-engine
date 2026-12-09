import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api';
import { size } from '../files';
import { DataTable, type Col } from '@/components/ui/data-table';

interface Overview {
  storage: { used_bytes: number; limit_bytes: number; share: number; warn: boolean; warn_share: number; files: { kind: string; files: number; bytes: number }[] };
  runs: Record<string, number>; counts: { products: number; users: number }; stuck_minutes: number;
  stuck: { id: number; status: string; created_at: string; dispatch_note: string | null; code: string }[];
  failed: { id: number; error: string | null; finished_at: string; code: string }[];
  claude: { calls: number; cache_hits: number; cost_usd: number; runs: number; tokens: number; problems: number; median_cost_usd_per_run: number | null;
            all_time: { calls: number; cost_usd: number; tokens: number }; by_stage: { stage: string; calls: number; cost_usd: number; tokens: number }[] };
}

export function Admin() {
  const [d, setD] = useState<Overview | null>(null);
  const [error, setError] = useState('');
  useEffect(() => { api<Overview>('/admin/overview').then(setD).catch((e) => setError(e.message)); }, []);
  if (!d) return <section>{error ? <p className="error">{error}</p> : <p className="muted">Loading…</p>}</section>;
  const s = d.storage, pct = Math.round(100 * s.share);
  return (
    <section>
      <div className="card">
        <h3>Database space</h3>
        <div className="meter"><span className={s.warn ? 'warn' : ''} style={{ width: `${Math.min(100, pct)}%` }} /></div>
        <p>{size(s.used_bytes)} of {size(s.limit_bytes)} used ({pct}%).{' '}
          {s.warn ? <b className="error">Over {Math.round(100 * s.warn_share)}%: delete old products or files, or move to a larger plan (D-12).</b>
                  : <span className="muted">Warning at {Math.round(100 * s.warn_share)}%. The limit is the DB_STORAGE_LIMIT_MB setting: check it against the Neon dashboard.</span>}</p>
        <DataTable rows={s.files} rowKey={(f) => f.kind} initialSort={{ key: 'bytes', dir: 'desc' }} maxHeight={320} empty="No files yet." cols={[
          { key: 'kind', header: 'Kind of file', sort: (f) => f.kind, cell: (f) => f.kind },
          { key: 'files', header: 'Files', align: 'right', sort: (f) => f.files, text: () => '', cell: (f) => f.files },
          { key: 'bytes', header: 'Space', align: 'right', sort: (f) => f.bytes, text: () => '', cell: (f) => size(f.bytes) },
        ]} />
        <p className="muted">{d.counts.products} products · {d.counts.users} people · runs: {Object.entries(d.runs).map(([k, n]) => `${n} ${k}`).join(', ') || 'none'}</p>
      </div>
      <div className="card">
        <h3 style={{ marginTop: 0 }}>AI tokens, last 30 days</h3>
        <p>{d.claude.calls} questions in {d.claude.runs} runs · {d.claude.cache_hits} from the answer cache · {d.claude.tokens.toLocaleString()} tokens ·{' '}
          <b>{d.claude.cost_usd.toFixed(2)} USD</b> · median per run {d.claude.median_cost_usd_per_run == null ? '-' : `${d.claude.median_cost_usd_per_run.toFixed(4)} USD`}
          {d.claude.problems > 0 && <span className="error"> · {d.claude.problems} declined, invalid or failed</span>}</p>
        <p className="muted">Since the start: {d.claude.all_time.calls} calls · {d.claude.all_time.tokens.toLocaleString()} tokens · <b>{d.claude.all_time.cost_usd.toFixed(2)} USD</b></p>
        {d.claude.by_stage.length > 0 && (
          <DataTable rows={d.claude.by_stage} rowKey={(x) => x.stage} initialSort={{ key: 'usd', dir: 'desc' }} maxHeight={320} cols={[
            { key: 'stage', header: 'Step (last 30 days)', sort: (x) => x.stage, cell: (x) => x.stage },
            { key: 'calls', header: 'Calls', align: 'right', sort: (x) => x.calls, text: () => '', cell: (x) => x.calls },
            { key: 'tokens', header: 'Tokens', align: 'right', sort: (x) => x.tokens, text: () => '', cell: (x) => x.tokens.toLocaleString() },
            { key: 'usd', header: 'USD', align: 'right', sort: (x) => x.cost_usd, text: () => '', cell: (x) => x.cost_usd.toFixed(4) },
          ]} />
        )}
        <p className="muted">Prices from engine/standards/llm_prices.json. No prompt or answer text is stored (D-15).</p>
      </div>
      <h3>Runs waiting or running for more than {d.stuck_minutes} minutes</h3>
      <DataTable rows={d.stuck} rowKey={(r) => r.id} initialSort={{ key: 'run', dir: 'desc' }} maxHeight={360}
        empty="None. (If runs wait here, no worker is taking them: check the GitHub Actions secrets or start a poll worker.)" cols={[
          { key: 'run', header: 'Run', sort: (r) => r.id, text: (r) => `Run ${r.id}`, cell: (r) => <Link to={`/runs/${r.id}`}>Run {r.id}</Link> },
          { key: 'code', header: 'Product', sort: (r) => r.code, cell: (r) => r.code },
          { key: 'status', header: 'Status', sort: (r) => r.status, cell: (r) => r.status },
          { key: 'note', header: 'Note', text: (r) => r.dispatch_note || '', cell: (r) => <span className="muted">{r.dispatch_note}</span> },
        ]} />
      <h3>Failed runs, last 7 days</h3>
      <DataTable rows={d.failed} rowKey={(r) => r.id} initialSort={{ key: 'run', dir: 'desc' }} maxHeight={360} empty="None." cols={[
        { key: 'run', header: 'Run', sort: (r) => r.id, text: (r) => `Run ${r.id}`, cell: (r) => <Link to={`/runs/${r.id}`}>Run {r.id}</Link> },
        { key: 'code', header: 'Product', sort: (r) => r.code, cell: (r) => r.code },
        { key: 'error', header: 'What went wrong', text: (r) => r.error || '', cell: (r) => r.error },
      ]} />
    </section>
  );
}
