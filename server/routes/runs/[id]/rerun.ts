// POST /api/runs/:id/rerun - start the run again with the product's current files and the same choices (runs.start)
import { requireUser } from '../../../auth.js';
import { handle, json, param } from '../../../http.js';
import { rerun } from '../../../workflow.js';

export const POST = handle(async (request) => {
  const actor = await requireUser(request, 'runs.start');
  return json({ run: await rerun(actor, param(request, 'runs')) }, 201);
});
