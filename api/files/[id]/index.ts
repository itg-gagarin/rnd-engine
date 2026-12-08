// GET    /api/files/:id - the file's details (products.view)
// DELETE /api/files/:id - delete the file: its record stays, its content is cleared (products.edit, D-12)
import { requireUser } from '../../../server/auth.js';
import { deleteFile, getFile } from '../../../server/files.js';
import { HttpError, handle, json, param } from '../../../server/http.js';
import { can } from '../../../server/roles.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'products.view');
  return json({ file: await getFile(param(request, 'files')) });
});

export const DELETE = handle(async (request) => {
  const actor = await requireUser(request, 'products.edit');
  const id = param(request, 'files');
  if ((await getFile(id)).kind === 'rnd_workbook' && !can(actor.role, 'rnd.upload')) throw new HttpError(403, 'Only the R&D lead or an admin can delete an R&D workbook.');
  return json(await deleteFile(actor, id));
});
