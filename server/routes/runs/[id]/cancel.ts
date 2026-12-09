// POST /api/runs/:id/cancel - stop waiting for a queued or running run (runs.start)
import { requireUser } from '../../../auth.js';
import { handle, json, param } from '../../../http.js';
import { cancelRun } from '../../../runs.js';

export const POST = handle(async (request) => {
  const actor = await requireUser(request, 'runs.start');
  return json(await cancelRun(actor, param(request, 'runs')));
});
