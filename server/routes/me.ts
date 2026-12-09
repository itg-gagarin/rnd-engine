// GET /api/me - who is logged in, their role, and what the screens may show them.
import { requireUser } from '../auth.js';
import { authMode } from '../config.js';
import { handle, json } from '../http.js';
import { PERMISSIONS, can, type Action } from '../roles.js';

export const GET = handle(async (request) => {
  const user = await requireUser(request);
  const permissions = (Object.keys(PERMISSIONS) as Action[]).filter((a) => can(user.role, a));
  return json({ user, permissions, authMode: authMode() });
});
