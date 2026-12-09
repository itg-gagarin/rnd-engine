// POST /api/files/:id/complete - all pieces sent: check the checksum (and the JSON shape) and make the file ready.
import { requireUser } from '../../../auth.js';
import { completeUpload } from '../../../files.js';
import { handle, json, param } from '../../../http.js';

export const POST = handle(async (request) => {
  const actor = await requireUser(request, 'products.edit');
  return json({ file: await completeUpload(actor, param(request, 'files')) });
});
