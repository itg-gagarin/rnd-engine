// POST /api/runs/:id/recost {edits: [{id, T, W, L, qty, mat}]} - save a person's edits as a new parts file and cost it again (products.edit)
import { requireUser } from '../../../auth.js';
import { handle, json, param, readJson } from '../../../http.js';
import { recost } from '../../../workflow.js';

export const POST = handle(async (request) => {
  const actor = await requireUser(request, 'products.edit');
  return json({ run: await recost(actor, param(request, 'runs'), await readJson(request)) }, 201);
});
