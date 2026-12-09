// POST /api/studio/start {file_name} - create the product for a dropped drawing (products.edit). The screen then uploads
// the files and starts the run with the normal endpoints.
import { requireUser } from '../../auth.js';
import { handle, json, readJson } from '../../http.js';
import { startFromDrop } from '../../studio.js';

export const POST = handle(async (request) => {
  const actor = await requireUser(request, 'products.edit');
  return json({ product: await startFromDrop(actor, await readJson(request)) }, 201);
});
