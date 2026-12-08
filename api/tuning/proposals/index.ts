// POST /api/tuning/proposals {changes: {"section.key": value}, reason} - propose a change; opens a pull request (tuning.edit)
import { requireUser } from '../../../server/auth.js';
import { handle, json, readJson } from '../../../server/http.js';
import { propose } from '../../../server/tuning.js';

export const POST = handle(async (request) => {
  const actor = await requireUser(request, 'tuning.edit');
  return json(await propose(actor, await readJson(request)), 201);
});
