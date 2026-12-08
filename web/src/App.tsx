import { useCallback, useEffect, useState } from 'react';
import { NavLink, Navigate, Route, Routes } from 'react-router-dom';
import { api, ApiError, type Me } from './api';
import { Login } from './pages/Login';
import { Products } from './pages/Products';
import { Product } from './pages/Product';
import { Run } from './pages/Run';
import { Admin } from './pages/Admin';
import { Tests } from './pages/Tests';
import { Tuning } from './pages/Tuning';
import { Users } from './pages/Users';
import { Activity } from './pages/Activity';

export function App() {
  const [me, setMe] = useState<Me | null>(null);
  const [state, setState] = useState<'loading' | 'out' | 'in' | 'error'>('loading');
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    try {
      setMe(await api<Me>('/me'));
      setState('in');
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) setState('out');
      else { setError((e as Error).message); setState('error'); }
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  if (state === 'loading') return <div className="center muted">Loading…</div>;
  if (state === 'error') return <div className="center"><p className="error">{error}</p><button onClick={load}>Try again</button></div>;
  if (state === 'out' || !me) return <Login onDone={load} />;

  const can = (p: string) => me.permissions.includes(p);
  const logout = async () => { await api('/auth/logout', { method: 'POST' }).catch(() => {}); setMe(null); setState('out'); };

  return (
    <div className="shell">
      <header className="top">
        <span className="brand">Integra MBF costing</span>
        <nav>
          <NavLink to="/" end>Products</NavLink>
          <NavLink to="/tests">Blind tests</NavLink>
          {can('users.view') && <NavLink to="/people">People</NavLink>}
          {can('audit.view') && <NavLink to="/activity">Activity</NavLink>}
          {can('tuning.edit') && <NavLink to="/tuning">Tuning</NavLink>}
          {can('admin.view') && <NavLink to="/admin">Admin</NavLink>}
        </nav>
        <span className="who">
          {me.user.name} · {me.user.role}
          <button className="link" onClick={logout}>Log out</button>
        </span>
      </header>
      {me.authMode === 'dummy' && (
        <div className="banner">Test login: do not upload real buyer drawings or R&amp;D workbooks until Google login is on (D-11).</div>
      )}
      <main>
        <Routes>
          <Route path="/" element={<Products me={me} />} />
          <Route path="/products/:id" element={<Product me={me} />} />
          <Route path="/runs/:id" element={<Run me={me} />} />
          <Route path="/people" element={can('users.view') ? <Users me={me} /> : <Navigate to="/" />} />
          <Route path="/activity" element={can('audit.view') ? <Activity /> : <Navigate to="/" />} />
          <Route path="/tests" element={<Tests />} />
          <Route path="/tuning" element={can('tuning.edit') ? <Tuning /> : <Navigate to="/" />} />
          <Route path="/admin" element={can('admin.view') ? <Admin /> : <Navigate to="/" />} />
          <Route path="*" element={<Navigate to="/" />} />
        </Routes>
      </main>
    </div>
  );
}
