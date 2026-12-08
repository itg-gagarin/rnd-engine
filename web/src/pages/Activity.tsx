import { useEffect, useState } from 'react';
import { api } from '../api';

interface Entry { id: number; action: string; entity: string; entity_id: number | null; before: unknown; after: unknown; created_at: string; actor_name: string | null }

const show = (x: unknown) => (x == null ? '' : JSON.stringify(x));

export function Activity() {
  const [entries, setEntries] = useState<Entry[]>([]);
  const [error, setError] = useState('');
  useEffect(() => { api<{ entries: Entry[] }>('/audit?limit=200').then((d) => setEntries(d.entries)).catch((e) => setError(e.message)); }, []);

  return (
    <section>
      <h2>Activity</h2>
      <p className="muted">Every change and login, newest first.</p>
      {error && <p className="error">{error}</p>}
      <table>
        <thead><tr><th>When</th><th>Who</th><th>What</th><th>Before</th><th>After</th></tr></thead>
        <tbody>
          {entries.map((e) => (
            <tr key={e.id}>
              <td className="nowrap">{new Date(e.created_at).toLocaleString()}</td>
              <td>{e.actor_name || 'system'}</td>
              <td>{e.action} {e.entity}{e.entity_id ? ` #${e.entity_id}` : ''}</td>
              <td className="mono">{show(e.before)}</td>
              <td className="mono">{show(e.after)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}
