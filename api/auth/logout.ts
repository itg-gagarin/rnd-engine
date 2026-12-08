// POST /api/auth/logout - forget the session cookie.
import { handle, json } from '../../server/http.js';
import { clearCookie } from '../../server/session.js';

export const POST = handle(async (request) => json({ ok: true }, 200, { 'set-cookie': clearCookie(request) }));
