// GET /api/products/:id/prediction - the prediction, or null (products.view)
// PUT /api/products/:id/prediction {identified, mat, size, part, price_pct} - write it before R&D's sheet (products.edit)
import { requireUser } from '../../../server/auth.js';
import { db } from '../../../server/db.js';
import { handle, json, param, readJson } from '../../../server/http.js';
import { getPrediction, savePrediction } from '../../../server/prediction.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'products.view');
  return json({ prediction: await getPrediction(db(), param(request, 'products')) });
});

export const PUT = handle(async (request) => {
  const actor = await requireUser(request, 'products.edit');
  return json({ prediction: await savePrediction(actor, param(request, 'products'), await readJson(request)) });
});
