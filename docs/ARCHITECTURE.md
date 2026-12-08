# Architecture: Integra MBF costing platform (draft for owner approval)
Written by Claude Code · 8 Dec 2026 · Status: **approved by the owner 8 Dec 2026; slices P1-P7 built** (not yet deployed: see section 2)

The platform puts screens and a database around the existing engine (`engine/`). The engine itself does not change: it stays a Python command-line program that is tuned through files, tested with `ladder.regress`, and run by GitHub Actions instead of on a person's computer.

## 1. The parts and where each one runs

```
 Browser (costing engineer, engine owner, R&D lead)
    │  React + TypeScript (Vite)  ── hosted on Vercel
    ▼
 Vercel Functions (TypeScript, folder api/)
    │  login + role check on every request, business rules, short requests only
    ├──────────────► Neon PostgreSQL (Singapore)
    │                  records: products, runs, files, resolutions, scores, rule versions, audit
    │                  files: DWG, parts file, R&D workbook, MBF and pictures (bytea, see section 4)
    │
    └── "start run" ─► GitHub Actions workflow  engine-run.yml   (workflow_dispatch, input = run id only)
                         ubuntu runner: LibreDWG (cached) + LibreOffice + Python engine
                         1. read the run's input files from Neon
                         2. python -m ladder.run_product ...
                         3. write status, run summary and output files back to Neon
                         (no drawing or price ever goes into the GitHub log or artifacts)
```

- **Why GitHub Actions for the engine:** one run takes 20-120 s and needs LibreOffice and LibreDWG; a Vercel Function cannot hold them and stops at its time limit. CLAUDE.md section 3 names GitHub Actions for long jobs, so no new vendor is needed (D-09).
- **Why the run id is the only thing sent to GitHub:** the workflow input and its log are visible to anyone who can see the repository. Confidential data moves only between Neon and the runner.
- **The screen waits by asking** for the run status every few seconds (`GET /api/runs/:id`). A run takes about 1-3 minutes including the runner start.

## 2. Prerequisites before the platform goes live (still open)
1. **The repository is private.** With a public repository, anyone can read the Actions logs, and the workflow would hold the database connection as a secret in a public project. Today `itg-gagarin/rnd-engine` is public (D-07). Until then, engine runs come from a poll worker on a computer, not GitHub Actions.
2. DX lead approves D-01 (Python engine) and is told about D-08 (platform hold lifted) and D-09 / D-10.
3. Google login (slice P1b) replaces the test login before real drawings are uploaded (Q1 answered: Google).

## 3. Data (Neon)
Every table has `id`, `created_at`, `updated_at` (UTC), `created_by`, `updated_by`, `deleted_at` (CLAUDE.md section 6). Structure changes only through migration files in `db/migrations/`.

| Table | What a row is | Key fields |
|---|---|---|
| `app_user` | a person who can log in | email (company login), name, role: `engineer` / `engine_owner` / `rnd_lead` / `viewer` |
| `product` | one product to cost | code (from the buyer / ITG master data, never invented), name, buyer, buyer_table, price_book, in_sample |
| `product_file` | one uploaded or generated file | product_id, run_id (for outputs), kind (`dwg`, `parts`, `views`, `resolutions`, `rnd_workbook`, `mbf`, `picture`, ...), file name, size, sha256, content (bytea) |
| `prediction` | scores written before R&D's sheet | product_id, identified / mat / size / part / price_pct, locked_at; cannot change once an R&D workbook exists |
| `run` | one engine run | product_id, status (`queued` / `running` / `blocked` / `done` / `failed`), stage reached, block reason, rulebook version + sha, settings version, summary (JSONB), started / finished, GitHub run link |
| (scores) | kept in the run's summary (JSONB) and its `score.json` output; `run.blind` says whether it was the blind test | - |
| `cause` (later) | why one line differs from R&D: today `python -m ladder.learn causes` on the downloaded files | - |
| (resolutions) | kept in the engine's own `resolutions.json` / `conv_resolutions.json` files, a new version per save (slice P4), so the engine and the platform read the same thing | - |
| `tuning_proposal` | a proposed settings change, its reason, and the pull request it opened (slice P7) | changes (JSONB), reason, status, pr_url, file_text |
| `standards_version` (later) | a frozen copy of the tunable files | kind (`settings`, `rulebook`, `buyer_table`, `price_book`, `house_rules`), name, version, content (JSONB), sha, approved_by, approved_at |
| `audit_log` | every change and approval | who, what, before, after, when |

No personal data beyond the users' work email and name.

## 4. Files in Neon: limits and how we stay inside them
- Neon free plan: **1 GB per project** [Medium confidence: from CLAUDE.md section 3; check the current Neon plan page]. A product with its DWG, parts file and one run's outputs (MBF, 3 pictures, DXF, reports) is roughly 2-8 MB (synthetic example: 1.3 MB of outputs; real DWGs are usually 0.5-5 MB). That is about **125-500 products** before the database is full.
- Rules to stay inside it: only the newest 3 runs per product keep their output files (older runs keep summary and score only); the conversion cache (`out/work`) is never stored; an admin screen shows the space used and warns at 70%.
- **Upload size:** a Vercel Function accepts a request body of about 4.5 MB [Medium confidence: Vercel documentation, needs live verification]. Files are uploaded in 4 MB pieces and joined in the database, so a 20 MB DWG still works.
- Moving files to a blob store later is a change to `product_file` only.

## 5. Tunable files: git stays the master copy
The engine reads `engine/standards/*.json`. On the platform, the engine owner edits settings and approves rule changes on a screen; each approval writes a new `standards_version` row **and** opens a pull request with the same file, so git history and the review rule (CLAUDE.md section 8) still apply. A run records which version it used. (Open question Q3: confirm this, or let the database be the master.)

## 6. Secrets (names only; values only in Vercel and GitHub settings)
| Name | Where | Used by |
|---|---|---|
| `DATABASE_URL` | Vercel, GitHub Actions | API, engine job (a separate database role with access to runs and files only) |
| `GITHUB_DISPATCH_TOKEN` | Vercel | API, to start the workflow (fine-grained token: this repository, Actions write only) |
| login secrets (depend on Q1) | Vercel | API |
| `ANTHROPIC_API_KEY` | GitHub Actions | engine reviser and later the reader assistant (slice P8; added later by the owner) |

## 7. Free-plan limits to design around
- **GitHub Actions:** private repositories on a free account get a monthly allowance of minutes [Medium confidence: about 2,000 minutes; check GitHub's billing page]. A run is about 2-4 minutes with LibreDWG cached and LibreOffice installed each time, i.e. roughly 500-1,000 runs a month.
- **Vercel functions:** keep every request short; no engine work runs there.
- **Neon:** 1 GB and limited compute hours; the database sleeps when idle, so the first request after a pause is slower.

## 8. What the platform cannot do yet
- **Stage 1 needs a parts file.** Today a person or a Claude Code session writes it from the drawing (`docs/engine/READER_GUIDE.md`). Until slice P8 (Claude drafts it, needs the API key), the platform asks for the parts file and views file as uploads.
- **Accuracy is unproven** (2 blind tests, about ±10 points). Every result screen shows "unvalidated: R&D signs off" until the decision gate in `docs/engine/RULEBOOK_AND_TEST_PROTOCOL.md` is passed.
