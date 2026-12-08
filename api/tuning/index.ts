// GET /api/tuning - every tunable setting with meaning, safe range and current value, plus earlier proposals (tuning.edit)
import { requireUser } from '../../server/auth.js';
import { handle, json } from '../../server/http.js';
import { SCHEMA, currentSettings, listProposals } from '../../server/tuning.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'tuning.edit');
  const cur = await currentSettings();
  return json({ schema: SCHEMA, values: cur.values, source: cur.source, proposals: await listProposals() });
});
