// Small helpers so every API function answers the same way: JSON, plain-language errors, no stack traces.
import { ConfigError } from './config.js';

export class HttpError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export function json(data: unknown, status = 200, headers: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', ...headers },
  });
}

export async function readJson<T = Record<string, unknown>>(request: Request): Promise<T> {
  try {
    const body = await request.json();
    if (!body || typeof body !== 'object' || Array.isArray(body)) throw new Error('not an object');
    return body as T;
  } catch {
    throw new HttpError(400, 'The request must be a JSON object.');
  }
}

/** Wrap an API handler: known errors become their status and message; anything else is logged and hidden. */
export function handle(fn: (request: Request) => Promise<Response>) {
  return async (request: Request): Promise<Response> => {
    try {
      return await fn(request);
    } catch (e) {
      if (e instanceof HttpError) return json({ error: e.message }, e.status);
      if (e instanceof ConfigError) {
        console.error('config error:', e.message);
        return json({ error: `The server is not set up: ${e.message}` }, 500);
      }
      const ref = Math.random().toString(36).slice(2, 8);
      console.error(`unexpected error ref=${ref}`, e);
      return json({ error: `Something went wrong on the server (reference ${ref}). Try again; if it repeats, give the reference to the builder.` }, 500);
    }
  };
}

/** The last path segment as a positive whole number, e.g. /api/users/12 -> 12. */
export function idFromPath(request: Request): number {
  const last = new URL(request.url).pathname.replace(/\/+$/, '').split('/').pop() || '';
  const id = Number(last);
  if (!Number.isInteger(id) || id <= 0) throw new HttpError(404, 'Not found.');
  return id;
}

/** The whole number that follows `name` in the path, e.g. param(req, 'files') on /api/files/7/parts/2 -> 7. */
export function param(request: Request, name: string): number {
  const seg = new URL(request.url).pathname.split('/');
  const i = seg.indexOf(name);
  const n = i >= 0 ? Number(seg[i + 1]) : NaN;
  if (!Number.isInteger(n) || n < 0) throw new HttpError(404, 'Not found.');
  return n;
}
