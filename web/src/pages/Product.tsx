import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { api, type Me } from '../api';
import { downloadFile, size, uploadFile } from '../files';
import { DataTable, type Col } from '@/components/ui/data-table';
import { STATUS_TEXT } from './Run';
import type { Prediction } from './Score';
import { KeyNumbers } from './KeyNumbers';
import type { Product as P } from './Products';

interface FileRow { id: number; kind: string; file_name: string; size_bytes: number; part_count: number; content_type: string; created_at: string; current: boolean; sha256: string }
interface Kind { value: string; label: string; ext: string[] }
interface RunListRow { id: number; status: string; until_stage: number; blocked_reason: string | null; error: string | null; created_at: string; started_by: string | null; selling: string | null }
interface Detail { product: P; files: FileRow[]; kinds: Kind[]; buyer_tables: string[]; price_books: string[]; suppliers?: { code: string | null; name: string }[]; max_file_bytes: number }

export function Product({ me }: { me: Me }) {
  const { id } = useParams();
  const nav = useNavigate();
  const [d, setD] = useState<Detail | null>(null);
  const [error, setError] = useState('');
  const [form, setForm] = useState<P | null>(null);
  const [busy, setBusy] = useState<{ name: string; share: number } | null>(null);
  const [kind, setKind] = useState('dwg');
  const [runs, setRuns] = useState<RunListRow[]>([]);
  const [until, setUntil] = useState(5);
  const [useLlm, setUseLlm] = useState(false);
  const [pred, setPred] = useState<Prediction | null>(null);
  const [predForm, setPredForm] = useState<Record<string, string>>({});
  const edit = me.permissions.includes('products.edit');
  const rnd = me.permissions.includes('rnd.upload');

  const load = useCallback(async () => {
    try {
      const x = await api<Detail>(`/products/${id}`);
      setD(x); setForm(x.product);
      setRuns((await api<{ runs: RunListRow[] }>(`/products/${id}/runs`)).runs);
      const pr = (await api<{ prediction: Prediction | null }>(`/products/${id}/prediction`)).prediction;
      setPred(pr);
      setPredForm(pr ? Object.fromEntries(['identified', 'mat', 'size', 'part', 'price_pct'].map((k) => [k, String(pr[k as keyof Prediction])])) : {});
    } catch (e) { setError((e as Error).message); }
  }, [id]);
  useEffect(() => { load(); }, [load]);

  const run = async (fn: () => Promise<unknown>) => {
    setError('');
    try { await fn(); await load(); } catch (e) { setError((e as Error).message); }
  };

  if (!d || !form) return <section>{error ? <p className="error">{error}</p> : <p className="muted">Loading…</p>}</section>;

  const save = () => run(() => api(`/products/${id}`, { method: 'PATCH', body: {
    code: form.code, name: form.name, buyer: form.buyer, buyer_table: form.buyer_table || null,
    price_book: form.price_book || null, in_sample: form.in_sample, notes: form.notes, rnd_sheet: form.rnd_sheet,
    rnd_sizing: form.rnd_sizing !== false, supplier: form.supplier || null } }));

  const pick = (f: File | undefined) => {
    if (!f) return;
    if (f.size > d.max_file_bytes) { setError(`${f.name} is ${size(f.size)}; the most is ${size(d.max_file_bytes)}.`); return; }
    run(async () => {
      setBusy({ name: f.name, share: 0 });
      try { await uploadFile(d.product.id, kind, f, (share) => setBusy({ name: f.name, share })); } finally { setBusy(null); }
    });
  };

  const kinds = d.kinds.filter((k) => k.value !== 'rnd_workbook' || rnd);
  const accept = d.kinds.find((k) => k.value === kind)?.ext.join(',') || undefined;
  const label = (v: string) => d.kinds.find((k) => k.value === v)?.label || v;

  return (
    <section>
      <p><Link to="/library">← Library</Link></p>
      <div className="headline"><h2>{d.product.code} · {d.product.name}</h2></div>
      {error && <p className="error">{error}</p>}

      <div className="card grid2">
        <label>Code<input value={form.code} disabled={!edit} onChange={(e) => setForm({ ...form, code: e.target.value })} /></label>
        <label>Name<input value={form.name} disabled={!edit} onChange={(e) => setForm({ ...form, name: e.target.value })} /></label>
        <label>Buyer<input value={form.buyer} disabled={!edit} onChange={(e) => setForm({ ...form, buyer: e.target.value })} /></label>
        <label>Buyer table
          <select value={form.buyer_table || ''} disabled={!edit} onChange={(e) => setForm({ ...form, buyer_table: e.target.value || null })}>
            <option value="">none (Tier 2 rules only flag)</option>{d.buyer_tables.map((t) => <option key={t}>{t}</option>)}
          </select>
        </label>
        <label>Price book
          <select value={form.price_book || ''} disabled={!edit} onChange={(e) => setForm({ ...form, price_book: e.target.value || null })}>
            <option value="">the form's own month</option>{d.price_books.map((t) => <option key={t}>{t}</option>)}
          </select>
        </label>
        <label>Supplier
          <select value={form.supplier || ''} disabled={!edit} onChange={(e) => setForm({ ...form, supplier: e.target.value || null })}>
            <option value="">None</option>{(d.suppliers || []).map((x) => <option key={x.code || x.name} value={x.code || x.name}>{x.code ? `${x.code} · ${x.name}` : x.name}</option>)}
          </select>
        </label>
        <label className="check"><input type="checkbox" checked={form.rnd_sizing !== false} disabled={!edit} onChange={(e) => setForm({ ...form, rnd_sizing: e.target.checked })} />
          R&amp;D sizing rules (off: the sizes stay as read from the drawing; the rules only flag what they would change)</label>
        <label className="check"><input type="checkbox" checked={form.in_sample} disabled={!edit} onChange={(e) => setForm({ ...form, in_sample: e.target.checked })} />
          In-sample (R&amp;D's sheet for this product has been seen: not a blind test)</label>
        <label>R&amp;D sheet name (in R&amp;D's workbook)<input value={form.rnd_sheet || ''} disabled={!edit} placeholder="e.g. NIGHT STAND" onChange={(e) => setForm({ ...form, rnd_sheet: e.target.value })} /></label>
        <label className="wide">Notes<textarea rows={3} value={form.notes} disabled={!edit} onChange={(e) => setForm({ ...form, notes: e.target.value })} /></label>
        {edit && <div className="wide row-right">
          <button className="link danger" onClick={() => confirm(`Delete ${d.product.code}? Its files are cleared too.`) &&
            run(async () => { await api(`/products/${id}`, { method: 'DELETE' }); nav('/'); })}>Delete product</button>
          <button onClick={save}>Save</button>
        </div>}
      </div>


      <h3>Input files <span className="muted" style={{ fontWeight: 400, fontSize: 13 }}>· the files each run made are on its result page</span></h3>
      <DataTable card rows={d.files.filter((f) => f.kind !== 'output')} rowKey={(f) => f.id} initialSort={{ key: 'when', dir: 'desc' }} maxHeight={420}
        rowClassName={(f) => (f.current ? undefined : 'old')} empty="No files yet. A run needs at least the drawing (DWG) and the parts file (or key numbers)." cols={[
          { key: 'kind', header: 'Kind', sort: (f) => label(f.kind), cell: (f) => <>{label(f.kind)}{!f.current && <span className="tag">older</span>}</> },
          { key: 'file', header: 'File', sort: (f) => f.file_name, cell: (f) => <span title={`sha256 ${f.sha256}`}>{f.file_name}</span> },
          { key: 'size', header: 'Size', align: 'right', sort: (f) => f.size_bytes, text: () => '', cell: (f) => size(f.size_bytes) },
          { key: 'when', header: 'Uploaded', sort: (f) => f.created_at, text: () => '', cell: (f) => <span className="nowrap">{new Date(f.created_at).toLocaleString()}</span> },
          { key: 'act', header: '', cell: (f) => <span className="nowrap">
            {(f.kind !== 'rnd_workbook' || rnd) && <button className="link" onClick={() => run(() => downloadFile(f))}>Download</button>}
            {edit && (f.kind !== 'rnd_workbook' || rnd) && <button className="link danger" onClick={() => confirm(`Delete ${f.file_name}?`) &&
              run(() => api(`/files/${f.id}`, { method: 'DELETE' }))}>Delete</button>}
          </span> },
        ]} />
      {edit && (
        <div className="card row">
          <strong>Upload</strong>
          <select value={kind} onChange={(e) => setKind(e.target.value)} disabled={!!busy}>
            {kinds.map((k) => <option key={k.value} value={k.value}>{k.label}</option>)}
          </select>
          <input type="file" accept={accept} disabled={!!busy} onChange={(e) => { pick(e.target.files?.[0]); e.target.value = ''; }} />
          {busy && <span className="progress"><span className="track"><span style={{ width: `${Math.round(busy.share * 100)}%` }} /></span> {busy.name} {Math.round(busy.share * 100)}%</span>}
        </div>
      )}

      <h3>Engine runs</h3>
      <DataTable card rows={runs} rowKey={(r) => r.id} initialSort={{ key: 'run', dir: 'desc' }} maxHeight={420} onRowClick={(r) => nav(`/runs/${r.id}`)} empty="No runs yet." cols={[
        { key: 'run', header: 'Run', sort: (r) => r.id, text: (r) => `Run ${r.id}`, cell: (r) => <Link to={`/runs/${r.id}`} onClick={(e) => e.stopPropagation()}>Run {r.id}</Link> },
        { key: 'status', header: 'Status', sort: (r) => STATUS_TEXT[r.status] || r.status, cell: (r) => <span className={`pill ${r.status}`}>{STATUS_TEXT[r.status] || r.status}</span> },
        { key: 'until', header: 'Stop after', sort: (r) => r.until_stage, text: (r) => `stage ${r.until_stage}`, cell: (r) => `stage ${r.until_stage}` },
        { key: 'selling', header: 'Selling (USD)', align: 'right', sort: (r) => (r.selling ? Number(r.selling) : null), text: () => '', cell: (r) => (r.selling ? Number(r.selling).toFixed(2) : '') },
        { key: 'when', header: 'Started', sort: (r) => r.created_at, text: () => '', cell: (r) => <span className="nowrap">{new Date(r.created_at).toLocaleString()}</span> },
        { key: 'by', header: 'By', sort: (r) => r.started_by || '', cell: (r) => r.started_by },
      ]} />
      {me.permissions.includes('runs.start') && (
        <div className="card row">
          <strong>Run the engine</strong>
          <select value={until} onChange={(e) => setUntil(Number(e.target.value))}>
            <option value={5}>All stages: parts, check against the drawing, cost, MBF</option>
            <option value={4}>Stop after stage 4 (check against the drawing, no costing)</option>
            <option value={2}>Stop after stage 2 (parts and material only)</option>
            <option value={0}>Stage 0 only: list the notes in the drawing for the reader</option>
          </select>
          <button onClick={() => run(async () => { const r = await api<{ run: { id: number } }>(`/products/${id}/runs`, { method: 'POST', body: { until, use_llm: useLlm } }); nav(`/runs/${r.run.id}`); })}>Start run</button>
          <label className="check"><input type="checkbox" checked={useLlm} onChange={(e) => setUseLlm(e.target.checked)} />
            Ask the AI agents about the notes and open items (suggestions only)</label>
        </div>
      )}
    </section>
  );
}
