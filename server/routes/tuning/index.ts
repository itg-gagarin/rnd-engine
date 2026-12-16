// GET /api/tuning - every tunable setting with meaning, safe range and its live value, plus the history of saves (tuning.edit)
// PUT /api/tuning {changes: {"section.key": value}, reason?} - save the changed values now (S4); the regression check follows (tuning.edit)
import { requireUser } from '../../auth.js';
import { handle, json, readJson } from '../../http.js';
import { SCHEMA, currentSettings, listProposals, saveSettings } from '../../tuning.js';
import { RULES_CATALOG } from '../../rules_catalog.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'tuning.edit');
  const cur = await currentSettings();
  return json({ schema: SCHEMA, values: cur.values, source: cur.source, proposals: await listProposals(), rules: RULES_CATALOG });
});

export const PUT = handle(async (request) => {
  const actor = await requireUser(request, 'tuning.edit');
  return json(await saveSettings(actor, await readJson(request)));
});
