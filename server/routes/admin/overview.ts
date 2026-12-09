// GET /api/admin/overview - database space, runs that need attention (admin.view)
import { overview } from '../../admin.js';
import { requireUser } from '../../auth.js';
import { handle, json } from '../../http.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'admin.view');
  return json(await overview());
});
