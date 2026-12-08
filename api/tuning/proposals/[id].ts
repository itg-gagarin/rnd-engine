// GET /api/tuning/proposals/:id - the proposed engine_settings.json, as a download (tuning.edit)
import { requireUser } from '../../../server/auth.js';
import { handle, param } from '../../../server/http.js';
import { getProposalFile } from '../../../server/tuning.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'tuning.edit');
  const text = await getProposalFile(param(request, 'proposals'));
  return new Response(text, { headers: { 'content-type': 'application/json', 'content-disposition': 'attachment; filename="engine_settings.json"', 'cache-control': 'no-store' } });
});
