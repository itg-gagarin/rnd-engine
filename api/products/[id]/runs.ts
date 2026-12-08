// GET  /api/products/:id/runs - the product's runs, newest first (products.view)
// POST /api/products/:id/runs {until?: 0|2|4|5} - start a run on the current files (runs.start)
import { requireUser } from '../../../server/auth.js';
import { handle, json, param, readJson } from '../../../server/http.js';
import { listRuns, startRun } from '../../../server/runs.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'products.view');
  return json({ runs: await listRuns(param(request, 'products')) });
});

export const POST = handle(async (request) => {
  const actor = await requireUser(request, 'runs.start');
  const body = request.headers.get('content-length') === '0' ? {} : await readJson(request).catch(() => ({}));
  return json({ run: await startRun(actor, param(request, 'products'), body) }, 201);
});
