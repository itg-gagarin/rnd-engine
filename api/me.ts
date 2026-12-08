// GET /api/me - who is logged in, their role, and what the screens may show them.
import { requireUser } from '../server/auth.js';
import { authMode } from '../server/config.js';
import { handle, json } from '../server/http.js';
import { PERMISSIONS, can, type Action } from '../server/roles.js';

export const GET = handle(async (request) => {
  const user = await requireUser(request);
  const permissions = (Object.keys(PERMISSIONS) as Action[]).filter((a) => can(user.role, a));
  return json({ user, permissions, authMode: authMode() });
});
