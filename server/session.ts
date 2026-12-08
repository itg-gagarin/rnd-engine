// Login session: a signed cookie holding only the user id and an expiry time. The role is read from the
// database on every request, so a role change or a deleted account takes effect immediately.
import { createHmac, timingSafeEqual } from 'node:crypto';
import { sessionSecret } from './config.js';

export const COOKIE = 'mbf_session';
const HOURS = 12;

function sign(data: string): string {
  return createHmac('sha256', sessionSecret()).update(data).digest('base64url');
}

export function makeToken(userId: number, now = Date.now()): string {
  const data = Buffer.from(JSON.stringify({ uid: userId, exp: now + HOURS * 3600_000 })).toString('base64url');
  return `${data}.${sign(data)}`;
}

/** The user id in a valid, unexpired token; null otherwise. */
export function readToken(token: string | undefined, now = Date.now()): number | null {
  if (!token) return null;
  const [data, sig] = token.split('.');
  if (!data || !sig) return null;
  const want = Buffer.from(sign(data));
  const got = Buffer.from(sig);
  if (want.length !== got.length || !timingSafeEqual(want, got)) return null;
  try {
    const p = JSON.parse(Buffer.from(data, 'base64url').toString());
    if (!Number.isInteger(p.uid) || typeof p.exp !== 'number' || p.exp < now) return null;
    return p.uid;
  } catch {
    return null;
  }
}

export function cookieFrom(request: Request): string | undefined {
  const header = request.headers.get('cookie') || '';
  for (const part of header.split(';')) {
    const [k, ...v] = part.trim().split('=');
    if (k === COOKIE) return v.join('=');
  }
  return undefined;
}

function secureFlag(request: Request): string {
  return new URL(request.url).protocol === 'https:' ? '; Secure' : '';   // plain http only on localhost
}

export function setCookie(request: Request, token: string): string {
  return `${COOKIE}=${token}; Path=/; HttpOnly; SameSite=Lax; Max-Age=${HOURS * 3600}${secureFlag(request)}`;
}

export function clearCookie(request: Request): string {
  return `${COOKIE}=; Path=/; HttpOnly; SameSite=Lax; Max-Age=0${secureFlag(request)}`;
}
