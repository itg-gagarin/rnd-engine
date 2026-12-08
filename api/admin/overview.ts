// GET /api/admin/overview - database space, runs that need attention (admin.view)
import { overview } from '../../server/admin.js';
import { requireUser } from '../../server/auth.js';
import { handle, json } from '../../server/http.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'admin.view');
  return json(await overview());
});
