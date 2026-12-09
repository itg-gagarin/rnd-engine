// The ONE Vercel function for the whole API (Hobby plan: at most 12 functions per deployment).
// vercel.json rewrites /api/<anything> to /api/main?__path=<anything>; this puts the original address back and lets
// server/router.ts find the handler. The handlers themselves are in server/routes/ (one file per address).
import { dispatch } from '../server/router.js';

async function main(request: Request): Promise<Response> {
  const url = new URL(request.url);
  const original = url.searchParams.get('__path');
  if (original !== null) {
    url.searchParams.delete('__path');
    url.pathname = '/api/' + original.replace(/^\/+/, '');
    const hasBody = !['GET', 'HEAD'].includes(request.method);
    request = new Request(url, { method: request.method, headers: request.headers, body: hasBody ? await request.arrayBuffer() : undefined });
  }
  return dispatch(request);
}

export const GET = main;
export const POST = main;
export const PUT = main;
export const PATCH = main;
export const DELETE = main;
