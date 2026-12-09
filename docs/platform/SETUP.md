# Platform setup (screens + API)
For the builder. Claude Code never connects to production and never sees secret values (CLAUDE.md section 5).

## 1. Run it on your computer (optional; developers)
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

## 2.0 Current setup (done 9 Dec 2026 by Claude Code through the Vercel and Neon APIs, owner's tokens)
- **Vercel:** team `gagarin`, project `rnd-engine` (linked to `itg-gagarin/rnd-engine`), functions in `sin1`, one function (`api/main.ts`). Deployment protection: Vercel login on every deployment.
- **Neon:** the team's Neon organisation is managed by Vercel, so the database was created through Vercel's Neon connection: store `integra-mbf` = Neon project `integra-mbf` (PostgreSQL 18, Singapore), connected to **Preview and Development only**. Production has no database.
- **Variables (Preview):** from the Neon connection `DATABASE_URL` (+ Neon's extras, unused); set by Claude Code `AUTH_MODE=dummy`, `SESSION_SECRET` (generated, sensitive, never displayed), `DB_STORAGE_LIMIT_MB=512`. At the owner's request also `DEV_LOGIN_PASSWORD` (generated, never displayed; the owner reads it in Vercel > Settings > Environment Variables with the eye icon, and can replace it there), `BOOTSTRAP_ADMIN_EMAIL` and `BOOTSTRAP_ADMIN_NAME` (first admin created on the preview build of 9 Dec 2026).
- **Production branch** is still the working branch (`main` does not exist yet), so every push also makes a production deployment (no database; test login refused). Previews are started through the API until `main` exists (decision D-18).

## 2. Neon and Vercel: a preview link, by clicks only (about 20 minutes)
Done by the account owner, in your own accounts (CLAUDE.md section 4). No terminal needed: the preview build creates the
tables and your first admin by itself (`scripts/vercel-build.ts`). Screen names below can differ slightly as Neon and Vercel
change their sites.

**A. Neon (database)**
1. Go to neon.tech and sign up with your ITG Google account (two-step login on).
2. Create a project: name `integra-mbf`, newest PostgreSQL version, region **AWS Asia Pacific (Singapore)**.
3. Open **Branches** > **Create branch**: name `preview`, from `main`. Previews only ever use this branch.
4. Open the `preview` branch > **Connect**. Choose **Pooled connection**, copy the connection string (starts with
   `postgresql://`, ends with `sslmode=require`). Keep the window open; paste it only into Vercel (step B5).
5. Note the storage your plan allows (Settings / Billing); you need it for `DB_STORAGE_LIMIT_MB`.

**B. Vercel (screens and API)**
1. Go to vercel.com and sign up **with GitHub**, using the account that holds `itg-gagarin/rnd-engine`.
2. **Add New** > **Project** > import `rnd-engine` (allow Vercel's GitHub app to see the repository if asked).
3. Leave framework, build and output as detected (they come from `vercel.json`). Do not deploy yet if the screen lets you
   add variables first; if it deploys at once, that first deployment is fine to ignore.
4. **Settings > Git > Production Branch**: type `main` and save. The repository has no `main` yet, so the working branch
   (`claude/eloquent-heisenberg-qnqrce`) deploys as a **preview**, never as production.
5. **Settings > Environment Variables**. Add each one with only **Preview** ticked:
   | Name | Value |
   |---|---|
   | `DATABASE_URL` | the Neon `preview` pooled connection string (A4) |
   | `SESSION_SECRET` | a random text of at least 32 characters (a password manager's generator is fine) |
   | `AUTH_MODE` | `dummy` |
   | `DEV_LOGIN_PASSWORD` | the shared test password, at least 12 characters; give it to testers in person |
   | `BOOTSTRAP_ADMIN_EMAIL` | your work email: the first admin, created on the first preview build |
   | `BOOTSTRAP_ADMIN_NAME` | your name |
   | `DB_STORAGE_LIMIT_MB` | your Neon plan's storage in MB (A5) |
6. **Settings > Deployment Protection**: keep **Vercel Authentication** on for previews (only people in your Vercel team can
   open them; the test login is a shared password, D-11).
7. **Deployments**: open the newest deployment of the working branch > **Redeploy** (or ask Claude Code to push a commit).
   In the build log you should see `applied 001_users_and_audit.sql` ... `006_...` and `first admin created`.
8. Open the preview link. Check `<preview link>/api/health` shows `"ok": true`, then log in with your email and the test password.

**What works on the preview, and what not yet**
- Everything on the screens: people, products, uploads, prediction, key numbers, tuning proposals (saved for download), admin.
- **Engine runs stay "Waiting for the engine"** until a worker takes them: GitHub Actions needs the private repository and the
  secrets (section 3), or someone runs `python -m ladder.platform_worker --poll` on a computer with `DATABASE_URL` set to the
  same Neon `preview` branch.
- **Production** (the `main` branch) is deliberately not set up: the test login refuses to work there until Google login (P1b).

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

When someone changes the settings list in `engine/ladder/settings.py`, run `python tools/platform/export_settings_schema.py` from `engine/` and commit `server/engine_settings.schema.ts` (a test fails until then).

**Production:** the test login refuses to work there on purpose. Production waits for Google login (plan slice P1b).

## 4. What runs where
| Part | Where | Folder |
|---|---|---|
| Screens | Vercel (static files) | `web/` |
| API | one Vercel Function (Node.js 22, TypeScript) routing every `/api/...` address | `api/main.ts`, `server/routes/` (one file per address), `server/routes.ts` (the table) |
| Database structure | Neon, changed only by migration files | `db/migrations/` |
| Engine | GitHub Actions `engine-run.yml`, or `python -m ladder.platform_worker --poll` on a computer | `engine/` (`ladder/platform_worker.py`) |
| Automatic checks | GitHub Actions on every push | `.github/workflows/ci.yml` |

## 5. To check on the first preview link
The API functions use the Web-standard style (`export const GET = ...` returning a `Response`). Vercel documents this for Node.js functions, but it has not been tried on this project's preview yet. If `/api/health` answers 404 or 500 on the preview, tell Claude Code which one.
