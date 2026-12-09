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

## 3. Engine runs (slice P3)
The "Start run" button queues a run. Something must then run the engine:

**A. GitHub Actions (the plan, D-09). Only with a PRIVATE repository** (the run log and the database secret live there).
1. GitHub > the repository > Settings > Secrets and variables > Actions > New secret `ENGINE_DATABASE_URL` = the Neon connection string for the same branch the preview uses. Better: a separate Neon role that can only read products and files and write runs and files.
2. Make a fine-grained GitHub token: only this repository, permission "Actions: Read and write", nothing else.
3. Vercel > Environment Variables: `GITHUB_DISPATCH_TOKEN` = that token, `GITHUB_REPOSITORY` = `owner/repo`, `ENGINE_WORKFLOW_REF` = the branch whose `.github/workflows/engine-run.yml` should run (normally `main`).
4. The first run builds the DWG reader (about 8 minutes) and caches it; later runs take about 2-4 minutes.

**B. A computer as the worker** (local development, or if GitHub is not set up): from `engine/`, with `DATABASE_URL` in `.env`:
```
python -m ladder.platform_worker --poll
```
It takes queued runs one by one until you stop it (Ctrl+C). Needs the engine set up (`engine/setup_ubuntu.sh`) and `pip install -r requirements.txt`.

Either way the worker prints only the run number and status; the engine's messages are stored with the run (Run page > Engine messages).

## 3a. Claude and the holdout gate (D-14)
- `ANTHROPIC_API_KEY` as a GitHub Actions secret (not in Vercel): used by `engine-run.yml` for runs started with "Ask Claude", and by `holdout-gate.yml`. Without it those questions go to a person.
- `holdout-gate.yml` runs on every pull request that changes `engine/`, and on `main` after a merge (that run becomes the baseline). It needs `ENGINE_DATABASE_URL`; without it the job says so and stops.
- Steps that send drawing content stay off until the DX lead approves; then set `llm.send_drawing_content` to true on the Tuning screen.
- Full checklist: `docs/ARCHITECTURE.md` section 9.7.

## 3b. Tuning screen (slice P7)
Without GitHub connected, the Tuning screen saves a proposal and offers the new `engine_settings.json` to download; a person commits it on a branch and opens a pull request.
To let the screen open the pull request itself: make a second fine-grained GitHub token for this repository only, with **Contents: read and write** and **Pull requests: read and write**, and put it in Vercel as `GITHUB_TUNING_TOKEN` (with `GITHUB_REPOSITORY` and `ENGINE_WORKFLOW_REF` as for engine runs). It is kept apart from `GITHUB_DISPATCH_TOKEN` so each token can do as little as possible. The pull request still needs review, `python -m ladder.regress` and a merge before the engine uses the new values (D-13).

When someone changes the settings list in `engine/ladder/settings.py`, run `python tools/platform/export_settings_schema.py` from `engine/` and commit `server/engine_settings.schema.json` (a test fails until then).

**Production:** the test login refuses to work there on purpose. Production waits for Google login (plan slice P1b).

## 4. What runs where
| Part | Where | Folder |
|---|---|---|
| Screens | Vercel (static files) | `web/` |
| API | Vercel Functions (Node.js, TypeScript) | `api/` (one file per address), `server/` (shared rules) |
| Database structure | Neon, changed only by migration files | `db/migrations/` |
| Engine | GitHub Actions `engine-run.yml`, or `python -m ladder.platform_worker --poll` on a computer | `engine/` (`ladder/platform_worker.py`) |
| Automatic checks | GitHub Actions on every push | `.github/workflows/ci.yml` |

## 5. To check on the first preview link
The API functions use the Web-standard style (`export const GET = ...` returning a `Response`). Vercel documents this for Node.js functions, but it has not been tried on this project's preview yet. If `/api/health` answers 404 or 500 on the preview, tell Claude Code which one.
