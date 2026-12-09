// GET /api/runs/:id - one run: status, summary, block reason, output files (products.view)
import { requireUser } from '../../../auth.js';
import { handle, json, param } from '../../../http.js';
import { getRun } from '../../../runs.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'products.view');
  return json(await getRun(param(request, 'runs')));
});
