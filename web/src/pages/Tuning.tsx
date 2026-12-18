// Engine settings (S4, owner 16 Dec 2026: "a side bar within, combine several settings into one so it is more compact, and save
// my change in real time, not just propose"). A side menu of five groups; each value is saved the moment it is changed (a
// number or text when you leave the field, an on/off or a choice at once). Every save is checked against the safe range,
// logged (who, what, why) and followed by the regression check on the stored products, whose result shows here.
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Check, Cpu, Calculator, ListChecks, Loader2, Ruler, ScrollText, Search, ShieldCheck } from 'lucide-react';
import { api } from '../api';
import { cn } from '@/lib/utils';
import { Card } from '@/components/ui/card';
import { Input } from '@/components/ui/input';

interface Spec { type: 'number' | 'boolean' | 'text'; default: unknown; min: number | null; max: number | null; meaning: string }
interface Save { id: number; changes: Record<string, { old: unknown; new: unknown }>; reason: string; status: string; pr_url: string | null; created_at: string; by: string;
  regress_status: 'queued' | 'running' | 'done' | 'failed' | null; regress_result: { differences?: number | null; report?: string[]; note?: string; error?: string } | null; regress_at: string | null }
interface EngineRule { code: string; tier: number; acts: string; changes_numbers: boolean; what: string[]; basis: string[]; recommendation: string }
interface BookRule { code: string; cat: string; tier: number; kind: string; text: string; why: string | null; overall: number | null; worst_buyer: number | null; n_buyers: number | null; recommendation: string }
interface Data { schema: Record<string, Record<string, Spec>>; values: Record<string, Record<string, unknown>>; source: string; proposals: Save[];
  rules: { version: string; engine: EngineRule[]; book: BookRule[] } }

// the engine's sections, combined into five groups (S4)
const GROUPS = [
  { key: 'ai', title: 'AI agents & budget', sub: 'Which flow drafts the breakdown, models, turns, and the spend cap per costing', icon: Cpu, sections: ['llm'] },
  { key: 'drawing', title: 'Reading the drawing', sub: 'Lining up views, measuring the draft, explaining drawn lines, sections and fasteners', icon: Ruler, sections: ['pdf', 'proof', 'register', 'measure', 'reconcile', 'snap', 'confidence', 'conventions', 'hardware'] },
  { key: 'costing', title: 'Costing', sub: 'Finishing defaults, the draft check before the MBF, and when a size is trusted', icon: Calculator, sections: ['finishing', 'draft_check', 'checks'] },
  { key: 'rules', title: 'Rules', sub: 'How often the rules run, and when a habit seen on R&D sheets is used', icon: ScrollText, sections: ['ladder', 'habits'] },
  { key: 'quality', title: 'Quality checks', sub: 'Scoring against R&D costings and the merge gate', icon: ShieldCheck, sections: ['score', 'gate'] },
] as const;
const SECTION: Record<string, string> = {
  llm: 'AI agents', pdf: 'PDF drawing sets (R&D working drawings)', proof: 'Prove every size (1:1)', confidence: 'Confidence', register: 'Lining up the views', reconcile: 'Redraw and reconcile', measure: 'Measure the AI draft', snap: 'Snap to dimensions', conventions: 'Sections and X-boxes',
  hardware: 'Fasteners on the drawing', finishing: 'Finishing', draft_check: 'Draft check', checks: 'Checks', ladder: 'Rule passes', habits: 'Habits', score: 'Comparison scoring', gate: 'Merge gate',
};
const MODELS = ['claude-opus-5-5', 'claude-sonnet-5-5', 'claude-haiku-5-5'];
const AGENT_MODELS = Object.fromEntries(['reader', 'planner', 'builder', 'inspector', 'drafter', 'revision', 'resolver'].map((a) => [`llm.model_${a}`, ['same', ...MODELS]]));
const CHOICES: Record<string, string[]> = { ...AGENT_MODELS, 'llm.model': MODELS, 'llm.flow': ['crew', 'revise', 'resolve'], 'llm.draft_mode': ['as_drawn', 'costing'], 'pdf.size': ['finished', 'premilling'], 'llm.effort': ['low', 'medium', 'high', 'xhigh', 'max'], 'llm.simple_effort': ['low', 'medium', 'high', 'xhigh', 'max'] };
const human = (k: string) => k.replace(/_/g, ' ').replace(/\bmm\b/, '(mm)').replace(/\busd\b/, '(USD)').replace(/^./, (c) => c.toUpperCase());
const plain = (t: string) => t.replace(/\s*\((?:[^()]*?[;,]\s*)?D-\d+[^()]*\)/g, '').replace(/[;,]?\s*\bD-\d+\b/g, '');
const show = (v: unknown) => (typeof v === 'boolean' ? (v ? 'on' : 'off') : String(v));

export function Tuning() {
  const [d, setD] = useState<Data | null>(null);
  const [group, setGroup] = useState<(typeof GROUPS)[number]['key']>('ai');
  const [q, setQ] = useState('');
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [state, setState] = useState<Record<string, 'saving' | 'saved' | string>>({});     // per setting: saving, saved, or the error
  const [reason, setReason] = useState('');
  const [error, setError] = useState('');
  const load = useCallback(() => api<Data>('/tuning').then(setD).catch((e) => setError(e.message)), []);
  useEffect(() => { load(); }, [load]);
  const pending = d?.proposals.some((p) => p.regress_status === 'queued' || p.regress_status === 'running');
  useEffect(() => { if (!pending) return; const t = setInterval(load, 8000); return () => clearInterval(t); }, [pending, load]);
  const timers = useRef<Record<string, number>>({});

  const save = async (name: string, spec: Spec, raw: unknown) => {
    const v = spec.type === 'number' ? Number(raw) : raw;
    if (spec.type === 'number' && (raw === '' || !Number.isFinite(v as number))) { setState((s) => ({ ...s, [name]: 'Give a number.' })); return; }
    const [sec, key] = name.split('.');
    if (d && d.values[sec][key] === v) { setState((s) => ({ ...s, [name]: '' })); return; }
    setState((s) => ({ ...s, [name]: 'saving' }));
    try {
      await api('/tuning', { method: 'PUT', body: { changes: { [name]: v }, reason: reason.trim() || undefined } });
      setState((s) => ({ ...s, [name]: 'saved' })); setDraft((x) => { const y = { ...x }; delete y[name]; return y; });
      window.clearTimeout(timers.current[name]); timers.current[name] = window.setTimeout(() => setState((s) => ({ ...s, [name]: '' })), 2500);
      load();
    } catch (e) { setState((s) => ({ ...s, [name]: (e as Error).message })); }
  };

  const rows = useMemo(() => {
    if (!d) return [];
    const g = GROUPS.find((x) => x.key === group);
    if (!g && !q) return [];                                  // Rule review and Saved changes are views of their own
    const secs = q || !g ? Object.keys(d.schema) : g.sections.filter((s) => d.schema[s]);
    return secs.map((s) => ({ s, keys: Object.entries(d.schema[s]).filter(([k, spec]) => !q || `${s} ${k} ${spec.meaning}`.toLowerCase().includes(q.toLowerCase())) }))
      .filter((x) => x.keys.length);
  }, [d, group, q]);

  if (!d) return <section>{error ? <p className="error">{error}</p> : <p className="muted">Loading…</p>}</section>;
  const last = d.proposals.find((p) => p.status === 'applied');
  const g = GROUPS.find((x) => x.key === group) || GROUPS[0];

  return (
    <div className="grid gap-4">
      <Card className="flex flex-wrap items-center gap-x-6 gap-y-2 p-4 text-sm">
        <span><span className="text-muted-foreground">Live settings:</span> {d.source}</span>
        {last && <span className="flex items-center gap-1.5"><span className="text-muted-foreground">Regression check after the last save:</span>
          {last.regress_status === 'done' ? <b>{last.regress_result?.differences ?? '?'} difference{last.regress_result?.differences === 1 ? '' : 's'} on the stored products</b>
            : last.regress_status === 'failed' ? <b className="text-destructive">could not run</b>
            : <><Loader2 className="size-3.5 animate-spin" />{last.regress_status === 'running' ? 'running' : 'waiting for the worker'}</>}</span>}
        <label className="ml-auto flex min-w-[260px] flex-1 items-center gap-2 sm:max-w-[420px] !text-xs">Why (optional, kept in the log)
          <Input value={reason} onChange={(e) => setReason(e.target.value)} placeholder="e.g. trial: fewer turns for the builder" /></label>
      </Card>

      <div className="grid gap-4 lg:grid-cols-[250px_minmax(0,1fr)]">
        <Card className="h-max p-2">
          <div className="relative m-1 mb-2"><Search className="absolute left-2.5 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
            <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Find a setting" className="pl-8" /></div>
          <nav className="grid gap-0.5" aria-label="Settings groups">
            {GROUPS.map((x) => (
              <button data-shell key={x.key} onClick={() => { setGroup(x.key); setQ(''); }} aria-current={!q && group === x.key ? 'page' : undefined}
                className={cn('flex items-center gap-2.5 rounded-xl px-3 py-2.5 text-left text-sm', !q && group === x.key ? 'bg-ink text-white' : 'text-foreground hover:bg-secondary')}>
                <x.icon className="size-4 shrink-0" /><span className="flex-1">{x.title}</span>
                <span className={cn('text-xs', !q && group === x.key ? 'text-white/70' : 'text-muted-foreground')}>{x.sections.reduce((n, s) => n + Object.keys(d.schema[s] || {}).length, 0)}</span>
              </button>
            ))}
            <button data-shell onClick={() => { setGroup('review' as any); setQ(''); }} aria-current={group === ('review' as any) ? 'page' : undefined}
              className={cn('mt-1 flex items-center gap-2.5 rounded-xl px-3 py-2.5 text-left text-sm', group === ('review' as any) ? 'bg-ink text-white' : 'text-foreground hover:bg-secondary')}>
              <ListChecks className="size-4" /><span className="flex-1">Rule review</span><span className="text-xs opacity-70">{d.rules.engine.filter((r) => r.changes_numbers).length}</span></button>
            <button data-shell onClick={() => { setGroup('history' as any); setQ(''); }} aria-current={group === ('history' as any) ? 'page' : undefined}
              className={cn('mt-1 flex items-center gap-2.5 rounded-xl px-3 py-2.5 text-left text-sm', group === ('history' as any) ? 'bg-ink text-white' : 'text-foreground hover:bg-secondary')}>
              <Check className="size-4" /><span className="flex-1">Saved changes</span><span className="text-xs opacity-70">{d.proposals.length}</span></button>
          </nav>
        </Card>

        {group === ('review' as any) && !q ? <RuleReview d={d} save={(v) => save('ladder.rules_off', d.schema.ladder.rules_off, v)} state={state['ladder.rules_off']} />
          : group === ('history' as any) && !q ? <History saves={d.proposals} /> : (
          <Card className="p-0">
            <div className="border-b border-border px-5 py-4"><h3 className="!m-0 text-[17px] font-semibold">{q ? `Settings matching "${q}"` : g.title}</h3>
              {!q && <p className="!m-0 text-sm text-muted-foreground">{g.sub}. Each change is saved at once and used from the next costing.</p>}</div>
            {!rows.length && <p className="p-5 text-sm text-muted-foreground">No setting matches.</p>}
            {rows.map(({ s, keys }) => (
              <div key={s}>
                <div className="bg-secondary/60 px-5 py-1.5 text-xs font-semibold uppercase tracking-wider text-muted-foreground">{SECTION[s] || s}</div>
                {keys.map(([k, spec]) => {
                  const name = `${s}.${k}`; const cur = d.values[s][k]; const st = state[name];
                  const changedFromDefault = cur !== spec.default;
                  return (
                    <div key={k} className="grid gap-2 border-b border-border/70 px-5 py-3 last:border-0 sm:grid-cols-[minmax(0,1fr)_220px] sm:items-center">
                      <div className="min-w-0"><div className="text-sm font-medium">{human(k)}{changedFromDefault && <span className="ml-2 rounded bg-[#e9efe7] px-1.5 py-0.5 text-[10px] font-semibold text-primary" title={`engine default: ${show(spec.default)}`}>changed</span>}</div>
                        <div className="text-xs leading-snug text-muted-foreground">{plain(spec.meaning)}{spec.type === 'number' && spec.min !== null ? ` Range ${spec.min} to ${spec.max}.` : ''}</div></div>
                      <div className="flex items-center justify-end gap-2">
                        {st === 'saving' ? <Loader2 className="size-4 animate-spin text-muted-foreground" /> : st === 'saved' ? <span className="flex items-center gap-1 text-xs text-primary"><Check className="size-3.5" />saved</span> : null}
                        {spec.type === 'boolean' ? (
                          <label className="flex items-center gap-2 !text-sm"><input type="checkbox" checked={cur === true} onChange={(e) => save(name, spec, e.target.checked)} />{cur ? 'On' : 'Off'}</label>
                        ) : CHOICES[name] ? (
                          <select className="h-9 w-[180px]" value={String(cur)} onChange={(e) => save(name, spec, e.target.value)}>{CHOICES[name].map((o) => <option key={o}>{o}</option>)}</select>
                        ) : (
                          <Input className={cn('h-9 w-[180px]', spec.type === 'number' && 'text-right font-mono')} value={draft[name] ?? show(cur)}
                            onChange={(e) => setDraft({ ...draft, [name]: e.target.value })}
                            onBlur={() => draft[name] !== undefined && save(name, spec, draft[name])}
                            onKeyDown={(e) => { if (e.key === 'Enter') (e.target as HTMLInputElement).blur(); if (e.key === 'Escape') setDraft((x) => { const y = { ...x }; delete y[name]; return y; }); }} />
                        )}
                      </div>
                      {st && st !== 'saving' && st !== 'saved' && <p className="!m-0 text-xs text-destructive sm:col-span-2">{st}</p>}
                    </div>
                  );
                })}
              </div>
            ))}
          </Card>
        )}
      </div>
    </div>
  );
}

function History({ saves }: { saves: Save[] }) {
  return (
    <Card className="p-0">
      <div className="border-b border-border px-5 py-4"><h3 className="!m-0 text-[17px] font-semibold">Saved changes</h3>
        <p className="!m-0 text-sm text-muted-foreground">Who changed what, why, and what the regression check found on the stored products afterwards.</p></div>
      {!saves.length && <p className="p-5 text-sm text-muted-foreground">Nothing saved yet: the engine uses the repository file.</p>}
      {saves.map((p) => (
        <details key={p.id} className="border-b border-border/70 px-5 py-3 last:border-0">
          <summary className="flex cursor-pointer flex-wrap items-center gap-x-3 gap-y-1 text-sm">
            <b>{Object.keys(p.changes).join(', ')}</b>
            <span className="text-xs text-muted-foreground">{new Date(p.created_at).toLocaleString()} · {p.by}{p.reason ? ` · ${p.reason}` : ''}</span>
            <span className="ml-auto text-xs">{p.status !== 'applied' ? (p.pr_url ? <a href={p.pr_url} target="_blank" rel="noreferrer">pull request</a> : `proposal (${p.status})`)
              : p.regress_status === 'done' ? (p.regress_result?.note ? p.regress_result.note : `${p.regress_result?.differences ?? '?'} differences`)
              : p.regress_status === 'failed' ? 'check could not run' : 'check waiting'}</span>
          </summary>
          <div className="mt-2 grid gap-1 text-xs">
            {Object.entries(p.changes).map(([n, c]) => <div key={n} className="font-mono">{n}: {show(c.old)} → <b>{show(c.new)}</b></div>)}
            {p.regress_result?.report && <pre className="mt-1 max-h-[260px] overflow-auto rounded-lg bg-secondary p-2 text-[11px] leading-snug">{p.regress_result.report.join('\n')}</pre>}
            {p.regress_result?.error && <p className="!m-0 text-destructive">{p.regress_result.error}</p>}
          </div>
        </details>
      ))}
    </Card>
  );
}

/** S5 (owner, 16 Dec 2026): which rules change numbers, on what evidence, and a switch per rule (engine setting ladder.rules_off). */
function RuleReview({ d, save, state }: { d: Data; save: (v: string) => void; state?: string }) {
  const [onlyReview, setOnlyReview] = useState(false);
  const saved = String(d.values.ladder.rules_off || 'none');
  const [mine, setMine] = useState<string | null>(null);           // shown at once; the saved value takes over after the reload
  useEffect(() => { setMine(null); }, [saved]);
  const off = new Set((mine ?? saved).split(/[,;\s]+/).map((x) => x.trim().toUpperCase()).filter((x) => x && x !== 'NONE'));
  const toggle = (code: string, use: boolean) => {
    const next = new Set(off); if (use) next.delete(code); else next.add(code);
    const v = [...next].sort().join(', ') || 'none';
    setMine(v); save(v);
  };
  const applied = d.rules.engine.filter((r) => r.changes_numbers);
  const idle = d.rules.engine.filter((r) => !r.changes_numbers);
  const book = d.rules.book.filter((r) => !onlyReview || r.recommendation.startsWith('review'));
  const pct = (v: number | null) => (v == null ? '-' : `${Math.round(v * 100)} %`);
  return (
    <div className="grid gap-4">
      <Card className="p-0">
        <div className="border-b border-border px-5 py-4"><h3 className="!m-0 text-[17px] font-semibold">Rules that change numbers</h3>
          <p className="!m-0 text-sm text-muted-foreground">These apply to every product (one general standard: no buyer tables). Untick one to switch it off: it then only flags what it would have changed. Saved at once; the regression check follows.
            {state === 'saving' ? ' Saving…' : state === 'saved' ? ' Saved.' : state ? ` ${state}` : ''}</p></div>
        {applied.map((r) => (
          <div key={r.code} className={cn('grid gap-2 border-b border-border/70 px-5 py-3 last:border-0 sm:grid-cols-[70px_minmax(0,1fr)_120px] sm:items-start', off.has(r.code) && 'opacity-60')}>
            <b className="font-mono">{r.code}</b>
            <div className="min-w-0 text-sm"><ul className="!m-0 !pl-4">{r.what.map((w) => <li key={w}>{w}</li>)}</ul>
              <div className={cn('mt-1 text-xs', r.recommendation.startsWith('review') ? 'font-semibold text-[#8a6417]' : 'text-muted-foreground')}>{r.recommendation}</div></div>
            <label className="flex items-center justify-end gap-2 !text-sm"><input type="checkbox" checked={!off.has(r.code)} onChange={(e) => toggle(r.code, e.target.checked)} />{off.has(r.code) ? 'Off' : 'In use'}</label>
          </div>
        ))}
        <details className="px-5 py-3 text-sm"><summary className="cursor-pointer text-muted-foreground">{idle.length} rules that only flag now (buyer or collection specific)</summary>
          <div className="mt-2 grid gap-1">{idle.map((r) => <div key={r.code} className="text-xs"><b className="font-mono">{r.code}</b> · {r.acts}{r.what.length ? ` · ${r.what.slice(0, 3).join('; ')}` : ''}</div>)}</div></details>
      </Card>
      <Card className="p-0">
        <div className="flex flex-wrap items-end gap-3 border-b border-border px-5 py-4"><div className="min-w-0 flex-1"><h3 className="!m-0 text-[17px] font-semibold">R&amp;D conventions in the rulebook ({d.rules.version})</h3>
          <p className="!m-0 text-sm text-muted-foreground">Evidence from R&amp;D's own costing sheets: how often each convention held, overall and for the buyer where it held least. The engine checks against these; a "review" one is used everywhere but failed for at least one buyer.</p></div>
          <label className="flex items-center gap-2 !text-sm"><input type="checkbox" checked={onlyReview} onChange={(e) => setOnlyReview(e.target.checked)} />Only the ones to review</label></div>
        <div className="max-h-[560px] overflow-auto">
          <table className="w-full text-sm"><thead className="sticky top-0 bg-card text-left text-xs text-muted-foreground"><tr>
            <th className="px-5 py-2">Rule</th><th className="py-2">What R&amp;D does</th><th className="py-2 text-right">Held</th><th className="py-2 text-right">Weakest buyer</th><th className="py-2 text-right">Buyers</th><th className="px-5 py-2">Recommendation</th></tr></thead>
            <tbody>{book.map((r) => (
              <tr key={r.code} className="border-t border-border/70 align-top">
                <td className="px-5 py-2 font-mono font-semibold">{r.code}<div className="font-sans text-[11px] font-normal text-muted-foreground">tier {r.tier}</div></td>
                <td className="py-2 pr-3">{r.text}</td>
                <td className="whitespace-nowrap py-2 text-right font-mono">{pct(r.overall)}</td><td className="whitespace-nowrap py-2 text-right font-mono">{pct(r.worst_buyer)}</td><td className="py-2 text-right font-mono">{r.n_buyers ?? '-'}</td>
                <td className={cn('px-5 py-2 text-xs', r.recommendation.startsWith('review') ? 'font-semibold text-[#8a6417]' : 'text-muted-foreground')}>{r.recommendation}</td>
              </tr>))}</tbody></table>
        </div>
      </Card>
    </div>
  );
}
