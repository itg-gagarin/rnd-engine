// POST /api/studio/preview {file_name} - the name and the buyer the studio would use for this drawing (products.view)
import { requireUser } from '../../auth.js';
import { handle, json, readJson } from '../../http.js';
import { preview } from '../../studio.js';

export const POST = handle(async (request) => {
  await requireUser(request, 'products.view');
  return json(await preview((await readJson(request)).file_name));
});
