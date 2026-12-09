// Claude usage (owner's request 9 Dec 2026): tokens and USD per agent, per costing and per day, from the usage log in
// the database (no prompt or answer text is kept, D-15).
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';

interface Agent { task: string; calls: number; cache_hits: number; input: number; cache_read: number; cache_write: number; output: number; tokens: number; cost_usd: number; avg_ms: number; problems: number }
interface RunU { run_id: number; code: string; at: string; calls: number; tokens: number; cost_usd: number; by_agent: Record<string, number> }
interface Day { day: string; calls: number; tokens: number; cost_usd: number }
interface U { total: { calls: number; tokens: number; cost_usd: number }; by_agent: Agent[]; by_run: RunU[]; by_day: Day[] }

// what each agent (prompt) does, in plain words
export const AGENT_TEXT: Record<string, string> = {
  reader: 'Reader agents: read each drawing sheet and quote its notes',
  planner: 'Planner: finds the views, size and key numbers',
  drafter: 'Drafter: writes the full parts breakdown',
  resolver: 'Resolver: proposes a fix for each drawn item no part explains',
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
        <Card className="p-5"><div className="text-[13px] text-muted-foreground">Spent on Claude, since the start</div><div className="text-[26px] font-bold">{usd(u.total.cost_usd)}</div></Card>
        <Card className="p-5"><div className="text-[13px] text-muted-foreground">Tokens</div><div className="text-[26px] font-bold">{u.total.tokens.toLocaleString()}</div></Card>
        <Card className="border-transparent bg-gradient-to-br from-[#87a493] to-[#5d8169] p-5 text-white"><div className="text-[13px] text-white/85">Calls to Claude</div>
          <div className="text-[26px] font-bold">{u.total.calls}</div><div className="text-xs text-white/75">answers reused from the cache cost nothing</div></Card>
      </div>

      <Card>
        <CardHeader><CardTitle>Per agent</CardTitle><CardDescription>Input is what the agent reads; output includes Claude's thinking. Cache read is the rulebook prefix, billed at 5 %.</CardDescription></CardHeader>
        <CardContent className="pt-0">
          <Table>
            <TableHeader><TableRow><TableHead>Agent</TableHead><TableHead className="text-right">Calls</TableHead><TableHead className="text-right">Input</TableHead><TableHead className="text-right">Cache read</TableHead>
              <TableHead className="text-right">Output</TableHead><TableHead className="text-right">Avg time</TableHead><TableHead className="text-right">USD</TableHead><TableHead className="text-right">Share</TableHead></TableRow></TableHeader>
            <TableBody>
              {u.by_agent.map((a) => (
                <TableRow key={a.task}>
                  <TableCell><b>{a.task}</b><div className="text-xs text-muted-foreground">{AGENT_TEXT[a.task] || ''}{a.problems ? ` · ${a.problems} declined / invalid / failed` : ''}</div></TableCell>
                  <TableCell className="text-right font-mono">{a.calls}{a.cache_hits ? <span className="text-muted-foreground"> ({a.cache_hits} cached)</span> : ''}</TableCell>
                  <TableCell className="text-right font-mono">{a.input.toLocaleString()}</TableCell>
                  <TableCell className="text-right font-mono">{a.cache_read.toLocaleString()}</TableCell>
                  <TableCell className="text-right font-mono">{a.output.toLocaleString()}</TableCell>
                  <TableCell className="text-right font-mono">{a.avg_ms ? `${(a.avg_ms / 1000).toFixed(0)} s` : '-'}</TableCell>
                  <TableCell className="text-right font-mono">{usd(a.cost_usd)}</TableCell>
                  <TableCell className="text-right font-mono">{u.total.cost_usd ? `${Math.round((100 * a.cost_usd) / u.total.cost_usd)} %` : '-'}</TableCell>
                </TableRow>
              ))}
              {!u.by_agent.length && <TableRow><TableCell colSpan={8} className="text-muted-foreground">No call to Claude yet.</TableCell></TableRow>}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      <div className="grid gap-5 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader><CardTitle>Per costing</CardTitle></CardHeader>
          <CardContent className="pt-0">
            <Table>
              <TableHeader><TableRow><TableHead>Costing</TableHead><TableHead>Agents (USD)</TableHead><TableHead className="text-right">Tokens</TableHead><TableHead className="text-right">USD</TableHead></TableRow></TableHeader>
              <TableBody>
                {u.by_run.map((r) => (
                  <TableRow key={r.run_id}>
                    <TableCell><Link to={`/studio/${r.run_id}`} className="!text-foreground hover:!text-primary">{r.code}</Link><div className="text-xs text-muted-foreground">run {r.run_id} · {new Date(r.at).toLocaleString()}</div></TableCell>
                    <TableCell className="text-xs text-muted-foreground">{Object.entries(r.by_agent || {}).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${k} ${Number(v).toFixed(3)}`).join(' · ')}</TableCell>
                    <TableCell className="text-right font-mono">{r.tokens.toLocaleString()}</TableCell>
                    <TableCell className="text-right font-mono">{usd(r.cost_usd)}</TableCell>
                  </TableRow>
                ))}
                {!u.by_run.length && <TableRow><TableCell colSpan={4} className="text-muted-foreground">No costing has used Claude yet.</TableCell></TableRow>}
              </TableBody>
            </Table>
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
