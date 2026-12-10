// GET /api/studio/accuracy - accuracy tracker: every costing's "vs drawing" and every comparison with R&D (products.view)
import { requireUser } from '../../auth.js';
import { handle, json } from '../../http.js';
import { accuracy } from '../../studio.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'products.view');
  return json(await accuracy());
});
