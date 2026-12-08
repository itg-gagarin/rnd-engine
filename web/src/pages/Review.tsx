// Review panel for a blocked run (slice P4): acknowledge the drawing's notes, explain unexplained lines and sections,
// then run again. Every save makes a new version of the parts or resolutions file (the old one stays).
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api } from '../api';
import { fetchBlob, type StoredFile } from '../files';

interface Note { id: string; kind: string; text: string }
interface Pic { id: string; png?: string }
interface Cluster { view: string; at: Record<string, number>; length: number; resolved: string; note: string }
interface Section { view: string; kind: string; at: Record<string, [number, number]>; size: [number, number]; covered: number; part: string | null }

const json = async (f?: StoredFile) => (f ? JSON.parse(await (await fetchBlob(f)).text()) : null);
const where = (at: Record<string, unknown>) => Object.entries(at).map(([k, v]) => `${k} ${Array.isArray(v) ? v.join('–') : v}`).join(', ');

export function Review({ productId, runId, until, outputs, canEdit }: { productId: number; runId: number; until: number; outputs: StoredFile[]; canEdit: boolean }) {
  const nav = useNavigate();
  const [notes, setNotes] = useState<Note[]>([]);
  const [pics, setPics] = useState<Pic[]>([]);
  const [acked, setAcked] = useState<Record<string, string>>({});
  const [clusters, setClusters] = useState<Cluster[]>([]);
  const [sections, setSections] = useState<Section[]>([]);
  const [text, setText] = useState<Record<string, string>>({});
  const [kinds, setKinds] = useState<Record<string, string>>({});
  const [done, setDone] = useState<Record<string, boolean>>({});
  const [error, setError] = useState('');
  const [msg, setMsg] = useState('');

  useEffect(() => {
    (async () => {
      try {
        const inv = await json(outputs.find((o) => o.file_name === 'work/inventory.json'));
        const s4 = await json(outputs.find((o) => o.file_name === 'work/stage4.json'));
        const prod = await api<{ files: (StoredFile & { kind: string; current: boolean })[] }>(`/products/${productId}`);
        const parts = await json(prod.files.find((f) => f.kind === 'parts' && f.current));
        setNotes(inv?.must_read || []); setPics(inv?.pictures || []); setAcked(parts?.notes_ack || {});
        setClusters((s4?.clusters || []).filter((c: Cluster) => c.resolved === 'UNRESOLVED'));
        setSections((s4?.sections || []).filter((s: Section) => !s.part));
      } catch (e) { setError((e as Error).message); }
    })();
  }, [outputs, productId]);

  const open = [...notes.map((n) => n.id), ...pics.map((p) => p.id)].filter((id) => !acked[id] && !done[id]);
  const save = async (fn: () => Promise<unknown>, key: string, ok: string) => {
    setError(''); setMsg('');
    try { await fn(); setDone((d) => ({ ...d, [key]: true })); setMsg(ok); } catch (e) { setError((e as Error).message); }
  };
  const ackAll = () => {
    const chosen = Object.fromEntries(open.filter((id) => (text[id] || '').trim()).map((id) => [id, text[id]]));
    if (!Object.keys(chosen).length) { setError('Write what you did with at least one note.'); return; }
    save(async () => { await api(`/products/${productId}/acknowledge`, { method: 'POST', body: { notes: chosen } });
      setDone((d) => ({ ...d, ...Object.fromEntries(Object.keys(chosen).map((k) => [k, true])) })); }, 'ack', `Saved: ${Object.keys(chosen).join(', ')} acknowledged in a new parts file version.`);
  };
  const rerun = async () => {
    try { const r = await api<{ run: { id: number } }>(`/products/${productId}/runs`, { method: 'POST', body: { until } }); nav(`/runs/${r.run.id}`); }
    catch (e) { setError((e as Error).message); }
  };
  const picFile = (p: Pic) => outputs.find((o) => p.png && o.file_name.endsWith(`/${p.png.split('/').pop()}`));

  if (!notes.length && !pics.length && !clusters.length && !sections.length) return null;

  return (
    <div className="card review">
      <h3>Clear the block</h3>
      {error && <p className="error">{error}</p>}
      {msg && <p className="ok">{msg}</p>}

      {(notes.length > 0 || pics.length > 0) && (
        <>
          <h4>Notes and pictures in the drawing ({open.length} still to acknowledge)</h4>
          <p className="muted">Read each one and write what you did with it (e.g. "material list applied to the parts file").</p>
          {notes.map((n) => (
            <div key={n.id} className={`note ${acked[n.id] || done[n.id] ? 'acked' : ''}`}>
              <div><b>{n.id}</b> <span className="muted">{n.kind}</span><pre>{n.text}</pre></div>
              {acked[n.id] ? <div className="muted">Acknowledged: {acked[n.id]}</div> : done[n.id] ? <div className="ok">Saved</div> :
                canEdit && <textarea rows={2} placeholder="What did you do with this note?" value={text[n.id] || ''} onChange={(e) => setText({ ...text, [n.id]: e.target.value })} />}
            </div>
          ))}
          {pics.map((p) => {
            const f = picFile(p);
            return (
              <div key={p.id} className={`note ${acked[p.id] || done[p.id] ? 'acked' : ''}`}>
                <div><b>{p.id}</b> <span className="muted">embedded picture</span>
                  {f ? <button className="link" onClick={() => fetchBlob(f).then((b) => window.open(URL.createObjectURL(b)))}>Open picture</button>
                     : <span className="muted"> not decoded: open the DWG in CAD</span>}</div>
                {acked[p.id] ? <div className="muted">Acknowledged: {acked[p.id]}</div> : done[p.id] ? <div className="ok">Saved</div> :
                  canEdit && <textarea rows={2} placeholder="What does the picture show, and what did you do with it?" value={text[p.id] || ''} onChange={(e) => setText({ ...text, [p.id]: e.target.value })} />}
              </div>
            );
          })}
          {canEdit && open.length > 0 && <button onClick={ackAll}>Save acknowledgements</button>}
        </>
      )}

      {(clusters.length > 0 || sections.length > 0) && (
        <>
          <h4>Drawing items no part explains (stage 4)</h4>
          <p className="warn">If the lines are a real part, add the part to the parts file and upload it again. Never explain a missing part with a note.</p>
          {clusters.map((c, i) => {
            const key = `c${i}`;
            return (
              <div key={key} className="note">
                <div><b>Lines</b> in view <b>{c.view}</b> at {where(c.at)} · {c.length} mm long</div>
                {done[key] ? <div className="ok">Resolution saved</div> : canEdit && (
                  <div className="row tight">
                    <select value={kinds[key] || 'detail'} onChange={(e) => setKinds({ ...kinds, [key]: e.target.value })}>
                      {['detail', 'hardware', 'dimension', 'text', 'turned', 'other'].map((k) => <option key={k}>{k}</option>)}
                    </select>
                    <input placeholder="What are these lines, and why are they not a part?" value={text[key] || ''} onChange={(e) => setText({ ...text, [key]: e.target.value })} />
                    <button onClick={() => save(() => api(`/products/${productId}/resolutions`, { method: 'POST',
                      body: { type: 'cluster', view: c.view, at: c.at, kind: kinds[key] || 'detail', note: text[key] || '' } }), key, 'Resolution saved in a new resolutions file version.')}>Save</button>
                  </div>
                )}
              </div>
            );
          })}
          {sections.map((s, i) => {
            const key = `s${i}`;
            return (
              <div key={key} className="note">
                <div><b>{s.kind === 'hatch' ? 'Hatched section' : 'X-box (solid block)'}</b> {s.size?.join(' x ')} in view <b>{s.view}</b> at {where(s.at)} · best cover {Math.round(100 * s.covered)}%</div>
                {done[key] ? <div className="ok">Resolution saved</div> : canEdit && (
                  <div className="row tight">
                    <input placeholder="Why is no part drawn here? (e.g. a detail drawn beside the view)" value={text[key] || ''} onChange={(e) => setText({ ...text, [key]: e.target.value })} />
                    <button onClick={() => save(() => api(`/products/${productId}/resolutions`, { method: 'POST',
                      body: { type: 'section', view: s.view, at: s.at, note: text[key] || '' } }), key, 'Section resolution saved.')}>Save</button>
                  </div>
                )}
              </div>
            );
          })}
        </>
      )}
      {canEdit && <p><button onClick={rerun}>Run again with the new files</button> <span className="muted">Run {runId} keeps the files it used.</span></p>}
    </div>
  );
}
