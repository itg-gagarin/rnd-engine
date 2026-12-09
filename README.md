# Integra MBF costing engine
Claude Code keeps this file current.

- **What it does (platform):** people log in, create products, upload the drawing and parts file, start an engine run, clear blocks on screen, download the MBF, run blind tests against R&D, and propose tuning changes. **Engine:** reads a buyer's DWG and a parts file, checks every part against the drawing, applies R&D's costing rules, and writes a recalculated Integra Material Breakdown Form (MBF) with the parts breakdown and the price. When R&D's costing exists, it scores itself against it.
- **Level:** 2 (screens, API, database, engine worker) · **Owner / reviewer:** [to confirm]
- **Hosted in the accounts of:** [builder's name] (GitHub repository only; no Vercel or Neon project yet)
- **Live at:** not deployed (preview links once the Vercel project is connected) · **Database:** Neon PostgreSQL for the platform (`db/migrations/`); the engine itself uses files in `engine/standards/` and `engine/products/`
- **How to run it on your computer:** Ubuntu or WSL2 Ubuntu on Windows. Run `engine/setup_ubuntu.sh` once, copy `.env.example` to `.env` and fill in `LIBREDWG_HOME`, put the Claude API key in with `python -m ladder.setkey` (hidden prompt, from `engine/`), then from `engine/`: `python -m ladder.run_product products/<name>/product.json`. Full steps: `docs/engine/HOW_TO_RUN.md`.
- **Tuning:** `docs/engine/TUNING.md` (thresholds in `engine/standards/engine_settings.json`, rule tiers, house rules, buyer tables, price books).
- **Scheduled jobs:** none
- **Secrets it needs:** see `.env.example` (names only)
- **Last session:** see `HANDOFF.md`

- **Platform (screens + API), slices P1-P7:** `npm ci`, fill `.env`, `npm run db:migrate`, `npm run db:add-admin -- you@company.com "Your Name"`, `npm run dev` (http://localhost:3000). Vercel and Neon steps: `docs/platform/SETUP.md`. Login is a temporary test login (D-11). Engine runs need a worker: GitHub Actions (`.github/workflows/engine-run.yml`, private repository only) or `python -m ladder.platform_worker --poll` from `engine/`.
- **Automatic checks:** `npm run typecheck`, `npm test`, and from `engine/`: `python -m unittest discover -s tests`. They also run on GitHub for every push (`.github/workflows/ci.yml`).

## Folders
| Folder | What |
|---|---|
| `web/` | the screens (React + TypeScript, Vite) |
| `api/main.ts` | the one Vercel Function that serves the whole API (Hobby plan: at most 12 functions per deployment) |
| `server/routes/` | the API handlers, one file per address; listed in `server/routes.ts` |
| `server/` | rules shared by the API: login, roles, people, audit log, database; the router |
| `db/migrations/` | database structure (SQL), applied with `npm run db:migrate` |
| `tests/` | API tests (`npm test`) |
| `scripts/` | local dev server, migrate, add an admin |
| `engine/ladder/` | the engine (Python) |
| `engine/standards/` | everything the team tunes: settings, rulebook versions, house rules, buyer and collection tables, price books, learning evidence |
| `engine/products/<name>/` | one folder per product: `product.json`, the reader's parts file, views, resolutions, baselines; DWG in `dwg/` (not committed) |
| `engine/templates/` | the MBF form (rev 30-10-26) |
| `engine/tools/` | DWG conversion (LibreDWG), recalculation (LibreOffice), research scripts |
| `docs/` | brief, spec, plan, decisions, test log |
| `docs/engine/` | how to run, tuning, reader guide, Claude API, rulebook and test protocol, drawing audit checklist, costing standard |
| `docs/reference/` | related decisions from earlier work (SG standard list audit) |
