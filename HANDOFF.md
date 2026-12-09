# Handoff: Integra MBF costing engine
Written: 8 Dec 2026 · Branch: claude/eloquent-heisenberg-qnqrce · Step: 4 (Build) → 5 (Test) · Slice: platform P1-P7 built, waiting for the first Vercel preview

## Where we are
The platform runs end to end on a development computer. People log in (test login), create products, upload the drawing and parts file, start an engine run, clear blocks on screen, download the MBF, run blind tests and propose tuning changes. Nothing is deployed yet: no Vercel preview link, and GitHub Actions has not run a real engine job (the repository is public; it must be private first).

## Done this session
- Engine v1.0 imported and running (LibreDWG + LibreOffice); synthetic run 88.08 USD, 0 formula errors; `ladder.setkey` for the Claude API key.
- Platform slices, each with tests and a browser run on synthetic data:
  - P1 test login, roles, people, activity log
  - P2 products, uploads/downloads in 3 MB pieces with checksums
  - P3 engine runs (queue, GitHub Actions workflow, Python worker, run page)
  - P4 clear a block on screen (acknowledge notes, write resolutions, rerun)
  - P5 admin screen (database space, stuck and failed runs)
  - P6 blind tests (prediction locked by the R&D upload, blind vs in-sample, test log)
  - P7 tuning screen (safe ranges, pull request per proposal)
- Checks: 61 API tests, 10 engine unit + 7 worker tests + 1 schema test; GitHub CI runs them on every push.
- Cloud workspace `rnd-engine` (personal) installs the DWG reader and Python packages for new sessions.

## Added 9 Dec 2026: target engine architecture (proposal)
- The owner's proposal (code does the measuring, Claude only for notes/pictures and exceptions, holdout-gated changes) is written into `docs/ARCHITECTURE.md` section 9 with adjustments (section 9.5), decisions D-14, D-15 and a D-02 amendment (all pending), and plan slices E1-E6. Nothing of it is built.

## Not finished
- No Vercel preview yet: the Vercel project and Neon branch are not connected (docs/platform/SETUP.md section 2).
- GitHub Actions engine runs and tuning pull requests are tested only with a poll worker and a fake GitHub.
- Google login (P1b) not built: the test login is refused in production.
- Not on screen yet: line-by-line cause coding (`ladder.learn causes`), regression results and rule-tier approvals (command line).
- Claude API: no key yet (owner: later); slice P8 waits for it.

## Next steps (in order)
0. Owner: approve or change D-14 / D-15 and the gate numbers (SPEC open questions); if approved, build slice E1 (LLM gateway; testable without the API key).
1. Owner: make the repository private (D-07); then connect Vercel + Neon `preview` branch and set the variables (SETUP.md sections 2-3).
2. Run `npm run db:migrate` and `npm run db:add-admin` against the Neon preview branch; open the preview, check `/api/health`, log in.
3. Add `ENGINE_DATABASE_URL` to GitHub secrets and the dispatch token to Vercel; start the synthetic product from the preview (check P-05 through GitHub Actions; the first run builds the DWG reader, about 8 minutes).
4. Build P1b (Google login) before any real buyer drawing is uploaded.
5. Later: API key (`python -m ladder.setkey` locally; GitHub secret for the worker), then P8.

## Decisions made
- D-07 public repository (builder's choice); D-08 platform hold lifted; D-09 engine in GitHub Actions; D-10 files in Neon; D-11 temporary test login; D-12 files kept until deleted, old run outputs cleared; D-13 git is the master copy for tuning (all in docs/DECISIONS.md).

## Open questions for the owner
- Owner and reviewer names (CLAUDE.md, README).
- Neon plan limit: CLAUDE.md says 1 GB, the current free plan may be smaller; set `DB_STORAGE_LIMIT_MB` to what the Neon dashboard shows.
- MBF columns D / E / F: as drawn or as cut?
- Pull requests: this work is on one branch; open one pull request for review, or split per slice?

## Watch out
- **The repository is public.** The engine workflow must not be connected (database secret, run logs) until it is private.
- Test login = one shared password: keep Vercel Deployment Protection on for previews; no real drawings until Google login.
- The worker's database role can read every file: use a separate Neon role for `ENGINE_DATABASE_URL` (SETUP.md).
- Vercel limits used in the design (4.5 MB per request, Web-style handlers) are from documentation, not yet tried on a preview.
- Accuracy still rests on 2 blind tests (about ±10 points); every result screen says "unvalidated".

## Uncommitted work
- none

## Links
- Preview: none yet · Pull request: none (branch `claude/eloquent-heisenberg-qnqrce`)
