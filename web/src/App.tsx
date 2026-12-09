import { useCallback, useEffect, useState } from 'react';
import { Link, NavLink, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom';
import { Activity as ActivityIcon, Bell, FlaskConical, FolderOpen, LayoutGrid, LogOut, Search, Settings2, ShieldCheck, SlidersHorizontal, Users as UsersIcon } from 'lucide-react';
import { cn } from '@/lib/utils';
import { api, ApiError, type Me } from './api';
import { Login } from './pages/Login';
import { StudioHome } from './pages/StudioHome';
import { Studio } from './pages/Studio';
import { Products } from './pages/Products';
import { Product } from './pages/Product';
import { Run } from './pages/Run';
import { Admin } from './pages/Admin';
import { Tests } from './pages/Tests';
import { Tuning } from './pages/Tuning';
import { Users } from './pages/Users';
import { Activity } from './pages/Activity';

export function App() {
  const location = useLocation();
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
  const wide = location.pathname.startsWith('/studio/');
  const logout = async () => { await api('/auth/logout', { method: 'POST' }).catch(() => {}); setMe(null); setState('out'); };

  const first = me.user.name.split(/\s+/)[0] || me.user.name;
  const initials = me.user.name.split(/\s+/).map((w) => w[0]).join('').slice(0, 2).toUpperCase();
  const nav: [string, string, typeof LayoutGrid, boolean][] = [
    ['/', 'Costing studio', LayoutGrid, true], ['/library', 'Library', FolderOpen, true], ['/tests', 'Blind tests', FlaskConical, true],
    ['/tuning', 'Tuning', SlidersHorizontal, can('tuning.edit')], ['/people', 'People', UsersIcon, can('users.view')],
    ['/activity', 'Activity', ActivityIcon, can('audit.view')], ['/admin', 'Admin: storage and Claude spend', ShieldCheck, can('admin.view')],
  ];

  return (
    <div className="min-h-screen bg-background p-4 md:p-6">
      <div className="mx-auto flex max-w-[1500px] gap-5">
        {/* sidebar: icon rail, as in the reference design */}
        <aside className="sticky top-6 hidden h-[calc(100vh-3rem)] w-[72px] shrink-0 flex-col items-center gap-2 rounded-[28px] bg-card py-4 shadow-[0_1px_2px_rgba(28,36,32,.05)] md:flex">
          <Link to="/" title="Integra Costing studio" className="mb-3 grid size-11 grid-cols-2 gap-[3px] p-[9px]">
            <i className="rounded-[3px] bg-ink" /><i className="rounded-[3px] bg-sage-2" /><i className="rounded-[3px] bg-sage-2" /><i className="rounded-[3px] bg-ink" />
          </Link>
          {nav.filter((n) => n[3]).map(([to, label, Icon]) => (
            <NavLink key={to} to={to} end={to === '/'} title={label} aria-label={label}
              className={({ isActive }) => cn('grid size-11 place-items-center rounded-full text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground',
                isActive && 'bg-ink text-white hover:bg-ink hover:text-white')}>
              <Icon className="size-[19px]" strokeWidth={1.8} />
            </NavLink>
          ))}
          <div className="flex-1" />
          <span title={`${me.user.name} - ${me.user.role}`} className="mb-1 grid size-11 place-items-center rounded-full bg-accent text-sm font-semibold text-accent-foreground">{initials}</span>
          <button data-shell onClick={logout} title="Log out" aria-label="Log out" className="!m-0 grid size-11 place-items-center rounded-full !bg-transparent !p-0 text-muted-foreground hover:!bg-secondary hover:text-foreground">
            <LogOut className="size-[19px]" strokeWidth={1.8} />
          </button>
        </aside>

        <div className="min-w-0 flex-1">
          <header className="mb-5 flex flex-wrap items-center gap-4">
            <div className="min-w-0 flex-1">
              <h1 className="!m-0 !text-[26px] !font-semibold !tracking-tight">Hello, {first}!</h1>
              <p className="!m-0 text-sm text-muted-foreground">Cost buyer drawings and check every part against the drawing</p>
            </div>
            <SearchBox />
            {can('audit.view') && (
              <Link to="/activity" title="Activity" aria-label="Activity" className="grid size-12 place-items-center rounded-full bg-card text-foreground shadow-[0_1px_2px_rgba(28,36,32,.05)] hover:bg-secondary">
                <Bell className="size-5" strokeWidth={1.8} />
              </Link>
            )}
            {can('admin.view') && (
              <Link to="/admin" title="Admin" aria-label="Admin" className="grid size-12 place-items-center rounded-full bg-card text-foreground shadow-[0_1px_2px_rgba(28,36,32,.05)] hover:bg-secondary">
                <Settings2 className="size-5" strokeWidth={1.8} />
              </Link>
            )}
          </header>
          {me.authMode === 'dummy' && (
            <div className="banner mb-5">Test login: do not upload real buyer drawings or R&amp;D workbooks until Google login is on (D-11).</div>
          )}
          {/* phones: the sidebar becomes a row of icons */}
          <nav className="mb-4 flex gap-1 overflow-x-auto rounded-2xl bg-card p-1.5 md:hidden">
            {nav.filter((n) => n[3]).map(([to, label, Icon]) => (
              <NavLink key={to} to={to} end={to === '/'} aria-label={label} className={({ isActive }) => cn('grid size-10 shrink-0 place-items-center rounded-full text-muted-foreground', isActive && 'bg-ink text-white')}>
                <Icon className="size-[18px]" /></NavLink>
            ))}
          </nav>
      <main className={wide ? 'wide' : ''}>
        <Routes>
          <Route path="/" element={<StudioHome me={me} />} />
          <Route path="/studio/:id" element={<Studio me={me} />} />
          <Route path="/library" element={<Products me={me} />} />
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
      </div>
    </div>
  );
}

/** Search the library of costings by code, name or buyer (opens the Library filtered). */
function SearchBox() {
  const nav = useNavigate();
  const [q, setQ] = useState('');
  return (
    <form onSubmit={(e) => { e.preventDefault(); nav(`/library?q=${encodeURIComponent(q.trim())}`); }}
      className="flex h-12 w-full max-w-[360px] items-center gap-2 rounded-full bg-card pl-5 pr-1.5 shadow-[0_1px_2px_rgba(28,36,32,.05)]">
      <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search costings…" aria-label="Search costings"
        className="!m-0 h-full min-w-0 flex-1 !border-0 !bg-transparent !p-0 text-sm outline-none" />
      <button data-shell type="submit" aria-label="Search" className="!m-0 grid size-9 place-items-center rounded-full !bg-ink !p-0 text-white"><Search className="size-4" /></button>
    </form>
  );
}
