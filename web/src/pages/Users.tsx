import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { api, type Me } from '../api';
import { DataTable, type Col } from '@/components/ui/data-table';
import { Modal } from '@/components/ui/modal';
import { Button } from '@/components/ui/button';
import { UserPlus } from 'lucide-react';

interface Person { id: number; email: string; name: string; role: string }
interface RoleOpt { value: string; label: string }

export function Users({ me }: { me: Me }) {
  const [people, setPeople] = useState<Person[]>([]);
  const [roles, setRoles] = useState<RoleOpt[]>([]);
  const [error, setError] = useState('');
  const [form, setForm] = useState({ email: '', name: '', role: 'admin' });
  const manage = me.permissions.includes('users.manage');
  const [adding, setAdding] = useState(false);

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
    act(async () => { await api('/users', { method: 'POST', body: form }); setForm({ email: '', name: '', role: form.role }); setAdding(false); });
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
      <DataTable card rows={people} cols={cols} rowKey={(p) => p.id} initialSort={{ key: 'name', dir: 'asc' }} filterPlaceholder="Filter people" empty="No people yet."
        actions={manage ? <Button onClick={() => setAdding(true)}><UserPlus />Add person</Button> : undefined} />
      <Modal open={adding} onClose={() => setAdding(false)} title="Add a person">
        <form className="grid gap-3" onSubmit={add}>
          <label className="grid gap-1 !text-xs">Name<input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required /></label>
          <label className="grid gap-1 !text-xs">Email<input type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required /></label>
          <label className="grid gap-1 !text-xs">Role<select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
            {roles.map((r) => <option key={r.value} value={r.value}>{r.label}</option>)}</select></label>
          {error && <p className="error !m-0">{error}</p>}
          <div className="flex justify-end gap-2"><Button type="button" variant="ghost" onClick={() => setAdding(false)}>Cancel</Button><Button type="submit">Add</Button></div>
        </form>
      </Modal>
    </section>
  );
}
