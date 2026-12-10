// AI spend per day, last 30 days, as one line (owner, 10 Dec 2026: "make 30 days a line chart that is easy to understand").
// Every day is a point; a day without AI calls is 0 USD (nothing was spent). One series, so no legend; a crosshair and a tooltip
// give the value on hover. Plain SVG, no chart library.
import { useEffect, useMemo, useRef, useState } from 'react';

export interface DaySpend { day: string; cost_usd: number }

const H = 180, PAD = { l: 44, r: 12, t: 12, b: 26 };
const fmt = (v: number) => `$${v < 10 ? v.toFixed(2) : v.toFixed(0)}`;

export function SpendLine({ days }: { days: DaySpend[] }) {
  const box = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(320);
  const [hover, setHover] = useState<number | null>(null);
  useEffect(() => {
    if (!box.current) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(240, Math.round(e.contentRect.width))));
    ro.observe(box.current); return () => ro.disconnect();
  }, []);
  // the last 30 calendar days, oldest first; missing days are 0
  const pts = useMemo(() => {
    const by = Object.fromEntries(days.map((d) => [d.day, d.cost_usd]));
    const out: DaySpend[] = [];
    const t = new Date(); t.setUTCHours(0, 0, 0, 0);
    for (let i = 29; i >= 0; i--) { const d = new Date(t.getTime() - i * 864e5).toISOString().slice(0, 10); out.push({ day: d, cost_usd: by[d] || 0 }); }
    return out;
  }, [days]);
  const max = Math.max(...pts.map((p) => p.cost_usd), 0.01);
  const step = max <= 1 ? 0.25 : max <= 5 ? 1 : max <= 20 ? 5 : max <= 50 ? 10 : 25;
  const top = Math.ceil(max / step) * step;
  const iw = w - PAD.l - PAD.r, ih = H - PAD.t - PAD.b;
  const x = (i: number) => PAD.l + (iw * i) / (pts.length - 1);
  const y = (v: number) => PAD.t + ih - (ih * v) / top;
  const ticks = Array.from({ length: Math.round(top / step) + 1 }, (_, i) => i * step);
  const line = pts.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${y(p.cost_usd).toFixed(1)}`).join('');
  const total = pts.reduce((n, p) => n + p.cost_usd, 0);
  const short = (d: string) => new Date(d + 'T00:00:00Z').toLocaleDateString(undefined, { day: 'numeric', month: 'short', timeZone: 'UTC' });
  const onMove = (e: React.MouseEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    const i = Math.round(((e.clientX - r.left - PAD.l) / iw) * (pts.length - 1));
    setHover(i >= 0 && i < pts.length ? i : null);
  };
  const h = hover != null ? pts[hover] : null;

  return (
    <div ref={box} className="relative w-full">
      <div className="mb-2 text-xs text-muted-foreground">{fmt(total)} in 30 days</div>
      <svg width={w} height={H} onMouseMove={onMove} onMouseLeave={() => setHover(null)} role="img" aria-label="AI spend per day, last 30 days">
        {ticks.map((t) => (
          <g key={t}>
            <line x1={PAD.l} x2={w - PAD.r} y1={y(t)} y2={y(t)} stroke="currentColor" className="text-border" strokeWidth={1} />
            <text x={PAD.l - 6} y={y(t) + 4} textAnchor="end" className="fill-muted-foreground text-[10px]">{fmt(t)}</text>
          </g>
        ))}
        {[0, 14, 29].map((i) => (
          <text key={i} x={x(i)} y={H - 6} textAnchor={i === 0 ? 'start' : i === 29 ? 'end' : 'middle'} className="fill-muted-foreground text-[10px]">{short(pts[i].day)}</text>
        ))}
        <path d={line} fill="none" stroke="#5d8169" strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
        {h && hover != null && (
          <g>
            <line x1={x(hover)} x2={x(hover)} y1={PAD.t} y2={PAD.t + ih} stroke="currentColor" className="text-muted-foreground" strokeDasharray="3 3" strokeWidth={1} />
            <circle cx={x(hover)} cy={y(h.cost_usd)} r={4.5} fill="#5d8169" stroke="white" strokeWidth={2} />
          </g>
        )}
      </svg>
      {h && hover != null && (
        <div className="pointer-events-none absolute top-6 rounded-lg border border-border bg-card px-2.5 py-1.5 text-xs shadow-sm"
          style={{ left: Math.min(Math.max(x(hover) - 50, 0), w - 110) }}>
          <div className="text-muted-foreground">{short(h.day)}</div><div className="font-mono font-semibold">{fmt(h.cost_usd)}</div>
        </div>
      )}
    </div>
  );
}
