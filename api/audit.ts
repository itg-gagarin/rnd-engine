// GET /api/audit?limit=100 - the newest audit entries with who did them (audit.view)
import { requireUser } from '../server/auth.js';
import { db } from '../server/db.js';
import { handle, json } from '../server/http.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'audit.view');
  const limit = Math.min(Math.max(Number(new URL(request.url).searchParams.get('limit')) || 100, 1), 500);
  const r = await db().query(
    `SELECT a.id::int, a.action, a.entity, a.entity_id::int, a.before, a.after, a.created_at, u.name AS actor_name, u.email AS actor_email
       FROM audit_log a LEFT JOIN app_user u ON u.id = a.created_by
      WHERE a.deleted_at IS NULL ORDER BY a.id DESC LIMIT $1`, [limit]);
  return json({ entries: r.rows });
});
