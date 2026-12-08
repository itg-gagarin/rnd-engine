import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api';
import type { Prediction, ScoreData } from './Score';

interface T { run_id: number; blind: boolean; finished_at: string; product_id: number; code: string; name: string; buyer: string; score: ScoreData | null; rulebook: string; prediction: Prediction | null }
const pct = (x?: number) => (typeof x === 'number' ? `${Math.round(100 * x)}%` : '–');

export function Tests() {
  const [rows, setRows] = useState<T[]>([]);
  const [error, setError] = useState('');
  useEffect(() => { api<{ tests: T[] }>('/tests').then((d) => setRows(d.tests)).catch((e) => setError(e.message)); }, []);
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
    </section>
  );
}
