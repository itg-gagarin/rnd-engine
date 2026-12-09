import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Link, useNavigate } from 'react-router-dom';
import { api, type Me } from '../api';

export interface Product {
  id: number; code: string; name: string; buyer: string; buyer_table: string | null; price_book: string | null;
  in_sample: boolean; notes: string; rnd_sheet?: string; holdout?: string; updated_at: string; files?: number;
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

  return (
    <section>
      <div className="headline">
        <h2>Products</h2>
        <input placeholder="Search code, name or buyer" value={filter} onChange={(e) => setFilter(e.target.value)} />
      </div>
      {error && <p className="error">{error}</p>}
      <table>
        <thead><tr><th>Code</th><th>Name</th><th>Buyer</th><th>Buyer table</th><th>Files</th><th>Changed</th></tr></thead>
        <tbody>
          {shown.map((p) => (
            <tr key={p.id}>
              <td><Link to={`/products/${p.id}`}>{p.code}</Link>{p.in_sample && <span className="tag">in-sample</span>}</td>
              <td>{p.name}</td><td>{p.buyer}</td><td>{p.buyer_table || <span className="muted">none</span>}</td>
              <td>{p.files}</td><td className="nowrap">{new Date(p.updated_at).toLocaleDateString()}</td>
            </tr>
          ))}
          {!shown.length && <tr><td colSpan={6} className="muted">{rows.length ? 'No product matches.' : 'No products yet.'}</td></tr>}
        </tbody>
      </table>
      {edit && (
        <form className="card row" onSubmit={create}>
          <strong>New product</strong>
          <input placeholder="Code (from the buyer / ITG)" value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} required />
          <input placeholder="Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required />
          <input placeholder="Buyer" value={form.buyer} onChange={(e) => setForm({ ...form, buyer: e.target.value })} />
          <select value={form.buyer_table} onChange={(e) => setForm({ ...form, buyer_table: e.target.value })}>
            <option value="">Buyer table: none (Tier 2 rules only flag)</option>
            {tables.map((t) => <option key={t}>{t}</option>)}
          </select>
          <select value={form.price_book} onChange={(e) => setForm({ ...form, price_book: e.target.value })}>
            <option value="">Price book: the form's own month</option>
            {books.map((t) => <option key={t}>{t}</option>)}
          </select>
          <button type="submit">Create</button>
        </form>
      )}
    </section>
  );
}
