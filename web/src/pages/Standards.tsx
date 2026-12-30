// Master data (was 'Standards'; owner's requests 9 and 16 Dec 2026, D-24, S2): prices (a price list from the template and the
// month's IDR per USD rate, used by every costing) and the other files the engine and the agents use. The newest upload of a
// file replaces the built-in copy from the next costing on; reference documents are kept for people.
import { useCallback, useEffect, useRef, useState } from 'react';
import { BookOpen, Download, FileUp, Trash2 } from 'lucide-react';
import { api, type Me } from '../api';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { DataTable } from '@/components/ui/data-table';

interface Up { id: number; kind: string; file_name: string; target_path: string | null; meta: Record<string, string>; size_bytes: number; note: string | null; created_at: string; uploaded_by: string; in_use: boolean | null }
interface L { uploads: Up[]; kinds: Record<string, string>; built_in: { buyer_tables: string[]; price_books: string[]; other: string[] } }

const HOW: Record<string, string> = {
  house_rules: 'JSON. Construction values every product uses (spares, offsets, klos). Replaces house_rules.json.',
  routing_kb: 'routing_kb.json, built from the SAP routing exports (python -m ladder.routing_kb build). Gives every part of a costing its workcenters: the Work centers tab of each product, from its next costing on. Upload a new build to replace it.',
  buyer_table: 'JSON named buyer_<NAME>.json. A buyer\'s habits (Tier 2 rules) and prices. Appears in the buyer list on the studio.',
  price_book: 'JSON. Material and labour prices of a month. Appears in the price-book list on the studio.',
  rulebook: 'JSON named rulebook_v<number>.json. The highest version is used. Change rules with care: every costing changes.',
  known_product: 'JSON parts file of a product R&D has already costed. The drafter agent uses known products as patterns: the more good ones, the better its drafts.',
  supplier: 'ITG supplier list: Excel (.xlsx, first sheet), CSV or JSON, with a code column and a name column (headers such as Code / Kode and Name / Nama). The newest list fills the Supplier dropdown on the studio; None stays a choice.',
  reference: 'Any file (PDF, Excel, text): costing standards, master data. Kept here for people; the engine does not read it.',
};

const toB64 = (f: File) => new Promise<string>((ok, bad) => {
  const r = new FileReader(); r.onload = () => ok(String(r.result).split(',')[1] || ''); r.onerror = () => bad(r.error); r.readAsDataURL(f);
});

const month0 = () => new Date().toISOString().slice(0, 7);

/** The prices every costing uses: the price list (from the template) and the month's exchange rate (S2). */
function Prices({ d, edit, reload }: { d: L | null; edit: boolean; reload: () => void }) {
  const list = d?.uploads.find((u) => u.kind === 'price_list' && u.in_use);
  const fx = d?.uploads.find((u) => u.kind === 'fx' && u.in_use);
  const [file, setFile] = useState<File | null>(null);
  const [month, setMonth] = useState(month0()); const [rate, setRate] = useState(''); const [rateMonth, setRateMonth] = useState(month0());
  const [msg, setMsg] = useState(''); const [error, setError] = useState('');
  const input = useRef<HTMLInputElement>(null);
  const send = async (body: Record<string, unknown>, done: string) => {
    setError(''); setMsg('Saving…');
    try { await api('/standards', { method: 'POST', body }); setMsg(done); reload(); } catch (e) { setError((e as Error).message); setMsg(''); }
  };
  const uploadList = async () => {
    if (!file) return;
    await send({ kind: 'price_list', file_name: file.name, content_base64: await toB64(file), month }, `${file.name}: used by every costing from the next one on.`);
    setFile(null);
  };
  // the price list in use, back as the same one-sheet CSV (edit it in Excel and upload it again)
  const downloadCurrent = async () => {
    if (!list) return;
    const r = await api<{ content_base64: string }>(`/standards/${list.id}`);
    const b = JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(r.content_base64), (c) => c.charCodeAt(0))));
    const q = (x: unknown) => `"${String(x ?? '').replace(/"/g, '""')}"`;
    const rows: unknown[][] = [['Category', 'Item', 'Unit', 'Currency', 'Price', 'Notes']];
    for (const [k, v] of Object.entries<any>(b.items || {})) rows.push([/^(MAHONI|PINUS|KARET|RED OAK|SUNGKAI|JATI|MINDI|THERMO|AKASIA|MANGO|GMELINA|WALNUT|WHITE ASH|BALSA|SENGON NON|MIXWOOD|OAK EUROPEAN)/i.test(k) && /m3/i.test(v.unit) ? 'Kayu' : /m2/i.test(v.unit) ? 'Veneer' : 'Panel', k, v.unit, '', v.value, v.src]);
    for (const [k, v] of Object.entries<any>(b.finishing || {})) (v as number[]).forEach((x, i) => rows.push(['Finishing', `${k} - ${'ABCDE'[i]}`, 'USD/m2', 'USD', x, '']));
    for (const [k, v] of Object.entries<any>(b.hardware || {})) rows.push(['Hardware', k, v.unit, 'IDR', v.value, v.src]);
    const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([rows.map((r) => r.map(q).join(',')).join('\n')], { type: 'text/csv' }));
    a.download = `price list ${list.meta.month || ''}.csv`; a.click();
  };
  return (
    <div className="grid gap-5 lg:grid-cols-2">
      <Card>
        <CardHeader><CardTitle>Price list</CardTitle>
          <CardDescription>Boards, veneer, solid wood, finishing and hardware. Used by every costing; rows without a price keep the form's own price.</CardDescription></CardHeader>
        <CardContent className="grid gap-3 text-sm">
          {list ? <div className="rounded-xl bg-secondary p-3"><b>{list.file_name}</b> · {list.meta.month}<div className="text-xs text-muted-foreground">
              {list.meta.items} boards, veneer and wood · {list.meta.finishing_systems} finishing systems · {list.meta.hardware} hardware items · uploaded {new Date(list.created_at).toLocaleDateString()} by {list.uploaded_by}</div>
              {list.meta.warnings && <ul className="mt-1 list-disc pl-4 text-xs text-amber-700">{String(list.meta.warnings).split(' | ').map((w: string, i: number) => <li key={i}>{w}</li>)}</ul>}</div>
            : <p className="!m-0 text-muted-foreground">None uploaded: costings use the MBF form's own prices, and hardware costs 0.</p>}
          <div className="flex flex-wrap gap-2">
            <Button variant="outline" size="sm" asChild><a href="/price_list_template.csv" download><Download />Template (every item the form prices)</a></Button>
            {list && <Button variant="outline" size="sm" onClick={() => downloadCurrent().catch((e) => setError(e.message))}><Download />Current list</Button>}</div>
          {edit && <div className="grid gap-2 sm:grid-cols-[1fr_auto_auto] sm:items-end">
            <div className="grid min-w-0 gap-1 text-xs text-muted-foreground">File (Excel or CSV, one sheet)
              <div className="flex min-w-0 items-center gap-2"><Button variant="outline" size="sm" className="shrink-0" onClick={() => input.current?.click()}><FileUp />{file ? 'Change' : 'Choose'}</Button>
                <span className="min-w-0 truncate text-sm text-foreground">{file?.name || <span className="text-muted-foreground">no file chosen</span>}</span></div>
              <input ref={input} type="file" hidden accept=".xlsx,.csv" onChange={(e) => { setFile(e.target.files?.[0] || null); e.target.value = ''; }} /></div>
            <label className="grid gap-1 !text-xs">Prices of month<Input type="month" value={month} onChange={(e) => setMonth(e.target.value)} /></label>
            <Button onClick={uploadList} disabled={!file}><FileUp />Upload</Button></div>}
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle>Exchange rate</CardTitle><CardDescription>IDR per 1 USD for a month: one rate for every product, applied on top of the price list.</CardDescription></CardHeader>
        <CardContent className="grid gap-3 text-sm">
          {fx ? <div className="rounded-xl bg-secondary p-3"><b className="text-[20px]">{Number(fx.meta.fx).toLocaleString()} IDR</b> per USD · {fx.meta.month}
              <div className="text-xs text-muted-foreground">set {new Date(fx.created_at).toLocaleDateString()} by {fx.uploaded_by}</div></div>
            : <p className="!m-0 text-muted-foreground">None set: costings use the MBF form's own rate (17,500).</p>}
          {edit && <div className="grid gap-2 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
            <label className="grid gap-1 !text-xs">IDR per USD<Input inputMode="numeric" placeholder="e.g. 16000" value={rate} onChange={(e) => setRate(e.target.value)} /></label>
            <label className="grid gap-1 !text-xs">Month<Input type="month" value={rateMonth} onChange={(e) => setRateMonth(e.target.value)} /></label>
            <Button onClick={() => send({ kind: 'fx', fx: rate, month: rateMonth }, `${rate} IDR per USD is used from the next costing on.`).then(() => setRate(''))} disabled={!rate}>Save rate</Button></div>}
          {msg && <span className="text-sm text-muted-foreground">{msg}</span>}{error && <span className="text-sm text-destructive">{error}</span>}
        </CardContent>
      </Card>
    </div>
  );
}

export function Standards({ me }: { me: Me }) {
  const [d, setD] = useState<L | null>(null);
  const [kind, setKind] = useState('known_product');
  const [file, setFile] = useState<File | null>(null);
  const [meta, setMeta] = useState({ code: '', type: 'nightstand', buyer: '', note: '' });
  const [msg, setMsg] = useState(''); const [error, setError] = useState('');
  const input = useRef<HTMLInputElement>(null);
  const edit = me.permissions.includes('standards.edit');
  const load = useCallback(() => api<L>('/standards').then(setD).catch((e) => setError(e.message)), []);
  useEffect(() => { load(); }, [load]);

  const upload = async () => {
    if (!file) return;
    setError(''); setMsg('Uploading…');
    try {
      await api('/standards', { method: 'POST', body: { kind, file_name: file.name, content_base64: await toB64(file), ...meta } });
      setMsg(`${file.name} uploaded. ${kind === 'reference' ? '' : 'It is used from the next costing on.'}`); setFile(null); load();
    } catch (e) { setError((e as Error).message); setMsg(''); }
  };
  const remove = async (u: Up) => {
    if (!confirm(`Stop using ${u.file_name}? The built-in copy (or the previous upload) is used again.`)) return;
    try { await api(`/standards/${u.id}`, { method: 'DELETE' }); load(); } catch (e) { setError((e as Error).message); }
  };
  const download = async (u: Up) => {
    const r = await api<{ file_name: string; content_base64: string }>(`/standards/${u.id}`);
    const a = document.createElement('a'); a.href = `data:application/octet-stream;base64,${r.content_base64}`; a.download = r.file_name; a.click();
  };

  return (
    <div className="grid gap-5">
      <Prices d={d} edit={edit} reload={load} />
      <div className="grid gap-5 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader><CardTitle>Other master data</CardTitle>
            <CardDescription>The newest upload is used from the next costing.</CardDescription></CardHeader>
          <CardContent className="grid gap-3">
            {edit ? (
              <>
                {/* one field per row: the long kind names no longer run into the file button (owner, 10 Dec 2026) */}
                <div className="grid min-w-0 gap-1 text-xs text-muted-foreground">What is it
                  <Select value={kind} onValueChange={setKind}>
                    <SelectTrigger className="w-full min-w-0 [&>span]:truncate"><SelectValue /></SelectTrigger>
                    <SelectContent>{Object.entries(d?.kinds || {}).filter(([k]) => !['price_list', 'fx', 'buyer_table'].includes(k)).map(([k, v]) => <SelectItem key={k} value={k}>{v}</SelectItem>)}</SelectContent></Select></div>
                <div className="grid min-w-0 gap-1 text-xs text-muted-foreground">File
                  <div className="flex min-w-0 items-center gap-3"><Button variant="outline" className="shrink-0" onClick={() => input.current?.click()}><FileUp />{file ? 'Change file' : 'Choose file'}</Button>
                    <span className="min-w-0 truncate text-sm text-foreground">{file?.name || <span className="text-muted-foreground">no file chosen</span>}</span></div>
                  <input ref={input} type="file" hidden accept={kind === 'supplier' ? '.xlsx,.csv,.json' : kind === 'reference' ? undefined : '.json'}
                    onChange={(e) => { setFile(e.target.files?.[0] || null); e.target.value = ''; }} /></div>
                <p className="!m-0 rounded-xl bg-secondary p-3 text-sm text-muted-foreground">{HOW[kind]}</p>
                {kind === 'known_product' && (
                  <div className="grid gap-3 sm:grid-cols-3">
                    <label className="grid gap-1 !text-xs">Item code<Input value={meta.code} onChange={(e) => setMeta({ ...meta, code: e.target.value })} placeholder="e.g. NI3-07001" /></label>
                    <label className="grid gap-1 !text-xs">Product type<Input value={meta.type} onChange={(e) => setMeta({ ...meta, type: e.target.value })} placeholder="nightstand, dresser…" /></label>
                    <label className="grid gap-1 !text-xs">Buyer<Input value={meta.buyer} onChange={(e) => setMeta({ ...meta, buyer: e.target.value })} placeholder="BJS" /></label>
                  </div>
                )}
                <label className="grid gap-1 !text-xs">Note (what changed, where it comes from)<Input value={meta.note} onChange={(e) => setMeta({ ...meta, note: e.target.value })} /></label>
                <div className="flex items-center gap-3"><Button onClick={upload} disabled={!file}><FileUp />Upload</Button>
                  {msg && <span className="text-sm text-muted-foreground">{msg}</span>}{error && <span className="text-sm text-destructive">{error}</span>}</div>
              </>
            ) : <p className="text-sm text-muted-foreground">Your role can see the standards but not change them.</p>}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Built in (from the engine)</CardTitle><CardDescription>Used when nothing is uploaded for the same file.</CardDescription></CardHeader>
          <CardContent className="grid gap-2 text-sm">
            {[...(d?.built_in.price_books || []), ...(d?.built_in.other || [])].map((x) => (
              <div key={x} className="flex items-center gap-2"><BookOpen className="size-4 text-primary" /><span className="truncate">{x}</span></div>
            ))}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader><CardTitle>Uploaded</CardTitle></CardHeader>
        <CardContent className="pt-0">
          <DataTable rows={d?.uploads || []} rowKey={(u) => u.id} initialSort={{ key: 'when', dir: 'desc' }} maxHeight={520} filterPlaceholder="Filter uploads"
            empty="Nothing uploaded yet: the engine uses its built-in files." cols={[
              { key: 'file', header: 'File', sort: (u) => u.file_name, text: (u) => `${u.file_name} ${u.note || ''} ${u.meta.code || ''}`, cell: (u) => <>
                <b>{u.file_name}</b>{u.note && <div className="text-xs text-muted-foreground">{u.note}</div>}
                {u.kind === 'known_product' && <div className="text-xs text-muted-foreground">{u.meta.code} · {u.meta.type}{u.meta.buyer ? ` · ${u.meta.buyer}` : ''}</div>}
                {u.kind === 'supplier' && <div className="text-xs text-muted-foreground">{u.meta.count} suppliers</div>}</> },
              { key: 'kind', header: 'Kind', sort: (u) => (d?.kinds[u.kind] || u.kind).split(' (')[0], cell: (u) => <span className="text-sm">{(d?.kinds[u.kind] || u.kind).split(' (')[0]}</span> },
              { key: 'target', header: 'Used as', sort: (u) => u.target_path || 'for people', cell: (u) => <span className="font-mono text-xs">{u.target_path || 'for people'}</span> },
              { key: 'status', header: 'Status', sort: (u) => (u.in_use === null ? 'reference' : u.in_use ? 'in use' : 'replaced'),
                cell: (u) => (u.in_use === null ? <Badge variant="secondary">reference</Badge> : u.in_use ? <Badge variant="success">in use</Badge> : <Badge variant="secondary">replaced</Badge>) },
              { key: 'when', header: 'Uploaded', sort: (u) => u.created_at, text: (u) => u.uploaded_by, cell: (u) => <span className="whitespace-nowrap text-xs text-muted-foreground">{new Date(u.created_at).toLocaleString()}<br />{u.uploaded_by}</span> },
              { key: 'act', header: '', align: 'right', cell: (u) => <span className="whitespace-nowrap">
                <Button size="sm" variant="ghost" onClick={() => download(u)}><Download /></Button>
                {edit && <Button size="sm" variant="ghost" onClick={() => remove(u)}><Trash2 /></Button>}</span> },
            ]} />
        </CardContent>
      </Card>
    </div>
  );
}
