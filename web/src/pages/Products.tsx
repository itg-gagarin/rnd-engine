import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Link, useNavigate } from 'react-router-dom';
import { api, type Me } from '../api';
import { DataTable, type Col } from '@/components/ui/data-table';
import { Modal } from '@/components/ui/modal';
import { Button } from '@/components/ui/button';
import { Plus } from 'lucide-react';

export interface Product {
  id: number; code: string; name: string; buyer: string; buyer_table: string | null; price_book: string | null;
  in_sample: boolean; notes: string; rnd_sheet?: string; rnd_sizing?: boolean; supplier?: string | null; holdout?: string; updated_at: string; files?: number;
}

const EMPTY = { code: '', name: '', buyer: '', buyer_table: '', price_book: '' };

export function Products({ me }: { me: Me }) {
  const [rows, setRows] = useState<Product[]>([]);
  const [tables, setTables] = useState<string[]>([]);
  const [books, setBooks] = useState<string[]>([]);
  const [form, setForm] = useState(EMPTY);
  const [error, setError] = useState('');
  const [params] = useSearchParams();
  const [filter, setFilter] = useState(params.get('q') || '');
  useEffect(() => { setFilter(params.get('q') || ''); }, [params]);
  const edit = me.permissions.includes('products.edit');
  const nav = useNavigate();
  const [adding, setAdding] = useState(false);

  const load = useCallback(async () => {
    try {
      const d = await api<{ products: Product[]; buyer_tables: string[]; price_books: string[] }>('/products');
      setRows(d.products); setTables(d.buyer_tables); setBooks(d.price_books);
    } catch (e) { setError((e as Error).message); }
  }, []);
  useEffect(() => { load(); }, [load]);

  const create = async (e: FormEvent) => {
    e.preventDefault(); setError('');
    try {
      const d = await api<{ product: Product }>('/products', { method: 'POST', body: form });
      nav(`/products/${d.product.id}`);
    } catch (err) { setError((err as Error).message); }
  };

  const q = filter.trim().toLowerCase();
  const shown = rows.filter((p) => !q || `${p.code} ${p.name} ${p.buyer}`.toLowerCase().includes(q));
  const cols: Col<Product>[] = [
    { key: 'code', header: 'Code', sort: (p) => p.code, cell: (p) => <><Link to={`/products/${p.id}`} onClick={(e) => e.stopPropagation()}>{p.code}</Link>{p.in_sample && <span className="tag">in-sample</span>}</> },
    { key: 'name', header: 'Name', sort: (p) => p.name, cell: (p) => p.name },
    { key: 'buyer', header: 'Buyer', sort: (p) => p.buyer, cell: (p) => p.buyer },
    { key: 'table', header: 'Buyer table', sort: (p) => p.buyer_table || '', cell: (p) => p.buyer_table || <span className="muted">none</span> },
    { key: 'files', header: 'Files', align: 'right', sort: (p) => p.files ?? 0, text: () => '', cell: (p) => p.files },
    { key: 'changed', header: 'Changed', sort: (p) => p.updated_at, text: () => '', cell: (p) => <span className="nowrap">{new Date(p.updated_at).toLocaleDateString()}</span> },
  ];

  return (
    <section>
      {error && <p className="error">{error}</p>}
      {q && <p className="muted">Showing products matching “{filter}”. <button className="link" onClick={() => nav('/library')}>Show all</button></p>}
      <DataTable card rows={shown} cols={cols} rowKey={(p) => p.id} initialSort={{ key: 'changed', dir: 'desc' }} filterPlaceholder="Filter code, name or buyer"
        onRowClick={(p) => nav(`/products/${p.id}`)} empty="No products yet." 
        actions={edit ? <Button onClick={() => setAdding(true)}><Plus />New product</Button> : undefined} />
      <Modal open={adding} onClose={() => setAdding(false)} title="New product">
        <form className="grid gap-3" onSubmit={create}>
          <input className="w-full" placeholder="Code (from the buyer / ITG)" value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} required />
          <input className="w-full" placeholder="Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required />
          <input className="w-full" placeholder="Buyer" value={form.buyer} onChange={(e) => setForm({ ...form, buyer: e.target.value })} />
          <select className="w-full" value={form.buyer_table} onChange={(e) => setForm({ ...form, buyer_table: e.target.value })}>
            <option value="">Buyer table: none</option>
            {tables.map((t) => <option key={t}>{t}</option>)}
          </select>
          <select className="w-full" value={form.price_book} onChange={(e) => setForm({ ...form, price_book: e.target.value })}>
            <option value="">Price book: the form's own month</option>
            {books.map((t) => <option key={t}>{t}</option>)}
          </select>
                    {error && <p className="error !m-0">{error}</p>}
          <div className="flex justify-end gap-2"><Button type="button" variant="ghost" onClick={() => setAdding(false)}>Cancel</Button><Button type="submit">Create</Button></div>
        </form>
      </Modal>
    </section>
  );
}
