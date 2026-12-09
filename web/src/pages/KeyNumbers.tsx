// Key numbers for the parts generator (D-14 steps 3-4): the 10-15 numbers read from the drawing.
// The engine generates the parts from R&D's template and the rulebook sizes them; the redraw check verifies them.
import { useEffect, useState } from 'react';
import { api } from '../api';

type Drawer = Record<'face_W' | 'face_H' | 'box_depth' | 'n' | 'x0' | 'z0', string>;
const LAYOUT: [string, string][] = [['top_T', 'Top thickness'], ['feet_H', 'Feet / base height'], ['Hc', 'Carcass height'], ['W_in', 'Inner width'], ['D_in', 'Inner depth'], ['front_frame_T', 'Front frame thickness']];
const DRAWER: [keyof Drawer, string][] = [['face_W', 'Face W'], ['face_H', 'Face H'], ['box_depth', 'Box depth'], ['n', 'How many'], ['x0', 'Face left X'], ['z0', 'Face bottom Z']];
const emptyDrawer = (): Drawer => ({ face_W: '', face_H: '', box_depth: '', n: '1', x0: '', z0: '' });
const str = (x: unknown) => (x === undefined || x === null ? '' : String(x));

export function KeyNumbers({ productId, canEdit, onSaved }: { productId: number; canEdit: boolean; onSaved: () => void }) {
  const [types, setTypes] = useState<string[]>([]);
  const [type, setType] = useState('nightstand');
  const [size, setSize] = useState({ W: '', D: '', H: '' });
  const [layout, setLayout] = useState<Record<string, string>>({});
  const [drawers, setDrawers] = useState<Drawer[]>([]);
  const [source, setSource] = useState('');
  const [has, setHas] = useState(false);
  const [msg, setMsg] = useState(''); const [error, setError] = useState('');

  useEffect(() => {
    api<{ key_numbers: any; product_types: string[] }>(`/products/${productId}/key-numbers`).then(({ key_numbers: k, product_types }) => {
      setTypes(product_types);
      if (!k) return;
      setHas(true); setType(k.product_type);
      setSize({ W: str(k.size?.W), D: str(k.size?.D), H: str(k.size?.H) });
      setLayout(Object.fromEntries(LAYOUT.map(([n]) => [n, str(k.layout?.[n])])));
      setDrawers((k.layout?.drawers || []).map((d: any) => Object.fromEntries(DRAWER.map(([n]) => [n, str(d[n])])) as Drawer));
      setSource(k.source?.note || '');
    }).catch((e) => setError(e.message));
  }, [productId]);

  const save = async () => {
    setError(''); setMsg('');
    try {
      await api(`/products/${productId}/key-numbers`, { method: 'PUT', body: {
        product_type: type, size, source: source ? { note: source } : {},
        layout: { ...Object.fromEntries(Object.entries(layout).filter(([, v]) => v !== '')), drawers } } });
      setMsg('Saved as a new version of the key-numbers file.'); setHas(true); onSaved();
    } catch (e) { setError((e as Error).message); }
  };

  return (
    <div className="card">
      <p className="muted">Instead of a hand-written parts file: the numbers below come from the drawing; the engine generates the parts from R&amp;D's
        template (<code>{type}</code>) and the rulebook sizes them. The current template is a draft: parts whose R&amp;D formula is missing stop the run with a list for R&amp;D.
        {!has && ' No key numbers saved yet.'}</p>
      {error && <p className="error">{error}</p>}{msg && <p className="ok">{msg}</p>}
      <div className="kn">
        <label>Product type<select value={type} disabled={!canEdit} onChange={(e) => setType(e.target.value)}>{types.map((t) => <option key={t}>{t}</option>)}</select></label>
        {(['W', 'D', 'H'] as const).map((k) => (
          <label key={k}>{k} (overall)<input type="number" value={size[k]} disabled={!canEdit} onChange={(e) => setSize({ ...size, [k]: e.target.value })} /></label>
        ))}
        {LAYOUT.map(([k, l]) => <label key={k}>{l}<input type="number" value={layout[k] || ''} disabled={!canEdit} onChange={(e) => setLayout({ ...layout, [k]: e.target.value })} /></label>)}
      </div>
      <h4>Drawers (one row per drawer type)</h4>
      {drawers.map((d, i) => (
        <div key={i} className="kn">
          {DRAWER.map(([k, l]) => <label key={k}>{l}<input type="number" value={d[k]} disabled={!canEdit}
            onChange={(e) => setDrawers(drawers.map((x, j) => (j === i ? { ...x, [k]: e.target.value } : x)))} /></label>)}
          {canEdit && <button className="link danger" onClick={() => setDrawers(drawers.filter((_, j) => j !== i))}>Remove</button>}
        </div>
      ))}
      {canEdit && (
        <div className="row">
          <button className="link" onClick={() => setDrawers([...drawers, emptyDrawer()])}>+ Add a drawer type</button>
          <input className="grow" placeholder="Where the numbers come from (labels, views, notes)" value={source} onChange={(e) => setSource(e.target.value)} />
          <button onClick={save}>Save key numbers</button>
        </div>
      )}
    </div>
  );
}
