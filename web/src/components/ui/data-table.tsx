// One table for every list (owner's request 9 Dec 2026): frozen header, filter box, sortable columns, pages of
// 10 / 20 / 50 / 100 rows, and optional groups whose header row opens and closes (e.g. parts by assembly).
import * as React from 'react';
import { ArrowDown, ArrowUp, ArrowUpDown, ChevronDown, ChevronLeft, ChevronRight, Search } from 'lucide-react';
import { cn } from '@/lib/utils';

export interface Col<T> {
  key: string;
  header: React.ReactNode;
  cell: (row: T) => React.ReactNode;
  sort?: (row: T) => string | number | null | undefined;   // sortable when given
  text?: (row: T) => string;                                // what the filter searches (default: the sort value)
  align?: 'left' | 'right';
  className?: string;
}

export function DataTable<T>({ rows, cols, rowKey, initialSort, pageSizes = [10, 20, 50, 100], pageSize: ps0 = 10, filterPlaceholder = 'Filter…',
  onRowClick, rowClassName, groupBy, toolbar, actions, card, empty = 'Nothing here yet.', className }: {
  rows: T[]; cols: Col<T>[]; rowKey: (row: T, i: number) => string | number; initialSort?: { key: string; dir: 'asc' | 'desc' };
  pageSizes?: number[]; pageSize?: number; filterPlaceholder?: string; maxHeight?: number | string; onRowClick?: (row: T) => void;
  actions?: React.ReactNode; card?: boolean;
  rowClassName?: (row: T) => string | undefined; groupBy?: { key: (row: T) => string; label?: (group: string, rows: T[]) => React.ReactNode; defaultOpen?: boolean };
  toolbar?: React.ReactNode; empty?: string; className?: string;
}) {
  const [q, setQ] = React.useState('');
  const [sort, setSort] = React.useState(initialSort || null);
  const [size, setSize] = React.useState(ps0);
  const [page, setPage] = React.useState(0);
  const [closed, setClosed] = React.useState<Record<string, boolean>>({});

  const filtered = React.useMemo(() => {
    const s = q.trim().toLowerCase();
    if (!s) return rows;
    return rows.filter((r) => cols.some((c) => {
      const v = c.text ? c.text(r) : c.sort ? c.sort(r) : null;
      return v != null && String(v).toLowerCase().includes(s);
    }));
  }, [rows, cols, q]);
  const sorted = React.useMemo(() => {
    const c = sort && cols.find((x) => x.key === sort.key);
    if (!c?.sort) return filtered;
    const m = sort!.dir === 'asc' ? 1 : -1;
    return [...filtered].sort((a, b) => {
      const x = c.sort!(a), y = c.sort!(b);
      if (x == null && y == null) return 0; if (x == null) return 1; if (y == null) return -1;
      return (typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y), undefined, { numeric: true })) * m;
    });
  }, [filtered, sort, cols]);
  const pages = Math.max(1, Math.ceil(sorted.length / size));
  React.useEffect(() => { if (page > pages - 1) setPage(0); }, [pages, page]);
  const shown = sorted.slice(page * size, page * size + size);
  const toggleSort = (k: string) => setSort((s) => (!s || s.key !== k ? { key: k, dir: 'asc' } : s.dir === 'asc' ? { key: k, dir: 'desc' } : null));

  // group rows of the current page (a group cut by a page break shows its header again on the next page)
  const body: React.ReactNode[] = [];
  if (groupBy) {
    const order: string[] = []; const by: Record<string, T[]> = {};
    for (const r of shown) { const g = groupBy.key(r); if (!by[g]) { by[g] = []; order.push(g); } by[g].push(r); }
    const all: Record<string, T[]> = {};
    for (const r of sorted) (all[groupBy.key(r)] ||= []).push(r);
    for (const g of order) {
      const open = !(closed[g] ?? groupBy.defaultOpen === false);
      body.push(
        <tr key={`g-${g}`} className="cursor-pointer bg-secondary/70 hover:bg-secondary" onClick={() => setClosed({ ...closed, [g]: open })}>
          <td colSpan={cols.length} className="!py-2">
            <span className="flex items-center gap-2 text-xs font-semibold tracking-wide text-muted-foreground uppercase">
              <ChevronDown className={cn('size-3.5 transition-transform', !open && '-rotate-90')} />
              {groupBy.label ? groupBy.label(g, all[g]) : g}<span className="font-normal normal-case">· {all[g].length}</span>
            </span>
          </td>
        </tr>,
      );
      if (open) by[g].forEach((r, i) => body.push(row(r, i)));
    }
  } else shown.forEach((r, i) => body.push(row(r, i)));

  function row(r: T, i: number) {
    return (
      <tr key={rowKey(r, i)} onClick={onRowClick ? () => onRowClick(r) : undefined}
        className={cn('border-b border-border last:border-0', onRowClick && 'cursor-pointer', rowClassName?.(r))}>
        {cols.map((c) => <td key={c.key} className={cn('!px-3 !py-2.5 align-middle', c.align === 'right' && 'text-right', c.className)}>{c.cell(r)}</td>)}
      </tr>
    );
  }

  return (
    <div className={cn('dt grid gap-3', card && 'rounded-2xl border border-border bg-card p-5 shadow-sm', className)}>
      <div className="flex flex-wrap items-center gap-2">
        <label className="!flex h-9 min-w-[200px] flex-1 items-center gap-2 rounded-xl border border-input bg-card px-3 sm:max-w-[320px]">
          <Search className="size-4 text-muted-foreground" />
          <input value={q} onChange={(e) => { setQ(e.target.value); setPage(0); }} placeholder={filterPlaceholder}
            className="!m-0 !min-h-0 h-full w-full !border-0 !bg-transparent !p-0 text-sm !shadow-none outline-none" />
        </label>
        {toolbar}
        <span className="ml-auto text-xs text-muted-foreground">{sorted.length === rows.length ? `${rows.length} rows` : `${sorted.length} of ${rows.length} rows`}</span>
        {actions}
      </div>
      <div className="overflow-x-auto rounded-xl border border-border">
        <table className="w-full border-separate border-spacing-0 text-sm">
          <thead>
            <tr>
              {cols.map((c) => (
                <th key={c.key} onClick={c.sort ? () => toggleSort(c.key) : undefined}
                  className={cn('sticky top-0 z-10 border-b border-border bg-card !px-3 !py-2.5 text-left text-xs font-medium whitespace-nowrap text-muted-foreground', c.sort && 'cursor-pointer select-none hover:text-foreground', c.align === 'right' && 'text-right')}>
                  <span className={cn('inline-flex items-center gap-1', c.align === 'right' && 'flex-row-reverse')}>
                    {c.header}
                    {c.sort && (sort?.key === c.key ? (sort.dir === 'asc' ? <ArrowUp className="size-3" /> : <ArrowDown className="size-3" />) : <ArrowUpDown className="size-3 opacity-40" />)}
                  </span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>{body.length ? body : <tr><td colSpan={cols.length} className="!px-3 !py-6 text-center text-muted-foreground">{q ? 'No row matches the filter.' : empty}</td></tr>}</tbody>
        </table>
      </div>
      <div className="flex flex-wrap items-center gap-3 text-xs text-muted-foreground">
        <span>Rows per page</span>
        <select value={size} onChange={(e) => { setSize(Number(e.target.value)); setPage(0); }} className="!min-h-0 h-8 rounded-lg !px-2 !py-0 text-xs">
          {pageSizes.map((n) => <option key={n} value={n}>{n}</option>)}
        </select>
        <span className="ml-auto">{sorted.length ? `${page * size + 1}-${Math.min(sorted.length, page * size + size)} of ${sorted.length}` : '0 of 0'}</span>
        <button data-shell type="button" disabled={page === 0} onClick={() => setPage(page - 1)} aria-label="Previous page"
          className="!m-0 grid size-8 place-items-center rounded-lg border border-input !bg-card !p-0 text-foreground disabled:opacity-40"><ChevronLeft className="size-4" /></button>
        <span>Page {page + 1} of {pages}</span>
        <button data-shell type="button" disabled={page >= pages - 1} onClick={() => setPage(page + 1)} aria-label="Next page"
          className="!m-0 grid size-8 place-items-center rounded-lg border border-input !bg-card !p-0 text-foreground disabled:opacity-40"><ChevronRight className="size-4" /></button>
      </div>
    </div>
  );
}
