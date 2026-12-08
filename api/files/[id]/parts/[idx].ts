// PUT /api/files/:id/parts/:idx - send one piece (raw bytes in the body) (products.edit)
// GET /api/files/:id/parts/:idx - read one piece back, for downloads (products.view)
import { requireUser } from '../../../../server/auth.js';
import { getFile, putPart, readPart } from '../../../../server/files.js';
import { HttpError, handle, json, param } from '../../../../server/http.js';
import { can } from '../../../../server/roles.js';

export const PUT = handle(async (request) => {
  const actor = await requireUser(request, 'products.edit');
  const bytes = Buffer.from(await request.arrayBuffer());
  return json(await putPart(actor, param(request, 'files'), param(request, 'parts'), bytes));
});

export const GET = handle(async (request) => {
  const user = await requireUser(request, 'products.view');
  const id = param(request, 'files');
  if ((await getFile(id)).kind === 'rnd_workbook' && !can(user.role, 'rnd.upload') && !can(user.role, 'tuning.edit')) {
    throw new HttpError(403, 'Your role does not allow opening R&D workbooks.');
  }
  const bytes = await readPart(id, param(request, 'parts'));
  return new Response(new Uint8Array(bytes), { headers: { 'content-type': 'application/octet-stream', 'cache-control': 'private, no-store' } });
});
