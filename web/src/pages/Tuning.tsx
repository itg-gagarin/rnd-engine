// Tuning (slice P7, D-13): change the engine's thresholds within their safe ranges. Nothing changes the engine directly:
// a pull request is opened for review (or the new file is offered for download when GitHub is not connected).
import { CollapsibleCard } from '@/components/ui/collapsible-card';
import { useEffect, useState } from 'react';
import { api } from '../api';
import { DataTable } from '@/components/ui/data-table';

interface Spec { type: 'number' | 'boolean' | 'text'; default: unknown; min: number | null; max: number | null; meaning: string }
interface Proposal { id: number; changes: Record<string, { old: unknown; new: unknown }>; reason: string; status: string; pr_url: string | null; note: string | null; created_at: string; by: string }
interface Data { schema: Record<string, Record<string, Spec>>; values: Record<string, Record<string, unknown>>; source: string; proposals: Proposal[] }

// plain names for the settings groups
const GROUP: Record<string, [string, string]> = {
  ladder: ['Rule passes', 'How often the rules run again while they still find fixes'],
  checks: ['Checks', 'When a drawn size is trusted or flagged'],
  reconcile: ['Redraw and reconcile', 'When drawing lines count as explained, and what blocks costing'],
  hardware: ['Hardware on the drawing', 'Finding bolts and fasteners in the drawing'],
  conventions: ['Sections and X-boxes', 'Hatched sections and boxes that must be covered by a part'],
  habits: ['Buyer habits', 'When a buyer layout habit is applied'],
  score: ['Comparison scoring', 'How engine lines are matched and scored against a manual costing'],
  measure: ['Measure the AI draft', 'How code moves each drafted part onto the drawn lines and sizes it from them (step 4b)'],
  llm: ['AI agents', 'Model, effort, token and cost limits, drawing content, resolve rounds'],
  gate: ['Merge gate', 'How much a change may lower the scores before it is refused'],
};

// decision numbers (D-12 ...) are for the decision log, not the screen
const plain = (t: string) => t.replace(/\s*\((?:[^()]*?[;,]\s*)?D-\d+[^()]*\)/g, '').replace(/[;,]?\s*\bD-\d+\b/g, '');

export function Tuning() {
  const [d, setD] = useState<Data | null>(null);
  const [edit, setEdit] = useState<Record<string, string>>({});
  const [reason, setReason] = useState('');
  const [error, setError] = useState('');
  const [msg, setMsg] = useState<{ text: string; url?: string; id?: number } | null>(null);
  const load = () => api<Data>('/tuning').then(setD).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);
  if (!d) return <section>{error ? <p className="error">{error}</p> : <p className="muted">Loading…</p>}</section>;

  const parse = (spec: Spec, raw: string) => (spec.type === 'number' ? Number(raw) : spec.type === 'boolean' ? raw === 'true' : raw);
  const changed = Object.entries(edit).filter(([n, raw]) => { const [s, k] = n.split('.'); return parse(d.schema[s][k], raw) !== d.values[s][k]; });
  const submit = async () => {
    setError(''); setMsg(null);
    try {
      const body = { reason, changes: Object.fromEntries(changed.map(([n, raw]) => { const [s, k] = n.split('.'); return [n, parse(d.schema[s][k], raw)]; })) };
      const r = await api<{ id: number; status: string; pr_url: string | null }>('/tuning/proposals', { method: 'POST', body });
      setMsg(r.pr_url ? { text: 'Pull request opened. The reviewer runs the regression check before merging.', url: r.pr_url }
                      : { text: 'Saved. GitHub is not connected: download the new file, commit it on a branch and open a pull request.', id: r.id });
      setEdit({}); setReason(''); load();
    } catch (e) { setError((e as Error).message); }
  };
  const download = async (id: number) => {
    const res = await fetch(`/api/tuning/proposals/${id}`);
    const url = URL.createObjectURL(await res.blob());
    Object.assign(document.createElement('a'), { href: url, download: 'engine_settings.json' }).click();
  };

  return (
    <section>
      <p className="muted">Current values from {d.source}. A change becomes a pull request with the new <code>engine/standards/engine_settings.json</code>;
        it takes effect only after review, the regression check (<code>python -m ladder.regress</code>) and merge.</p>
      {error && <p className="error">{error}</p>}
      {msg && <p className="ok">{msg.text} {msg.url && <a href={msg.url} target="_blank" rel="noreferrer">Open the pull request</a>}
        {msg.id && <button className="link" onClick={() => download(msg.id!)}>Download engine_settings.json</button>}</p>}
      {Object.entries(d.schema).map(([sec, keys]) => (
        <CollapsibleCard key={sec} title={GROUP[sec]?.[0] || sec} description={GROUP[sec]?.[1]} meta={`${Object.keys(keys).length} settings${changed.some(([c]) => c.startsWith(sec + '.')) ? ' · changed' : ''}`} defaultOpen={false}>
          <DataTable rows={Object.entries(keys).map(([k, spec]) => ({ k, spec, n: `${sec}.${k}` }))} rowKey={(r) => r.n} pageSize={20} maxHeight={480}
            filterPlaceholder="Filter settings" rowClassName={(r) => (changed.some(([c]) => c === r.n) ? 'changed' : undefined)} cols={[
              { key: 'k', header: 'Setting', sort: (r) => r.k, cell: (r) => <span className="mono">{r.k}</span> },
              { key: 'meaning', header: 'Meaning', sort: (r) => r.spec.meaning, cell: (r) => plain(r.spec.meaning) },
              { key: 'range', header: 'Safe range', text: () => '', cell: ({ spec }) => <span className="nowrap">{spec.type === 'number' ? `${spec.min} to ${spec.max}` : spec.type === 'boolean' ? 'true / false' : 'text'}</span> },
              { key: 'value', header: 'Value', text: (r) => String(d.values[sec][r.k]), cell: ({ k, spec, n }) => {
                const cur = d.values[sec][k], raw = edit[n] ?? String(cur);
                return <>{spec.type === 'boolean'
                  ? <select value={raw} onChange={(e) => setEdit({ ...edit, [n]: e.target.value })}><option>true</option><option>false</option></select>
                  : <input className="val" type={spec.type === 'number' ? 'number' : 'text'} step="any" value={raw} min={spec.min ?? undefined} max={spec.max ?? undefined}
                      onChange={(e) => setEdit({ ...edit, [n]: e.target.value })} />}
                  {changed.some(([c]) => c === n) && <span className="muted"> was {String(cur)}</span>}</>;
              } },
            ]} />
        </CollapsibleCard>
      ))}
      <div className="card row sticky">
        <strong>{changed.length} change{changed.length === 1 ? '' : 's'}</strong>
        <input className="grow" placeholder="Why? (goes into the pull request and docs/DECISIONS.md)" value={reason} onChange={(e) => setReason(e.target.value)} />
        <button disabled={!changed.length} onClick={submit}>Propose change</button>
      </div>

      <h3>Earlier proposals</h3>
      <DataTable card rows={d.proposals} rowKey={(p) => p.id} initialSort={{ key: 'id', dir: 'desc' }} maxHeight={420} empty="None yet." cols={[
        { key: 'id', header: '#', sort: (p) => p.id, cell: (p) => p.id },
        { key: 'when', header: 'When', sort: (p) => p.created_at, text: () => '', cell: (p) => <span className="nowrap">{new Date(p.created_at).toLocaleString()}</span> },
        { key: 'by', header: 'By', sort: (p) => p.by, cell: (p) => p.by },
        { key: 'changes', header: 'Changes', text: (p) => Object.keys(p.changes).join(' '),
          cell: (p) => <span className="mono">{Object.entries(p.changes).map(([n, c]) => `${n}: ${c.old} → ${c.new}`).join('; ')}</span> },
        { key: 'why', header: 'Why', sort: (p) => p.reason, cell: (p) => p.reason },
        { key: 'status', header: 'Status', sort: (p) => p.status, cell: (p) => <>{p.pr_url ? <a href={p.pr_url} target="_blank" rel="noreferrer">pull request</a> : p.status}
          {p.status !== 'pr_opened' && <button className="link" onClick={() => download(p.id)}>file</button>}
          {p.note && <div className="muted">{p.note}</div>}</> },
      ]} />
    </section>
  );
}
