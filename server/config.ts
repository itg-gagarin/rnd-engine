// Every setting comes from environment variables (CLAUDE.md section 6). Names are listed in .env.example.
// Values: Vercel environment variables (preview / production), or a local .env for development.

export type AuthMode = 'dummy' | 'google';

export class ConfigError extends Error {}

function need(name: string): string {
  const v = (process.env[name] || '').trim();
  if (!v) throw new ConfigError(`The setting ${name} is missing. Add it to the environment (see .env.example).`);
  return v;
}

/** The database: DATABASE_URL, or NEON_DATABASE_URL when Vercel's Neon connection was made with the prefix NEON_ (D-75,
 *  30 Dec 2026: the replacement database was connected that way and the app found no database). */
export function databaseUrl(): string {
  const v = (process.env.DATABASE_URL || process.env.NEON_DATABASE_URL || '').trim();
  if (!v) throw new ConfigError('The setting DATABASE_URL (or NEON_DATABASE_URL) is missing. Add it to the environment (see .env.example).');
  return v;
}

export function sessionSecret(): string {
  const s = need('SESSION_SECRET');
  if (s.length < 32) throw new ConfigError('SESSION_SECRET must be at least 32 characters (make one with: openssl rand -hex 32).');
  return s;
}

/** Vercel sets VERCEL_ENV to production / preview / development. Locally it is not set. */
export function isProduction(): boolean {
  return process.env.VERCEL_ENV === 'production';
}

/** D-23 (owner, 9 Dec 2026): production runs as a DEMO (synthetic drawings, test login) while DEMO_PRODUCTION=yes is set in
 *  Vercel's production settings. Remove the variable to restore the D-11 rule (no test login in production). */
export function demoProduction(): boolean {
  return (process.env.DEMO_PRODUCTION || '').trim().toLowerCase() === 'yes';
}

export function authMode(): AuthMode {
  const m = (process.env.AUTH_MODE || 'dummy').trim();
  if (m !== 'dummy' && m !== 'google') throw new ConfigError(`AUTH_MODE must be "dummy" or "google" (got "${m}").`);
  return m;
}

/** The shared password for the temporary dummy login. Never used in production (D-11). */
export function devLoginPassword(): string {
  const p = need('DEV_LOGIN_PASSWORD');
  if (p.length < 12) throw new ConfigError('DEV_LOGIN_PASSWORD must be at least 12 characters.');
  return p;
}
