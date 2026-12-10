// POST /api/runs/:id/resume - queue a paused costing again (runs.start)
import { requireUser } from '../../../auth.js';
import { handle, json, param } from '../../../http.js';
import { resumeRun } from '../../../runs.js';

export const POST = handle(async (request) => {
  const actor = await requireUser(request, 'runs.start');
  return json(await resumeRun(actor, param(request, 'runs')));
});
