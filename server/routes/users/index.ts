// GET  /api/users  - list active people (users.view)
// POST /api/users  {email, name, role} - add a person (users.manage)
import { requireUser } from '../../auth.js';
import { db } from '../../db.js';
import { handle, json, readJson } from '../../http.js';
import { ROLES, ROLE_LABEL } from '../../roles.js';
import { createUser, listUsers } from '../../users.js';

export const GET = handle(async (request) => {
  await requireUser(request, 'users.view');
  return json({ users: await listUsers(db()), roles: ROLES.map((r) => ({ value: r, label: ROLE_LABEL[r] })) });
});

export const POST = handle(async (request) => {
  const actor = await requireUser(request, 'users.manage');
  return json({ user: await createUser(actor, await readJson(request)) }, 201);
});
