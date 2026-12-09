// GET /api/studio/recent - the newest costing of each product, for the studio home (products.view)
import { requireUser } from '../../auth.js';
import { handle, json } from '../../http.js';
import { recent } from '../../studio.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'products.view');
  return json({ costings: await recent() });
});
