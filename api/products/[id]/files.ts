// POST /api/products/:id/files {kind, file_name, size_bytes, sha256, content_type} - announce an upload (products.edit;
// an R&D workbook needs rnd.upload). Answers with the file id, the piece size and the number of pieces to send.
import { requireUser } from '../../../server/auth.js';
import { startUpload } from '../../../server/files.js';
import { HttpError, handle, json, param, readJson } from '../../../server/http.js';
import { can } from '../../../server/roles.js';

export const POST = handle(async (request) => {
  const actor = await requireUser(request, 'products.edit');
  const body = await readJson(request);
  if (body.kind === 'rnd_workbook' && !can(actor.role, 'rnd.upload')) throw new HttpError(403, 'Only the R&D lead or an admin can upload an R&D workbook.');
  return json({ file: await startUpload(actor, param(request, 'products'), body) }, 201);
});
