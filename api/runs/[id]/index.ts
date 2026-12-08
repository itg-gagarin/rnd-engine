// GET /api/runs/:id - one run: status, summary, block reason, output files (products.view)
import { requireUser } from '../../../server/auth.js';
import { handle, json, param } from '../../../server/http.js';
import { getRun } from '../../../server/runs.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'products.view');
  return json(await getRun(param(request, 'runs')));
});
