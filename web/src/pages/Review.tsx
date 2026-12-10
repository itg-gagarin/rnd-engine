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
interface NoteFact { id: string; kind: string; summary: string; items: { name: string; value: string }[]; suggested_ack: string }
interface Proposal { kind: string; view: string; at: Record<string, unknown>; verdict: string; reason: string; part: { name: string; T: number | null; W: number | null; L: number | null; qty: number | null } | null; question_for_rnd: string | null }
const sameAt = (a: Record<string, unknown>, b: Record<string, unknown>) => JSON.stringify(a, Object.keys(a).sort()) === JSON.stringify(b, Object.keys(b).sort());
const KIND_FOR: Record<string, string> = { detail: 'detail', hardware: 'hardware', dimension: 'dimension', text: 'text', turned: 'turned' };

const json = async (f?: StoredFile) => (f ? JSON.parse(await (await fetchBlob(f)).text()) : null);
const where = (at: Record<string, unknown>) => Object.entries(at).map(([k, v]) => `${k} ${Array.isArray(v) ? v.join('–') : v}`).join(', ');

export function Review({ productId, runId, until, useLlm, outputs, canEdit, reason, aiRun }: { productId: number; runId: number; until: number; useLlm: boolean; outputs: StoredFile[]; canEdit: boolean; reason?: string | null; aiRun?: boolean }) {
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
  const [facts, setFacts] = useState<Record<string, NoteFact>>({});
  const [props, setProps] = useState<Proposal[]>([]);
  const [hasFile, setHasFile] = useState<boolean | null>(null);   // acknowledgements live in the parts (or key-numbers) file
  const [ackMsg, setAckMsg] = useState<{ ok: boolean; text: string } | null>(null);

  useEffect(() => {
    (async () => {
      try {
        const inv = await json(outputs.find((o) => o.file_name === 'work/inventory.json'));
        const s4 = await json(outputs.find((o) => o.file_name === 'work/stage4.json'));
        const nf = await json(outputs.find((o) => o.file_name === 'notes_facts.json'));
        const ep = await json(outputs.find((o) => o.file_name === 'exception_proposals.json'));
        setFacts(Object.fromEntries(((nf?.notes || []) as NoteFact[]).map((n) => [n.id, n])));
        setProps((ep?.proposals || []) as Proposal[]);
        const prod = await api<{ files: (StoredFile & { kind: string; current: boolean })[] }>(`/products/${productId}`);
        const parts = await json(prod.files.find((f) => f.kind === 'parts' && f.current));
        setHasFile(prod.files.some((f) => (f.kind === 'parts' || f.kind === 'key_numbers') && f.current));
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
  const ackAll = async () => {
    const chosen = Object.fromEntries(open.filter((id) => (text[id] || '').trim()).map((id) => [id, text[id]]));
    if (!Object.keys(chosen).length) { setAckMsg({ ok: false, text: 'Choose an answer for at least one note first.' }); return; }
    setAckMsg(null);
    try {
      await api(`/products/${productId}/acknowledge`, { method: 'POST', body: { notes: chosen } });
      setDone((d) => ({ ...d, ...Object.fromEntries(Object.keys(chosen).map((k) => [k, true])) }));
      setAckMsg({ ok: true, text: `Saved ${Object.keys(chosen).length} answer${Object.keys(chosen).length === 1 ? '' : 's'} in a new version of the parts file. Now press Run again.` });
    } catch (e) { setAckMsg({ ok: false, text: (e as Error).message }); }
  };
  // identical notes (e.g. "MDF" written three times) are one question; the answer goes to every copy
  const groups = Object.values(notes.reduce<Record<string, { text: string; kind: string; ids: string[] }>>((g, n) => {
    const key = `${n.kind}|${n.text.trim().toLowerCase().replace(/\s+/g, ' ')}`;
    (g[key] ||= { text: n.text.trim(), kind: n.kind, ids: [] }).ids.push(n.id);
    return g;
  }, {}));
  const setGroup = (ids: string[], v: string) => setText((t) => ({ ...t, ...Object.fromEntries(ids.map((id) => [id, v])) }));
  const answered = open.filter((id) => (text[id] || '').trim()).length;
  const rerun = async () => {
    try { const r = await api<{ run: { id: number } }>(`/products/${productId}/runs`, { method: 'POST', body: { until, use_llm: useLlm } }); nav(`/runs/${r.run.id}`); }
    catch (e) { setError((e as Error).message); }
  };
  const picFile = (p: Pic) => outputs.find((o) => p.png && o.file_name.endsWith(`/${p.png.split('/').pop()}`));

  // a costing from a drawing alone (AI agents): the notes form does not apply; say why it stopped and what to do
  if (aiRun) return (
    <div className="card review">
      <h3>Why this costing stopped</h3>
      <p>{reason || 'The AI flow stopped before costing.'}</p>
      <p className="muted">Nothing to fill in here. Fix the cause above, then start the costing again from the studio (Run again).</p>
    </div>
  );
  if (!notes.length && !pics.length && !clusters.length && !sections.length) return null;

  return (
    <div className="card review">
      <h3>Clear the block</h3>
      {error && <p className="error">{error}</p>}
      {msg && <p className="ok">{msg}</p>}

      {(notes.length > 0 || pics.length > 0) && (
        <>
          <h4>Notes and pictures on the drawing ({open.length} still to answer)</h4>
          {hasFile === false ? (
            <p className="warn">This costing has no parts file, so the notes cannot be answered here. Upload the product's parts file
              (or start the costing from the drawing alone with the AI agents), then run again.</p>
          ) : (
            <p className="muted">The engine stops until a person confirms each note written on the drawing is in the parts file, so no
              instruction on the drawing is missed. For each one, choose the answer that fits.</p>
          )}
          {groups.map((g) => {
            const ids = g.ids, first = ids[0], isDone = ids.every((id) => acked[id] || done[id]);
            const cur = text[first] || '';
            return (
              <div key={ids.join(',')} className={`note ${isDone ? 'acked' : ''}`}>
                <div className="grid gap-1">
                  <span className="text-xs text-muted-foreground">{ids.join(', ')} · {g.kind}{ids.length > 1 ? ` · written ${ids.length} times on the drawing` : ''}</span>
                  <b>The drawing says: <span className="font-mono">“{g.text}”</span></b>
                  {!isDone && <span>Is this in the parts file?</span>}
                </div>
                {facts[first] && !isDone && <Suggestion fact={facts[first]} onUse={() => setGroup(ids, facts[first].suggested_ack)} />}
                {acked[first] ? <div className="muted">Answered: {acked[first]}</div> : isDone ? <div className="ok">Saved</div> : canEdit && hasFile !== false && (
                  <Answers ids={ids} value={cur} onChange={(v) => setGroup(ids, v)} choices={NOTE_CHOICES} other="What did you do with it?" />
                )}
              </div>
            );
          })}
          {pics.map((p) => {
            const f = picFile(p), isDone = !!(acked[p.id] || done[p.id]);
            return (
              <div key={p.id} className={`note ${isDone ? 'acked' : ''}`}>
                <div className="grid gap-1">
                  <span className="text-xs text-muted-foreground">{p.id} · picture embedded in the drawing</span>
                  <b>{f ? <>Open the picture: <button className="link" onClick={() => fetchBlob(f).then((b) => window.open(URL.createObjectURL(b)))}>open {p.id}</button></> : 'The picture could not be decoded: open the DWG in CAD.'}</b>
                  {!isDone && <span>Is what it shows in the parts file?</span>}
                </div>
                {facts[p.id] && !isDone && <Suggestion fact={facts[p.id]} onUse={() => setText({ ...text, [p.id]: facts[p.id].suggested_ack })} />}
                {acked[p.id] ? <div className="muted">Answered: {acked[p.id]}</div> : isDone ? <div className="ok">Saved</div> : canEdit && hasFile !== false && (
                  <Answers ids={[p.id]} value={text[p.id] || ''} onChange={(v) => setText({ ...text, [p.id]: v })} choices={PIC_CHOICES} other="What does it show, and what did you do with it?" />
                )}
              </div>
            );
          })}
          {canEdit && open.length > 0 && hasFile !== false && (
            <div className="mt-4 flex flex-wrap items-center gap-3 rounded-xl bg-secondary px-4 py-3">
              <button onClick={ackAll} disabled={!answered}>Step 1: Save {answered} answer{answered === 1 ? '' : 's'}</button>
              {ackMsg ? <span className={ackMsg.ok ? 'ok' : 'error'}>{ackMsg.text}</span> : <span className="muted">{answered} of {open.length} answered; unanswered notes still stop the next run.</span>}
            </div>
          )}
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
                <ClaudeSays p={props.find((x) => x.kind === 'cluster' && x.view === c.view && sameAt(x.at, c.at))}
                  onUse={(p) => { setKinds({ ...kinds, [key]: KIND_FOR[p.verdict] || 'other' }); setText({ ...text, [key]: `${p.reason} (AI agent, checked by me)` }); }} />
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
                <ClaudeSays p={props.find((x) => x.kind === 'section' && x.view === s.view && sameAt(x.at, s.at))}
                  onUse={(p) => setText({ ...text, [key]: `${p.reason} (AI agent, checked by me)` })} />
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
      {canEdit && (
        <div className="mt-6 flex flex-wrap items-center gap-3 border-t border-border pt-5">
          <button onClick={rerun}>Step 2: Run again</button>
          <span className="muted max-w-[560px]">Starts a new costing with the product's newest files, including the answers you saved. This run ({runId}) stays as it was, so you can compare.</span>
        </div>
      )}
    </div>
  );
}

const NOTE_CHOICES = ['Already in the parts file', 'Added to the parts file now', 'Not for costing (title, label or dimension text)'];
const PIC_CHOICES = ['Shown in the parts file already', 'Added to the parts file now', 'Not for costing (logo, finish sample or reference only)'];

// one-click answers plus "Other" with free text; the answer is what gets saved as the acknowledgement
function Answers({ ids, value, onChange, choices, other }: { ids: string[]; value: string; onChange: (v: string) => void; choices: string[]; other: string }) {
  const isOther = !!value && !choices.includes(value);
  const [showOther, setShowOther] = useState(isOther);
  return (
    <div className="mt-2 grid gap-2">
      <div className="flex flex-wrap gap-2">
        {choices.map((c) => (
          <button key={c} type="button" data-shell onClick={() => { setShowOther(false); onChange(c); }}
            className={`rounded-full border px-3 py-1.5 text-sm ${value === c ? 'border-primary bg-primary text-primary-foreground' : 'border-input bg-card text-foreground hover:bg-secondary'}`}>{c}</button>
        ))}
        <button type="button" data-shell onClick={() => { setShowOther(true); if (choices.includes(value)) onChange(''); }}
          className={`rounded-full border px-3 py-1.5 text-sm ${showOther ? 'border-primary bg-primary text-primary-foreground' : 'border-input bg-card text-foreground hover:bg-secondary'}`}>Other…</button>
      </div>
      {showOther && <textarea rows={2} placeholder={other} value={isOther ? value : ''} onChange={(e) => onChange(e.target.value)} aria-label={`Answer for ${ids.join(', ')}`} />}
    </div>
  );
}

function Suggestion({ fact, onUse }: { fact: NoteFact; onUse: () => void }) {
  return (
    <div className="suggest">
      <span className="tag">AI read</span> {fact.summary}
      {fact.items.length > 0 && <ul>{fact.items.slice(0, 12).map((it, i) => <li key={i}>{it.name}: {it.value}</li>)}</ul>}
      <div>Suggested: <i>{fact.suggested_ack}</i> <button className="link" onClick={onUse}>Use this text</button> <span className="muted">(you still save it)</span></div>
    </div>
  );
}

function ClaudeSays({ p, onUse }: { p?: Proposal; onUse: (p: Proposal) => void }) {
  if (!p) return null;
  if (p.verdict === 'missing_part') {
    return (
      <div className="suggest warn-box">
        <span className="tag">AI agent</span> This looks like a <b>missing part</b>{p.part ? `: ${p.part.name} ${[p.part.T, p.part.W, p.part.L].map((x) => x ?? '?').join(' x ')}` : ''}. {p.reason}
        {p.question_for_rnd && <div>Question for R&amp;D: {p.question_for_rnd}</div>}
        <div>Add the part to the parts file and upload it again. Do not write a resolution for it.</div>
      </div>
    );
  }
  return (
    <div className="suggest">
      <span className="tag">AI agent</span> {p.verdict}: {p.reason}
      {p.verdict !== 'unsure' && <> <button className="link" onClick={() => onUse(p)}>Use this</button> <span className="muted">(check the crop first; you still save it)</span></>}
    </div>
  );
}
