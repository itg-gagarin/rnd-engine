// Interactive redraw: the drawing's lines (grey) with the engine's parts on top, coloured by confidence. Pan with drag,
// zoom with the wheel, click a part to select it. Drawing coordinates go up; the screen goes down, so y is flipped.
import { useEffect, useMemo, useRef, useState } from 'react';

export interface RView { name: string; box: [number, number, number, number]; lines: number[][]; parts: { id: string; name: string; asm: string; r: number[] }[] }
type Level = 'high' | 'medium' | 'low' | 'not checked' | null;
const COLOR: Record<string, string> = { high: '#1fd46b', medium: '#f2b33d', low: '#ff6b5e', 'not checked': '#6f7d75' };

export function RedrawViewer({ view, levels, selected, onSelect }: { view: RView; levels: Record<string, Level>; selected: string | null; onSelect: (id: string) => void }) {
  const [x0, y0, x1, y1] = view.box;
  const pad = 0.04 * Math.max(x1 - x0, y1 - y0);
  const home = useMemo(() => ({ x: x0 - pad, y: -(y1 + pad), w: x1 - x0 + 2 * pad, h: y1 - y0 + 2 * pad }), [x0, y0, x1, y1, pad]);
  const [vb, setVb] = useState(home);
  const [tip, setTip] = useState<{ x: number; y: number; t: string } | null>(null);
  const svg = useRef<SVGSVGElement>(null);
  const drag = useRef<{ x: number; y: number; moved: number } | null>(null);
  useEffect(() => setVb(home), [home]);

  const path = useMemo(() => view.lines.map((l) => `M${l[0]} ${-l[1]}L${l[2]} ${-l[3]}`).join(''), [view]);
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
  const stroke = vb.w / 1400;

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
        onPointerUp={() => { drag.current = null; }}>
        <path d={path} fill="none" stroke="#4d5d55" strokeWidth={stroke} vectorEffect="non-scaling-stroke" style={{ strokeWidth: 0.8 }} />
        {[...view.parts].sort((a, b) => Math.abs((b.r[2] - b.r[0]) * (b.r[3] - b.r[1])) - Math.abs((a.r[2] - a.r[0]) * (a.r[3] - a.r[1]))).map((p, i) => {   // big first: small parts stay clickable on top
          const [a, b, c, d] = p.r, lv = levels[p.id], on = p.id === selected;
          return (
            <rect key={i} x={Math.min(a, c)} y={-Math.max(b, d)} width={Math.abs(c - a)} height={Math.abs(d - b)}
              fill={on ? 'rgba(236,255,235,.22)' : (COLOR[lv || 'not checked'] + '1f')} stroke={on ? '#ecffeb' : COLOR[lv || 'not checked']}
              vectorEffect="non-scaling-stroke" style={{ strokeWidth: on ? 2.2 : 1, cursor: 'pointer' }}
              onPointerEnter={(e) => setTip({ x: e.nativeEvent.offsetX, y: e.nativeEvent.offsetY, t: `${p.id} ${p.name}` })}
              onPointerLeave={() => setTip(null)}
              onClick={() => { if (!drag.current || drag.current.moved < 5) onSelect(p.id); }} />
          );
        })}
      </svg>
      <div className="legend">
        <span><i className="sw high" />high confidence</span><span><i className="sw medium" />medium</span><span><i className="sw low" />low</span>
        <span><i className="sw" style={{ background: '#4d5d55' }} />drawing lines</span>
      </div>
      {tip && <div className="tip" style={{ left: tip.x, top: tip.y }}>{tip.t}</div>}
      <div className="hint">Drag to move, scroll to zoom, click a part. <button className="link" onClick={() => setVb(home)}>Fit</button></div>
    </div>
  );
}
