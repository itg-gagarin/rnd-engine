# Handoff: Integra MBF costing engine
Written: 9 Dec 2026 (evening) · Branch: claude/eloquent-heisenberg-qnqrce · Step: 4 (Build) → 5 (Test) · Slices: platform P1-P7, target engine E1-E6, studio (D-19), multi-agent run M0-M5 (D-20) built

## Where we are
The owner's multi-agent design (D-20) is built and approved: drop a DWG alone and tick "Use Claude". Claude's reader agents, planner and drafter produce a draft breakdown, and the resolve loop fixes it against the drawing. The engine then costs it, and a person accepts the draft. Every Claude answer is checked in code first. Everything is tested with a scripted Claude only: **no real Claude call has been made yet**. The owner has the key; it has to go into the GitHub secret `ANTHROPIC_API_KEY`, never chat. Estimated cost is 0.34-0.80 USD per run on the synthetic nightstand.

## Latest (9 Dec, late night): design pass 2
- Agent-flow progress (loader card + vertical stepper with status words while running; dot stepper when finished), drawing hover/isolate/zoom, collapsible sections, split-screen login, "Token usage", page headers; worker always on (cron every 30 min, Neon compute stays awake: watch the free-plan allowance). All 84 API tests pass; screenshots of every page taken locally.
- Open: the drafter's accuracy (live trial: price -43 %) is the next real work; the owner's reference designs came as pictures (Dribbble pages are blocked from the cloud session).

## Earlier (9 Dec, night): working showcase on production
- Production https://rnd-engine.vercel.app is the demo (D-23): same Neon database as previews, test login, no Vercel login needed. Worker: `engine-poller.yml` (secret `ENGINE_DATABASE_URL` set by the owner), weekdays 08:00-19:45 WIB or Run workflow by hand.
- D-24 built and tested (84 API tests, engine tests, a browser run locally: upload -> cost -> edit + recost -> compare -> standards upload): live steps, Run again, DWG redraw, editable parts, Compare, Standards (uploads replace repository files at run time), Claude usage page, expandable sidebar; forecast / holdout / key-number forms removed.
- Not checked from here: the production site itself (this session's network cannot open it); the owner tests it.

## Earlier (9 Dec, evening, showcase)
- Live trial with the real key: reading and planning work; the drafted breakdown does NOT (part score 0.41, price -43 % vs R&D; hand-written file 0.93, -6.5 %); 1.48 USD and 6.5 min per run. Details: docs/TEST.md A-04, ARCHITECTURE 10.2.
- Fixed from the live runs: the drafter's schema was too large for structured outputs (now JSON by instruction, checked in code); optional part fields no longer reject an answer.
- Hosted worker without a dispatch token: `engine-poller.yml` (D-21); waits for the GitHub secret `ENGINE_DATABASE_URL`. The synthetic test drawing may go to Claude on the platform; buyer drawings may not (D-21).
- New look (D-22): icon sidebar, greeting header with search, shadcn/ui cards on Tailwind v4, light sage theme. Preview: rnd-engine-gw75ws58b-gagarin.vercel.app.
- Next: owner adds `ENGINE_DATABASE_URL` (hosted Neon, unpooled), then Actions > engine-poller > Run workflow (or wait for the schedule); improve the drafter against the trial (it misses and mis-sizes parts the geometry gate does not catch).

## Done this session (9 Dec, later)
- Step 1 `engine/ladder/entities.py` collects texts, dimensions and drawn groups per sheet, plus sheet pictures. On the synthetic DWG it finds exactly the 4 views at the hand-written origins.
- `engine/ladder/agents.py`:
  - Readers: one per sheet, in parallel; a fact whose quote is not on the drawing is dropped.
  - Planner: each number must equal a dimension or a measured outline; view origins are computed in code.
  - Drafter: patterns come from OTHER known products only (`standards/drafter_examples.json`); the answer is streamed, up to 64k tokens.
  - Resolve loop: a change is kept only when the redraw improves and nothing new is unexplained; 2 rounds.
- Prompts `engine/standards/prompts/{reader,planner,drafter,resolver}.json`. Settings `llm.agents` and `llm.resolve_rounds`.
- Gateway: streaming for long answers, tokens and USD per step (`by_stage`), safe for parallel calls.
- `run_product`:
  - a draft is costed with leftover items as flags; a person's own parts file still blocks at stage 4;
  - a clear block when drawing content is off.
- Fixed: a buyer layout habit with a missing layout number crashed the cost stage (`rnd_layout.apply`).
- Platform:
  - a drawing alone with Claude starts a full run;
  - `POST /api/runs/:id/accept-draft`;
  - studio: six-step flow, "Claude draft" banner with Accept, questions for R&D, Claude spend per step;
  - Admin: spend since the start and per step.
- Workflows: `claude-check.yml` (one-call key check) and `agent-trial.yml` (cost and score trial on the synthetic product, estimate or live).
- Tests: 79 API, 64 engine (scripted Claude, real LibreDWG/LibreOffice); check-all OK; regression 0 differences.
- Preview: rnd-engine-ei88i5j50-gagarin.vercel.app (Vercel login first).

## Not finished
- **No live Claude call yet.** The trial's real numbers (tokens, USD, minutes, draft score) are pending the GitHub secret.
- Hosted studio runs stay queued: there is no worker for the hosted database. This needs the private repository, the `ENGINE_DATABASE_URL` secret, and `GITHUB_DISPATCH_TOKEN`, `GITHUB_REPOSITORY` and `ENGINE_WORKFLOW_REF` in Vercel.
- On the platform `llm.send_drawing_content` stays false (DX lead), so a hosted DWG-only run stops with that reason.
- Not built yet: Google login (P1b), and `main` as the publishing branch.

## Next steps (in order)
1. Owner: add the GitHub secret `ANTHROPIC_API_KEY` (Settings > Secrets and variables > Actions), run Actions > `claude-check`, then Actions > `agent-trial` (mode live, variant both). Read the job summary: USD per step, minutes, draft score against the hand-written file.
2. Claude Code: from the trial artifact, compare the drafted parts with the hand-written file, tune the prompts if needed (through the holdout gate), and set `llm.budget_usd_per_run` from the measured cost.
3. DX lead: D-02 (Anthropic as a vendor) and its amendment (drawing content). If approved, set `llm.send_drawing_content` = true on the Tuning screen.
4. Owner: make the repository private and connect the hosted worker (step list in "Not finished").
5. R&D: the 8-10 holdout products, to measure the agents on real drawings (the synthetic drawing is a best case).

## Decisions made
- D-20 approved, with the owner's choices:
  - step 4 drafts from the engine's own known parts files (no R&D formulas);
  - Neon for spend, no Langfuse;
  - resolve changes are kept by the geometry gate, and the whole result is a draft a person accepts;
  - drafts are costed even with leftover items.

## Open questions for the owner
- Budget per run in USD (after the live trial).
- Owner and reviewer names; create `main`?

## Watch out
- The repository is still public. The Claude key is safe as a secret: no workflow runs fork pull requests with secrets, and the trial sends only the synthetic drawing. Don't add `ENGINE_DATABASE_URL` until the repository is private.
- The synthetic drawing was drawn FROM a parts list, so trial scores overstate real-drawing accuracy.
- The drafter's answer can be long: max 64k tokens, streamed. Watch for `invalid: cut off` in the spend table.
- Prices in `engine/standards/llm_prices.json` date from 3 Nov 2026; check the live pricing page.

## Uncommitted work
- none

## Links
- Preview: https://rnd-engine-gw75ws58b-gagarin.vercel.app · Pull request: none (branch above)
- Trial workflow: GitHub > Actions > agent-trial
