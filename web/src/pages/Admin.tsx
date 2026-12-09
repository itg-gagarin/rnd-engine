import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api';
import { size } from '../files';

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
      <h2>Admin</h2>
      <div className="card">
        <h3>Database space</h3>
        <div className="meter"><span className={s.warn ? 'warn' : ''} style={{ width: `${Math.min(100, pct)}%` }} /></div>
        <p>{size(s.used_bytes)} of {size(s.limit_bytes)} used ({pct}%).{' '}
          {s.warn ? <b className="error">Over {Math.round(100 * s.warn_share)}%: delete old products or files, or move to a larger plan (D-12).</b>
                  : <span className="muted">Warning at {Math.round(100 * s.warn_share)}%. The limit is the DB_STORAGE_LIMIT_MB setting: check it against the Neon dashboard.</span>}</p>
        <table>
          <thead><tr><th>Kind of file</th><th>Files</th><th>Space</th></tr></thead>
          <tbody>{s.files.map((f) => <tr key={f.kind}><td>{f.kind}</td><td>{f.files}</td><td>{size(f.bytes)}</td></tr>)}
            {!s.files.length && <tr><td colSpan={3} className="muted">No files yet.</td></tr>}</tbody>
        </table>
        <p className="muted">{d.counts.products} products · {d.counts.users} people · runs: {Object.entries(d.runs).map(([k, n]) => `${n} ${k}`).join(', ') || 'none'}</p>
      </div>
      <div className="card">
        <h3 style={{ marginTop: 0 }}>Claude, last 30 days</h3>
        <p>{d.claude.calls} questions in {d.claude.runs} runs · {d.claude.cache_hits} from the answer cache · {d.claude.tokens.toLocaleString()} tokens ·{' '}
          <b>{d.claude.cost_usd.toFixed(2)} USD</b> · median per run {d.claude.median_cost_usd_per_run == null ? '-' : `${d.claude.median_cost_usd_per_run.toFixed(4)} USD`}
          {d.claude.problems > 0 && <span className="error"> · {d.claude.problems} declined, invalid or failed</span>}</p>
        <p className="muted">Since the start: {d.claude.all_time.calls} calls · {d.claude.all_time.tokens.toLocaleString()} tokens · <b>{d.claude.all_time.cost_usd.toFixed(2)} USD</b></p>
        {d.claude.by_stage.length > 0 && (
          <table>
            <thead><tr><th>Step (last 30 days)</th><th className="num">Calls</th><th className="num">Tokens</th><th className="num">USD</th></tr></thead>
            <tbody>{d.claude.by_stage.map((x) => <tr key={x.stage}><td>{x.stage}</td><td className="num">{x.calls}</td><td className="num">{x.tokens.toLocaleString()}</td><td className="num">{x.cost_usd.toFixed(4)}</td></tr>)}</tbody>
          </table>
        )}
        <p className="muted">Prices from engine/standards/llm_prices.json. No prompt or answer text is stored (D-15).</p>
      </div>
      <h3>Runs waiting or running for more than {d.stuck_minutes} minutes</h3>
      <table>
        <tbody>{d.stuck.map((r) => <tr key={r.id}><td><Link to={`/runs/${r.id}`}>Run {r.id}</Link></td><td>{r.code}</td><td>{r.status}</td><td className="muted">{r.dispatch_note}</td></tr>)}
          {!d.stuck.length && <tr><td className="muted">None. (If runs wait here, no worker is taking them: check the GitHub Actions secrets or start a poll worker.)</td></tr>}</tbody>
      </table>
      <h3>Failed runs, last 7 days</h3>
      <table>
        <tbody>{d.failed.map((r) => <tr key={r.id}><td><Link to={`/runs/${r.id}`}>Run {r.id}</Link></td><td>{r.code}</td><td>{r.error}</td></tr>)}
          {!d.failed.length && <tr><td className="muted">None.</td></tr>}</tbody>
      </table>
    </section>
  );
}
