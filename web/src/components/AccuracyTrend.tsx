// Accuracy tracker chart (owner, 10 Dec 2026: "record the percentage of each drawing and the R&D compare so we can oversee
// the progress of accuracy"). One axis, 0-100 %. Across: every score in the order it was made, one even step each (runs
// minutes apart would otherwise sit on top of each other); the first and last dates are shown under the axis. Three series, each a line with its own marker shape so colour
// is never the only cue:
//   vs drawing     every costing that reached the drawing check (from the drawing alone)
//   R&D breakdown  share of R&D's lines the engine found (needs R&D's Excel uploaded on Compare)
//   R&D sizing     share of T, W, L that agree with R&D
// A dashed line marks the 90 % target. Hover a point for the drawing, the run and the value. Plain SVG, no chart library.
import { useEffect, useMemo, useRef, useState } from 'react';

export interface TrendPoint { t: string; v: number; label: string; sub: string; href: string }
export interface TrendSeries { key: string; name: string; color: string; shape: 'circle' | 'square' | 'triangle'; points: TrendPoint[] }

const H = 220, PAD = { l: 40, r: 14, t: 12, b: 26 };

function Marker({ shape, x, y, color, r = 4 }: { shape: TrendSeries['shape']; x: number; y: number; color: string; r?: number }) {
  const ring = { fill: color, stroke: 'white', strokeWidth: 2 };
  if (shape === 'square') return <rect x={x - r} y={y - r} width={2 * r} height={2 * r} rx={1} {...ring} />;
  if (shape === 'triangle') return <path d={`M${x},${y - r - 1}L${x + r + 1},${y + r}L${x - r - 1},${y + r}Z`} {...ring} />;
  return <circle cx={x} cy={y} r={r} {...ring} />;
}

export function AccuracyTrend({ series, target, onOpen }: { series: TrendSeries[]; target: number; onOpen?: (href: string) => void }) {
  const box = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(480);
  const [hover, setHover] = useState<{ s: TrendSeries; p: TrendPoint } | null>(null);
  useEffect(() => {
    if (!box.current) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(260, Math.round(e.contentRect.width))));
    ro.observe(box.current); return () => ro.disconnect();
  }, []);
  const all = series.flatMap((s) => s.points.map((p) => new Date(p.t).getTime()));
  const order = useMemo(() => [...new Set(all)].sort((a, b) => a - b), [all.join(',')]);
  const iw = w - PAD.l - PAD.r, ih = H - PAD.t - PAD.b;
  const x = (t: string) => { const i = order.indexOf(new Date(t).getTime()); return PAD.l + (order.length > 1 ? (iw * i) / (order.length - 1) : iw / 2); };
  const y = (v: number) => PAD.t + ih - (ih * Math.max(0, Math.min(100, v))) / 100;
  const [t0, t1] = [order[0], order[order.length - 1]];
  const day = (t: number) => new Date(t).toLocaleDateString(undefined, { day: 'numeric', month: 'short' });

  return (
    <div ref={box} className="relative w-full">
      <div className="mb-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
        {series.map((s) => (
          <span key={s.key} className="inline-flex items-center gap-1.5">
            <svg width={14} height={10}><line x1={0} x2={14} y1={5} y2={5} stroke={s.color} strokeWidth={2} /><Marker shape={s.shape} x={7} y={5} color={s.color} r={3} /></svg>
            {s.name} <span className="text-foreground/60">({s.points.length})</span>
          </span>
        ))}
        <span className="inline-flex items-center gap-1.5"><svg width={14} height={10}><line x1={0} x2={14} y1={5} y2={5} stroke="currentColor" strokeDasharray="3 2" /></svg>target {target} %</span>
      </div>
      <svg width={w} height={H} role="img" aria-label="Accuracy over time: vs drawing, R&D breakdown, R&D sizing" onMouseLeave={() => setHover(null)}>
        {[0, 25, 50, 75, 100].map((t) => (
          <g key={t}>
            <line x1={PAD.l} x2={w - PAD.r} y1={y(t)} y2={y(t)} stroke="currentColor" className="text-border" strokeWidth={1} />
            <text x={PAD.l - 6} y={y(t) + 4} textAnchor="end" className="fill-muted-foreground text-[10px]">{t} %</text>
          </g>
        ))}
        <line x1={PAD.l} x2={w - PAD.r} y1={y(target)} y2={y(target)} stroke="currentColor" className="text-muted-foreground" strokeDasharray="4 3" strokeWidth={1} />
        {all.length > 0 && [t0, t1].map((t, i) => (
          <text key={i} x={i ? w - PAD.r : PAD.l} y={H - 6} textAnchor={i ? 'end' : 'start'} className="fill-muted-foreground text-[10px]">{day(t)}</text>
        ))}
        {series.map((s) => s.points.length > 1 && (
          <path key={s.key} fill="none" stroke={s.color} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round"
            d={s.points.map((p, i) => `${i ? 'L' : 'M'}${x(p.t).toFixed(1)},${y(p.v).toFixed(1)}`).join('')} />
        ))}
        {series.map((s) => s.points.map((p, i) => (
          <g key={`${s.key}${i}`} className={onOpen ? 'cursor-pointer' : undefined} onMouseEnter={() => setHover({ s, p })} onClick={() => onOpen?.(p.href)}>
            <circle cx={x(p.t)} cy={y(p.v)} r={10} fill="transparent" />
            <Marker shape={s.shape} x={x(p.t)} y={y(p.v)} color={s.color} r={hover?.p === p ? 5 : 4} />
          </g>
        )))}
        {!all.length && <text x={w / 2} y={H / 2} textAnchor="middle" className="fill-muted-foreground text-xs">No scores yet</text>}
      </svg>
      {hover && (
        <div className="pointer-events-none absolute rounded-lg border border-border bg-card px-2.5 py-1.5 text-xs shadow-sm"
          style={{ left: Math.min(Math.max(x(hover.p.t) - 90, 0), w - 200), top: Math.max(y(hover.p.v) - 70, 18), width: 200 }}>
          <div className="truncate font-medium">{hover.p.label}</div>
          <div className="text-muted-foreground">{hover.s.name} · {hover.p.sub}</div>
          <div className="font-mono font-semibold">{Math.round(hover.p.v)} %</div>
        </div>
      )}
    </div>
  );
}
