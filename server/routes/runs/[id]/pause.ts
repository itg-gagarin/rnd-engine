// POST /api/runs/:id/pause - pause a waiting or running costing (it stops after its current step) (runs.start)
import { requireUser } from '../../../auth.js';
import { handle, json, param } from '../../../http.js';
import { pauseRun } from '../../../runs.js';

export const POST = handle(async (request) => {
  const actor = await requireUser(request, 'runs.start');
  return json(await pauseRun(actor, param(request, 'runs')));
});
