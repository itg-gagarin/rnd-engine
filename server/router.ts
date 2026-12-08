// Finds the API function for a URL the same way Vercel does: api/users/index.ts -> /api/users,
// api/users/[id].ts -> /api/users/:id. Used by the local dev server and the tests; Vercel does its own routing.
import { readdirSync, statSync } from 'node:fs';
import { join, relative, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

export const API_DIR = resolve(import.meta.dirname, '..', 'api');

interface Route { pattern: RegExp; file: string; static: number }

function scan(dir: string): string[] {
  return readdirSync(dir).flatMap((f) => {
    const p = join(dir, f);
    return statSync(p).isDirectory() ? scan(p) : f.endsWith('.ts') ? [p] : [];
  });
}

function table(): Route[] {
  // Rescanned on every call: a handful of files, and new API files show up without a restart.
  const routes = scan(API_DIR).map((file) => {
    const parts = relative(API_DIR, file).replace(/\.ts$/, '').split(/[\\/]/);
    if (parts[parts.length - 1] === 'index') parts.pop();
    const re = parts.map((p) => (/^\[.+\]$/.test(p) ? '([^/]+)' : p.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))).join('/');
    return { pattern: new RegExp(`^/api${re ? '/' + re : ''}/?$`), file, static: parts.filter((p) => !p.startsWith('[')).length };
  }).sort((a, b) => b.static - a.static);                 // fixed paths win over [id] paths
  return routes;
}

type Handler = (r: Request) => Promise<Response>;

/** Call the API function for this request, or answer 404 / 405 like Vercel. */
export async function dispatch(request: Request): Promise<Response> {
  const path = new URL(request.url).pathname;
  const route = table().find((r) => r.pattern.test(path));
  const notJson = (status: number, error: string) => new Response(JSON.stringify({ error }), { status, headers: { 'content-type': 'application/json' } });
  if (!route) return notJson(404, 'Not found.');
  const mod = (await import(pathToFileURL(route.file).href)) as Record<string, Handler>;
  const fn = mod[request.method];
  if (typeof fn !== 'function') return notJson(405, `${request.method} is not allowed here.`);
  return fn(request);
}
