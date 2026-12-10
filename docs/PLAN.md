# Plan: Integra MBF costing engine
Written by Claude Code · Approved by: [owner] on [date]

## Slices (each one a user can try within a day or two)
| # | Slice | Screens | Tables / files | Done-when checks covered | Status |
|---|---|---|---|---|---|
| 1 | Engine v1.0: tunable settings file, one run command, regression check, learning with approval, Claude API wired, Starter Kit docs | none (command line) | `standards/engine_settings.json`, `rulebook_v*.json`, `learning/` | SPEC 5: all except the colleague run | built; runs end to end in the cloud workspace (T-07) - waiting for owner review |
| 2 | Colleague run: a second person sets up WSL from `HOW_TO_RUN.md` and runs NI1 and DR1 with their DWGs; saves full baselines (`ladder.regress --save`) | none | `products/*/baseline/` | SPEC 5: colleague run | planned |
| 3 | Claude API live check: `ladder.llm ping`, then `--llm` on DR1's open flags; review proposals; record cost per run | none | `llm_proposals.json` | reviser answers are reviewed, never silently applied | key entry ready (`ladder.setkey`, T-08); live ping not done: no key yet; needs D-02 approval |
| 4 | Blind holdout set: 8-10 products from R&D (DWG + MBF of the same revision, mixed buyers); 3 for development, the rest blind one at a time with predictions written first | none | `products/<name>/`, `learning/evidence.json` | decision gate: out-of-sample size >= 75% on known collections | planned (needs R&D samples) |
| 5 | (replaced by E3-E5, D-14) Reader assistant: Claude drafts the parts file and views file from the reader pack (notes, labels, dimensions, view pictures); a person reviews; the stage-4 gate checks it | none | `products/<name>/bom_reader_draft.json` | reader draft passes stage 4 with fewer than 5 written resolutions on 2 products | idea |
| 6 | (replaced by E4, D-14) R&D formula generator: 10-15 key numbers from the drawing + R&D's sheet formulas + buyer table -> parts list, verified by the redraw | none | `standards/templates/<product type>.json` | size score on the holdout set improves vs slice 4 | idea |
| 7 | Platform (Level 2): see the P slices below and `docs/ARCHITECTURE.md` | 8 screens | Neon tables in ARCHITECTURE section 3 | SPEC section 7 | hold lifted (D-08); **plan waiting for owner approval** |

## Platform slices (D-08; architecture in `docs/ARCHITECTURE.md`)
Plan approved by the owner on 8 Dec 2026 (answers to Q1-Q4 and the request to build). Each slice is its own branch and pull request with a Vercel preview link.

| # | Slice | Screens | Tables | Done-when (SPEC 7.5) | Status |
|---|---|---|---|---|---|
| P0 | Prerequisites: repository private; company login chosen (Q1); DX lead told about D-08 to D-13 | none | none | repository shows "Private"; Q1 answered | Q1 answered (Google, test login first); **repository still public** |
| P1 | Skeleton: Vite + React app, `api/health`, first migration, test login (D-11), role check, people and activity screens | Login, People, Activity | `app_user`, `audit_log` | P-01, P-02 | **built**, tests pass locally; waiting for the first Vercel preview |
| P1b | Google login (replaces the test login; needed before real drawings and before production) | Login | - | P-01 with Google | planned |
| P2 | Products and uploads: create a product, upload DWG / parts / views / resolutions in 3 MB pieces (checksum-verified), download, list and detail | Products, Product | `product`, `product_file`, `file_part` | P-03, P-04 | **built**, tests pass locally |
| P3 | Run the engine: "Start run" queues a run, a worker (GitHub Actions `engine-run.yml`, or `ladder.platform_worker --poll` on a computer) runs it and writes back status, summary and files; run screen shows stages, block reason, price, pictures, MBF download | Run | `run` | P-05, P-06 | **built**, tested locally with the poll worker; GitHub Actions path needs the private repository and the secrets (docs/platform/SETUP.md section 3) |
| P4 | Clear a block: acknowledge notes and pictures (rung 0); write resolutions for unexplained lines and sections (stage 4); rerun. Each save is a new version of the parts / resolutions file | Run (review panel) | none new (resolutions stay in the engine's JSON files) | P-07 | **built**, tested locally |
| P5 | Outputs and admin: MBF download, pictures, "unvalidated" banner (built with P3); old run outputs cleared after the newest 3 (worker); Admin screen with database space (warning at 70%), stuck and failed runs | Run, Admin | - | P-08, P-09 | **built**, tested locally |
| P6 | Blind test: prediction locked by the R&D workbook upload; the first scored run is the blind test, then the product is in-sample; scores beside the prediction; Blind tests log. Causes per line: still `python -m ladder.learn causes` (not on screen yet) | Product, Run, Blind tests | `prediction` (+ `run.blind`, `product.rnd_sheet`); scores stay in the run summary | P-10 | **built**, tested locally (causes screen not built) |
| P7 | Tuning: edit engine settings within their safe ranges; each proposal opens a pull request (or is saved for download without GitHub). Regression result and rule-tier approvals stay on the command line for now (`ladder.regress`, `ladder.learn`) | Tuning | `tuning_proposal` | P-11 | **built** (settings only), tested locally with a fake GitHub |
| P8 | (replaced by E1-E5, D-14) Claude in the platform: reviser answers on the run screen; then Claude drafts the parts file from the drawing (slice 5) | Run | - | P-12 | later: needs the API key and D-02 |

## Risks and free-plan limits
- The engine needs LibreOffice and LibreDWG and runs for 20-120 s per product: it cannot run as a Vercel Function. Today it runs on the builder's computer (WSL); later as a GitHub Actions job or a small server (decision needed before slice 7).
- LibreDWG can drop entities or truncate long text on some DWGs; the engine reads the DXF as a second source and blocks on unread notes, but a person should open the DWG in CAD when a block looks wrong.
- Claude API cost per run is not yet measured (slice 3).
- Two blind tests so far (NI1, DR1): every accuracy figure is roughly ±10 points until the holdout set is run.

## Target engine slices (D-14, proposed 9 Dec 2026; architecture in `docs/ARCHITECTURE.md` section 9)
Approved 9 Dec 2026 and built the same day. What remains is input, not code: the API key, the DX lead's decision on drawing content, R&D's holdout products and construction formulas.

| # | Slice | What a user can try | Needs | Status |
|---|---|---|---|---|
| E1 | LLM gateway: answer cache in Neon, frozen prompt prefix with cache breakpoint, schema check, token cap per run (run blocked with reason), `llm_call` usage log, cost per run on the Admin and Run screens | today's reviser (`--llm`) through the gateway; "Run again" does not pay twice | owner approval of D-14/D-15; the API key only for a live check | **built, tested with a fake Claude (live check needs the key)** |
| E2 | Holdout and merge gate: development / sealed split, worker runs `ladder.regress` on the development set from Neon (Batch API for model steps), gate result on the pull request | a tuning pull request shows "score holds / falls" and cost per run | R&D's 8-10 holdout products; private repository; gate thresholds approved | **built; needs R&D's 8-10 holdout products and the private repository** |
| E3 | Step 2: read notes and embedded pictures once with vision; facts cached by file hash and shown for acknowledgement | the review panel pre-fills what each note says | E1; API key; D-02 amendment | **built; off until the DX lead approves the D-02 amendment** |
| E4 | Steps 3-4 for nightstands: 10-15 key numbers from the drawing + collection standard -> parts from R&D's formulas | a nightstand without a hand-written parts file | R&D formulas and collection standards; E2 to measure | **built; nightstand template is a draft (carcass formulas from R&D)** |
| E5 | Step 6: only the step-5 exceptions, with crops, go to Claude; answers become proposals on the run page | fewer, targeted questions per run | E1, E3, E4 | **built; off until the D-02 amendment** |
| E6 | Cost trial: Claude Opus 5.5 at lower effort, then Claude Haiku 5.5, for simple flags, kept only if the development set shows no drop | lower cost per run | E1, E2 | **built (`ladder.holdout compare`); needs the key and the holdout set** |

## Multi-agent slices (D-20; approved by the owner 9 Dec 2026; architecture in `docs/ARCHITECTURE.md` section 10)
| # | Slice | What a user can try | Needs | Status |
|---|---|---|---|---|
| M0 | Claude key: GitHub secret + `claude-check` workflow; `agent-trial` workflow (cost and score, synthetic product) | Actions > claude-check shows "ok"; Actions > agent-trial shows tokens, USD and score | owner adds the secret | **built**; waiting for the secret |
| M1 | Step 1 `entities.json`: texts, dimension values, drawn groups per sheet, sheet pictures | the run's files include entities.json and the sheet pictures | none | **built**, tested on the synthetic DWG |
| M2 | Step 2 reader agents per sheet with citation check -> `facts.json` | facts with the drawing text each quotes | M1, D-02 amendment | **built**, tested with a scripted Claude |
| M3 | Step 3 planner with dimension / extent check -> `plan.json`; views computed in code | size and key numbers, each tied to the drawing | M1, D-02 amendment | **built**, tested with a scripted Claude |
| M4 | Step 4 drafter (patterns from known products) + step 5 resolve loop with geometry gate (2 rounds, leftovers -> questions) | a breakdown and a costing from a DWG alone; each kept change shows its before / after check | D-02 amendment | **built**, tested with a scripted Claude (22 -> 2 unexplained, 2 kept, 8 undone) |
| M5 | Studio: DWG alone with "Use Claude"; six-step flow; draft banner with Accept; questions for R&D; Claude spend per step; Admin spend since the start and per step | drop one DWG and press Start | M1-M4 | **built**, API tests pass |
| M6 | Drafter accuracy without new information (D-25..D-27): costing sizes with the rulebook's spares (drafter-7), measure step (off), cost cap no longer blocks costing | live trial: costing size within 5 mm of the hand-written file | live trials on the synthetic product | **in progress**: sizes 20/39 -> 31/37 parts; price not yet measured (trial 3 hit the token cap before costing; fixed by D-27) |
| M7 | Accuracy tracker and comparison download (owner, 10 Dec 2026) | dashboard chart and table of vs drawing and vs R&D over time; Download Excel on a comparison | existing run summaries | **done** (A-07), on production |

## Platform risks
- The repository is public today (D-07): the engine job cannot run safely in GitHub Actions until it is private.
- Without slice P8, someone still writes the parts file outside the platform; the platform speeds up review and costing, not the reading of the drawing.
- Neon 1 GB holds about 125-500 products with files; GitHub Actions minutes cap the runs per month (ARCHITECTURE section 7).
- Accuracy is still unproven; screens must not present results as validated.

## Questions for the owner
- Who reviews pull requests for this repository?
- Approve slices 2 and 3 now, and ask R&D for the slice 4 samples?
