// GET /api/standards/:id - download one upload (products.view); DELETE - stop using it (standards.edit)
import { requireUser } from '../../auth.js';
import { handle, json, param } from '../../http.js';
import { deleteStandard, getStandard } from '../../standards.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'products.view');
  return json(await getStandard(param(request, 'standards')));
});

export const DELETE = handle(async (request) => {
  const actor = await requireUser(request, 'standards.edit');
  return json(await deleteStandard(actor, param(request, 'standards')));
});
