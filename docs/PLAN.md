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

## Owner's requests of 16 Dec 2026 (proposed, waiting for the owner's approval)
Found first: NI2 against R&D's own costing came out about two-thirds low. Causes: 17 parts never reached the MBF (fixed, 1.19);
finishing costed 0 (the crew builder gives no finishing codes; the old drafter had the same gap until drafter-8, 10 Dec); hardware
costed 0 (the hardware lines carry no price: no price source holds hardware).

| Slice | What a user will see | Done when |
|---|---|---|
| S1 Finishing and hardware in AI costings (done 16 Dec, 1.20) | Every AI costing has finishing and priced hardware, or a clear question saying which is missing (never a silent 0) | builder-5 gives finishing codes and the rulebook's hardware; a costing with no finishing code or an unpriced hardware line is flagged; NI2 run 31 recosted offline; one live run |
| S2 Master data and pricing (done 16 Dec, 1.21) | "Standards" becomes "Master data": upload price lists (boards, solid wood, finishing, hardware), see what each one holds, choose the active one; set the IDR per USD rate and its month | the engine prices a costing from the active uploads; the rate used is shown on every costing |
| S3 One page per product (done 16 Dec, 1.22) | Drop a drawing -> the product page opens. Tabs: Dashboard (today's costing-studio summary), Costing (breakdown, redraw, MBF), Compare with R&D (upload R&D's sheet there), Runs and files. The separate Costing studio result page, the Compare list and the "Run the engine" box go; "Run again" stays | old links open the right tab; no page left that shows the same product twice |
| S4 Engine settings, one compact page (done 16 Dec, 1.23) | A settings page with its own side menu (General, AI agents, Reading the drawing, Costing, Pricing and FX), grouped and compact, saved as you change it | each save is checked, recorded (who, what, why) and followed by an automatic regression run whose result is shown |
| S5 Rules review and buyer tables (done 16 Dec, 1.24: the review and the switches; which rules go is the owner's choice) | A report per rule: how often it fired on every product with an R&D sheet and whether it moved sizes toward or away from R&D; the owner picks what goes. Buyer tables merge into one general R&D standard (numbers editable in Master data); the buyer-table choice disappears | regression before and after; each removed rule in docs/DECISIONS.md |

Rule conflicts to settle before S4 and S5 (CLAUDE.md "This app"):
- S4 (save as you change): today a settings change opens a pull request for review (D-03, and the rule "run check-all and regress
  before and after every change, record it"). Saving live needs an exception in docs/DECISIONS.md; proposed: the database holds
  the live settings, every save is validated and audited with a reason, a regression run follows automatically, and the file in
  the repository is updated by the worker. The owner (and the DX lead, if it counts as a process change) approves.
- S5 (remove rules / buyer tables): removing a rule is a tuning change, made by the owner from evidence, never automatically.
  The evidence is thin: four products with R&D sheets, three of them one buyer (BJS). A rule that looks useless on them may be
  needed for the next buyer, so S5 shows the evidence and the owner decides rule by rule.

## PDF reader for R&D working-drawing sets (owner approved F1-F5 on 18 Dec 2026: "f1 to f5 all"; built the same day, engine 1.42)
Status: F1-F5 built and tested (engine tests on a made-up PDF set, platform tests, worker test). The questions below are
answered by defaults until the owner decides: Q1 total per product (setting pdf.qty_is_total), Q2 finished size (pdf.size),
Q3 stone and fittings not costed, asked as a question, Q4 PDF gives the parts when both are dropped, Q5 only this form.
F6 (owner, 18 Dec 2026): a PDF that is a drawing (mock-up or buyer drawing) is made into a true-size drawing and costed like a DWG
(AI breakdown, redraw over it, proof, costing; D-68). Done when: every number on a dimension line of the two mock-ups becomes a
dimension at its value (done: 138 of 139 and 74 of 74, all 30 labels kept) and a platform run reaches the costing (owner's test).
Results on the first real set (local only, numbers not in this public repository): every one of the 36 component and
assembly sheets read exactly as written (checked by eye against the sheets), 81% of the distinct sizes agree with their
own dimension line, the rest are on parts drawn shortened to fit the sheet or with arrows outside, which are listed, not
flagged.
Why: R&D's own knock-down drawing sets (one sheet per component) cannot be read from the DWG (their views are Mechanical Desktop
objects), but a vector PDF plotted from AutoCAD carries every sheet as lines and text, and each title block states the component:
COMP. NAME, QTY / UNIT, MATERIAL, with the finished sizes in bold. Tested on the vanity (#01.194, local only): code read all 36
component sheets in seconds, no AI: 30 parts, 63 pieces, names, quantities and materials exactly as written (D-67).

| Slice | What a user will see | Done when |
|---|---|---|
| F1 PDF sheet reader (engine, code only) | nothing yet on screen; a parts file and a "PDF read" report (each part: page, name, qty, material, sizes, what was unclear) | the vanity PDF gives 30 parts / 63 pieces, every field as its title block, every size equal to the sheet's bold numbers; a sheet with missing fields, unclear sizes (not 2-3 distinct bold numbers), an unknown material or no text (scanned) is flagged, never guessed; tests on a synthetic PDF (no buyer data in the repo); regression 0 differences |
| F2 Costing from a PDF (engine) | a PDF alone runs to the MBF: parts from F1, then the same draft check, finishing, general rules and pricing as an AI draft; no AI call | the vanity PDF gives an MBF with a price and no formula errors; every part reaches the MBF; stone and fittings handled as Q3 says |
| F3 Drop a PDF on the platform | the drop screen takes a .pdf (alone, or with the .dwg); the Costing page lists the parts with "sheet N" as their source; the PDF pages show as pictures in the drawing pane | the vanity PDF dropped on the preview link costs with no AI spend; migration adds the file kind; tests pass |
| F4 Check the bold sizes against the drawn lines (later) | each part shows "drawn on sheet N" or a mismatch | each sheet's scale is worked out from its dimension texts; on the vanity every bold size is found as a drawn length or flagged |
| F5 R&D's PDF as the answer key (later) | on Compare with R&D, a PDF breakdown can be the reference instead of an Excel sheet | the vanity's buyer-drawing costing compared part by part with its PDF breakdown |

Order: F1, F2, F3 (usable end to end), then F4 and F5. Each slice: tests first without any API spend, regression before and after.

Risks and limits:
- It depends on R&D's title-block form (FR/IG/ITG/IN/RNDV/022: COMP. NAME, QTY / UNIT, MATERIAL, bold finished sizes). Another
  template needs adding; a sheet the reader cannot place is flagged.
- It reads R&D's own decisions: right for costing R&D's drawings, not a test of reading a buyer drawing.
- Bold sizes are taken as written until F4 checks them against the lines.
- Scanned PDFs (pictures only) cannot be read by code; they stop with a clear message.
- New library: pdfplumber (MIT, maintained; already used locally for the test). Real PDFs stay out of the public repository.

Questions for the owner (the answers go into docs/SPEC.md):
- Q1 Is QTY / UNIT on a component sheet the total for one product? (The first set read suggests yes: a door panel's quantity equals the number of doors.)
- Q2 When a sheet gives both a finished size and a premilling (cut) size (e.g. a door panel cut a few mm over and trimmed after assembly), which one is costed?
- Q3 Stone top, backsplash, sink and fittings: cost lines in the MBF (which block), or left out with a note?
- Q4 Proposed default: when a DWG and a PDF are dropped together, the parts come from the PDF and the DWG gives the drawing pictures.
- Q5 Is the title-block form above the same on every R&D drawing set, or are there others to support?

## Questions for the owner
- Who reviews pull requests for this repository?
- Approve slices 2 and 3 now, and ask R&D for the slice 4 samples?

## New MBF format "Format Costing Update Des 26" (owner, 18 Dec 2026: "attached format costing is what can we use"; waiting for answers)
What was compared (the owner's file, opened with the password given; content not used, not in the repository):
- Same four sheets and the same input layout as the form the engine fills now (rev 30-10-26): headers, part rows 18-142,
  columns B-I (name, sizes, qty, wood, board), V (finishing code), AC (note). The engine can write into it as it does now.
- Changed: the wood list moved to Matrix Price rows 224-254 and some codes changed (RO, RO1-RO3, W2, PIN, PCN); the cost
  lookup reaches row 145 (more boards); 68 helper columns AY-EL work out carton / pallet volumes; Master Harga prices updated.
- Changed price block: TOTAL DM W278, DLC 279, FOH 280, MARGIN 281, defect 282, PRICE 283, ADDED COST 284, TOTAL PRICE 285,
  program, agent, SELLING PRICE 288; and a second "SELLING PRICE NEW FORMULA" (column AD: FOH 11 %, margin 15 %, defect 5 %,
  added cost 5 %) with TARGET PRICE (W289), COUNTER WEIGHT (W290) and customer service / freight percentages (rows 291-292).
  The engine's current clean-up of rows 289-291 would delete these, so it must change with the form.

| Slice | What a user will see | Done when |
|---|---|---|
| N1 New form as the template | the MBF download is the Des 26 form, sheet named date_product (e.g. 18122026_Vanity_60) | an emptied copy is the template; wood codes and slots follow the new list; every stored product costs with 0 formula errors; the regression check shows only the expected price changes, listed for the owner |
| N2 Readers follow the new form | Compare and the cost summary read the new rows and the sheet named by date | R&D sheets in both the old and the new form are read (labels, not fixed cells) |

Questions for the owner:
- N-Q1 Which selling price is the engine's: the usual one (column W) or "SELLING PRICE NEW FORMULA" (column AD)? Show both?
- N-Q2 Target price, counter weight, customer service and freight lines: left empty for a person, or filled from somewhere?
- N-Q3 Sheet name: date of the costing and the product, e.g. 18122026_Vanity_60 (ddmmyyyy_name)?

## Work centers per part (D-80, 30 Dec 2026) - built
- [x] Knowledge base from SAP routings 2024-2025 (ladder/routing_kb.py), accuracy measured with each product left out
- [x] Each costing writes workcenter.json; Standards upload kind routing_kb; Work centers tab (milestone steps, confidence, accuracy)
- [ ] Owner / PPIC: check the routes of 3 products; run and setup times per workcenter (not in SAP) before any hours or capacity
