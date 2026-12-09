// POST /api/runs/:id/compare {file_id, sheet} - compare this costing with an uploaded manual costing (rnd.upload)
import { requireUser } from '../../../auth.js';
import { handle, json, param, readJson } from '../../../http.js';
import { startCompare } from '../../../workflow.js';

export const POST = handle(async (request) => {
  const actor = await requireUser(request, 'rnd.upload');
  return json({ run: await startCompare(actor, param(request, 'runs'), await readJson(request)) }, 201);
});
