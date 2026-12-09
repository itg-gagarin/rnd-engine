// POST /api/auth/logout - forget the session cookie.
import { handle, json } from '../../http.js';
import { clearCookie } from '../../session.js';

export const POST = handle(async (request) => json({ ok: true }, 200, { 'set-cookie': clearCookie(request) }));
