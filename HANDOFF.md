# Handoff: Integra MBF costing engine
Written: 9 Dec 2026 · Branch: claude/eloquent-heisenberg-qnqrce · Step: 4 (Build) → 5 (Test) · Slices: platform P1-P7 and target engine E1-E6 built

## Where we are
The platform (login, products, uploads, engine runs, block clearing, blind tests, tuning, admin) and the target engine (D-14) are built and tested on synthetic data on a development computer. Claude is wired in through one gateway but has never been called for real: there is no API key yet, and drawing content stays off until the DX lead approves. Nothing is deployed (no Vercel preview).

## Done this session (9 Dec)
- Owner approved D-14 (code first, Claude only for notes/pictures and exceptions), D-15 (cost tracking in Neon), the D-02 amendment (owner side) and the gate numbers (D-16).
- E1 gateway `engine/ladder/gateway.py`: answer cache, cached rulebook prefix (~7,700 tokens), schema check, token/cost caps, fallback, batch mode, usage log. Prompts and prices are files in `engine/standards/`.
- E3 notes and pictures read once; E5 only unexplained drawing items with crops. Both are suggestions in the review panel.
- E2 holdout sets and merge gate (`ladder.holdout`, `holdout-gate.yml`, Blind tests page); E6 cost trial (`ladder.holdout compare`).
- E4 key numbers form + parametric generator; draft nightstand template stops with the list of R&D formulas still missing.
- Fixed: a passed but unmerged pull request no longer becomes the gate's reference.
- Tests: 70 API, 52 engine (incl. real engine runs); CI green on GitHub.

## Added 9 Dec 2026 (later): hosting and the Costing studio
- Hosted preview (Vercel team `gagarin`, project `rnd-engine`; Neon `integra-mbf` via Vercel, Singapore; Preview only), whole API in one function (Hobby limit). Admin: the owner; test password in Vercel env (eye icon).
- Costing studio is the home screen (D-19): drop DWG + parts/views files, named after the drawing, buyer detected from the file name; workbench with confidence per part, cost lines, interactive redraw, downloads (MBF, DXF, PNG). Latest preview: rnd-engine-3v6aiqfo5-gagarin.vercel.app.
- **Hosted runs do not run yet**: no worker for the hosted database (GitHub Actions needs the private repository + secrets + a dispatch token).

## Not finished
- No live Claude call yet (no key). Holdout gate and engine workflow never run on GitHub (need secrets and a private repository), so hosted studio runs stay queued.
- Vercel production branch is the working branch (`main` does not exist); previews are started through the Vercel API.
- Nightstand template: carcass formulas missing (R&D). Google login (P1b) not built.

## Next steps (in order)
1. Owner: make the repository private; then add GitHub secret `ENGINE_DATABASE_URL` (hosted Neon) and Vercel env `GITHUB_DISPATCH_TOKEN`, `GITHUB_REPOSITORY`, `ENGINE_WORKFLOW_REF` so hosted runs start. Decide whether to create `main`.
2. When the key arrives: follow `docs/ARCHITECTURE.md` section 9.7 (GitHub secret, `python -m ladder.llm ping`, set `llm.budget_usd_per_run`, one synthetic "Ask Claude" run, compare cost with the estimate).
3. DX lead: decide the D-02 amendment; if yes, set `llm.send_drawing_content` = true on the Tuning screen.
4. R&D: the 8-10 holdout products (mark them on the product pages: about 6 development, at least 3 sealed) and the nightstand construction formulas (the list from a generated run).
5. Build P1b (Google login) before real drawings.

## Decisions made
- D-14, D-15 approved; D-02 amendment approved by owner, DX lead pending; D-16 gate reference and numbers; D-17 prompts and templates are tunable files, template stays a draft until R&D gives formulas.

## Open questions for the owner
- Budget per run in USD (`llm.budget_usd_per_run`, `gate.max_cost_usd_per_run`; both 0 = not set).
- Owner and reviewer names; MBF columns D/E/F as drawn or as cut; one pull request or one per slice.

## Watch out
- **Repository is public** (D-07): do not add `ENGINE_DATABASE_URL` or `ANTHROPIC_API_KEY` secrets until it is private.
- Prices in `engine/standards/llm_prices.json` come from a reference cached 3 Nov 2026; check the live pricing page.
- Neon free-plan size may be below the 1 GB in CLAUDE.md; set `DB_STORAGE_LIMIT_MB`.
- Accuracy still rests on 2 blind tests; Claude's answers are suggestions and never clear a block.

## Uncommitted work
- none

## Links
- Preview: none · Pull request: none (branch above)
