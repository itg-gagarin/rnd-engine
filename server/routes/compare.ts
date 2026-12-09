// GET /api/compare - every comparison of an engine costing with a manual costing, newest first (products.view)
import { requireUser } from '../auth.js';
import { handle, json } from '../http.js';
import { listCompares } from '../workflow.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'products.view');
  return json({ compares: await listCompares() });
});
