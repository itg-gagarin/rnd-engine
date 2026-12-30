// Costing studio workbench for one run: parts with confidence and cost (left), the redraw over the drawing (centre),
// the selected part (right). Downloads: the MBF costing (Excel), the redraw (DXF) and the redraw picture (PNG).
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { api, type Me } from '../api';
import { downloadFile, fetchBlob, type StoredFile } from '../files';
import { RedrawViewer, type RView } from './RedrawViewer';
import { STATUS_BADGE, Switch } from './StudioHome';
import { RunProgress } from '../components/RunProgress';
import { Bot, Check, ChevronDown, Pause, Play, Square, CircleCheck, CircleDashed, CircleX, Download, GitCompareArrows, Loader2, Pencil, RotateCcw, Save } from 'lucide-react';
import { DataTable } from '@/components/ui/data-table';
import { Input } from '@/components/ui/input';
import { uploadFile } from '../files';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { cn } from '@/lib/utils';
import { STATUS_TEXT } from './Run';
import { lineFinishingUsd, lineMaterialUsd, previewSummary, volumeM3, type PriceLine, type Sizes } from '../costPreview';
import { partMatches, partText } from '../partSearch';
import { proofLine, toCheck, type PartProof } from '../proofView';
import { pagePicture, pdfLines, pdfSummaryLine, type PartAi, type PartPdf, type PdfSummary } from '../pdfView';

type Level = 'high' | 'medium' | 'low' | 'not checked';
interface BPart { id: string; asm: string | null; name: string; role: string; T: number; W: number; L: number; qty: number; mat: string; evidence?: string; visible?: boolean | null;
  drawn: number[][]; support: number | null; edited?: boolean; confidence: Level | null; reasons: string[]; changes: { rule: string; field: string; old: unknown; new: unknown }[]; note: string;
  open?: string[]; dimensioned?: Record<string, string[]>; proof?: PartProof; pdf?: PartPdf; ai?: PartAi }   // open: questions for R&D on this part, apart from the confidence (10 Dec 2026)
interface Breakdown { parts: BPart[]; counts: Record<string, number>; open_general: string[]; checked: boolean; rule: Record<string, string>; error?: string }
interface CLine extends PriceLine { kind: string; name: string; asm?: string | null; volume_m3?: number | null; wood?: string; board?: string; fin_code?: string }
// material codes as words (owner, 17 Dec 2026: 'just write the material: mixwood, mahony, sengon or PB'); a solid wood code
// takes the species the costing priced it as (M is the product's main wood: mahogany on most, sungkai on the console)
const BOARD: Record<string, string> = { m: 'MDF', m1: 'MDF', p: 'PB', p1: 'PB', l: 'LVL sengon', y: 'Plywood', asm: '' };
const SOLID: Record<string, string> = { M: 'Mahony', MX: 'Mixwood', s: 'Sungkai', SU: 'Sungkai', P: 'Pinus', PI: 'Pinus import', K: 'Karet', J: 'Jati', MA: 'Mango', A: 'Akasia', MI: 'Mindi', S: 'Sengon' };
/** a stable text of the edits, to tell whether what is on screen is saved */
function draftSig(e: object, h: object, f: object, fin: string | undefined) { return JSON.stringify([clean(e as any), clean(h as any), clean1(f as any), fin ?? null]); }
function clean1(o: Record<string, string | undefined>) { return Object.fromEntries(Object.entries(o || {}).filter(([, v]) => v !== undefined && v !== '').sort()); }
function clean(o: Record<string, Record<string, string | undefined>>) {
  return Object.fromEntries(Object.entries(o || {}).map(([k, v]) => [k, clean1(v)]).filter(([, v]) => Object.keys(v as object).length).sort());
}
/** materials a part can be set to: the boards the form prices and the woods of this costing (a typed 'MDF' was not a code) */
function matChoices(species: Record<string, { name: string | null }> | undefined, current?: string | null): [string, string][] {
  const out: [string, string][] = [['m', 'm · MDF'], ['m1', 'm1 · MDF (M1)'], ['p', 'p · particle board'], ['p1', 'p1 · particle board (P1)'], ['l', 'l · LVL'], ['y', 'y · plywood']];
  for (const [c, x] of Object.entries(species || {})) out.push([c, `${c} · ${x.name || c}`]);
  if (current && !out.some(([v]) => v === current)) out.unshift([current, current === '?' ? '? · not written - choose' : `${current} (as read)`]);
  return out;
}

function matName(code: string | null | undefined, species?: Record<string, { name: string | null }>): string {
  if (!code) return '';
  const sp = species?.[code]?.name;
  if (sp) return sp.replace(/\b(NON\s+)?FSC\b/gi, '').trim().toLowerCase().replace(/^\w/, (c) => c.toUpperCase());
  return BOARD[code] ?? SOLID[code] ?? code;
}
const FACTOR: Record<string, 'DLC' | 'FOH' | 'MARGIN' | 'DEFECT'> = { dlc: 'DLC', foh: 'FOH', margin: 'MARGIN', defect: 'DEFECT' };   // cost-summary lines a person may change
interface HwLine { row: number; name: string; qty: number | null; price_idr: number | null; total_idr: number | null; usd: number | null; note?: string | null }
const FIN_SYSTEMS = ['ME', 'NC Solid High', 'NC Solid Low', 'NC Stn 3-Stp High', 'NC Stn 3-Stp Low', 'NC Stn 4-Stp High', 'NC Stn 4-Stp Low', 'Solid lead content'];
interface Costing { board_prices?: Record<string, Record<string, number>>; finishing_system?: string | null; species?: Record<string, { name: string | null; usd_per_m3?: number | null }>; lines: CLine[]; hardware?: HwLine[]; summary: { key: string; label: string; usd: number | null; factor?: number | null; m3?: number }[]; fx_idr_per_usd: number; dm_share: number; error?: string }
interface Step { step: string; status: string; at: string; info?: Record<string, unknown> }
interface Detail { run: { id: number; status: string; until_stage: number; use_llm: boolean; progress: Step[] | null; blocked_reason: string | null; error: string | null; dispatch_note: string | null; summary: any; product_id: number; created_at: string;
  draft_edits?: { parts?: Record<string, Record<string, string>>; hardware?: Record<string, Record<string, string>>; factors?: Record<string, string>; finishing?: string | null; saved_at?: string } | null };
  outputs: (StoredFile & { size_bytes: number })[]; product: { id: number; code: string; name: string; rnd_sizing?: boolean; supplier?: string | null }; llm_calls: LlmCall[] }
interface LlmCall { stage: string; task: string; status: string; cache_hit: boolean; input_tokens: number; cache_read_tokens: number; cache_write_tokens: number; output_tokens: number; cost_usd: number | null }
interface Draft { by: string; accepted: boolean; accepted_by?: string; patterns: string[]; parts: number; unexplained_left: number; resolve_kept: number; resolve_undone: number }

/** Tokens and USD of a run's Claude calls, per step (from the usage log in Neon, D-15). */
function Spend({ calls }: { calls: LlmCall[] }) {
  if (!calls.length) return null;
  const tok = (c: LlmCall) => c.input_tokens + c.cache_read_tokens + c.cache_write_tokens + c.output_tokens;
  const by: Record<string, { n: number; t: number; usd: number }> = {};
  for (const c of calls) { const k = c.stage.replace(/ round \d+$/, ''); const x = (by[k] ||= { n: 0, t: 0, usd: 0 }); x.n++; x.t += tok(c); x.usd += c.cost_usd || 0; }
  const total = Object.values(by).reduce((a, x) => ({ n: a.n + x.n, t: a.t + x.t, usd: a.usd + x.usd }), { n: 0, t: 0, usd: 0 });
  return (
    <div>
      <h5><span>AI tokens and cost</span><span>{total.usd.toFixed(3)} USD</span></h5>
      <div className="spend">
        <span className="h">Step</span><span className="h n">Calls</span><span className="h n">Tokens</span><span className="h n">USD</span>
        {Object.entries(by).map(([k, x]) => <span key={k} style={{ display: 'contents' }}><span>{k}</span><span className="n">{x.n}</span><span className="n">{x.t.toLocaleString()}</span><span className="n">{x.usd.toFixed(4)}</span></span>)}
        <span><b>Total</b></span><span className="n">{total.n}</span><span className="n"><b>{total.t.toLocaleString()}</b></span><span className="n"><b>{total.usd.toFixed(4)}</b></span>
      </div>
    </div>
  );
}

// a stored value can be text (an MBF cell error such as "#VALUE!"): only real numbers are formatted, anything else shows '-'
const usd = (v: unknown, d = 2) => (typeof v === 'number' && Number.isFinite(v) ? v.toFixed(d) : '-');
const lvKey = (l: Level | null) => (l === 'not checked' ? 'nc' : l || 'nc');

async function readJson<T>(outputs: StoredFile[], name: string): Promise<T | null> {
  const f = outputs.find((o) => o.file_name === name);
  return f ? JSON.parse(await (await fetchBlob(f)).text()) : null;
}

export function Studio({ me, runId }: { me: Me; runId?: number }) {
  const params = useParams();
  const id = runId ?? params.id;                           // S3: shown inside the product page's Costing tab, or on its own (old links)
  const [d, setD] = useState<Detail | null>(null);
  const [bd, setBd] = useState<Breakdown | null>(null);
  const [cost, setCost] = useState<Costing | null>(null);
  const [rd, setRd] = useState<{ views: RView[] } | null>(null);
  const [view, setView] = useState(0);
  const [sel, setSel] = useState<string | null>(null);
  const [filter, setFilter] = useState<Level | 'all'>('all');
  const [find, setFind] = useState('');
  const [error, setError] = useState('');
  const [edits, setEdits] = useState<Record<string, Partial<Record<'T' | 'W' | 'L' | 'qty' | 'mat' | 'name', string>>>>({});
  const [finEdit, setFinEdit] = useState<string | undefined>(undefined);   // finishing system chosen in the cost summary ('none' = no finishing)
  const [factorEdits, setFactorEdits] = useState<Partial<Record<'DLC' | 'FOH' | 'MARGIN' | 'DEFECT', string>>>({});   // % typed in the cost summary
  const [hwEdits, setHwEdits] = useState<Record<string, { qty?: string; price?: string }>>({});                       // hardware lines by name
  const [busy, setBusy] = useState('');
  const [isolate, setIsolate] = useState(false);
  const [closedAsm, setClosedAsm] = useState<Record<string, boolean>>({});   // assembly headers folded in the parts list
  const [sheet, setSheet] = useState('Tgl - Ket');
  const [fileErr, setFileErr] = useState('');
  const [pdfPage, setPdfPage] = useState<number | null>(null);          // D-67: the PDF page shown in the drawing pane
  const [pdfImg, setPdfImg] = useState<string | null>(null);
  const [zoom, setZoom] = useState(1);                                   // PDF page zoom (1 = whole page)
  const [nat, setNat] = useState<{ w: number; h: number } | null>(null);  // the page picture's own size
  const pane = useRef<HTMLDivElement>(null);
  const drag = useRef<{ x: number; y: number; l: number; t: number } | null>(null);
  const [compares, setCompares] = useState<{ id: number; status: string; diff_pct: number | null; part_score: number | null; source_run_id: number }[]>([]);
  const nav = useNavigate();

  const restored = useRef<string | null>(null);
  const [savedSig, setSavedSig] = useState('');
  const load = useCallback(async () => {
    try {
      const x = await api<Detail>(`/runs/${id}`);
      setD(x);
      if (restored.current !== String(x.run.id)) {    // edits saved as a draft come back after a refresh (D-73), once per run
        restored.current = String(x.run.id);
        const dr = x.run.draft_edits;
        if (dr) {
          setEdits((dr.parts || {}) as any); setHwEdits((dr.hardware || {}) as any); setFactorEdits((dr.factors || {}) as any);
          setFinEdit(dr.finishing ?? undefined);
        }
        setSavedSig(draftSig(dr?.parts || {}, dr?.hardware || {}, dr?.factors || {}, dr?.finishing ?? undefined));
      }
      if (!['queued', 'running'].includes(x.run.status)) {
        const [b, c, r] = await Promise.all([readJson<Breakdown>(x.outputs, 'breakdown.json'), readJson<Costing>(x.outputs, 'costing.json'), readJson<{ views: RView[] }>(x.outputs, 'redraw.json')]);
        // a studio file the engine could not build holds {error} instead (studio.write): show the message, treat it as missing
        const bad = (x: unknown) => (x && typeof x === 'object' && 'error' in (x as object) ? String((x as { error: unknown }).error) : '');
        setFileErr([bad(b) && `Parts list: ${bad(b)}`, bad(r) && `Redraw: ${bad(r)}`].filter(Boolean).join(' · '));
        setBd(bad(b) ? null : b); setCost(c); setRd(bad(r) ? null : r);
        api<{ compares: { id: number; status: string; diff_pct: number | null; part_score: number | null; source_run_id: number }[] }>('/compare').then((y) => setCompares(y.compares.filter((k) => k.source_run_id === x.run.id))).catch(() => {});
      }
    } catch (e) { setError((e as Error).message); }
  }, [id]);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {          // a part picked in the list: show a view that draws it, and scroll the list to it
    if (!sel) { setIsolate(false); return; }
    if (rd?.views && !rd.views[view]?.parts.some((x) => x.id === sel)) {
      const i = rd.views.findIndex((v) => v.parts.some((x) => x.id === sel)); if (i >= 0) setView(i);
    }
    document.getElementById(`prow-${sel}`)?.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }, [sel]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {          // a PDF costing: the selected part's own sheet
    const q = sel && bd?.parts.find((x) => x.id === sel);
    if (q && q.pdf?.page) setPdfPage(q.pdf.page);
  }, [sel, bd]);
  useEffect(() => {
    const f = pdfPage && d?.outputs.find((o) => o.file_name === pagePicture(pdfPage));
    if (!f) { setPdfImg(null); return; }
    let url = '';
    fetchBlob(f).then((b) => { url = URL.createObjectURL(b); setPdfImg(url); }).catch(() => setPdfImg(null));
    return () => { if (url) URL.revokeObjectURL(url); };
  }, [pdfPage, d]);
  useEffect(() => { setPdfPage(null); setD(null); setSel(null); setEdits({}); setFactorEdits({}); setHwEdits({}); setFinEdit(undefined); setBd(null); setCost(null); setRd(null); setFileErr(''); }, [id]);   // another run: start clean
  const active = d && ['queued', 'running'].includes(d.run.status);
  useEffect(() => { if (!active) return; const t = setInterval(load, 4000); return () => clearInterval(t); }, [active, load]);

  // cost per part: the MBF lines are in the parts' order within each assembly, matched by name
  const partCost = useMemo(() => {
    const m: Record<string, CLine> = {};
    if (!cost?.lines || !bd?.parts) return m;
    const queue: Record<string, CLine[]> = {};
    for (const l of cost.lines) if (l.kind === 'part') (queue[`${l.asm}|${l.name}`] ||= []).push(l);
    for (const p of bd.parts) { const q = queue[`${p.asm}|${p.name}`]; if (q?.length) m[p.id] = q.shift()!; }
    // parts with no assembly are listed after the last assembly in the MBF, so the form shows them under it (Haven: under
    // RAKITAN PALET, and every loose part showed no cost, 24 Dec 2026): match what is left by name
    const left: Record<string, CLine[]> = {};
    for (const q of Object.values(queue)) for (const l of q) (left[l.name] ||= []).push(l);
    for (const p of bd.parts) if (p.role !== 'assembly' && !m[p.id]) { const q = left[p.name]; if (q?.length) m[p.id] = q.shift()!; }
    return m;
  }, [cost, bd]);
  useEffect(() => {
    const a = sel && bd?.parts.find((p) => p.id === sel);
    if (a) setClosedAsm((c) => (c[a.asm || 'Loose parts'] ? { ...c, [a.asm || 'Loose parts']: false } : c));
  }, [sel, bd]);
  const levels = useMemo(() => Object.fromEntries((bd?.parts || []).map((p) => [p.id, p.confidence])), [bd]);

  const dirty = draftSig(edits, hwEdits, factorEdits, finEdit) !== savedSig;
  useEffect(() => {                                   // a warning before the page is left with edits not saved (D-73)
    if (!dirty) return;
    const h = (e: BeforeUnloadEvent) => { e.preventDefault(); e.returnValue = ''; };
    window.addEventListener('beforeunload', h); return () => window.removeEventListener('beforeunload', h);
  }, [dirty]);

  if (!d) return <section style={{ padding: '2rem' }}>{error ? <p className="error">{error}</p> : <p className="muted">Loading…</p>}</section>;
  const { run, outputs, product } = d;
  const totals = run.summary?.stages?.['5 cost']?.totals;
  // the % typed in the cost summary, as fractions; the USD lines follow them at once (preview of the form's own formulas)
  // the sizes a part has with the edits typed on screen, and its line cost at those sizes (owner, 23 Dec 2026: dynamic)
  const sizesOf = (p: BPart): Sizes => {
    const e = edits[p.id] || {};
    const n = (k: 'T' | 'W' | 'L' | 'qty') => (e[k] !== undefined && e[k] !== '' ? Number(e[k]) : Number(p[k]));
    return { T: n('T'), W: n('W'), L: n('L'), qty: n('qty'), mat: e.mat !== undefined && e.mat !== '' ? String(e.mat) : p.mat };
  };
  const isEdited = (p: BPart) => Object.values(edits[p.id] || {}).some((v) => v !== undefined && v !== '');
  const nameOf = (p: BPart) => edits[p.id]?.name || p.name;
  // D-77: Claude's proposal for a sheet code could not complete, taken into the edits (a name only replaces a placeholder name)
  const aiEdit = (p: BPart) => {
    const a = p.ai; if (!a) return {};
    return { ...(a.name && /TITLE BLOCK EMPTY|NO TITLE/.test(p.name) ? { name: a.name } : {}), ...(a.qty && !p.qty ? { qty: String(a.qty) } : {}),
             ...(a.mat && (!p.mat || p.mat === '?') ? { mat: a.mat } : {}),
             ...(a.sizes && a.sizes.length === 3 && (p.T == null || p.W == null || p.L == null) ? { T: String(a.sizes[0]), W: String(a.sizes[1]), L: String(a.sizes[2]) } : {}) };
  };
  const aiOpen = (bd?.parts || []).filter((p) => p.ai && !p.ai.applied && Object.entries(aiEdit(p)).some(([k, v]) => (edits[p.id] as any)?.[k] !== v));
  const acceptAi = (ps: BPart[]) => setEdits((cur) => { const n = { ...cur }; for (const p of ps) n[p.id] = { ...n[p.id], ...aiEdit(p) }; return n; });
  // the material follows the colour of the order on some sheets (Haven: Warm Walnut = mahogany, Sierra Oak = pine)
  const colourParts = (bd?.parts || []).filter((p) => p.pdf?.colour_options && Object.keys(p.pdf.colour_options).length);
  const colours = [...new Set(colourParts.flatMap((p) => Object.keys(p.pdf!.colour_options!)))];
  const pickColour = (c: string) => setEdits((cur) => { const n = { ...cur };
    for (const p of colourParts) { const m = p.pdf!.colour_options![c]; if (m) n[p.id] = { ...n[p.id], mat: m === p.mat ? undefined : m }; }
    return n; });
  const colourNow = colours.find((c) => colourParts.every((p) => !p.pdf!.colour_options![c] || (edits[p.id]?.mat || p.mat) === p.pdf!.colour_options![c]));
  const livePart = (p: BPart): { usd: number | null; delta: number; known: boolean } => {
    const l = partCost[p.id];
    const old = l ? (l.material_usd || 0) + (l.finishing_usd || 0) : 0;
    if (!isEdited(p)) return { usd: l ? old : null, delta: 0, known: true };
    const s = sizesOf(p);
    const base: PriceLine = l || { T: p.T, W: p.W, L: p.L, qty: p.qty, material_usd: 0, finishing_usd: 0 };
    const m = lineMaterialUsd(base, s, cost?.species, cost?.board_prices);
    if (m == null) return { usd: null, delta: 0, known: false };
    const f = l ? lineFinishingUsd(base, s) || 0 : 0;
    return { usd: m + f, delta: m + f - old, known: true };
  };
  const edDelta = (bd?.parts || []).filter((p) => p.role !== 'assembly' && isEdited(p)).reduce((n, p) => n + livePart(p).delta, 0);
  const unknownEdits = (bd?.parts || []).filter((p) => p.role !== 'assembly' && isEdited(p) && !livePart(p).known).map((p) => p.name);
  const typed = Object.fromEntries(Object.entries(factorEdits).filter(([, v]) => v !== undefined && v.trim() !== '').map(([k, v]) => [k, Number(v) / 100]));
  const typedBad = Object.values(typed).some((v) => !Number.isFinite(v) || v < 0 || v > 0.6) ? 'Each % must be a number from 0 to 60.' : '';
  const noFin = (finEdit ?? cost?.finishing_system) === 'none' && (cost?.summary.find((x) => x.key === 'finishing')?.usd || 0) > 0;
  const preview = cost && !cost.error && !typedBad && (Object.keys(typed).length || Math.abs(edDelta) > 1e-9 || noFin)
    ? previewSummary(cost.summary, typed, { dmDelta: edDelta, noFinishing: noFin }) : null;
  const out = (n: string) => outputs.find((o) => o.file_name === n);
  const dl = (n: string) => { const f = out(n); if (f) downloadFile(f).catch((e) => setError(e.message)); };
  const parts = (bd?.parts || []).filter((p) => p.role !== 'assembly');
  const shown = parts.filter((p) => (filter === 'all' || p.confidence === filter) && partMatches(partText(p, matName(p.mat, cost?.species)), find));
  const asms = [...new Set(shown.map((p) => p.asm || 'Loose parts'))];
  const sp = bd?.parts.find((p) => p.id === sel) || null;
  const seenPart = (pid: string) => !!bd?.parts.find((x) => x.id === pid)?.visible;     // plain function: this sits after an early return
  const lineCost = (pid: string) => { const p = bd?.parts.find((x) => x.id === pid); return p ? livePart(p).usd : null; };
  const step: 'queued' | 'running' | 'done' = run.status === 'queued' ? 'queued' : run.status === 'running' ? 'running' : 'done';
  const draft: Draft | undefined = run.summary?.draft;
  const questions: string[] = run.summary?.questions || [];
  const canAccept = me.permissions.includes('products.edit');
  const pdfS = run.summary?.pdf as PdfSummary | undefined;
  const pageAt = (z: number): React.CSSProperties => {      // the page at z x its whole-page size (studio.css pins .canvas img to the pane)
    const cw = pane.current?.clientWidth || 800, ch = pane.current?.clientHeight || 600;
    const fitW = nat ? Math.min(cw, ch * (nat.w / nat.h)) : cw;
    return { position: 'static', inset: 'auto', margin: '0 auto', display: 'block', width: `${Math.round(fitW * z)}px`, height: 'auto', maxWidth: 'none', maxHeight: 'none' };
  };
  const pdfPages = outputs.filter((o) => o.file_name.startsWith('pdf_pages/')).map((o) => Number(o.file_name.replace(/\D/g, ''))).sort((a, b) => a - b);
  const proofS = run.summary?.proof as { sizes: number; proven: number; pct: number | null; copies_short?: number; work?: string[] } | undefined;
  const vsD = run.summary?.vs_drawing as { score: number; lines_explained: number; parts_backed: number; parts: number; copies_drawn?: number; copies_missing?: string[] } | undefined;
  const rnd = compares.filter((k) => k.part_score != null).sort((a, b) => b.id - a.id)[0];
  const aiRun = run.use_llm && !(run as any).input_files?.parts && !(run as any).input_files?.key_numbers;
  const canEdit = me.permissions.includes('products.edit') && ['done', 'blocked'].includes(run.status);
  const nEdits = Object.values(edits).reduce((n, e) => n + Object.values(e).filter((v) => v !== undefined && v !== '').length, 0)
    + Object.values(factorEdits).filter((v) => v !== undefined && v !== '').length + (finEdit !== undefined ? 1 : 0)
    + Object.values(hwEdits).reduce((n, e) => n + Object.values(e).filter((v) => v !== undefined && v !== '').length, 0);
  const act = async (what: 'pause' | 'resume' | 'cancel') => {
    setError(''); setBusy(what === 'pause' ? 'Pausing…' : what === 'resume' ? 'Resuming…' : 'Cancelling…');
    try { await api(`/runs/${run.id}/${what}`, { method: 'POST' }); await load(); } catch (e) { setError((e as Error).message); } finally { setBusy(''); }
  };
  const setRnd = async (v: boolean) => {
    setError(''); setBusy('Saving…');
    try { await api(`/products/${product.id}`, { method: 'PATCH', body: { rnd_sizing: v } }); await load(); } catch (e) { setError((e as Error).message); } finally { setBusy(''); }
  };
  const rerun = async () => {
    setError(''); setBusy('Starting again…');
    try { const r = await api<{ run: { id: number } }>(`/runs/${run.id}/rerun`, { method: 'POST' }); nav(`/products/${product.id}?tab=costing&run=${r.run.id}`); } catch (e) { setError((e as Error).message); } finally { setBusy(''); }
  };
  const sig = draftSig(edits, hwEdits, factorEdits, finEdit);
  const unsaved = canEdit && sig !== savedSig;
  const saveDraft = async () => {
    setError(''); setBusy('Saving the edits…');
    try {
      await api(`/runs/${run.id}/draft`, { method: 'PUT', body: { parts: clean(edits), hardware: clean(hwEdits), factors: clean1(factorEdits), finishing: finEdit ?? null } });
      setSavedSig(sig);
    } catch (e) { setError((e as Error).message); } finally { setBusy(''); }
  };
  const recost = async () => {
    setError(''); setBusy('Saving the edits and costing again…');
    try {
      const list = Object.entries(edits).map(([id, e]) => ({ id, ...Object.fromEntries(Object.entries(e).filter(([, v]) => v !== undefined && v !== '')) }));
      const pf = Object.fromEntries(Object.entries(factorEdits).filter(([, v]) => v !== undefined && v !== '').map(([k, v]) => [k, Number(v) / 100]));
      const hw = Object.entries(hwEdits).map(([name, e]) => ({ name, ...Object.fromEntries(Object.entries(e).filter(([, v]) => v !== undefined && v !== '')) }))
        .filter((h) => Object.keys(h).length > 1);
      const r = await api<{ run: { id: number } }>(`/runs/${run.id}/recost`, { method: 'POST', body: { edits: list, hardware: hw, ...(Object.keys(pf).length ? { price_factors: pf } : {}), ...(finEdit !== undefined ? { finishing: finEdit } : {}) } });
      api(`/runs/${run.id}/draft`, { method: 'PUT', body: {} }).catch(() => {});      // the edits now live in the new costing
      setEdits({}); setFactorEdits({}); setHwEdits({}); setFinEdit(undefined); setSavedSig(draftSig({}, {}, {}, undefined)); nav(`/products/${product.id}?tab=costing&run=${r.run.id}`);
    } catch (e) { setError((e as Error).message); } finally { setBusy(''); }
  };
  const compare = async (f: File | undefined) => {
    if (!f) return;
    setError(''); setBusy(`Uploading ${f.name}…`);
    try {
      const up = await uploadFile(product.id, 'rnd_workbook', f, (share) => setBusy(`Uploading ${f.name} ${Math.round(share * 100)}%`));
      setBusy('Starting the comparison…');
      const r = await api<{ run: { id: number } }>(`/runs/${run.id}/compare`, { method: 'POST', body: { file_id: up.file.id, sheet } });
      nav(`/products/${product.id}?tab=compare&cmp=${r.run.id}`);
    } catch (e) { setError((e as Error).message); } finally { setBusy(''); }
  };
  const steps: Step[] = run.progress || run.summary?.progress || [];
  const accept = async () => {
    setError('');
    try { await api(`/runs/${run.id}/accept-draft`, { method: 'POST' }); await load(); } catch (e) { setError((e as Error).message); }
  };

  const spendUsd = (d.llm_calls || []).reduce((n, c) => n + (c.cost_usd || 0), 0);
  const spendTok = (d.llm_calls || []).reduce((n, c) => n + c.input_tokens + c.cache_read_tokens + c.cache_write_tokens + c.output_tokens, 0);
  return (
    <div className="grid gap-5">
      <div className="grid gap-5 lg:grid-cols-[minmax(0,1.6fr)_repeat(3,minmax(0,1fr))]">
        <Card className="flex min-w-0 flex-col justify-center gap-1 p-5">
          <span className="text-xs text-muted-foreground">Costing · run {run.id}</span>
          <b className="text-lg leading-snug tracking-tight break-words">{product.code}</b>
          <span><Badge variant={STATUS_BADGE[run.status] || 'secondary'}>{STATUS_TEXT[run.status] || run.status}</Badge></span>
          <span className="text-xs text-muted-foreground">{[run.summary?.supplier, run.summary?.rnd_sizing === false ? 'drawn sizes' : "R&D's sizes"].filter(Boolean).join(' · ')}</span>
        </Card>
        <Card className="p-5"><div className="text-[13px] text-muted-foreground">Direct material</div><div className="text-[22px] font-bold tracking-tight">{usd(totals?.dm) === '-' ? '-' : `$${usd(totals?.dm)}`}</div><div className="text-xs text-muted-foreground">per piece</div></Card>
        <Card className="p-5"><div className="text-[13px] text-muted-foreground">AI spend</div><div className="text-[22px] font-bold tracking-tight">{spendUsd ? `$${spendUsd.toFixed(3)}` : '-'}</div><div className="text-xs text-muted-foreground">{spendTok ? `${Math.round(spendTok / 1000)}k tokens` : run.use_llm ? 'none yet' : 'no AI'}</div></Card>
        <Card className="border-transparent bg-gradient-to-br from-[#87a493] to-[#5d8169] p-5 text-white"><div className="text-[13px] text-white/85">Factory selling price</div>
          <div className="text-[26px] font-bold tracking-tight">{usd(totals?.selling) === '-' ? '-' : `$${usd(totals?.selling)}`}</div><div className="text-xs text-white/75">USD per piece</div></Card>
      </div>
      {!active && run.status !== 'paused' && (
        <div className="grid gap-5 lg:grid-cols-[repeat(2,minmax(0,1fr))_minmax(0,1.2fr)]">
          <Card className="p-5">
            {pdfS ? (<>
              <div className="text-[13px] text-muted-foreground">vs drawing · {(pdfS as any).source === 'dwg' ? 'DWG layouts' : 'PDF sheets'} read in full (code)</div>
              <div className="text-[26px] font-bold tracking-tight">{typeof vsD?.score === 'number' ? `${vsD.score} %` : '-'}</div>
              <div className="text-xs text-muted-foreground">{pdfSummaryLine(pdfS)}</div>
              {canEdit && !!colours.length && (
                <div className="mt-1 flex flex-wrap items-center gap-2 text-xs">
                  <span className="text-muted-foreground">Colour of the order (sets the material on {colourParts.length} part{colourParts.length === 1 ? '' : 's'}):</span>
                  <select className="h-7 rounded-md border border-input bg-background px-1 text-xs" value={colourNow || ''} onChange={(e) => e.target.value && pickColour(e.target.value)}>
                    <option value="">choose…</option>
                    {colours.map((c) => <option key={c} value={c}>{c}</option>)}
                  </select>
                </div>)}
              {canEdit && !!aiOpen.length && (
                <div className="mt-1 flex flex-wrap items-center gap-2 text-xs">
                  <span className="text-[#5a4a8a]">AI proposals waiting on {aiOpen.length} sheet{aiOpen.length === 1 ? '' : 's'} the code could not complete (open a part to see where it counted).</span>
                  <Button size="sm" variant="outline" className="h-7" onClick={() => acceptAi(aiOpen)}>Accept all</Button>
                </div>)}
              {!!(vsD as any)?.title_blocks_empty && (() => { const e = (vsD as any).title_blocks_empty as number, f = ((vsD as any).title_blocks_filled_from_twin || 0) as number; return (
                <div className="text-xs text-amber-700">{e} of {(vsD as any).sheets} sheets have an empty title block in the PDF itself (no name, quantity or material printed), so they cannot count as read in full: that is the {(vsD as any).score}%.
                  {f ? ` ${f} of them have the exact sizes of a named sheet (its mirror part): costed with that sheet's material and quantity, marked to confirm.` : ''}
                  {e - f ? ` ${e - f} are not costed until their quantity and material are filled in (choose them on the part, then Save edits).` : ''}</div>); })()}
            </>) : <>
            <div className="text-[13px] text-muted-foreground">vs drawing</div>
            <div className="text-[26px] font-bold tracking-tight">{typeof vsD?.score === 'number' ? `${vsD.score} %` : '-'}</div>
            <div className="text-xs text-muted-foreground">{typeof vsD?.score === 'number' ? `average of: parts on drawn lines ${vsD.parts_backed} % · share of all drawn lines the parts explain ${vsD.lines_explained} %${vsD.copies_drawn != null ? ` · pieces drawn ${vsD.copies_drawn} %` : ''}` : 'not checked'}</div>
            </>}
            {run.summary?.pdf_drawing && <div className="text-xs text-muted-foreground" title={(run.summary.pdf_drawing.pages || []).map((x: any) => `${x.file} p${x.page}: 1 mm = ${x.scale_pt_per_mm} pt (${x.scale_from}), ${x.dims} dimensions, ${x.hatched_sections} hatched sections`).join('\n')}>
              Drawing made from {(run.summary.pdf_drawing.files || []).length} PDF{(run.summary.pdf_drawing.files || []).length === 1 ? '' : 's'}: {(run.summary.pdf_drawing.pages || []).reduce((n: number, x: any) => n + x.dims, 0)} dimensions read at true size</div>}
            {!!vsD?.copies_missing?.length && <div className="text-xs text-amber-700" title={vsD.copies_missing.join('\n')}>Not on the redraw: {vsD.copies_missing.slice(0, 3).join(' · ')}{vsD.copies_missing.length > 3 ? ` +${vsD.copies_missing.length - 3} more` : ''}</div>}
            {proofS?.pct != null && (
              <div className="mt-2 border-t border-border pt-2 text-xs text-muted-foreground" title={(proofS.work || []).join('\n') || 'every size is proven by the drawing'}>
                <b className="text-sm text-foreground">Proven 1:1: {proofS.pct} %</b> of sizes ({proofS.proven} of {proofS.sizes}) · {proofS.sizes - proofS.proven} to check{proofS.copies_short ? ` · ${proofS.copies_short} parts with copies not placed` : ''}
              </div>
            )}
          </Card>
          <Card className="p-5">
            <div className="text-[13px] text-muted-foreground">vs R&amp;D</div>
            <div className="text-[26px] font-bold tracking-tight">{rnd?.part_score != null ? `${Math.round(rnd.part_score * 100)} %` : '-'}</div>
            <div className="text-xs text-muted-foreground">{rnd?.part_score != null ? <Link to={`/compare/${rnd.id}`}>price {rnd.diff_pct != null ? `${rnd.diff_pct > 0 ? '+' : ''}${rnd.diff_pct} %` : '-'}</Link> : 'upload R&D Excel'}</div>
          </Card>
          <Card className="flex items-start gap-3 p-5">
            <Switch checked={product.rnd_sizing !== false} disabled={!canEdit || !!busy} onChange={setRnd} />
            <div className="min-w-0 text-sm"><b>R&amp;D sizing rules {product.rnd_sizing !== false ? 'on' : 'off'}</b>
              <div className="text-xs text-muted-foreground">{(run.summary?.rnd_sizing !== false) !== (product.rnd_sizing !== false) ? <b className="text-foreground">Run again to apply</b> : product.rnd_sizing !== false ? "drawn + R&D's general allowances (+10 on skins, pallet)" : 'sizes exactly as drawn'}</div></div>
          </Card>
        </div>
      )}
      {!active && <div className="flex flex-wrap items-center gap-2">
        <Button onClick={() => dl('MBF_costing.xlsx')} disabled={!out('MBF_costing.xlsx')}><Download />Costing (MBF .xlsx)</Button>
        <Button variant="outline" onClick={() => dl('redraw.dwg')} disabled={!out('redraw.dwg')}><Download />Redraw (.dwg)</Button>
        <Button variant="outline" onClick={() => dl('redraw.dxf')} disabled={!out('redraw.dxf')}>Redraw (.dxf)</Button>
        <Button variant="outline" onClick={() => dl('redraw_vs_dwg.png')} disabled={!out('redraw_vs_dwg.png')}>Redraw picture (.png)</Button>
        {out('drawing_read.xlsx') && <Button variant="outline" onClick={() => dl('drawing_read.xlsx')} title="Every view, dimension and text the engine read from the DWG"><Download />Drawing as read (.xlsx)</Button>}
        {out('pdf_read.xlsx') && <Button variant="outline" onClick={() => dl('pdf_read.xlsx')} title="Every sheet of the PDF as read: title block, bold sizes, dimension-line check, notes"><Download />PDF as read (.xlsx)</Button>}
        {out('drawing_read.png') && <Button variant="outline" onClick={() => dl('drawing_read.png')} title="Each group of lines the engine read as a view, with its dimension values">Views as read (.png)</Button>}
        <span className="flex-1" />
        {busy && <span className="text-sm text-muted-foreground">{busy}</span>}
        {unsaved && <Button variant="outline" onClick={saveDraft} disabled={!!busy}><Save />Save edits</Button>}
        {canEdit && !unsaved && nEdits > 0 && <span className="self-center text-xs text-muted-foreground">Edits saved</span>}
        {nEdits > 0 && <Button onClick={recost} disabled={!!busy}><RotateCcw />Cost again with {nEdits} edit{nEdits === 1 ? '' : 's'}</Button>}
        {['done', 'blocked', 'failed'].includes(run.status) && me.permissions.includes('runs.start') && <Button variant="outline" onClick={rerun} disabled={!!busy}><RotateCcw />Run again</Button>}
        <Button asChild variant="ghost"><Link to={`/runs/${run.id}`} className="!text-foreground">Run details →</Link></Button>
      </div>}
      {error && <div className="blockbar failed !mb-0"><span>{error}</span></div>}
      {(() => {        // the MBF had formula errors: say where, prices that depend on them are not reliable (owner, 10 Dec 2026)
        const c5 = run.summary?.stages?.['5 cost'];
        const n = typeof c5?.formula_errors === 'number' ? c5.formula_errors : 0;
        if (!n) return null;
        const at = Object.entries((c5.errors_at || {}) as Record<string, unknown[]>).map(([t, l]) => `${t} at ${(l || []).slice(0, 5).join(', ')}`).join('; ');
        return <div className="rounded-2xl border border-[#ecc4bd] bg-[#fbefec] px-4 py-3 text-sm"><b>The MBF has {n} formula error{n > 1 ? 's' : ''}</b>{at ? ` (${at})` : ''}: prices that depend on them are not reliable. Open the MBF to see the cells.</div>;
      })()}
      {draft && (
        <Card className="flex flex-wrap items-center gap-3 border-[#ead9b3] bg-[#fbf6ea] p-4">
          <span className="grid size-10 place-items-center rounded-full bg-[#f3e4c2] text-[#94650f]"><Bot className="size-5" /></span>
          <span className="min-w-0 flex-1 text-sm"><b>AI draft.</b> {draft.parts} parts drafted from the drawing, patterned on {draft.patterns.join(', ') || 'no known product'};
            the drawing check kept {draft.resolve_kept} fixes and undid {draft.resolve_undone}; {draft.unexplained_left} drawn item{draft.unexplained_left === 1 ? '' : 's'} still unexplained.</span>
          {draft.accepted ? <Badge variant="success">Accepted{draft.accepted_by ? ` by ${draft.accepted_by}` : ''}</Badge>
            : canAccept && <Button onClick={accept}><Check />Accept as this product's parts file</Button>}
        </Card>
      )}
      {(active || run.status === 'paused') && me.permissions.includes('runs.start') && (
        <div className="flex flex-wrap items-center gap-2">
          {active && <Button variant="outline" onClick={() => act('pause')} disabled={!!busy || (run as any).stop_requested === 'pause'}><Pause />{(run as any).stop_requested === 'pause' ? 'Pausing…' : 'Pause'}</Button>}
          {run.status === 'paused' && <Button onClick={() => act('resume')} disabled={!!busy}><Play />Resume</Button>}
          <Button variant="ghost" onClick={() => confirm('Cancel this costing? It stops after the current step and cannot be resumed.') && act('cancel')} disabled={!!busy}><Square />Cancel</Button>
          <span className="text-sm text-muted-foreground">{run.status === 'paused' ? 'Resume continues where it stopped: the steps already done reuse their AI answers at no cost.' : 'Pause stops after the current step; nothing done so far is lost.'}</span>
        </div>
      )}
      <RunProgress events={steps} runStatus={run.status} calls={d.llm_calls || []} pausing={(run as any).stop_requested === 'pause'} agent={run.use_llm && !(run as any).input_files?.parts && !(run as any).input_files?.key_numbers}
        startedAt={(run as any).started_at || run.created_at} note={run.status === 'queued' ? run.dispatch_note : run.status === 'blocked' ? run.blocked_reason : run.status === 'failed' ? run.error : null} />
      {run.status === 'blocked' && (aiRun
        ? <div className="blockbar !mb-0"><span><b>Stopped:</b> {run.blocked_reason}</span></div>
        : <div className="blockbar !mb-0"><span><b>Needs a person:</b> answer the drawing's notes (or explain the lines no part covers), then run again.</span><Button asChild size="sm"><Link to={`/runs/${run.id}`} className="!text-white">Answer them</Link></Button></div>)}

      {active ? (
        null
      ) : (
        <div className="wb">
          <aside className="pane left">
            <div>
              <h5><span>Parts</span><span>{parts.length}</span></h5>
              {bd?.error && <p className="error">{bd.error}</p>}
              {!bd && (fileErr ? <p className="empty">The parts list could not be shown: {fileErr}. The costing itself finished: download the MBF above.</p>
                : <p className="empty">No breakdown: the run stopped before the parts were sized{run.until_stage === 0 ? ' (drawing only: add the parts file)' : ''}.</p>)}
              {bd && (
                <div className="chips">
                  {(['all', 'high', 'medium', 'low', 'not checked'] as const).filter((k) => k === 'all' || bd.counts[k]).map((k) => (
                    <button key={k} className={filter === k ? 'on' : ''} onClick={() => setFilter(k)}>{k} {k === 'all' ? parts.length : bd.counts[k]}</button>
                  ))}
                </div>
              )}
              {bd && (
                <div className="mb-2 flex items-center gap-2">
                  <Input value={find} onChange={(e) => setFind(e.target.value)} placeholder="Search parts: name, size, material…" className="h-8 text-xs" aria-label="Search parts" />
                  {find && <span className="whitespace-nowrap text-xs text-muted-foreground">{shown.length} found</span>}
                </div>
              )}
              {bd && find && !shown.length && <p className="empty">No part matches “{find}”.</p>}
              {asms.map((a) => {
                const rows = shown.filter((p) => (p.asm || 'Loose parts') === a);
                const sub = rows.reduce((n, p) => n + (lineCost(p.id) || 0), 0);
                const open = !closedAsm[a];
                return (
                  <div key={a}>
                    <button data-shell type="button" className="asm asm-h" onClick={() => setClosedAsm({ ...closedAsm, [a]: open })} aria-expanded={open}>
                      <ChevronDown className={cn('size-3.5 shrink-0 transition-transform', !open && '-rotate-90')} />
                      <span className="flex-1 truncate">{a}</span>
                      <span className="font-normal normal-case">{rows.length}{sub ? ` · ${usd(sub)}` : ''}</span>
                    </button>
                    {open && rows.map((p) => {
                      const c = lineCost(p.id);
                      return (
                        <button key={p.id} id={`prow-${p.id}`} className={`prow ${sel === p.id ? 'sel' : ''}`} onClick={() => setSel(sel === p.id ? null : p.id)}>
                          <span className={`dot ${lvKey(p.confidence)}`} title={p.confidence || ''} />
                          <span className="nm">{nameOf(p)}{p.ai && !p.ai.applied && aiOpen.includes(p) ? <span className="mr-1 ml-1.5 rounded bg-[#eae6f5] px-1 text-[10px] font-semibold text-[#5a4a8a]" title="AI proposal waiting: open the part">AI</span> : null}{p.qty > 1 ? ` ×${p.qty}` : ''}{toCheck(p.proof).length ? <span className="ml-1.5 rounded bg-[#eef0f6] px-1 text-[10px] font-semibold text-[#4a5a8a]" title={'Not proven by the drawing:\n' + toCheck(p.proof).join('\n')}>check {toCheck(p.proof).map((x) => x.split(' ')[0]).join(' ')}</span> : null}{p.open?.length ? <span className="ml-1.5 rounded bg-[#f6ecd6] px-1 text-[10px] font-semibold text-[#8a6417]" title={p.open.join('\n')}>? {p.open.length}</span> : null}{isEdited(p) || p.edited ? <span className="ml-1.5 rounded bg-[#e3efe7] px-1 text-[10px] font-semibold text-[#2f6b45]" title={isEdited(p) ? 'Edited on screen: save and cost again to keep it' : 'Edited on screen in an earlier costing'}>edited</span> : null}</span>
                          <span className={cn('c', isEdited(p) && 'font-semibold text-[#5d8169]')}>{c != null ? usd(c) : isEdited(p) ? '?' : ''}</span>
                          <span className="sub">{(() => { const z = sizesOf(p); return `${z.T} × ${z.W} × ${z.L} · ${matName(z.mat, cost?.species)}`; })()}</span>
                        </button>
                      );
                    })}
                  </div>
                );
              })}
              {!!cost?.hardware?.length && (() => {
                const hw = cost.hardware!.filter((h) => h.qty || h.price_idr);
                const open = !closedAsm.__hardware;
                const sum = hw.reduce((n, h) => n + (h.usd || 0), 0);
                return (
                  <div>
                    <button data-shell type="button" className="asm asm-h" onClick={() => setClosedAsm({ ...closedAsm, __hardware: open })} aria-expanded={open}>
                      <ChevronDown className={cn('size-3.5 shrink-0 transition-transform', !open && '-rotate-90')} />
                      <span className="flex-1 truncate">Hardware</span>
                      <span className="font-normal normal-case">{hw.length}{sum ? ` · ${usd(sum)}` : ''}</span>
                    </button>
                    {open && hw.map((h) => {
                      const e = hwEdits[h.name] || {};
                      const set = (k: 'qty' | 'price', v: string) => setHwEdits({ ...hwEdits, [h.name]: { ...e, [k]: v } });
                      return (
                        <div key={h.row} className="prow" title={h.note || ''}>
                          <span className={`dot ${h.price_idr ? 'high' : 'low'}`} title={h.price_idr ? 'priced' : 'no price: costs 0'} />
                          <span className="nm">{h.name}{h.qty && h.qty > 1 ? ` ×${h.qty}` : ''}</span>
                          <span className="c">{h.usd ? usd(h.usd) : ''}</span>
                          <span className="sub">{canEdit ? <span className="inline-flex flex-wrap items-center gap-1">
                              qty <input aria-label={`${h.name} quantity`} className="mini w-[44px]" inputMode="numeric" value={e.qty ?? String(h.qty ?? '')} onChange={(x) => set('qty', x.target.value)} />
                              × <input aria-label={`${h.name} price`} className="mini w-[80px]" inputMode="numeric" placeholder="IDR" value={e.price ?? String(h.price_idr ?? '')} onChange={(x) => set('price', x.target.value)} /> IDR</span>
                            : `${h.qty ?? 0} × ${h.price_idr != null ? h.price_idr.toLocaleString() + ' IDR' : 'no price'}`}</span>
                        </div>);
                    })}
                  </div>);
              })()}
              {asms.length > 1 && <div className="mt-2 flex gap-3 text-xs">
                <button className="link" onClick={() => setClosedAsm({})}>Open all</button>
                <button className="link" onClick={() => setClosedAsm(Object.fromEntries(asms.map((a) => [a, true])))}>Close all</button>
              </div>}
            </div>
            {cost && !cost.error && (
              <div>
                <h5><span>Cost summary</span><span>USD</span></h5>
                <table className="sum"><tbody>
                  {cost.summary.filter((s) => s.usd || ['dm', 'selling'].includes(s.key) || (canEdit && (FACTOR[s.key] || s.key === 'finishing'))).map((s) => {
                    const shown = preview && preview[s.key] != null ? preview[s.key] : s.usd;
                    const moved = preview && preview[s.key] != null && s.usd != null && Math.abs(preview[s.key] - s.usd) > 0.005;
                    const fk = FACTOR[s.key];
                    const pct = s.factor != null ? Math.round(s.factor * 1000) / 10 : 0;
                    return (
                      <tr key={s.key} className={s.key === 'dm' ? 'tot' : s.key === 'selling' ? 'tot big' : ''}>
                        <td>{s.label}{fk && canEdit ? (
                          <span className="ml-1 inline-flex items-center gap-0.5 align-middle">
                            <input aria-label={`${s.label} %`} className="mini w-[52px]" inputMode="decimal"
                              value={factorEdits[fk] ?? String(pct)} onChange={(e) => setFactorEdits({ ...factorEdits, [fk]: e.target.value === String(pct) ? undefined : e.target.value })} />
                            <span className="muted text-xs">%</span></span>)
                          : s.factor ? <span className="muted"> {pct}%</span> : null}
                          {s.key === 'finishing' && canEdit && (
                            <select aria-label="Finishing system" className="mini ml-1 max-w-[150px] align-middle text-xs" value={finEdit ?? cost.finishing_system ?? ''}
                              onChange={(e) => setFinEdit(e.target.value === (cost.finishing_system ?? '') ? undefined : e.target.value)}>
                              {!cost.finishing_system && <option value="">as costed</option>}
                              <option value="none">No finishing</option>
                              {FIN_SYSTEMS.map((f) => <option key={f} value={f}>{f}</option>)}
                            </select>)}</td><td className={moved ? 'font-semibold text-[#5d8169]' : ''}>{usd(shown)}</td>
                      </tr>);
                  })}
                </tbody></table>
                {preview && <p className="muted mt-1 text-xs">Green values follow your edits (sizes, finishing, %). "Save and cost again" keeps them in the costing and the Excel download.</p>}
                {!!unknownEdits.length && <p className="mt-1 text-xs text-amber-700">Priced when costed again (no price on screen for that wood or thickness): {unknownEdits.slice(0, 4).join(', ')}</p>}
                {finEdit !== undefined && <p className="muted mt-1 text-xs">Finishing {finEdit === 'none' ? 'removed' : `as ${finEdit}`}: "Save and cost again" applies it.</p>}
                {typedBad && <p className="mt-1 text-xs text-red-700">{typedBad}</p>}
                {(() => {        // volume by material, with the sizes as edited on screen (owner, 23 Dec 2026: 'I want the cubic shown on the platform')
                  const vol: Record<string, number> = {};
                  for (const p of parts) { const z = sizesOf(p); if (!(z.qty > 0)) continue; const k = matName(z.mat, cost?.species) || z.mat; vol[k] = (vol[k] || 0) + volumeM3(z); }
                  const rows = Object.entries(vol).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1]);
                  if (!rows.length) return null;
                  return (<>
                    <h5 className="mt-3"><span>Volume by material</span><span>m³</span></h5>
                    <table className="sum"><tbody>
                      {rows.map(([k, v]) => <tr key={k}><td>{k}</td><td>{v.toFixed(5)}</td></tr>)}
                      <tr className="tot"><td>Total</td><td>{rows.reduce((n, [, v]) => n + v, 0).toFixed(5)}</td></tr>
                    </tbody></table>
                    <p className="muted mt-1 text-[11px]">T × W × L × qty of every costed part (the form prices solid wood by this volume; boards by sheets).</p>
                  </>);
                })()}
              </div>
            )}
            {cost && !cost.error && (
              <details>
                <summary className="muted" style={{ font: '500 11px var(--mono)', letterSpacing: '.08em', textTransform: 'uppercase' }}>Rates</summary>
                <div className="kv" style={{ marginTop: '.5rem' }}>
                  <span>IDR per USD</span><span>{cost.fx_idr_per_usd?.toLocaleString()}</span>
                  <span>Direct material share</span><span>{cost.dm_share}</span>
                  <span>Price list</span><span>{run.summary?.pricing?.price_book || run.summary?.price_book || 'form month'}</span>
                  <span>Rulebook</span><span>{run.summary?.rulebook?.version}</span>
                </div>
                <p className="muted" style={{ fontSize: 12 }}>Labour, overhead, margin and defect: change the % above and save to cost again. Prices and the exchange rate: Master data.</p>
              </details>
            )}
          </aside>

          <section className="stage">
            <div className="tools">
              {rd?.views?.length ? (
                <>
                  <div className="seg">{rd.views.map((v, i) => <button key={v.name} className={view === i ? 'on' : ''} onClick={() => setView(i)}>{v.name.replace(/_/g, ' ')}</button>)}</div>
                  <span className="flex-1" />
                  {sel && <span className="max-w-[40%] truncate text-xs text-muted-foreground">Selected: <b className="text-foreground">{bd?.parts.find((x) => x.id === sel)?.name || sel}</b></span>}
                  <div className="seg"><button className={!isolate ? 'on' : ''} onClick={() => setIsolate(false)}>All parts</button><button className={isolate ? 'on' : ''} disabled={!sel} onClick={() => setIsolate(true)} title="Show the selected part alone">Isolate</button></div>
                  {sel && <button className="link" onClick={() => { setSel(null); setIsolate(false); }}>Clear</button>}
                </>
              ) : pdfPages.length ? (
                <>
                  <span className="muted" style={{ fontSize: 12.5 }}>PDF page</span>
                  <select aria-label="PDF page" value={pdfPage ?? ''} onChange={(e) => setPdfPage(Number(e.target.value) || null)} className="h-8 rounded-md border border-border bg-card px-2 text-xs">
                    <option value="">choose a page</option>
                    {pdfPages.map((n) => { const q = bd?.parts.find((x) => x.pdf?.page === n); return <option key={n} value={n}>{n}{q ? ` · ${q.name}` : ''}</option>; })}
                  </select>
                  <div className="seg" aria-label="Zoom">
                    <button onClick={() => setZoom((z) => Math.max(1, Math.round((z / 1.5) * 10) / 10))} disabled={zoom <= 1} title="Zoom out">−</button>
                    <button onClick={() => setZoom(1)} className={zoom === 1 ? 'on' : ''} title="Whole page">{Math.round(zoom * 100)} %</button>
                    <button onClick={() => setZoom((z) => Math.min(4, Math.round(z * 1.5 * 10) / 10))} disabled={zoom >= 4} title="Zoom in">+</button>
                  </div>
                  <span className="flex-1" />
                  {sel && <span className="max-w-[40%] truncate text-xs text-muted-foreground">Selected: <b className="text-foreground">{bd?.parts.find((x) => x.id === sel)?.name || sel}</b></span>}
                </>
              ) : <span className="muted" style={{ fontSize: 12.5 }}>No redraw: {run.until_stage < 4 ? 'the run did not include the drawing check (add the views file)' : 'no views file or drawing lines'}.</span>}
            </div>
            {rd?.views?.[view] ? <RedrawViewer view={rd.views[view]} levels={levels} selected={sel} onSelect={setSel} isolate={isolate}
                info={(pid) => { const q = bd?.parts.find((x) => x.id === pid); return q ? `${q.name} · ${q.T} × ${q.W} × ${q.L}${q.qty > 1 ? ` ×${q.qty}` : ''}` : pid; }}
                seen={seenPart} />
              : pdfImg ? (
                <div ref={pane} className={cn('canvas overflow-auto bg-white', zoom > 1 ? 'cursor-grab' : '')}
                  onWheel={(e) => { if (!e.ctrlKey && !e.metaKey) return; e.preventDefault(); setZoom((z) => Math.min(4, Math.max(1, Math.round(z * (e.deltaY < 0 ? 1.25 : 0.8) * 10) / 10))); }}
                  onPointerDown={(e) => { if (zoom <= 1 || !pane.current) return; drag.current = { x: e.clientX, y: e.clientY, l: pane.current.scrollLeft, t: pane.current.scrollTop }; }}
                  onPointerMove={(e) => { const d = drag.current; if (!d || !pane.current) return; pane.current.scrollLeft = d.l - (e.clientX - d.x); pane.current.scrollTop = d.t - (e.clientY - d.y); }}
                  onPointerUp={() => { drag.current = null; }} onPointerLeave={() => { drag.current = null; }}
                  title="Ctrl + wheel to zoom, drag to move">
                  <img src={pdfImg} alt={`PDF page ${pdfPage}`} draggable={false} className="select-none"
                    onLoad={(e) => setNat({ w: e.currentTarget.naturalWidth, h: e.currentTarget.naturalHeight })}
                    style={zoom > 1 ? pageAt(zoom) : undefined} />
                </div>)
              : <div className="canvas">{pdfPages.length ? <p className="muted p-4 text-sm">Pick a part, or a page above, to see its sheet.</p> : null}</div>}
          </section>

          <aside className="pane right">
            {sp ? (
              <>
                <div>
                  <h5><span>{sp.id} · {sp.asm || 'loose'}</span><span className={`pill ${lvKey(sp.confidence)}`}>{sp.confidence}</span></h5>
                  <h2 style={{ margin: 0 }}>{nameOf(sp)}</h2>
                </div>
                  {sp.ai && (
                    <div>
                      <h5><span>AI proposal</span><span>{sp.ai.applied ? 'used (auto-apply on)' : `${sp.ai.confidence} confidence`}</span></h5>
                      <div className="kv">
                        {sp.ai.name && <><span>Name</span><span>{sp.ai.name}</span></>}
                        {sp.ai.sizes && <><span>T × W × L</span><span>{sp.ai.sizes.join(' × ')}{sp.ai.size_evidence ? <span className="muted"> · {sp.ai.size_evidence}</span> : null}</span></>}
                        <span>Quantity</span><span>{sp.ai.qty ?? 'not counted'}{sp.ai.qty_evidence ? <span className="muted"> · {sp.ai.qty_evidence}</span> : null}</span>
                        <span>Material</span><span>{sp.ai.mat ? matName(sp.ai.mat, cost?.species) : 'not given'}{sp.ai.material_evidence ? <span className="muted"> · {sp.ai.material_evidence}</span> : null}</span>
                      </div>
                      {canEdit && !sp.ai.applied && Object.keys(aiEdit(sp)).length > 0 && (
                        <Button size="sm" variant="outline" className="mt-1 h-7" onClick={() => acceptAi([sp])}>Accept</Button>)}
                      <p className="!mt-1 !mb-0 text-[11px] text-muted-foreground">A proposal from the drawing pictures, not written on the sheet: check where it counted before accepting. Sizes are never changed by the AI.</p>
                    </div>)}
                {canEdit && (
                  <div>
                    <h5><span>Edit this part</span><span><Pencil className="inline size-3" /> priced at once; save and cost again to keep it</span></h5>
                    <div className="grid grid-cols-5 gap-1.5">
                      {(['T', 'W', 'L', 'qty', 'mat'] as const).map((k) => k === 'mat' ? (
                        <label key={k} className="grid gap-0.5 !text-[11px]">Mat
                          <select className="h-8 rounded-md border border-input bg-background px-1 text-xs" value={edits[sp.id]?.mat ?? (sp.mat || '')}
                            onChange={(e) => setEdits({ ...edits, [sp.id]: { ...edits[sp.id], mat: e.target.value === (sp.mat || '') ? undefined : e.target.value } })}>
                            {matChoices(cost?.species, edits[sp.id]?.mat ?? sp.mat).map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                          </select></label>
                      ) : (
                        <label key={k} className="grid gap-0.5 !text-[11px]">{k === 'qty' ? 'Qty' : k}
                          <Input className="h-8 px-2 text-xs" value={edits[sp.id]?.[k] ?? (sp[k] == null ? '' : String(sp[k]))}
                            onChange={(e) => setEdits({ ...edits, [sp.id]: { ...edits[sp.id], [k]: e.target.value === (sp[k] == null ? '' : String(sp[k])) ? undefined : e.target.value } })} /></label>
                      ))}
                    </div>
                    <p className="!mt-1 !mb-0 text-[11px] text-muted-foreground">Priced at once. "Save edits" keeps them; "Cost again" makes the costing and the Excel.</p>
                  </div>
                )}
                <div>
                  <h5><span>Costing size</span><span>mm</span></h5>
                  <div className="kv">
                    {(() => { const z = sizesOf(sp); const lv = livePart(sp); const ed = isEdited(sp); return (<>
                      <span>T × W × L</span><span className={ed ? 'font-semibold text-[#5d8169]' : ''}>{z.T} × {z.W} × {z.L}</span>
                      <span>Quantity</span><span className={ed ? 'font-semibold text-[#5d8169]' : ''}>{z.qty}</span>
                      <span>Material</span><span>{matName(z.mat, cost?.species)} <span className="muted">({z.mat})</span></span>
                      <span>Volume</span><span>{volumeM3(z).toFixed(5)} m³</span>
                      {(partCost[sp.id] || ed) && <><span>Line cost</span><span><b className={ed ? 'text-[#5d8169]' : ''}>{lv.usd != null ? `${usd(lv.usd, 3)} USD` : 'priced when costed again'}</b>{ed && lv.known && partCost[sp.id] ? <span className="muted"> (was {usd((partCost[sp.id].material_usd || 0) + (partCost[sp.id].finishing_usd || 0), 3)})</span> : null}</span></>}
                    </>); })()}
                    {partCost[sp.id] && <><span>Material cost</span><span>{usd(partCost[sp.id].material_usd, 3)}{partCost[sp.id].volume_m3 ? ` (${partCost[sp.id].volume_m3} m³)` : ''}</span>
                      <span>Finishing{partCost[sp.id].fin_code ? ` (${partCost[sp.id].fin_code})` : ''}</span><span>{usd(partCost[sp.id].finishing_usd, 3)}</span></>}
                  </div>
                </div>
                {sp.pdf && (
                  <div>
                    <h5><span>From the PDF drawing set</span><span>page {sp.pdf.page}</span></h5>
                    <ul className="reasons">{pdfLines(sp.pdf).map((r, i) => <li key={i}>{r}</li>)}</ul>
                  </div>
                )}
                {sp.proof && (
                  <div>
                    <h5><span>Proven by the drawing</span><span>{3 - toCheck(sp.proof).length} of 3</span></h5>
                    <ul className="reasons">{(['T', 'W', 'L'] as const).filter((f) => sp.proof![f]).map((f) => <li key={f}>{proofLine(f, sp.proof![f]!)}</li>)}</ul>
                  </div>
                )}
                <div>
                  <h5><span>Why this confidence</span></h5>
                  <ul className="reasons">{sp.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
                </div>
                {!!sp.open?.length && (
                  <div>
                    <h5><span>Open for R&amp;D</span><span>{sp.open.length}</span></h5>
                    <ul className="reasons">{sp.open.map((r, i) => <li key={i}>{r}</li>)}</ul>
                  </div>
                )}
                {sp.drawn.length > 0 && (
                  <div>
                    <h5><span>As drawn (net boxes)</span><span>x · y · z</span></h5>
                    <ul className="reasons">{sp.drawn.map((b, i) => <li key={i} className="mono">{b[0]}–{b[1]} · {b[2]}–{b[3]} · {b[4]}–{b[5]}</li>)}</ul>
                  </div>
                )}
                {sp.changes.length > 0 && (
                  <div>
                    <h5><span>Rules applied</span></h5>
                    <ul className="reasons">{sp.changes.map((c, i) => <li key={i}>{c.rule}: {c.field} {String(c.old)} → <b style={{ color: 'var(--ink)' }}>{String(c.new)}</b></li>)}</ul>
                  </div>
                )}
                {sp.note && <details><summary className="muted">Engine notes</summary><p className="muted mono" style={{ whiteSpace: 'pre-wrap', fontSize: 11.5 }}>{sp.note}</p></details>}
              </>
            ) : (
              <>
                <div><h5><span>Overview</span></h5>
                  {bd ? <div className="kv">
                    {(['high', 'medium', 'low', 'not checked'] as const).map((k) => <span key={k} style={{ display: 'contents' }}><span><i className={`sw ${lvKey(k)}`} />{k}</span><span>{bd.counts[k] || 0}</span></span>)}
                  </div> : <p className="empty">Select a part on the left or in the drawing.</p>}
                </div>
                {run.summary?.stages?.['4 reconcile']?.explained && (
                  <div><h5><span>Drawing lines explained by parts</span></h5>
                    <div className="kv">{Object.entries(run.summary.stages['4 reconcile'].explained as Record<string, number>).map(([v, s]) => <span key={v} style={{ display: 'contents' }}><span>{v.replace(/_/g, ' ')}</span><span>{Math.round(s * 100)}%</span></span>)}</div>
                  </div>
                )}
                {questions.length > 0 && (
                  <div><h5><span>Questions for R&amp;D</span><span>{questions.length}</span></h5>
                    <ul className="reasons">{questions.slice(0, 12).map((q, i) => <li key={i}>{q}</li>)}</ul></div>
                )}
                <Spend calls={d.llm_calls || []} />
                {['done', 'blocked'].includes(run.status) && (
                  <div>
                    <h5><span>Compare with a manual costing</span><GitCompareArrows className="size-3.5" /></h5>
                    {compares.map((k) => <Link key={k.id} to={`/compare/${k.id}`} className="mb-1 block text-sm">Comparison {k.id}: {k.diff_pct == null ? STATUS_TEXT[k.status] || k.status : `price ${k.diff_pct > 0 ? '+' : ''}${k.diff_pct} %, parts ${Math.round((k.part_score || 0) * 100)} %`}</Link>)}
                    {me.permissions.includes('rnd.upload') ? (
                      <div className="grid gap-1.5">
                        <p className="!m-0 text-xs text-muted-foreground">Upload R&amp;D's MBF (Excel) for this product: the platform shows where the engine differs, costliest first. Or R&amp;D's working-drawing PDF: parts and sizes compared, no price.</p>
                        <label className="grid gap-0.5 !text-[11px]">Sheet with the costing<Input className="h-8 text-xs" value={sheet} onChange={(e) => setSheet(e.target.value)} /></label>
                        <label className="inline-flex w-fit cursor-pointer items-center gap-2 rounded-xl border border-input bg-card px-3 py-1.5 text-sm font-semibold text-foreground hover:bg-secondary">
                          <GitCompareArrows className="size-4" />Choose R&amp;D's costing (.xlsx) or drawing set (.pdf)
                          <input type="file" accept=".xlsx,.xlsm,.pdf" hidden onChange={(e) => { compare(e.target.files?.[0]); e.target.value = ''; }} /></label>
                      </div>
                    ) : <p className="!m-0 text-xs text-muted-foreground">Only the R&amp;D lead or an admin can upload a manual costing.</p>}
                  </div>
                )}
                {bd?.open_general?.length ? (
                  <div><h5><span>Open questions</span><span>{bd.open_general.length}</span></h5>
                    <ul className="reasons">{bd.open_general.slice(0, 8).map((q, i) => <li key={i}>{q}</li>)}</ul></div>
                ) : null}
                {bd && <p className="muted" style={{ fontSize: 12 }}>Confidence: high = {bd.rule.high}; medium = {bd.rule.medium}; low = {bd.rule.low}.</p>}
              </>
            )}
          </aside>
        </div>
      )}
      {!active && parts.length > 0 && (
        <Card className="gap-0 p-5">
          <div className="mb-3 flex flex-wrap items-baseline gap-2"><b className="text-base">Parts breakdown</b>
            <span className="text-sm text-muted-foreground">all {parts.length} parts in one table, grouped by assembly: click a group header to fold it, click a part to show it in the drawing</span>
            <span className="w-full text-xs text-muted-foreground">Confidence: <b>high</b> = on drawn lines in two views, every piece drawn, every size sourced, nothing open for R&amp;D · <b>medium</b> = the drawing shows it but one of those checks fails (hover for which) · <b>low</b> = barely or not on the drawing</span></div>
          <DataTable rows={parts} rowKey={(p) => p.id} pageSize={50} maxHeight={620} filterPlaceholder="Filter part, assembly or material"
            groupBy={{ key: (p) => p.asm || 'Loose parts', label: (g, rows) => <>{g}<span className="font-normal normal-case">· {usd(rows.reduce((n, p) => n + (lineCost(p.id) || 0), 0))} USD</span></> }}
            onRowClick={(p) => { setSel(p.id); document.querySelector('.wb')?.scrollIntoView({ behavior: 'smooth', block: 'start' }); }}
            rowClassName={(p) => (sel === p.id ? 'bg-accent' : undefined)} cols={[
              { key: 'id', header: 'ID', sort: (p) => p.id, cell: (p) => <span className="font-mono text-xs text-muted-foreground">{p.id}</span> },
              { key: 'name', header: 'Part', sort: (p) => p.name, text: (p) => `${p.name} ${p.asm || ''}`, cell: (p) => <span className="font-medium">{p.name}</span> },
              { key: 'conf', header: 'Confidence', sort: (p) => ['high', 'medium', 'low', 'not checked'].indexOf(p.confidence || 'not checked'), text: (p) => p.confidence || '',
                cell: (p) => <span className="inline-flex items-center gap-1.5 text-xs" title={(p.reasons || []).join('\n')}><i className={`sw ${lvKey(p.confidence)}`} />{p.confidence || '-'}
                  {p.open?.length ? <span className="rounded bg-[#f6ecd6] px-1 text-[10px] font-semibold text-[#8a6417]" title={p.open.join('\n')}>? {p.open.length} open</span> : null}</span> },
              { key: 'T', header: 'T', align: 'right', sort: (p) => p.T, text: () => '', cell: (p) => <span className="font-mono">{p.T}</span> },
              { key: 'W', header: 'W', align: 'right', sort: (p) => p.W, text: () => '', cell: (p) => <span className="font-mono">{p.W}</span> },
              { key: 'L', header: 'L', align: 'right', sort: (p) => p.L, text: () => '', cell: (p) => <span className="font-mono">{p.L}</span> },
              { key: 'qty', header: 'Qty', align: 'right', sort: (p) => p.qty, text: () => '', cell: (p) => <span className="font-mono">{p.qty}</span> },
              { key: 'mat', header: 'Material', sort: (p) => matName(p.mat, cost?.species), text: (p) => `${matName(p.mat, cost?.species)} ${p.mat}`, cell: (p) => <span title={`code ${p.mat}`}>{matName(p.mat, cost?.species)}</span> },
              { key: 'cost', header: 'Line cost (USD)', align: 'right', sort: (p) => lineCost(p.id), text: () => '', cell: (p) => <span className="font-mono">{lineCost(p.id) != null ? usd(lineCost(p.id), 3) : '-'}</span> },
            ]} />
        </Card>
      )}
    </div>
  );
}
