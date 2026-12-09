import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { api, type Me } from '../api';
import { DataTable, type Col } from '@/components/ui/data-table';

interface Person { id: number; email: string; name: string; role: string }
interface RoleOpt { value: string; label: string }

export function Users({ me }: { me: Me }) {
  const [people, setPeople] = useState<Person[]>([]);
  const [roles, setRoles] = useState<RoleOpt[]>([]);
  const [error, setError] = useState('');
  const [form, setForm] = useState({ email: '', name: '', role: 'admin' });
  const manage = me.permissions.includes('users.manage');

  const load = useCallback(async () => {
    try {
      const d = await api<{ users: Person[]; roles: RoleOpt[] }>('/users');
      setPeople(d.users); setRoles(d.roles);
    } catch (e) { setError((e as Error).message); }
  }, []);
  useEffect(() => { load(); }, [load]);

  const act = async (fn: () => Promise<unknown>) => {
    setError('');
    try { await fn(); await load(); } catch (e) { setError((e as Error).message); }
  };

  const add = (e: FormEvent) => {
    e.preventDefault();
    act(async () => { await api('/users', { method: 'POST', body: form }); setForm({ email: '', name: '', role: form.role }); });
  };

  const cols: Col<Person>[] = [
    { key: 'name', header: 'Name', sort: (p) => p.name, cell: (p) => <>{p.name}{p.id === me.user.id && <span className="muted"> (you)</span>}</> },
    { key: 'email', header: 'Email', sort: (p) => p.email, cell: (p) => p.email },
    { key: 'role', header: 'Role', sort: (p) => roles.find((r) => r.value === p.role)?.label || p.role, cell: (p) => manage ? (
      <select value={p.role} onChange={(e) => act(() => api(`/users/${p.id}`, { method: 'PATCH', body: { role: e.target.value } }))}>
        {roles.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
      </select>
    ) : p.role },
  ];
  if (manage) cols.push({ key: 'act', header: '', cell: (p) => p.id !== me.user.id && (
    <button className="link danger" onClick={() => confirm(`Remove ${p.name}? They will no longer be able to log in.`) &&
      act(() => api(`/users/${p.id}`, { method: 'DELETE' }))}>Remove</button>
  ) });

  return (
    <section>
      {error && <p className="error">{error}</p>}
      <DataTable rows={people} cols={cols} rowKey={(p) => p.id} initialSort={{ key: 'name', dir: 'asc' }} filterPlaceholder="Filter name, email or role" empty="No people yet." />
      {manage && (
        <form className="card row" onSubmit={add}>
          <strong>Add a person</strong>
          <input placeholder="Name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required />
          <input placeholder="Email" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required />
          <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
            {roles.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}
          </select>
          <button type="submit">Add</button>
        </form>
      )}
    </section>
  );
}
