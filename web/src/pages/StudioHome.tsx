// Studio home (reference design 9 Dec 2026: icon sidebar, white rounded cards, sage accent; shadcn/ui components).
// Drop the drawing and the costing starts at once: no name, code or buyer to type (named after the drawing).
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Bot, CircleDollarSign, Cpu, FileUp, ShieldCheck, Sparkles } from 'lucide-react';
import { api, type Me } from '../api';
import { detect, KIND_LABEL, plan, type Dropped } from '../detect';
import { uploadFile } from '../files';
import { STATUS_TEXT } from './Run';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Checkbox } from '@/components/ui/checkbox';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from '@/components/ui/table';
import { cn } from '@/lib/utils';

interface Preview { name: string; buyer: string | null; buyer_table: string | null; price_book: string | null; buyer_tables: string[]; price_books: string[] }
interface Recent { product_id: number; code: string; run_id: number | null; status: string | null; blocked_reason: string | null; created_at: string | null; selling: number | null; product_created: string }
interface Spend { cost_usd: number; tokens: number; calls: number; all_time: { cost_usd: number; tokens: number } }

export const STATUS_BADGE: Record<string, 'success' | 'warning' | 'danger' | 'info' | 'secondary'> = { done: 'success', blocked: 'warning', failed: 'danger', queued: 'info', running: 'info' };

// The engine's flow (owner's diagram, D-20): code steps in sage, Claude steps in amber. step: how far a run is.
const STEPS: [string, string, string, 'code' | 'agent'][] = [
  ['extract', 'Extract', 'lines, dimensions and texts from the DWG', 'code'],
  ['readers', 'Reader agents', 'one per sheet; every fact quotes the drawing', 'agent'],
  ['planner', 'Planner agent', 'views, size and key numbers, tied to dimensions', 'agent'],
  ['draft', 'Drafter agent', 'the first breakdown, patterned on known products', 'agent'],
  ['resolve', 'Redraw & reconcile', 'parts over the drawing; the resolver fixes what does not fit', 'agent'],
  ['rebreak', 'Re-breakdown', "R&D's rules, buyer habits, final check", 'code'],
  ['cost', 'Costing', 'price book, MBF recalculated in LibreOffice', 'code'],
];
export function Flow({ step, compact }: { step?: 'queued' | 'running' | 'done' | 'idle'; compact?: boolean }) {
  return (
    <ol className={cn('!m-0 grid !list-none gap-2.5 !p-0', compact && 'sm:grid-cols-3 lg:grid-cols-6')}>
      {STEPS.map(([k, t, d, kind], i) => {
        const state = !step || step === 'idle' ? '' : step === 'done' ? 'done' : step === 'queued' ? (i === 0 ? 'now' : '') : 'now';
        return (
          <li key={k} className={cn('flex items-start gap-3 rounded-xl px-1 py-0.5', state === 'now' && 'animate-pulse')}>
            <span className={cn('mt-0.5 h-9 w-1 shrink-0 rounded-full', kind === 'agent' ? 'bg-[#d9a441]' : 'bg-sage-2', state === '' && step && step !== 'idle' && 'opacity-30')} />
            <span className="min-w-0">
              <span className="flex items-center gap-2 text-[13.5px] font-semibold">{t}
                <Badge variant={kind === 'agent' ? 'warning' : 'success'} className="!px-1.5 !py-0 text-[10px]">{kind === 'agent' ? 'AI agent' : 'code'}</Badge></span>
              <span className="block text-xs text-muted-foreground">{d}</span>
            </span>
          </li>
        );
      })}
    </ol>
  );
}

function Bars({ values }: { values: number[] }) {
  const max = Math.max(...values, 1);
  return (
    <div className="flex h-10 items-end gap-1.5">
      {values.map((v, i) => <span key={i} className="w-2 rounded-full bg-sage-2" style={{ height: `${Math.max(12, (v / max) * 100)}%`, opacity: 0.45 + (0.55 * (i + 1)) / values.length }} />)}
    </div>
  );
}

const Wave = ({ light }: { light?: boolean }) => (
  <svg viewBox="0 0 90 36" className="h-9 w-24" fill="none"><path d="M2 30 C 16 30, 18 6, 32 8 S 46 30, 58 24 S 74 4, 88 6" stroke={light ? 'rgba(255,255,255,.85)' : '#8fa99a'} strokeWidth="2.4" strokeLinecap="round" /></svg>
);

function Stat({ label, value, sub, icon, side, tone }: { label: string; value: string; sub?: string; icon?: React.ReactNode; side?: React.ReactNode; tone?: 'sage' }) {
  return (
    <Card className={cn('flex items-center gap-4 p-5', tone === 'sage' && 'border-transparent bg-gradient-to-br from-[#87a493] to-[#5d8169] text-white')}>
      {icon && <span className="grid size-12 shrink-0 place-items-center rounded-full bg-accent text-accent-foreground">{icon}</span>}
      <div className="min-w-0 flex-1">
        <div className={cn('text-[13px]', tone === 'sage' ? 'text-white/85' : 'text-muted-foreground')}>{label}</div>
        <div className="truncate text-[22px] font-bold tracking-tight">{value}</div>
        {sub && <div className={cn('truncate text-xs', tone === 'sage' ? 'text-white/75' : 'text-muted-foreground')}>{sub}</div>}
      </div>
      {side}
    </Card>
  );
}

export function StudioHome({ me }: { me: Me }) {
  const nav = useNavigate();
  const input = useRef<HTMLInputElement>(null);
  const [files, setFiles] = useState<Dropped[]>([]);
  const [over, setOver] = useState(false);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [useLlm, setUseLlm] = useState(true);
  const [recent, setRecent] = useState<Recent[]>([]);
  const [spend, setSpend] = useState<Spend | null>(null);
  const [pv, setPv] = useState<Preview | null>(null);
  const [bt, setBt] = useState('none');
  const [pb, setPb] = useState('none');
  const dwgName = files.find((f) => f.kind === 'dwg')?.file.name;
  useEffect(() => {          // the name and buyer the studio will use, shown before starting
    if (!dwgName) { setPv(null); return; }
    api<Preview>('/studio/preview', { method: 'POST', body: { file_name: dwgName } })
      .then((x) => { setPv(x); setBt(x.buyer_table || 'none'); setPb(x.price_book || 'none'); }).catch(() => setPv(null));
  }, [dwgName]);
  const canRun = me.permissions.includes('runs.start');

  useEffect(() => {
    api<{ costings: Recent[] }>('/studio/recent').then((d) => setRecent(d.costings)).catch(() => {});
    if (me.permissions.includes('admin.view')) api<{ claude: Spend }>('/admin/overview').then((d) => setSpend(d.claude)).catch(() => {});
  }, [me]);

  const add = useCallback(async (list: FileList | null) => {
    if (!list) return;
    const found = await Promise.all([...list].map(detect));
    setFiles((cur) => {
      const merged = [...cur];
      for (const f of found) {
        const i = merged.findIndex((x) => x.kind === f.kind && f.kind !== 'skip');
        if (i >= 0) merged[i] = f; else merged.push(f);          // a second file of the same kind replaces the first
      }
      return merged;
    });
  }, []);

  const p = plan(files, useLlm);
  const start = async () => {
    setError('');
    try {
      const dwg = files.find((f) => f.kind === 'dwg')!;
      setBusy('Creating the costing…');
      const { product } = await api<{ product: { id: number } }>('/studio/start', { method: 'POST', body: { file_name: dwg.file.name, buyer_table: bt, price_book: pb } });
      for (const f of files.filter((x) => x.kind !== 'skip')) {
        await uploadFile(product.id, f.kind, f.file, (share) => setBusy(`Uploading ${f.file.name} ${Math.round(share * 100)}%`));
      }
      setBusy('Starting the engine…');
      const { run } = await api<{ run: { id: number } }>(`/products/${product.id}/runs`, { method: 'POST', body: { until: p.until, use_llm: useLlm } });
      nav(`/studio/${run.id}`);
    } catch (e) { setError((e as Error).message); setBusy(''); }
  };

  const stats = useMemo(() => {
    const month = new Date(); month.setDate(1); month.setHours(0, 0, 0, 0);
    const thisMonth = recent.filter((r) => r.created_at && new Date(r.created_at) >= month).length;
    const done = recent.filter((r) => r.status === 'done' && r.selling != null);
    const active = recent.filter((r) => r.status === 'queued' || r.status === 'running').length;
    const needs = recent.filter((r) => r.status === 'blocked').length;
    return { thisMonth, last: done[0], prices: done.slice(0, 6).map((r) => r.selling!).reverse(), active, needs };
  }, [recent]);

  return (
    <div className="grid gap-5">
      <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-4">
        <Stat label="Costings this month" value={String(stats.thisMonth)} sub={`${recent.length} in the library`} side={stats.prices.length > 1 ? <Bars values={stats.prices} /> : undefined} />
        <Stat label="Last selling price" value={stats.last ? `$${stats.last.selling!.toFixed(2)}` : '-'} sub={stats.last?.code} icon={<CircleDollarSign className="size-5" />} />
        {spend ? <Stat label="AI spend, 30 days" value={`$${spend.cost_usd.toFixed(2)}`} sub={`${spend.tokens.toLocaleString()} tokens · $${spend.all_time.cost_usd.toFixed(2)} since start`} icon={<Bot className="size-5" />} />
               : <Stat label="Needs a person" value={String(stats.needs)} sub="blocked costings" icon={<Bot className="size-5" />} />}
        <Stat tone="sage" label="Engine" value={stats.active ? `${stats.active} working` : 'Ready'} sub={stats.needs ? `${stats.needs} waiting for a person` : 'GitHub Actions worker'} side={<Wave light />} />
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader className="flex-row items-center justify-between">
            <div><CardTitle>New costing</CardTitle><CardDescription>Drop the buyer drawing. Nothing to type: the costing is named after the file.</CardDescription></div>
            <Badge variant="success">DWG → breakdown → MBF</Badge>
          </CardHeader>
          <CardContent className="grid gap-4">
            {canRun ? (
              <>
                <div onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
                  onDrop={(e) => { e.preventDefault(); setOver(false); add(e.dataTransfer.files); }}
                  className={cn('grid place-items-center gap-2 rounded-2xl border-2 border-dashed border-[#c9d6cd] bg-[#f6f8f6] px-6 py-8 text-center transition-colors', over && 'border-primary bg-accent')}>
                  <span className="grid size-12 place-items-center rounded-full bg-card text-primary shadow-sm"><FileUp className="size-5" /></span>
                  <div className="text-[15px] font-semibold">Drop the buyer DWG here</div>
                  <div className="text-xs text-muted-foreground">.dwg, plus the engine's parts and views .json files if you have them</div>
                  <div className="mt-1 flex gap-2">
                    <Button variant="outline" onClick={() => input.current?.click()} disabled={!!busy}>Choose files</Button>
                    {files.length > 0 && <Button onClick={start} disabled={!p.ok || !!busy}><Sparkles />Start costing</Button>}
                    {files.length > 0 && !busy && <Button variant="ghost" onClick={() => setFiles([])}>Clear</Button>}
                  </div>
                  <input ref={input} type="file" multiple accept=".dwg,.json" hidden onChange={(e) => { add(e.target.files); e.target.value = ''; }} />
                </div>
                <label className="!flex !cursor-pointer items-start gap-3 rounded-xl bg-secondary p-3 !text-sm !text-foreground">
                  <Checkbox checked={useLlm} onCheckedChange={(v) => setUseLlm(v === true)} className="mt-0.5" />
                  <span><b>Use the AI agents</b>: draft the breakdown from the drawing alone (or answer open items when you add a parts file). Tokens and USD are shown on the result.</span>
                </label>
                {files.length > 0 && <p className={cn('!m-0 text-sm', p.ok ? 'text-muted-foreground' : 'text-destructive')}>{busy || p.text}</p>}
                {pv && (
                  <div className="grid gap-3 sm:grid-cols-3">
                    <div className="grid gap-1 text-xs text-muted-foreground">Named<span className="truncate text-sm font-medium text-foreground">{pv.name}</span>
                      <span>{pv.buyer ? `${pv.buyer} detected from the file name` : 'no buyer found in the file name'}</span></div>
                    <div className="grid gap-1 text-xs text-muted-foreground">Buyer table
                      <Select value={bt} onValueChange={setBt}><SelectTrigger><SelectValue /></SelectTrigger>
                        <SelectContent><SelectItem value="none">none (Tier 2 rules only flag)</SelectItem>{pv.buyer_tables.map((t) => <SelectItem key={t} value={t}>{t}</SelectItem>)}</SelectContent></Select></div>
                    <div className="grid gap-1 text-xs text-muted-foreground">Price book
                      <Select value={pb} onValueChange={setPb}><SelectTrigger><SelectValue /></SelectTrigger>
                        <SelectContent><SelectItem value="none">the form's own month</SelectItem>{pv.price_books.map((t) => <SelectItem key={t} value={t}>{t}</SelectItem>)}</SelectContent></Select></div>
                  </div>
                )}
                {files.length > 0 && (
                  <div className="grid gap-1.5">
                    {files.map((f, i) => (
                      <div key={i} className="flex items-center gap-3 rounded-xl border border-border px-3 py-2 text-sm">
                        <span className="min-w-0 flex-1 truncate">{f.file.name}</span><span className="text-xs text-muted-foreground">{f.why}</span>
                        <Badge variant={f.kind === 'skip' ? 'secondary' : 'success'}>{KIND_LABEL[f.kind]}</Badge>
                      </div>
                    ))}
                  </div>
                )}
                {error && <p className="!m-0 text-sm text-destructive">{error}</p>}
              </>
            ) : <p className="text-sm text-muted-foreground">Your role can view costings but not start them.</p>}
          </CardContent>
        </Card>

        <Card>
          <CardHeader><CardTitle>How a costing is made</CardTitle><CardDescription>Code measures and checks; AI agents read, plan, draft and reconcile.</CardDescription></CardHeader>
          <CardContent><Flow /></CardContent>
        </Card>
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader><CardTitle>Recent costings</CardTitle></CardHeader>
          <CardContent className="pt-0">
            <Table>
              <TableHeader><TableRow><TableHead>Drawing</TableHead><TableHead>Status</TableHead><TableHead className="text-right">Selling price</TableHead><TableHead>When</TableHead></TableRow></TableHeader>
              <TableBody>
                {recent.slice(0, 10).map((r) => (
                  <TableRow key={r.product_id}>
                    <TableCell className="max-w-[280px] truncate font-medium">{r.run_id ? <Link className="!text-foreground hover:!text-primary" to={`/studio/${r.run_id}`}>{r.code}</Link> : <Link className="!text-foreground" to={`/products/${r.product_id}`}>{r.code}</Link>}</TableCell>
                    <TableCell>{r.status ? <Badge variant={STATUS_BADGE[r.status] || 'secondary'}>{STATUS_TEXT[r.status] || r.status}</Badge> : <span className="text-muted-foreground">no run yet</span>}</TableCell>
                    <TableCell className="text-right font-mono">{r.selling != null ? `$${r.selling.toFixed(2)}` : ''}</TableCell>
                    <TableCell className="whitespace-nowrap text-muted-foreground">{new Date(r.created_at || r.product_created).toLocaleString()}</TableCell>
                  </TableRow>
                ))}
                {!recent.length && <TableRow><TableCell colSpan={4} className="text-muted-foreground">No costings yet. Drop a drawing above.</TableCell></TableRow>}
              </TableBody>
            </Table>
          </CardContent>
        </Card>

        <Card className="flex flex-col items-center justify-center gap-3 p-6 text-center">
          <span className="grid size-16 place-items-center rounded-full bg-accent text-primary"><ShieldCheck className="size-8" strokeWidth={1.5} /></span>
          <div className="text-lg font-bold">Checked, not trusted</div>
          <p className="!m-0 max-w-[260px] text-sm text-muted-foreground">Every costing is a draft for R&amp;D. Compare it with a manual costing to see where the engine went wrong, and accept or edit the AI agents' drafts.</p>
          <Button asChild variant="default"><Link to="/compare" className="!text-white"><Cpu />Compare with manual costings</Link></Button>
        </Card>
      </div>
    </div>
  );
}
