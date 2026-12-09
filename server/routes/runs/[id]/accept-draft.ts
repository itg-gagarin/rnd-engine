// POST /api/runs/:id/accept-draft - a person accepts a Claude draft (D-20): its parts and views files become the product's own (products.edit)
import { requireUser } from '../../../auth.js';
import { handle, json, param } from '../../../http.js';
import { acceptDraft } from '../../../studio.js';

export const POST = handle(async (request) => {
  const actor = await requireUser(request, 'products.edit');
  return json(await acceptDraft(actor, param(request, 'runs')));
});
