// PUT /api/runs/:id/draft {parts, hardware, factors, finishing} - keep the edits typed on the Costing page without costing again (products.edit)
import { requireUser } from '../../../auth.js';
import { handle, json, param, readJson } from '../../../http.js';
import { saveDraft } from '../../../workflow.js';

export const PUT = handle(async (request) => {
  const actor = await requireUser(request, 'products.edit');
  return json({ draft: await saveDraft(actor, param(request, 'runs'), await readJson(request)) });
});
