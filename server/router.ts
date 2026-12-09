// Finds the handler for a URL from the fixed table in server/routes.ts. Used by the single Vercel function (api/main.ts),
// the local dev server and the tests, so all three route the same way. A fixed table (not a folder scan) lets Vercel's
// bundler see every handler.
import { ROUTES, type RouteModule } from './routes.js';

interface Compiled { re: RegExp; mod: RouteModule; fixed: number }

const TABLE: Compiled[] = ROUTES.map(([pattern, mod]) => {
  const segs = pattern.split('/').filter(Boolean);
  const re = new RegExp('^/' + segs.map((s) => (s.startsWith(':') ? '([^/]+)' : s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))).join('/') + '/?$');
  return { re, mod, fixed: segs.filter((s) => !s.startsWith(':')).length };
}).sort((a, b) => b.fixed - a.fixed);                         // fixed paths win over :id paths

const notJson = (status: number, error: string) =>
  new Response(JSON.stringify({ error }), { status, headers: { 'content-type': 'application/json' } });

/** Call the handler for this request, or answer 404 / 405. */
export async function dispatch(request: Request): Promise<Response> {
  const path = new URL(request.url).pathname;
  const route = TABLE.find((r) => r.re.test(path));
  if (!route) return notJson(404, 'Not found.');
  const fn = route.mod[request.method];
  if (typeof fn !== 'function') return notJson(405, `${request.method} is not allowed here.`);
  return fn(request);
}
