// GET /api/standards - uploaded standards and master data (products.view); POST - upload one (standards.edit)
import { requireUser } from '../../auth.js';
import { handle, json, readJson } from '../../http.js';
import { listStandards, uploadStandard } from '../../standards.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'products.view');
  return json(await listStandards());
});

export const POST = handle(async (request) => {
  const actor = await requireUser(request, 'standards.edit');
  return json({ file: await uploadStandard(actor, await readJson(request)) }, 201);
});
