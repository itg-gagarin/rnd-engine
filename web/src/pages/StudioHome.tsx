// Studio home: drop the files, the costing starts at once (no name, code or buyer to type: the costing is named after
// the drawing). Below: the engine's flow and the recent costings.
import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { api, type Me } from '../api';
import { detect, KIND_LABEL, plan, type Dropped } from '../detect';
import { uploadFile } from '../files';
import { STATUS_TEXT } from './Run';
import '../studio.css';

interface Preview { name: string; buyer: string | null; buyer_table: string | null; price_book: string | null; buyer_tables: string[]; price_books: string[] }
interface Recent { product_id: number; code: string; run_id: number | null; status: string | null; blocked_reason: string | null; created_at: string | null; selling: number | null; product_created: string }

// The engine's flow (owner's diagram, D-20): code steps in green, Claude steps in amber. step: how far a run is.
const STEPS: [string, string, string, 'code' | 'agent'][] = [
  ['extract', 'Extract', 'lines, dimensions, texts from DWG + DXF', 'code'],
  ['readers', 'Reader agents', 'one per sheet; each fact quotes the drawing', 'agent'],
  ['planner', 'Planner agent', 'views + key numbers, each tied to a dimension', 'agent'],
  ['draft', 'Draft + redraw', 'parts from known products, redrawn over the DWG', 'agent'],
  ['resolve', 'Resolve loop', 'fixes kept only if the drawing confirms them', 'agent'],
  ['cost', 'Cost', 'rules, buyer table, price book, LibreOffice', 'code'],
];
export function Flow({ step }: { step?: 'queued' | 'running' | 'done' | 'idle' }) {
  const st = (i: number) => (!step || step === 'idle' ? '' : step === 'done' ? 'on' : step === 'queued' ? (i === 0 ? 'run' : 'wait') : 'run');
  const out = step === 'done' ? 'on' : step && step !== 'idle' ? 'wait' : '';
  return (
    <div className="flow">
      <div className="col"><div className="lab">Input</div><div className={`box ${step && step !== 'idle' ? 'on' : ''}`}>Buyer DWG<small>parts / views files optional</small></div></div>
      <div className="arrow">→</div>
      <div className="col"><div className="lab">Process <span className="faint">· code · <span className="agent-t">Claude</span></span></div>
        {STEPS.map(([k, t, d, kind], i) => <div key={k} className={`box ${kind} ${st(i)}`}>{t}<small>{d}</small></div>)}
      </div>
      <div className="arrow">→</div>
      <div className="col"><div className="lab">Output</div>
        <div className={`box ${out}`}>Breakdown<small>with a confidence per part</small></div>
        <div className={`box ${out}`}>Redraw<small>to check by eye, downloadable</small></div>
        <div className={`box ${out}`}>MBF costing<small>downloadable Excel, marked unvalidated</small></div>
        <div className={`box ${out}`}>Spend<small>tokens and USD per step</small></div>
      </div>
    </div>
  );
}

export function StudioHome({ me }: { me: Me }) {
  const nav = useNavigate();
  const input = useRef<HTMLInputElement>(null);
  const [files, setFiles] = useState<Dropped[]>([]);
  const [over, setOver] = useState(false);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [useLlm, setUseLlm] = useState(false);
  const [recent, setRecent] = useState<Recent[]>([]);
  const [pv, setPv] = useState<Preview | null>(null);
  const [bt, setBt] = useState('none');
  const [pb, setPb] = useState('none');
  const dwgName = files.find((f) => f.kind === 'dwg')?.file.name;
  useEffect(() => {          // the name and buyer the studio will use, shown before starting
    if (!dwgName) { setPv(null); return; }
    api<Preview>('/studio/preview', { method: 'POST', body: { file_name: dwgName } })
      .then((x) => { setPv(x); setBt(x.buyer_table || 'none'); setPb(x.price_book || 'none'); }).catch(() => setPv(null));
  }, [dwgName]);
  const canRun = me.permissions.includes('runs.start');

  useEffect(() => { api<{ costings: Recent[] }>('/studio/recent').then((d) => setRecent(d.costings)).catch(() => {}); }, []);

  const add = useCallback(async (list: FileList | null) => {
    if (!list) return;
    const found = await Promise.all([...list].map(detect));
    setFiles((cur) => {
      const merged = [...cur];
      for (const f of found) {
        const i = merged.findIndex((x) => x.kind === f.kind && f.kind !== 'skip');
        if (i >= 0) merged[i] = f; else merged.push(f);          // a second file of the same kind replaces the first
      }
      return merged;
    });
  }, []);

  const p = plan(files, useLlm);
  const start = async () => {
    setError('');
    try {
      const dwg = files.find((f) => f.kind === 'dwg')!;
      setBusy('Creating the costing…');
      const { product } = await api<{ product: { id: number } }>('/studio/start', { method: 'POST', body: { file_name: dwg.file.name, buyer_table: bt, price_book: pb } });
      for (const f of files.filter((x) => x.kind !== 'skip')) {
        await uploadFile(product.id, f.kind, f.file, (share) => setBusy(`Uploading ${f.file.name} ${Math.round(share * 100)}%`));
      }
      setBusy('Starting the engine…');
      const { run } = await api<{ run: { id: number } }>(`/products/${product.id}/runs`, { method: 'POST', body: { until: p.until, use_llm: useLlm } });
      nav(`/studio/${run.id}`);
    } catch (e) { setError((e as Error).message); setBusy(''); }
  };

  return (
    <section>
      <div className="hero">
        <span className="eyebrow">DWG → breakdown → MBF</span>
        <h1>From buyer drawing to costing,<br />checked against the drawing</h1>
        <p>Drop the drawing. Claude reads it and drafts the breakdown; the engine checks every part against the drawing, applies R&amp;D's rules, redraws the parts so you can check them, and builds the MBF costing.</p>
      </div>
      {canRun ? (
        <div className={`drop ${over ? 'over' : ''}`} onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
          onDrop={(e) => { e.preventDefault(); setOver(false); add(e.dataTransfer.files); }}>
          <div className="big">Drop the buyer DWG here</div>
          <div className="muted">.dwg, plus the engine's parts and views .json files if you have them. Nothing to type: the costing is named after the drawing.</div>
          <div className="row">
            <button className="ghost" onClick={() => input.current?.click()} disabled={!!busy}>Choose files</button>
            <input ref={input} type="file" multiple accept=".dwg,.json" hidden onChange={(e) => { add(e.target.files); e.target.value = ''; }} />
            {files.length > 0 && <button onClick={start} disabled={!p.ok || !!busy}>Start costing</button>}
            {files.length > 0 && !busy && <button className="link" onClick={() => setFiles([])}>Clear</button>}
          </div>
          {files.length > 0 && <p className={p.ok ? 'muted' : 'error'} style={{ margin: '.8rem 0 0', fontSize: 13 }}>{busy || p.text}</p>}
          {pv && (
            <div className="row" style={{ fontSize: 13, color: 'var(--muted)' }}>
              <span>Named <b style={{ color: 'var(--ink)' }}>{pv.name}</b></span>
              <label className="check">Buyer table
                <select value={bt} onChange={(e) => setBt(e.target.value)}><option value="none">none (Tier 2 rules only flag)</option>{pv.buyer_tables.map((t) => <option key={t}>{t}</option>)}</select></label>
              <label className="check">Price book
                <select value={pb} onChange={(e) => setPb(e.target.value)}><option value="none">the form's own month</option>{pv.price_books.map((t) => <option key={t}>{t}</option>)}</select></label>
              <span className="faint">{pv.buyer ? `${pv.buyer} detected from the file name` : 'no buyer found in the file name'}</span>
            </div>
          )}
          <label className="check" style={{ justifyContent: 'center', marginTop: '.6rem' }}><input type="checkbox" checked={useLlm} onChange={(e) => setUseLlm(e.target.checked)} />
            Use Claude: draft the breakdown from the drawing alone (or answer open items when you add a parts file). Tokens and USD are shown on the result.</label>
        </div>
      ) : <p className="muted" style={{ textAlign: 'center' }}>Your role can view costings but not start them.</p>}
      {error && <p className="error" style={{ textAlign: 'center' }}>{error}</p>}
      {files.length > 0 && (
        <div className="files">
          {files.map((f, i) => (
            <div key={i} className="file"><span>{f.file.name}</span><span className="muted">{f.why}</span>
              <span className={`k ${f.kind === 'skip' ? 'skip' : ''}`}>{KIND_LABEL[f.kind]}</span></div>
          ))}
        </div>
      )}
      <Flow />
      <div className="recent">
        <h5 className="muted" style={{ font: '500 11px var(--mono)', letterSpacing: '.08em', textTransform: 'uppercase' }}>Recent costings</h5>
        <table>
          <thead><tr><th>Drawing</th><th>Status</th><th>Selling price</th><th>When</th></tr></thead>
          <tbody>
            {recent.map((r) => (
              <tr key={r.product_id}>
                <td>{r.run_id ? <Link to={`/studio/${r.run_id}`}>{r.code}</Link> : <Link to={`/products/${r.product_id}`}>{r.code}</Link>}</td>
                <td>{r.status ? <span className={`pill ${r.status}`}>{STATUS_TEXT[r.status] || r.status}</span> : <span className="muted">no run yet</span>}</td>
                <td className="num">{r.selling != null ? `${r.selling.toFixed(2)} USD` : ''}</td>
                <td className="nowrap muted">{new Date(r.created_at || r.product_created).toLocaleString()}</td>
              </tr>
            ))}
            {!recent.length && <tr><td colSpan={4} className="muted">No costings yet. Drop a drawing above.</td></tr>}
          </tbody>
        </table>
      </div>
    </section>
  );
}
