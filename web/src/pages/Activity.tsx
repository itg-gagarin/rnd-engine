import { useEffect, useState } from 'react';
import { api } from '../api';

interface Entry { id: number; action: string; entity: string; entity_id: number | null; before: unknown; after: unknown; created_at: string; actor_name: string | null }

// long before/after values are cut to one line; the full value is in the tooltip
const show = (x: unknown) => { const t = x == null ? '' : JSON.stringify(x); return t.length > 120 ? t.slice(0, 117) + '…' : t; };
const full = (x: unknown) => (x == null ? '' : JSON.stringify(x, null, 1));

export function Activity() {
  const [entries, setEntries] = useState<Entry[]>([]);
  const [error, setError] = useState('');
  const [n, setN] = useState(50);
  useEffect(() => { api<{ entries: Entry[] }>('/audit?limit=200').then((d) => setEntries(d.entries)).catch((e) => setError(e.message)); }, []);

  return (
    <section>
      <p className="muted">Every change and login, newest first.</p>
      {error && <p className="error">{error}</p>}
      <table>
        <thead><tr><th>When</th><th>Who</th><th>What</th><th>Before</th><th>After</th></tr></thead>
        <tbody>
          {entries.slice(0, n).map((e) => (
            <tr key={e.id}>
              <td className="nowrap">{new Date(e.created_at).toLocaleString()}</td>
              <td>{e.actor_name || 'system'}</td>
              <td>{e.action} {e.entity}{e.entity_id ? ` #${e.entity_id}` : ''}</td>
              <td className="mono" title={full(e.before)} style={{ maxWidth: 360, wordBreak: 'break-all' }}>{show(e.before)}</td>
              <td className="mono" title={full(e.after)} style={{ maxWidth: 360, wordBreak: 'break-all' }}>{show(e.after)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {entries.length > n && <div><button className="ghost" onClick={() => setN(n + 50)}>Show 50 more ({entries.length - n} older)</button></div>}
    </section>
  );
}
