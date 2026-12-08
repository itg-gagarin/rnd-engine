# Platform setup (screens + API)
For the builder. Claude Code never connects to production and never sees secret values (CLAUDE.md section 5).

## 1. Run it on your computer
Needs Node.js 22 and PostgreSQL 16 (or a Neon **branch**, never the production branch).
```
npm ci
cp .env.example .env          # fill DATABASE_URL, SESSION_SECRET, DEV_LOGIN_PASSWORD; AUTH_MODE=dummy
npm run db:migrate            # creates or updates the tables
npm run db:add-admin -- you@company.com "Your Name"
npm run dev                   # http://localhost:3000 (screens and API together)
```
Log in with your email and the `DEV_LOGIN_PASSWORD`.

Checks: `npm run typecheck`, `npm test` (needs `TEST_DATABASE_URL`, a database whose name ends in `_test`: the tests wipe it), `npm run build`.

## 2. Vercel (preview links)
1. Vercel: Add New > Project > import this GitHub repository. Framework "Vite" is read from `vercel.json`; build `npm run build`, output `dist`.
2. Neon: create the project in **Singapore**; create a branch `preview` for preview links.
3. Vercel > Settings > Environment Variables, for **Preview** (and Development):
   - `DATABASE_URL` = the `preview` branch's pooled connection string
   - `SESSION_SECRET` = `openssl rand -hex 32`
   - `AUTH_MODE` = `dummy`
   - `DEV_LOGIN_PASSWORD` = a long shared password, given to testers in person
4. On your computer, with `DATABASE_URL` pointing at the same Neon branch: `npm run db:migrate`, then `npm run db:add-admin -- ...`.
5. Keep Vercel's **Deployment Protection** on for previews, so only people logged in to your Vercel team can open them. This matters while the login is a shared password (D-11).
6. Open the preview link, check `/api/health` shows `"ok": true`, then log in.

**Production:** the test login refuses to work there on purpose. Production waits for Google login (plan slice P1b).

## 3. What runs where
| Part | Where | Folder |
|---|---|---|
| Screens | Vercel (static files) | `web/` |
| API | Vercel Functions (Node.js, TypeScript) | `api/` (one file per address), `server/` (shared rules) |
| Database structure | Neon, changed only by migration files | `db/migrations/` |
| Engine | GitHub Actions (from slice P3) | `engine/` |
| Automatic checks | GitHub Actions on every push | `.github/workflows/ci.yml` |

## 4. To check on the first preview link
The API functions use the Web-standard style (`export const GET = ...` returning a `Response`). Vercel documents this for Node.js functions, but it has not been tried on this project's preview yet. If `/api/health` answers 404 or 500 on the preview, tell Claude Code which one.
