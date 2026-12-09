// GET /api/usage - Claude tokens and USD per agent, per run and per day (usage.view)
import { requireUser } from '../auth.js';
import { handle, json } from '../http.js';
import { usage } from '../workflow.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'usage.view');
  return json(await usage());
});
