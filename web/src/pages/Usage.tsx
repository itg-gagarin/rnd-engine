// Claude usage (owner's request 9 Dec 2026): tokens and USD per agent, per costing and per day, from the usage log in
// the database (no prompt or answer text is kept, D-15).
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { DataTable } from '@/components/ui/data-table';

interface Agent { task: string; calls: number; cache_hits: number; input: number; cache_read: number; cache_write: number; output: number; tokens: number; cost_usd: number; avg_ms: number; problems: number }
interface RunU { run_id: number; code: string; at: string; calls: number; tokens: number; cost_usd: number; by_agent: Record<string, number> }
interface Day { day: string; calls: number; tokens: number; cost_usd: number }
interface U { total: { calls: number; tokens: number; cost_usd: number }; by_agent: Agent[]; by_run: RunU[]; by_day: Day[]; trials?: { calls: number; tokens: number; cost_usd: number } }

// what each agent (prompt) does, in plain words
export const AGENT_TEXT: Record<string, string> = {
  reader: 'Reader agents: read each drawing sheet and quote its notes',
  planner: 'Planner: finds the views, size and key numbers',
  drafter: 'Drafter: writes the full parts breakdown',
  revision: 'Revision: the drafter fixes the breakdown with every mismatch the redraw found (one call)',
  resolver: 'Resolver: proposes a fix for each drawn item no part explains (older flow)',
  reviser: 'Reviser: answers open questions after costing',
  notes: 'Notes reader (parts-file runs)',
  exceptions: 'Exceptions (parts-file runs)',
  key_numbers: 'Key numbers suggestion',
};

const usd = (v: number) => `$${v.toFixed(v < 1 ? 4 : 2)}`;

export function Usage() {
  const [u, setU] = useState<U | null>(null);
  const [error, setError] = useState('');
  useEffect(() => { api<U>('/usage').then(setU).catch((e) => setError(e.message)); }, []);
  if (error) return <p className="error">{error}</p>;
  if (!u) return <p className="muted">Loading…</p>;
  const maxDay = Math.max(...u.by_day.map((d) => d.cost_usd), 0.0001);
  return (
    <div className="grid gap-5">
      <div className="grid gap-5 sm:grid-cols-3">
        <Card className="p-5"><div className="text-[13px] text-muted-foreground">Spent on AI, since the start</div><div className="text-[26px] font-bold">{usd(u.total.cost_usd)}</div>
          <div className="text-xs text-muted-foreground">{u.trials?.cost_usd ? `costings ${usd(u.total.cost_usd - u.trials.cost_usd)} + live test runs ${usd(u.trials.cost_usd)}` : 'all on costings'}</div></Card>
        <Card className="p-5"><div className="text-[13px] text-muted-foreground">Tokens</div><div className="text-[26px] font-bold">{u.total.tokens.toLocaleString()}</div></Card>
        <Card className="border-transparent bg-gradient-to-br from-[#87a493] to-[#5d8169] p-5 text-white"><div className="text-[13px] text-white/85">AI calls</div>
          <div className="text-[26px] font-bold">{u.total.calls}</div><div className="text-xs text-white/75">answers reused from the cache cost nothing</div></Card>
      </div>

      <Card>
        <CardHeader><CardTitle>Per agent</CardTitle><CardDescription>Input is what the agent reads; output includes the model's thinking. Cache read is the rulebook prefix, billed at 5 %.</CardDescription></CardHeader>
        <CardContent className="pt-0">
          <DataTable rows={u.by_agent} rowKey={(a) => a.task} initialSort={{ key: 'usd', dir: 'desc' }} maxHeight={460} filterPlaceholder="Filter agents" empty="No AI call yet." cols={[
            { key: 'task', header: 'Agent', sort: (a) => a.task, text: (a) => `${a.task} ${AGENT_TEXT[a.task] || ''}`,
              cell: (a) => <><b>{a.task}</b><div className="text-xs text-muted-foreground">{AGENT_TEXT[a.task] || ''}{a.problems ? ` · ${a.problems} declined / invalid / failed` : ''}</div></> },
            { key: 'calls', header: 'Calls', align: 'right', sort: (a) => a.calls, text: () => '', cell: (a) => <span className="font-mono">{a.calls}{a.cache_hits ? <span className="text-muted-foreground"> ({a.cache_hits} cached)</span> : ''}</span> },
            { key: 'input', header: 'Input', align: 'right', sort: (a) => a.input, text: () => '', cell: (a) => <span className="font-mono">{a.input.toLocaleString()}</span> },
            { key: 'cache', header: 'Cache read', align: 'right', sort: (a) => a.cache_read, text: () => '', cell: (a) => <span className="font-mono">{a.cache_read.toLocaleString()}</span> },
            { key: 'output', header: 'Output', align: 'right', sort: (a) => a.output, text: () => '', cell: (a) => <span className="font-mono">{a.output.toLocaleString()}</span> },
            { key: 'ms', header: 'Avg time', align: 'right', sort: (a) => a.avg_ms, text: () => '', cell: (a) => <span className="font-mono">{a.avg_ms ? `${(a.avg_ms / 1000).toFixed(0)} s` : '-'}</span> },
            { key: 'usd', header: 'USD', align: 'right', sort: (a) => a.cost_usd, text: () => '', cell: (a) => <span className="font-mono">{usd(a.cost_usd)}</span> },
            { key: 'share', header: 'Share', align: 'right', text: () => '', cell: (a) => <span className="font-mono">{u.total.cost_usd ? `${Math.round((100 * a.cost_usd) / u.total.cost_usd)} %` : '-'}</span> },
          ]} />
        </CardContent>
      </Card>

      <div className="grid gap-5 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader><CardTitle>Per costing</CardTitle></CardHeader>
          <CardContent className="pt-0">
            <DataTable rows={u.by_run} rowKey={(r) => r.run_id} initialSort={{ key: 'when', dir: 'desc' }} maxHeight={460} filterPlaceholder="Filter costings"
              empty="No costing has used the AI agents yet." cols={[
                { key: 'code', header: 'Costing', sort: (r) => r.code, text: (r) => `${r.code} run ${r.run_id}`,
                  cell: (r) => <><Link to={`/studio/${r.run_id}`} className="!text-foreground hover:!text-primary">{r.code}</Link><div className="text-xs text-muted-foreground">run {r.run_id}</div></> },
                { key: 'when', header: 'When', sort: (r) => r.at, text: () => '', cell: (r) => <span className="whitespace-nowrap text-xs text-muted-foreground">{new Date(r.at).toLocaleString()}</span> },
                { key: 'agents', header: 'Agents (USD)', text: (r) => Object.keys(r.by_agent || {}).join(' '),
                  cell: (r) => <span className="text-xs text-muted-foreground">{Object.entries(r.by_agent || {}).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${k} ${Number(v).toFixed(3)}`).join(' · ')}</span> },
                { key: 'tokens', header: 'Tokens', align: 'right', sort: (r) => r.tokens, text: () => '', cell: (r) => <span className="font-mono">{r.tokens.toLocaleString()}</span> },
                { key: 'usd', header: 'USD', align: 'right', sort: (r) => r.cost_usd, text: () => '', cell: (r) => <span className="font-mono">{usd(r.cost_usd)}</span> },
              ]} />
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Last 30 days</CardTitle><CardDescription>USD per day</CardDescription></CardHeader>
          <CardContent className="grid gap-1.5">
            {u.by_day.map((d) => (
              <div key={d.day} className="grid grid-cols-[84px_1fr_64px] items-center gap-2 text-xs">
                <span className="text-muted-foreground">{d.day}</span>
                <span className="h-2.5 rounded-full bg-secondary"><span className="block h-full rounded-full bg-primary" style={{ width: `${Math.max(3, (100 * d.cost_usd) / maxDay)}%` }} /></span>
                <span className="text-right font-mono">{usd(d.cost_usd)}</span>
              </div>
            ))}
            {!u.by_day.length && <p className="text-sm text-muted-foreground">Nothing yet.</p>}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
