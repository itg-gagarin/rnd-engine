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
| `ANTHROPIC_API_KEY` | GitHub Actions (engine worker) | the LLM gateway, steps 2 and 6 of the target engine (section 9); added later by the owner |

## 7. Free-plan limits to design around
- **GitHub Actions:** private repositories on a free account get a monthly allowance of minutes [Medium confidence: about 2,000 minutes; check GitHub's billing page]. A run is about 2-4 minutes with LibreDWG cached and LibreOffice installed each time, i.e. roughly 500-1,000 runs a month.
- **Vercel functions:** keep every request short; no engine work runs there.
- **Neon:** 1 GB and limited compute hours; the database sleeps when idle, so the first request after a pause is slower.

## 8. What the platform cannot do yet
- **Stage 1 needs a parts file.** Today a person or a Claude Code session writes it from the drawing (`docs/engine/READER_GUIDE.md`), and the platform asks for it as an upload. The target engine (section 9) replaces this with steps 1-5.
- **Accuracy is unproven** (2 blind tests, about ±10 points). Every result screen shows "unvalidated: R&D signs off" until the decision gate in `docs/engine/RULEBOOK_AND_TEST_PROTOCOL.md` is passed.

## 9. Target engine architecture (D-14: approved 9 Dec 2026; built as slices E1-E6, not yet live: no API key, drawing content switched off)
Source: "Optimized costing engine architecture (proposal)", 9 Dec 2026, adjusted by Claude Code (section 9.5).
Idea: the engine does all measuring and checking in code and sends only the cases code cannot settle to Claude.
Every change to prompts, settings or the rulebook is accepted only if the holdout set shows the score holds and the cost per run stays in budget.
The platform around the engine (sections 1-8) stays as built.

```
 worker (GitHub Actions or poll worker; receives the run number only)
   1 Extract       DWG + DXF -> lines, dimensions, text                     code, 0 tokens   (exists: inventory, dtxt)
   2 Read notes    notes + embedded pictures, once, with vision              TOKENS, cached by file hash
   3 Key numbers   10-15 numbers from the drawing + collection standard     code, 0 tokens   (partly: rnd_layout habits)
   4 Generate      parts from R&D's parametric formulas                     code, 0 tokens   (NEW: formulas needed from R&D)
   5 Verify        redraw over the DWG -> missed / extra parts, size and count gaps
                                                                            code, 0 tokens   (exists: redraw, reconcile R1/R2/R6)
   6 Exceptions    only step-5 findings + small crops -> LLM gateway        TOKENS
   7 Cost          rules, MBF, LibreOffice recalculation, results to Neon   code, 0 tokens   (exists)
        │
        └── every model call: ladder/llm.py gateway ──► answer cache (Neon) ──► Claude API
                                                    └─► llm_call usage log (Neon) ──► Admin screen
```

Steps 1-5 replace the parts file a person writes today. Only steps 2 and 6 use tokens.

### 9.1 LLM gateway (`engine/ladder/gateway.py`, the only place that calls Claude)
Controls, in this order:
1. **Answer cache** in Neon. Key = sha256 of the input file(s) or crop + finding + prompt version + rulebook version + settings version + model + engine version. A hit means no call. Today "Run again" on a blocked product would pay for the same questions twice.
2. **Prompt caching.** The rulebook and standards form a frozen prefix with one cache breakpoint; the per-product question comes after it. On Claude Opus 5.5 a cache read costs $0.20 per million tokens against $4.00 standard input, i.e. 5% [Medium-High confidence: Claude API reference cached 2026-11-03; check the live pricing page before budgeting]. A 5-minute cache write costs 1.25x. The prefix must not contain dates or run ids, or it never hits.
3. **Lower effort before a smaller model.** First measure Claude Opus 5.5 at `low` effort on simple flags against the holdout. Move to Claude Haiku 5.5 only if that is not enough and a holdout run shows no score drop (each model has its own cache, so splitting models loses cache hits).
4. **JSON schema check** on every reply (today's `validate()`, extended to step-2 facts and step-6 answers). Unsafe or malformed answers are rejected and saved for review; locked drawing sizes are never changed.
5. **Token cap per run** (setting `llm.max_tokens_per_run`). Above the cap the run stops as **blocked** with the reason "token budget reached" and the questions go to a person.

Live runs use the standard API. Regression runs use the **Batch API**: 50% off every token, cache reads and writes included, so the discounts stack [same source]. A batch can take up to 24 hours, so the merge gate can take hours, not minutes.

**Usage log:** table `llm_call` (run, stage, prompt version, model, input / cached / output tokens, cost, cache hit, duration). It stores no prompt or reply text, so drawings and prices stay out of it. The Admin screen shows cost per run and per stage. Langfuse (proposal) stays an option for later; it is a new outside service and needs the DX lead's approval (D-15).

### 9.2 Evaluation loop (what raises accuracy; the gateway only lowers cost)
1. **Two sets from R&D's 8-10 holdout products** (same revision of DWG and MBF, mixed buyers):
   - **development set** (about 6): runs on every pull request that changes prompts, settings or the rulebook;
   - **sealed test set** (at least 3, or every product that arrives later): run only at milestones and for the decision gate (out-of-sample size >= 75% on known collections). Never used to accept or reject a single change.
2. **Merge gate** (thresholds to be approved by the owner): the development set's mean part score and mean size score do not fall by more than 2 points; no single product falls by more than 5 points; the median cost per run stays within budget.
3. **Where it runs:** a worker reads the holdout inputs from Neon, because drawings and R&D sheets never go into GitHub. It needs the private repository and the database secret, like engine runs (D-07, D-09).
4. New runs use the merged values; each run records the prompt, rulebook and settings versions it used.

### 9.3 Risks and limits
- **No architecture guarantees accuracy.** Until the holdout set exists, this design lowers cost but cannot show an accuracy gain. Expected size accuracy about 75-85% on collections R&D has standardised, about 60-70% on a new collection without R&D's answers to the 5 build questions [Medium-Low confidence: 2 blind tests].
- **Step 5 matching is the hard part.** Drawings mix sections, hidden lines and view scales. If matching misses parts, the exceptions list is incomplete and the model never sees what it most needs. The existing reconcile (87-90% of lines explained on NI1) is the starting point, not a solved problem.
- **Steps 3-4 depend on R&D formulas** that do not exist yet; R&D sheets have also been older layouts than the drawing (DR1: 12 of 53 lines).
- **The answer cache can hide a fix** if its key misses a version; hence the full key in 9.1.
- **Sending drawing content to Anthropic** (step 2 notes and pictures, step 6 crops) changes D-02, which today promises that no drawing files or pictures are sent. Needs the owner's and DX lead's decision.

### 9.4 Prerequisites
R&D's 8-10 holdout products; DX lead approval of D-02 (with the amendment for drawing content); the API key; the private repository; R&D's parametric formulas and collection standards for steps 3-4 (start with nightstands).

### 9.5 What was adjusted from the proposal, and why
| Proposal | Adjusted to | Why |
|---|---|---|
| Holdout set, never used to tune, AND the merge gate for every change | Development set gates changes; sealed test set only at milestones | Using one set to accept every change makes it training data (the overfitting the rulebook re-test found) |
| "Score holds" | Numeric gate (2 / 5 points, cost budget), owner approves the numbers | With 8-10 products and about ±10 points of noise, an undefined gate passes or fails by chance |
| Langfuse for tokens and cost | `llm_call` table in Neon + Admin screen first; Langfuse later if needed (D-15) | No new vendor (CLAUDE.md section 10); same numbers |
| Cache key: file hash + finding + prompt, rulebook and settings versions | Adds model and engine version | A model or code change must not serve an old answer |
| Smaller model for simple flags | Lower effort on the same model first, then a smaller model | Each model has its own prompt cache; lower effort often holds quality |
| "Run stops and asks a person" at the token cap | Run ends as `blocked` with the reason, questions listed on the run page | Uses the existing block-and-review flow (slice P4) |
| Step 2 and 6 send notes, pictures and crops | Same, but only after D-02 is amended | D-02 says no drawing content is sent today |
| Regression on every PR via `ladder.regress` | Same, run by a worker that reads the holdout from Neon | Confidential inputs cannot be in GitHub |

### 9.6 What is built (9 Dec 2026)
| Step / part | Code | Status |
|---|---|---|
| Gateway (cache, prompt caching, schema, caps, fallback, batch, usage log) | `engine/ladder/gateway.py`; prompts `engine/standards/prompts/*.json`; prices `engine/standards/llm_prices.json`; tables `llm_answer`, `llm_call` (migration 006) | built, tested with a fake Claude |
| Step 2 notes and pictures | `engine/ladder/notes_reader.py` | built; suggestions in the review panel |
| Step 3 key numbers | Product page form, `key_numbers` file; Claude suggestion via `generate.suggest` | built |
| Step 4 parts from formulas | `engine/ladder/generate.py`, `engine/standards/templates/nightstand.json` | built; **template is a draft: carcass formulas missing (R&D)**, runs stop with the list |
| Step 5 verify | existing redraw / reconcile | unchanged |
| Step 6 exceptions with crops | `engine/ladder/exceptions.py` | built; suggestions in the review panel |
| Evaluation loop | `engine/ladder/holdout.py` (`run`, `compare`, `list`), `.github/workflows/holdout-gate.yml`, table `gate_run` | built; needs R&D's holdout products and the private repository |

### 9.7 Switching on the Claude API (when the key arrives)
1. **Key:** GitHub > Settings > Secrets > Actions: `ANTHROPIC_API_KEY` (used by `engine-run.yml` and `holdout-gate.yml`). On a computer: `python -m ladder.setkey` (hidden prompt, `.env`). Never in Vercel: the platform's API never calls Claude, only the engine worker does.
2. **Check:** `python -m ladder.llm ping` prints `"ok": true` and the model (`claude-opus-5-5`).
3. **What is sent without further approval:** the reviser's parts list and open flags (D-02 as approved). Steps 2, 3 and 6 send drawing content (notes, labels, crops) and stay off until the DX lead approves the D-02 amendment; then the engine owner sets `llm.send_drawing_content` to `true` on the Tuning screen (a pull request, so it is reviewed and gated).
4. **Cost controls before the first real run:** set `llm.budget_usd_per_run` (0 = no cap today) and `gate.max_cost_usd_per_run` on the Tuning screen. `llm.max_tokens_per_run` is 200,000 by default. Check `engine/standards/llm_prices.json` against the live pricing page.
5. **First live trial:** start one synthetic run with "Ask Claude" and compare the Claude card's tokens and cost with the estimate (frozen prefix about 7,700 tokens: about 0.03 USD uncached, 0.0015 USD from the prompt cache, per call on Claude Opus 5.5).
6. **Refusals:** server-side fallback (`fallbacks: "default"`, beta `server-side-fallback-2026-07-01`) re-runs a declined request on another model; if the whole chain declines, the question goes to a person. Switch off with `llm.use_fallbacks`.

## 10. Multi-agent run (D-20, approved by the owner 9 Dec 2026; built, tested with a scripted Claude; live trial waiting for the key in GitHub)
Input: the buyer DWG only (plus the files in `engine/standards/`). Six steps in the worker; Claude only in steps 2-5, always through the gateway (9.1); every Claude answer is checked by code before it is used. The result is a **draft**: the studio shows "Claude draft" and a person accepts it as the product's parts file.

| Step | What it does | Code | Check in code |
|---|---|---|---|
| 1 Extract (code) | texts, dimension values, drawn groups (views, details, title block, frames) per sheet; one picture per sheet with the group ids | `engine/ladder/entities.py` -> `work/entities.json`, `work/sheet_S*.png` | groups found by joining touching lines on a grid (the synthetic drawing gives exactly its 4 views) |
| 2 Reader agents | one per sheet, in parallel: facts from the notes, what each group shows | `agents.read_sheets`, prompt `reader.json` -> `facts.json` | a fact whose quote is not in the drawing text it names is dropped and listed |
| 3 Planner agent | views (group, axes, sign, plan cut height), W/D/H, 10-15 key numbers | `agents.plan`, prompt `planner.json` -> `plan.json` | each number must equal a dimension (0.5 mm) or a group's measured width / height (1 mm); W, D, H unchecked = blocked; view origins and boxes computed from the groups, not taken from Claude |
| 4 Drafter agent | the full parts breakdown (parts with net boxes, hardware, layout, carton, note acknowledgements) | `agents.draft`, prompt `drafter.json` (streamed, up to 64,000 tokens) -> `parts_draft.json` | patterns are the engine's known parts files of OTHER products (`standards/drafter_examples.json`; the product on the drawing is never its own pattern); boxes put in order; layout in the rulebook's shape |
| 5 Resolve loop | for each drawn item no part explains: add or change a part | `agents.resolve`, prompt `resolver.json` -> `resolve_log.json`, `parts_resolved.json` | each change is tried on a copy with stages 1-4; kept only when unexplained items fall and none are added, else undone; 2 rounds (`llm.resolve_rounds`); "not a part" answers become questions |
| 6 Cost (code) | rulebook, buyer table, price book, LibreOffice -> MBF | stage 5 of `run_product` | unchanged; a draft is costed with leftover items as flags |
| Web | drop a DWG, tick "Use Claude", Start; draft banner with "Accept as this product's parts file"; questions for R&D; Claude spend per step | `web/src/pages/StudioHome.tsx`, `Studio.tsx`; `POST /api/runs/:id/accept-draft` | accepting stores the draft as new versions of the parts and views files (audited) |
| Shared | Neon (`llm_call`: tokens and USD per call and step; Admin: last 30 days, since the start, per step), Anthropic API, GitHub | `server/admin.ts`, `server/runs.ts` | no prompt or answer text stored (D-15) |
| Offline evaluation | holdout and merge gate (9.2); cost and effectiveness trial on the synthetic product | `ladder.holdout`, `ladder.agent_trial`, `.github/workflows/agent-trial.yml` | the trial scores the draft against the synthetic R&D sheet beside the hand-written parts file |

### 10.1 Where the Claude API key goes
- **Hosted runs and the trial:** GitHub > repository Settings > Secrets and variables > Actions > New repository secret, name `ANTHROPIC_API_KEY`. Check it with Actions > `claude-check` > Run workflow (one short call; the log shows `"ok": true` and the model, never the key). Then Actions > `agent-trial` > Run workflow (mode live) for the cost and effectiveness trial.
- **A computer:** `python -m ladder.setkey` (hidden prompt, saved in the gitignored `.env`), then `python -m ladder.llm ping` and `python -m ladder.agent_trial --live`.
- **Not** in Vercel (the platform's API never calls Claude), the Tuning screen, any file in the repository, or chat.

### 10.2 Cost and result of the live trial (9 Dec 2026, synthetic nightstand, same-buyer patterns)
**1.48 USD and 6.5 minutes per run** (drafter 0.79, resolve loop 0.22, reviser 0.20, planner 0.16, readers 0.12), twice the scripted estimate. Reading and planning worked (facts quoted, size and views right). **The drafted breakdown did not: part score 0.41 and selling price -43 % against R&D, where the hand-written parts file scores 0.93 and -6.5 %.** The resolve loop kept no change: the redraw check found only 6 unexplained items although parts were missing or mis-sized, because overlapping boxes of other parts explain the same lines. So the geometry gate alone does not catch a wrong breakdown; the draft must not be used for prices until the holdout gate says otherwise.

### 10.3 Risks
- The synthetic drawing was drawn FROM a parts list: every part is a clean rectangle, so the trial is a best case. Real buyer drawings (hatching, hidden lines, dimensions, several sheets) will score lower and cost more (more lines, more resolve items).
- Steps 2-5 send drawing content; until the DX lead approves the D-02 amendment, `llm.send_drawing_content` stays false on the platform and a DWG-only run stops with that reason.
- The geometry gate checks that lines are explained, not that sizes match R&D: a kept change can still be wrong. Results stay "unvalidated" until the holdout gate (D-06) is passed.
- Header values a drawing does not show (packing set, price factors, veneer codes) come from the pattern product of the same buyer.

## 11. The crew (D-44, live 15 Dec 2026)
Sections 9 and 10 above stay as written (the gateway and the first multi-agent run). Since 15 Dec 2026 an AI costing runs the
crew: code measures the drawing's cut pieces, a tool-using builder agent writes the breakdown with a source for every size,
code checks the sources and the spend (2.40 USD cap). Step-by-step before / after, settings, cost and measured accuracy:
`docs/ARCHITECTURE_BEFORE_AFTER.md`. Measurements: `docs/APPROACH_90.md` sections 0c and 0d. Code: `engine/ladder/crew/`.
