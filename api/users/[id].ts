// PATCH  /api/users/:id  {name?, role?} - change a person's name or role (users.manage)
// DELETE /api/users/:id  - soft-delete a person; they can no longer log in (users.manage)
import { requireUser } from '../../server/auth.js';
import { handle, idFromPath, json, readJson } from '../../server/http.js';
import { deleteUser, updateUser } from '../../server/users.js';

export const PATCH = handle(async (request) => {
  const actor = await requireUser(request, 'users.manage');
  return json({ user: await updateUser(actor, idFromPath(request), await readJson(request)) });
});

export const DELETE = handle(async (request) => {
  const actor = await requireUser(request, 'users.manage');
  return json(await deleteUser(actor, idFromPath(request)));
});
