// npm run dev - one local server on http://localhost:3000: the screens (Vite, with live reload) and the API functions.
// Needs a local .env with DATABASE_URL, SESSION_SECRET, DEV_LOGIN_PASSWORD (see .env.example).
import './env.js';
import { createServer as createHttp, type IncomingMessage } from 'node:http';
import { createServer as createVite } from 'vite';
import { dispatch } from '../server/router.js';

const PORT = Number(process.env.PORT) || 3000;
const vite = await createVite({ server: { middlewareMode: true }, appType: 'spa' });

async function toRequest(req: IncomingMessage): Promise<Request> {
  const chunks: Buffer[] = [];
  for await (const c of req) chunks.push(c as Buffer);
  const body = chunks.length ? Buffer.concat(chunks) : undefined;
  const headers = new Headers();
  for (const [k, v] of Object.entries(req.headers)) if (v !== undefined) headers.set(k, Array.isArray(v) ? v.join(', ') : v);
  return new Request(`http://localhost:${PORT}${req.url}`, { method: req.method, headers, body: req.method === 'GET' || req.method === 'HEAD' ? undefined : body });
}

createHttp(async (req, res) => {
  if (!req.url?.startsWith('/api/')) return vite.middlewares(req, res);
  try {
    const out = await dispatch(await toRequest(req));
    res.statusCode = out.status;
    out.headers.forEach((v, k) => res.setHeader(k, v));
    res.end(Buffer.from(await out.arrayBuffer()));
  } catch (e) {
    console.error(e);
    res.statusCode = 500; res.end(JSON.stringify({ error: 'dev server error' }));
  }
}).listen(PORT, () => console.log(`Integra MBF platform: http://localhost:${PORT}`));
