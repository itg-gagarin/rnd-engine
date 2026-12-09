import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { api, type Me } from '../api';
import { downloadFile, size, uploadFile } from '../files';
import { STATUS_TEXT } from './Run';
import type { Prediction } from './Score';
import { KeyNumbers } from './KeyNumbers';
import type { Product as P } from './Products';

interface FileRow { id: number; kind: string; file_name: string; size_bytes: number; part_count: number; content_type: string; created_at: string; current: boolean; sha256: string }
interface Kind { value: string; label: string; ext: string[] }
interface RunListRow { id: number; status: string; until_stage: number; blocked_reason: string | null; error: string | null; created_at: string; started_by: string | null; selling: string | null }
interface Detail { product: P; files: FileRow[]; kinds: Kind[]; buyer_tables: string[]; price_books: string[]; max_file_bytes: number }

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
    price_book: form.price_book || null, in_sample: form.in_sample, notes: form.notes, rnd_sheet: form.rnd_sheet } }));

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

      {(me.permissions.includes('tuning.edit') || me.permissions.includes('rnd.upload')) && (
        <div className="card row">
          <strong>Holdout set</strong>
          <select value={d.product.holdout || 'none'} onChange={(e) => {
            const v = e.target.value;
            const reason = d.product.holdout === 'sealed' && v !== 'sealed' ? prompt('This product is in the sealed test set. Why take it out?') || '' : '';
            run(() => api(`/products/${id}/holdout`, { method: 'PUT', body: { holdout: v, reason } }));
          }}>
            <option value="none">none</option>
            <option value="development">development: gates every change</option>
            <option value="sealed">sealed: final test, milestones only</option>
          </select>
          <span className="muted">Needs the DWG, parts file, views file, R&amp;D workbook and sheet name (D-14).</span>
        </div>
      )}

      <h3>Blind test prediction</h3>
      <div className="card">
        {pred?.locked_at ? (
          <p>Locked on {new Date(pred.locked_at).toLocaleString()} when R&amp;D's workbook was uploaded: identified {pred.identified}%, material {pred.mat}%,
            size {pred.size}%, part score {pred.part}%, price within ±{pred.price_pct}%.</p>
        ) : (
          <>
            <p className="muted">Write the scores you expect <b>before</b> R&amp;D's sheet is opened. Uploading R&amp;D's workbook locks them for good (test protocol step 2).</p>
            <div className="row tight preds">
              {[['identified', 'Identified %'], ['mat', 'Material %'], ['size', 'Size %'], ['part', 'Part score %'], ['price_pct', 'Price ± %']].map(([k, label]) => (
                <label key={k}>{label}<input type="number" min={0} max={100} value={predForm[k] || ''} disabled={!edit} onChange={(e) => setPredForm({ ...predForm, [k]: e.target.value })} /></label>
              ))}
              {edit && <button onClick={() => run(() => api(`/products/${id}/prediction`, { method: 'PUT', body: Object.fromEntries(Object.entries(predForm).map(([k, v]) => [k, Number(v)])) }))}>
                {pred ? 'Update prediction' : 'Save prediction'}</button>}
            </div>
          </>
        )}
      </div>

      <h3>Key numbers (parts generator)</h3>
      <KeyNumbers productId={d.product.id} canEdit={edit} onSaved={load} />

      <h3>Files</h3>
      <table>
        <thead><tr><th>Kind</th><th>File</th><th>Size</th><th>Uploaded</th><th /></tr></thead>
        <tbody>
          {d.files.map((f) => (
            <tr key={f.id} className={f.current ? '' : 'old'}>
              <td>{label(f.kind)}{!f.current && <span className="tag">older</span>}</td>
              <td title={`sha256 ${f.sha256}`}>{f.file_name}</td>
              <td>{size(f.size_bytes)}</td>
              <td className="nowrap">{new Date(f.created_at).toLocaleString()}</td>
              <td className="nowrap">
                {(f.kind !== 'rnd_workbook' || rnd) && <button className="link" onClick={() => run(() => downloadFile(f))}>Download</button>}
                {edit && (f.kind !== 'rnd_workbook' || rnd) && <button className="link danger" onClick={() => confirm(`Delete ${f.file_name}?`) &&
                  run(() => api(`/files/${f.id}`, { method: 'DELETE' }))}>Delete</button>}
              </td>
            </tr>
          ))}
          {!d.files.length && <tr><td colSpan={5} className="muted">No files yet. A run needs at least the drawing (DWG) and the parts file (or key numbers).</td></tr>}
        </tbody>
      </table>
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
      <table>
        <thead><tr><th>Run</th><th>Status</th><th>Stop after</th><th>Selling (USD)</th><th>Started</th><th>By</th></tr></thead>
        <tbody>
          {runs.map((r) => (
            <tr key={r.id}>
              <td><Link to={`/runs/${r.id}`}>Run {r.id}</Link></td>
              <td><span className={`pill ${r.status}`}>{STATUS_TEXT[r.status] || r.status}</span></td>
              <td>stage {r.until_stage}</td>
              <td>{r.selling ? Number(r.selling).toFixed(2) : ''}</td>
              <td className="nowrap">{new Date(r.created_at).toLocaleString()}</td>
              <td>{r.started_by}</td>
            </tr>
          ))}
          {!runs.length && <tr><td colSpan={6} className="muted">No runs yet.</td></tr>}
        </tbody>
      </table>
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
            Ask Claude about the notes and open items (suggestions only; needs the API key)</label>
        </div>
      )}
    </section>
  );
}
