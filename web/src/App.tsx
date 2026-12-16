import { useCallback, useEffect, useState } from 'react';
import { Link, NavLink, Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom';
import { Activity as ActivityIcon, Bell, Bot, BookOpen, ChevronsLeft, ChevronsRight, FolderOpen, GitCompareArrows, LayoutGrid, LogOut, Search, Settings2, ShieldCheck, SlidersHorizontal, Users as UsersIcon } from 'lucide-react';
import { cn } from '@/lib/utils';
import { api, ApiError, type Me } from './api';
import { Login } from './pages/Login';
import { ErrorBoundary } from './components/ErrorBoundary';
import { Compare, CompareList } from './pages/Compare';
import { Standards } from './pages/Standards';
import { Usage } from './pages/Usage';
import { StudioHome } from './pages/StudioHome';
import { Studio } from './pages/Studio';
import { Products } from './pages/Products';
import { Product } from './pages/Product';
import { Run } from './pages/Run';
import { Admin } from './pages/Admin';
import { Tuning } from './pages/Tuning';
import { Users } from './pages/Users';
import { Activity } from './pages/Activity';

export function App() {
  const location = useLocation();
  const [me, setMe] = useState<Me | null>(null);
  const [state, setState] = useState<'loading' | 'out' | 'in' | 'error'>('loading');
  const [error, setError] = useState('');
  const [open, setOpenState] = useState(() => localStorage.getItem('sidebar') !== 'icons');
  const setOpen = (v: boolean) => { setOpenState(v); localStorage.setItem('sidebar', v ? 'names' : 'icons'); };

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
  // menu: [path, label, what it is for, icon, shown]
  const nav: [string, string, string, typeof LayoutGrid, boolean][] = [
    ['/', 'Costing studio', 'Drop a drawing, get the breakdown and the costing', LayoutGrid, true],
    ['/library', 'Costings', 'Every costing and its files', FolderOpen, true],
    ['/compare', 'Compare', 'Engine result vs a manual costing: where it went wrong', GitCompareArrows, true],
    ['/standards', 'Master data', 'Prices, exchange rate, rules, known products and supplier list', BookOpen, true],
    ['/usage', 'Token usage', 'AI tokens and USD per agent, costing and day', Bot, can('usage.view')],
    ['/tuning', 'Engine settings', "Thresholds that decide when the engine trusts, flags or blocks", SlidersHorizontal, can('tuning.edit')],
    ['/people', 'People', 'Who can log in, and their role', UsersIcon, can('users.view')],
    ['/activity', 'Activity', 'Who changed what, and when', ActivityIcon, can('audit.view')],
    ['/admin', 'Admin', 'Database space, worker, stuck runs', ShieldCheck, can('admin.view')],
  ];
  const shown = nav.filter((n) => n[4]);
  // the header names the page; the greeting is for the home page
  const path = location.pathname;
  const deep: [RegExp, string, string][] = [[/^\/studio\//, 'Costing', 'The breakdown, the redraw and the costing of one run'], [/^\/products\//, 'Product', 'Its files and every run'],
    [/^\/runs\//, 'Run details', 'Everything the engine wrote for one run'], [/^\/compare\/\d/, 'Comparison', 'Engine costing against the manual costing']];
  const hit = deep.find(([re]) => re.test(path));
  const item = nav.find(([to]) => to !== '/' && path.startsWith(to));
  const page = path === '/' ? { title: `Hello, ${first}!`, sub: 'Cost buyer drawings and check every part against the drawing' }
    : hit ? { title: hit[1], sub: hit[2] } : item ? { title: item[1], sub: item[2] } : { title: 'Integra', sub: '' };

  return (
    <div className="min-h-screen bg-background p-4 md:p-6">
      <div className="mx-auto flex max-w-[1560px] gap-5">
        {/* sidebar: icons only, or icons with names (the button at the bottom; remembered on this computer) */}
        <aside className={cn('sticky top-6 hidden h-[calc(100vh-3rem)] shrink-0 flex-col gap-1 rounded-[28px] bg-card py-4 shadow-[0_1px_2px_rgba(28,36,32,.05)] transition-[width] duration-200 md:flex',
          open ? 'w-[236px] px-3' : 'w-[72px] items-center px-0')}>
          <Link to="/" title="Integra Costing studio" className={cn('mb-3 flex items-center gap-2.5 !text-foreground', open && 'px-1.5')}>
            <span className="grid size-11 shrink-0 grid-cols-2 gap-[3px] p-[9px]">
              <i className="rounded-[3px] bg-ink" /><i className="rounded-[3px] bg-sage-2" /><i className="rounded-[3px] bg-sage-2" /><i className="rounded-[3px] bg-ink" />
            </span>
            {open && <span className="leading-tight"><b className="block text-[15px]">Integra</b><span className="text-xs text-muted-foreground">Costing studio</span></span>}
          </Link>
          {shown.map(([to, label, hint, Icon]) => (
            <NavLink key={to} to={to} end={to === '/'} title={open ? hint : `${label}: ${hint}`} aria-label={label}
              className={({ isActive }) => cn('flex h-11 items-center gap-3 rounded-full text-sm font-medium text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground',
                open ? 'px-3.5' : 'w-11 justify-center', isActive && 'bg-ink text-white hover:bg-ink hover:text-white')}>
              <Icon className="size-[19px] shrink-0" strokeWidth={1.8} />{open && <span className="truncate">{label}</span>}
            </NavLink>
          ))}
          <div className="flex-1" />
          <button data-shell onClick={() => setOpen(!open)} title={open ? 'Show icons only' : 'Show the menu names'} aria-label="Expand or collapse the menu"
            className={cn('!m-0 flex h-11 items-center gap-3 rounded-full !bg-transparent !p-0 text-sm text-muted-foreground hover:!bg-secondary hover:text-foreground', open ? '!px-3.5' : 'w-11 justify-center')}>
            {open ? <ChevronsLeft className="size-[19px]" /> : <ChevronsRight className="size-[19px]" />}{open && 'Collapse'}
          </button>
          <div className={cn('flex items-center gap-3', open ? 'px-1.5' : 'flex-col')}>
            <span title={`${me.user.name} - ${me.user.role}`} className="grid size-11 shrink-0 place-items-center rounded-full bg-accent text-sm font-semibold text-accent-foreground">{initials}</span>
            {open && <span className="min-w-0 flex-1 leading-tight"><b className="block truncate text-sm">{me.user.name}</b><span className="text-xs text-muted-foreground">{me.user.role}</span></span>}
            <button data-shell onClick={logout} title="Log out" aria-label="Log out" className="!m-0 grid size-11 place-items-center rounded-full !bg-transparent !p-0 text-muted-foreground hover:!bg-secondary hover:text-foreground">
              <LogOut className="size-[19px]" strokeWidth={1.8} />
            </button>
          </div>
        </aside>

        <div className="min-w-0 flex-1">
          <header className="mb-5 flex flex-wrap items-center gap-4">
            <div className="min-w-0 flex-1">
              <h1 className="!m-0 !text-[26px] !font-semibold !tracking-tight">{page.title}</h1>
              <p className="!m-0 text-sm text-muted-foreground">{page.sub}</p>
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
            <div className="banner mb-5">Shared test login: anyone with the password can open every costing here.</div>
          )}
          {/* phones: the sidebar becomes a row of icons */}
          <nav className="mb-4 flex gap-1 overflow-x-auto rounded-2xl bg-card p-1.5 md:hidden">
            {shown.map(([to, label, , Icon]) => (
              <NavLink key={to} to={to} end={to === '/'} aria-label={label} className={({ isActive }) => cn('grid size-10 shrink-0 place-items-center rounded-full text-muted-foreground', isActive && 'bg-ink text-white')}>
                <Icon className="size-[18px]" /></NavLink>
            ))}
          </nav>
      <main className={wide ? 'wide' : ''}>
        <ErrorBoundary path={location.pathname}>
        <Routes>
          <Route path="/" element={<StudioHome me={me} />} />
          <Route path="/studio/:id" element={<Studio me={me} />} />
          <Route path="/library" element={<Products me={me} />} />
          <Route path="/products/:id" element={<Product me={me} />} />
          <Route path="/runs/:id" element={<Run me={me} />} />
          <Route path="/people" element={can('users.view') ? <Users me={me} /> : <Navigate to="/" />} />
          <Route path="/activity" element={can('audit.view') ? <Activity /> : <Navigate to="/" />} />
          <Route path="/compare" element={<CompareList me={me} />} />
          <Route path="/compare/:id" element={<Compare />} />
          <Route path="/standards" element={<Standards me={me} />} />
          <Route path="/usage" element={can('usage.view') ? <Usage /> : <Navigate to="/" />} />
          <Route path="/tests" element={<Navigate to="/compare" />} />
          <Route path="/tuning" element={can('tuning.edit') ? <Tuning /> : <Navigate to="/" />} />
          <Route path="/admin" element={can('admin.view') ? <Admin /> : <Navigate to="/" />} />
          <Route path="*" element={<Navigate to="/" />} />
        </Routes>
        </ErrorBoundary>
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
