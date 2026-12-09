import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api';
import type { Prediction, ScoreData } from './Score';

interface Gate { id: number; holdout_set: string; label: string; git_ref: string | null; status: string; mean_part: number | null; mean_size: number | null;
  median_cost_usd: number | null; verdict: string[] | null; created_at: string }
interface T { run_id: number; blind: boolean; finished_at: string; product_id: number; code: string; name: string; buyer: string; score: ScoreData | null; rulebook: string; prediction: Prediction | null }
const pct = (x?: number) => (typeof x === 'number' ? `${Math.round(100 * x)}%` : '–');

export function Tests() {
  const [rows, setRows] = useState<T[]>([]);
  const [gates, setGates] = useState<Gate[]>([]);
  const [sizes, setSizes] = useState<Record<string, number>>({});
  const [error, setError] = useState('');
  useEffect(() => {
    api<{ tests: T[] }>('/tests').then((d) => setRows(d.tests)).catch((e) => setError(e.message));
    api<{ gate_runs: Gate[]; set_sizes: Record<string, number> }>('/gate-runs').then((d) => { setGates(d.gate_runs); setSizes(d.set_sizes); }).catch((e) => setError(e.message));
  }, []);
  const blind = rows.filter((r) => r.blind), other = rows.filter((r) => !r.blind);
  const table = (list: T[]) => (
    <table>
      <thead><tr><th>Product</th><th>Buyer</th><th>Run</th><th>Rulebook</th><th>Part score (predicted)</th><th>Size (predicted)</th><th>Price vs R&amp;D (predicted)</th></tr></thead>
      <tbody>
        {list.map((r) => {
          const p = r.prediction?.part != null ? r.prediction : null, s = r.score;
          const sell = s?.price?.selling;
          return (
            <tr key={r.run_id}>
              <td><Link to={`/products/${r.product_id}`}>{r.code}</Link> {r.name}</td><td>{r.buyer}</td>
              <td><Link to={`/runs/${r.run_id}`}>Run {r.run_id}</Link></td><td>{r.rulebook}</td>
              <td><b>{pct(s?.agg?.part)}</b> {p && <span className="muted">({p.part}%)</span>}</td>
              <td><b>{pct(s?.agg?.size)}</b> {p && <span className="muted">({p.size}%)</span>}</td>
              <td><b>{sell ? `${sell.diff_pct > 0 ? '+' : ''}${sell.diff_pct}%` : '–'}</b> {p && <span className="muted">(±{p.price_pct}%)</span>}</td>
            </tr>
          );
        })}
        {!list.length && <tr><td colSpan={7} className="muted">None yet.</td></tr>}
      </tbody>
    </table>
  );
  return (
    <section>
      <h2>Blind tests</h2>
      <p className="muted">Only blind runs count as tests: the prediction was locked before R&amp;D's sheet was uploaded, and this was the first run scored against it. Decision gate: out-of-sample size at least 75% on known collections.</p>
      {error && <p className="error">{error}</p>}
      {table(blind)}
      <h3>In-sample reruns (not tests)</h3>
      {table(other)}
      <h3>Holdout gate runs</h3>
      <p className="muted">Development set: {sizes.development || 0} products (gates every change to settings, prompts and the rulebook: mean part and size may fall at most 2 points, one product at most 5).
        Sealed set: {sizes.sealed || 0} products (milestones only). Run by <code>python -m ladder.holdout</code> or the holdout-gate workflow.</p>
      <table>
        <thead><tr><th>When</th><th>Set</th><th>What</th><th>Result</th><th>Mean part</th><th>Mean size</th><th>Median Claude cost</th></tr></thead>
        <tbody>
          {gates.map((g) => (
            <tr key={g.id}>
              <td className="nowrap">{new Date(g.created_at).toLocaleString()}</td><td>{g.holdout_set}</td>
              <td>{g.label}{g.git_ref && <span className="muted"> ({g.git_ref})</span>}</td>
              <td><span className={`pill ${g.status === 'passed' || g.status === 'baseline' ? 'done' : g.status === 'running' ? 'running' : 'failed'}`}>{g.status}</span>
                {g.verdict && <details><summary className="muted">why</summary><ul>{g.verdict.map((v, i) => <li key={i} className="mono">{v}</li>)}</ul></details>}</td>
              <td>{g.mean_part ?? '-'}</td><td>{g.mean_size ?? '-'}</td><td>{g.median_cost_usd == null ? '-' : `${g.median_cost_usd.toFixed(4)} USD`}</td>
            </tr>
          ))}
          {!gates.length && <tr><td colSpan={7} className="muted">No gate run yet. Mark R&amp;D's holdout products on their product pages first.</td></tr>}
        </tbody>
      </table>
    </section>
  );
}
