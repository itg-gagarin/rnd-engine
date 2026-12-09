// Login (reference: split-screen sign-in shot, 9 Dec 2026): a sage panel with the product's promise and a tilted glimpse of
// a costing on the left, the sign-in form on the right. Test login until Google login is built (D-11, D-23).
import { useState, type FormEvent } from 'react';
import { Eye, EyeOff } from 'lucide-react';
import { api } from '../api';
import { Button } from '@/components/ui/button';

export function Login({ onDone }: { onDone: () => void }) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [show, setShow] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true); setError('');
    try {
      await api('/auth/login', { method: 'POST', body: { email, password } });
      onDone();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const field = '!m-0 h-14 w-full rounded-2xl !border-0 !bg-[#f3f4f2] px-4 text-[15px] text-foreground outline-none focus:!ring-2 focus:!ring-[#8fb39d]';
  return (
    <div className="grid min-h-screen place-items-center bg-[#ecebe6] p-4 md:p-8">
      <div className="grid w-full max-w-[1120px] overflow-hidden rounded-[28px] bg-card p-3 shadow-[0_30px_80px_-40px_rgba(28,36,32,.45)] md:grid-cols-[1fr_1.05fr]">
        {/* left: promise + a glimpse of a costing */}
        <div className="relative hidden min-h-[600px] overflow-hidden rounded-[22px] bg-gradient-to-br from-[#eef3ef] via-[#dfeae3] to-[#c9dccf] md:block">
          <div className="absolute top-6 right-7 flex gap-1.5"><i className="size-1.5 rounded-full bg-sage-2" /><i className="size-1.5 rounded-full bg-sage-2/30" /><i className="size-1.5 rounded-full bg-sage-2/30" /></div>
          <div className="px-11 pt-20">
            <div className="text-[64px] font-bold leading-[0.95] tracking-[-0.04em] text-[#2f4d3b]">Cost it</div>
            <div className="mt-3 text-[22px] tracking-tight text-[#56605b]">from buyer drawing to MBF</div>
          </div>
          {/* tilted card: a redraw and a price, drawn in code (no stock picture) */}
          <div className="absolute top-[250px] -right-10 left-10 origin-top-left rotate-[-7deg] rounded-[22px] bg-white/90 p-5 shadow-[0_30px_60px_-30px_rgba(28,36,32,.5)] backdrop-blur">
            <div className="mb-4 flex items-center gap-2">
              <span className="rounded-full border border-border px-3 py-1 text-[11px] text-muted-foreground">BJS - NI1 nightstand</span>
              <span className="rounded-full bg-ink px-3 py-1 text-[11px] text-white">MBF .xlsx</span>
              <span className="grid size-6 place-items-center rounded-full bg-ink text-xs text-white">+</span>
            </div>
            <div className="grid grid-cols-[1.1fr_1fr] gap-4">
              <svg viewBox="0 0 200 190" className="h-[220px] w-full" aria-hidden>
                <g fill="none" stroke="#9aa39e" strokeWidth="1.2">
                  <rect x="20" y="10" width="160" height="10" /><rect x="26" y="20" width="148" height="56" /><rect x="34" y="27" width="132" height="42" />
                  <rect x="20" y="76" width="160" height="8" /><rect x="26" y="84" width="148" height="56" /><rect x="22" y="140" width="22" height="44" /><rect x="156" y="140" width="22" height="44" />
                </g>
                <g fill="rgba(79,122,96,.18)" stroke="#4f7a60" strokeWidth="1.6">
                  <rect x="34" y="27" width="132" height="42" /><rect x="20" y="10" width="160" height="10" /><rect x="22" y="140" width="22" height="44" />
                </g>
                <rect x="156" y="140" width="22" height="44" fill="rgba(208,154,44,.2)" stroke="#d09a2c" strokeWidth="1.6" />
                <g fontFamily="Geist Mono, monospace" fontSize="8" fill="#6a736e"><text x="60" y="52">panel muka laci</text><text x="150" y="134">kaki</text></g>
              </svg>
              <div className="grid content-start gap-3">
                <div className="rounded-2xl border border-border p-3"><div className="text-[11px] text-muted-foreground">Factory selling price</div><div className="text-2xl font-bold tracking-tight">$88.08</div>
                  <span className="mt-1 inline-block rounded-full bg-[#e3efe6] px-2 py-0.5 text-[10px] text-[#2f6b45]">47 parts · 29 high</span></div>
                <div className="rounded-2xl bg-gradient-to-br from-[#87a493] to-[#5d8169] p-3 text-white"><div className="text-[11px] text-white/80">Drawing lines explained</div><div className="text-2xl font-bold">99%</div>
                  <span className="mt-1 inline-block rounded-full bg-white/20 px-2 py-0.5 text-[10px]">checked by code</span></div>
                <div className="flex items-end gap-1.5 pt-1">{[30, 48, 36, 60, 44, 70].map((h, i) => <span key={i} className="w-3 rounded-full bg-sage-2" style={{ height: h, opacity: 0.4 + i * 0.1 }} />)}</div>
              </div>
            </div>
          </div>
        </div>

        {/* right: the form */}
        <div className="flex flex-col px-6 py-8 md:px-16 md:py-10">
          <div className="flex items-center justify-center gap-2.5">
            <span className="grid size-9 grid-cols-2 gap-[3px] p-[5px]"><i className="rounded-[3px] bg-ink" /><i className="rounded-[3px] bg-sage-2" /><i className="rounded-[3px] bg-sage-2" /><i className="rounded-[3px] bg-ink" /></span>
            <span className="text-[22px] font-bold tracking-tight">Integra</span><span className="text-sm text-muted-foreground">Costing studio</span>
          </div>
          <form onSubmit={submit} className="my-auto grid gap-5 pt-12">
            <div><h1 className="!m-0 !text-[34px] !font-semibold !tracking-tight">Sign in</h1><p className="!mt-1 !mb-0 text-muted-foreground">Please log in to continue</p></div>
            <label className="grid gap-2 !text-[15px] !text-foreground">Email
              <input className={field} type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="username" required autoFocus /></label>
            <label className="grid gap-2 !text-[15px] !text-foreground">Password
              <span className="relative">
                <input className={`${field} pr-12`} type={show ? 'text' : 'password'} value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required />
                <button type="button" data-shell onClick={() => setShow(!show)} aria-label={show ? 'Hide password' : 'Show password'}
                  className="!m-0 absolute top-1/2 right-3 grid size-9 -translate-y-1/2 place-items-center rounded-full !bg-transparent !p-0 text-muted-foreground hover:text-foreground">
                  {show ? <EyeOff className="size-5" /> : <Eye className="size-5" />}</button>
              </span></label>
            {error && <p className="!m-0 rounded-xl bg-[#fbefec] px-3 py-2 text-sm text-[#a8392d]">{error}</p>}
            <Button type="submit" size="lg" className="h-14 rounded-2xl text-base" disabled={busy}>{busy ? 'Logging in…' : 'Log in'}</Button>
            <p className="!m-0 text-center text-sm text-muted-foreground">No account yet? Ask an admin to add your email.</p>
          </form>
          <div className="flex justify-center gap-6 pt-6 text-sm text-muted-foreground"><span>Test login (D-11)</span><span>Synthetic drawings only</span></div>
        </div>
      </div>
    </div>
  );
}
