// Interactive redraw: the drawing's lines (grey) with the engine's parts on top, coloured by confidence. Pan with drag,
// zoom with the wheel. Hover a part to see its name; click it to select it (the parts list follows); "Isolate" shows the
// selected part alone over the drawing. Drawing coordinates go up; the screen goes down, so y is flipped.
import { useEffect, useMemo, useRef, useState } from 'react';

export interface RView { name: string; box: [number, number, number, number]; lines: number[][]; parts: { id: string; name: string; asm: string; r: number[] }[] }
type Level = 'high' | 'medium' | 'low' | 'not checked' | null;
const COLOR: Record<string, string> = { high: '#3f8f5e', medium: '#d09a2c', low: '#c4473a', 'not checked': '#8b938e' };

export function RedrawViewer({ view, levels, selected, onSelect, isolate, info, seen }: {
  view: RView; levels: Record<string, Level>; selected: string | null; onSelect: (id: string | null) => void; isolate?: boolean;
  info?: (id: string) => string; seen?: (id: string) => boolean;
}) {
  const [x0, y0, x1, y1] = view.box;
  const pad = 0.04 * Math.max(x1 - x0, y1 - y0);
  const home = useMemo(() => ({ x: x0 - pad, y: -(y1 + pad), w: x1 - x0 + 2 * pad, h: y1 - y0 + 2 * pad }), [x0, y0, x1, y1, pad]);
  const [vb, setVb] = useState(home);
  const [hover, setHover] = useState<string | null>(null);
  const [tip, setTip] = useState<{ x: number; y: number; t: string } | null>(null);
  const svg = useRef<SVGSVGElement>(null);
  const drag = useRef<{ x: number; y: number; moved: number } | null>(null);
  useEffect(() => setVb(home), [home]);

  const path = useMemo(() => view.lines.map((l) => `M${l[0]} ${-l[1]}L${l[2]} ${-l[3]}`).join(''), [view]);
  // big first: small parts stay clickable on top. Two parts of the same outline (a front rail and the back rail right behind
  // it) are drawn hidden first, so hovering the outline names the part you actually see (owner, 17 Dec 2026)
  const area = (p: RView['parts'][number]) => Math.abs((p.r[2] - p.r[0]) * (p.r[3] - p.r[1]));
  const parts = useMemo(() => [...view.parts].sort((a, b) => {
    const d = area(b) - area(a);
    if (Math.abs(d) > 0.01 * Math.max(area(a), area(b))) return d;
    return (seen?.(a.id) ? 1 : 0) - (seen?.(b.id) ? 1 : 0);
  }), [view, seen]);
  const selRects = parts.filter((p) => p.id === selected);
  const toWorld = (cx: number, cy: number) => {
    const b = svg.current!.getBoundingClientRect();
    const s = Math.max(vb.w / b.width, vb.h / b.height);         // preserveAspectRatio meet
    const ox = vb.x - (b.width * s - vb.w) / 2, oy = vb.y - (b.height * s - vb.h) / 2;
    return { x: ox + (cx - b.left) * s, y: oy + (cy - b.top) * s, s };
  };
  const onWheel = (e: React.WheelEvent) => {
    const k = Math.exp(e.deltaY * 0.0015), p = toWorld(e.clientX, e.clientY);
    setVb((v) => ({ x: p.x - (p.x - v.x) * k, y: p.y - (p.y - v.y) * k, w: v.w * k, h: v.h * k }));
  };
  useEffect(() => {          // stop the page from scrolling while zooming the drawing
    const el = svg.current; if (!el) return;
    const stop = (e: WheelEvent) => e.preventDefault();
    el.addEventListener('wheel', stop, { passive: false });
    return () => el.removeEventListener('wheel', stop);
  }, []);
  const zoomTo = () => {     // frame the selected part
    if (!selRects.length) return;
    const xs = selRects.flatMap((p) => [p.r[0], p.r[2]]), ys = selRects.flatMap((p) => [p.r[1], p.r[3]]);
    const w = Math.max(...xs) - Math.min(...xs), h = Math.max(...ys) - Math.min(...ys), m = Math.max(w, h, 40) * 0.6;
    setVb({ x: Math.min(...xs) - m, y: -(Math.max(...ys) + m), w: w + 2 * m, h: h + 2 * m });
  };
  const label = (id: string, name: string) => (info ? info(id) : name);

  return (
    <div className="canvas">
      <svg ref={svg} viewBox={`${vb.x} ${vb.y} ${vb.w} ${vb.h}`} preserveAspectRatio="xMidYMid meet" role="img" aria-label={`Redraw of the ${view.name} view`}
        onWheel={onWheel}
        onPointerDown={(e) => { (e.target as Element).setPointerCapture?.(e.pointerId); drag.current = { x: e.clientX, y: e.clientY, moved: 0 }; }}
        onPointerMove={(e) => {
          if (drag.current) {
            const s = toWorld(0, 0).s, dx = e.clientX - drag.current.x, dy = e.clientY - drag.current.y;
            drag.current = { x: e.clientX, y: e.clientY, moved: drag.current.moved + Math.abs(dx) + Math.abs(dy) };
            setVb((v) => ({ ...v, x: v.x - dx * s, y: v.y - dy * s }));
          }
        }}
        onPointerUp={(e) => {
          const moved = drag.current?.moved ?? 0; drag.current = null;
          if (moved < 5 && e.target === svg.current) onSelect(null);          // a click on empty space clears the selection
        }}>
        <path d={path} fill="none" stroke="#9aa39e" strokeOpacity={isolate && selected ? 0.35 : 1} vectorEffect="non-scaling-stroke" style={{ strokeWidth: 0.8 }} />
        {parts.map((p, i) => {
          const [a, b, c, d] = p.r, lv = levels[p.id], on = p.id === selected, hv = p.id === hover;
          if (isolate && selected && !on) return null;
          const dim = !!selected && !on && !hv;
          return (
            <rect key={i} x={Math.min(a, c)} y={-Math.max(b, d)} width={Math.abs(c - a)} height={Math.abs(d - b)}
              fill={on ? 'rgba(79,122,96,.32)' : hv ? 'rgba(28,36,32,.10)' : (COLOR[lv || 'not checked'] + (dim ? '0d' : '1f'))}
              stroke={on ? '#1c2420' : hv ? '#1c2420' : COLOR[lv || 'not checked']} strokeOpacity={dim ? 0.35 : 1}
              vectorEffect="non-scaling-stroke" style={{ strokeWidth: on ? 2.4 : hv ? 1.8 : 1, cursor: 'pointer' }}
              onPointerEnter={(e) => { setHover(p.id); setTip({ x: e.nativeEvent.offsetX, y: e.nativeEvent.offsetY, t: label(p.id, p.name) }); }}
              onPointerMove={(e) => setTip({ x: e.nativeEvent.offsetX, y: e.nativeEvent.offsetY, t: label(p.id, p.name) })}
              onPointerLeave={() => { setHover(null); setTip(null); }}
              onClick={() => { if (!drag.current || drag.current.moved < 5) onSelect(p.id); }} />
          );
        })}
      </svg>
      <div className="legend">
        <span><i className="sw high" />high confidence</span><span><i className="sw medium" />medium</span><span><i className="sw low" />low</span>
        <span><i className="sw" style={{ background: '#9aa39e' }} />drawing lines</span>
      </div>
      {tip && <div className="tip" style={{ left: tip.x, top: tip.y }}>{tip.t}</div>}
      <div className="hint">Hover for the name, click to select, drag to move, scroll to zoom.
        <button className="link" onClick={() => setVb(home)}>Fit</button>{selected && selRects.length > 0 && <button className="link" onClick={zoomTo}>Zoom to part</button>}
        {selected && !selRects.length && <span> · the selected part is not drawn in this view</span>}</div>
    </div>
  );
}
