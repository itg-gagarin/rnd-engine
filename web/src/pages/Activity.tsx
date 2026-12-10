import { useEffect, useState } from 'react';
import { api } from '../api';
import { DataTable, type Col } from '@/components/ui/data-table';

interface Entry { id: number; action: string; entity: string; entity_id: number | null; before: unknown; after: unknown; created_at: string; actor_name: string | null }

// long before/after values are cut to one line; the full value is in the tooltip
const show = (x: unknown) => { const t = x == null ? '' : JSON.stringify(x); return t.length > 120 ? t.slice(0, 117) + '…' : t; };
const full = (x: unknown) => (x == null ? '' : JSON.stringify(x, null, 1));

const COLS: Col<Entry>[] = [
  { key: 'when', header: 'When', sort: (e) => e.created_at, text: (e) => new Date(e.created_at).toLocaleString(), cell: (e) => <span className="nowrap">{new Date(e.created_at).toLocaleString()}</span> },
  { key: 'who', header: 'Who', sort: (e) => e.actor_name || 'system', cell: (e) => e.actor_name || 'system' },
  { key: 'what', header: 'What', sort: (e) => `${e.action} ${e.entity}`, text: (e) => `${e.action} ${e.entity} ${e.entity_id ?? ''}`, cell: (e) => <>{e.action} {e.entity}{e.entity_id ? ` #${e.entity_id}` : ''}</> },
  { key: 'before', header: 'Before', text: (e) => show(e.before), cell: (e) => <span className="mono" title={full(e.before)} style={{ display: 'block', maxWidth: 360, wordBreak: 'break-all' }}>{show(e.before)}</span> },
  { key: 'after', header: 'After', text: (e) => show(e.after), cell: (e) => <span className="mono" title={full(e.after)} style={{ display: 'block', maxWidth: 360, wordBreak: 'break-all' }}>{show(e.after)}</span> },
];

export function Activity() {
  const [entries, setEntries] = useState<Entry[]>([]);
  const [error, setError] = useState('');
  useEffect(() => { api<{ entries: Entry[] }>('/audit?limit=500').then((d) => setEntries(d.entries)).catch((e) => setError(e.message)); }, []);

  return (
    <section>
      <p className="muted">Every change and login, newest first.</p>
      {error && <p className="error">{error}</p>}
      <DataTable card rows={entries} cols={COLS} rowKey={(e) => e.id} initialSort={{ key: 'when', dir: 'desc' }} filterPlaceholder="Filter who, what or values" empty="No activity yet." />
    </section>
  );
}
