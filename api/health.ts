// GET /api/health - is the API up, and can it reach the database? (no login needed; shows no data)
import { db } from '../server/db.js';
import { handle, json } from '../server/http.js';

export const GET = handle(async () => {
  let database = false;
  try { await db().query('SELECT 1'); database = true; } catch (e) { console.error('health: database not reachable', (e as Error).message); }
  return json({ ok: database, database, service: 'integra-mbf-platform' }, database ? 200 : 503);
});
