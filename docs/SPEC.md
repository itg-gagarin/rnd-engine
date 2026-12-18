# Spec: Integra MBF costing engine
Owner: [to confirm] · Version: 1.0 · Date: 8 Dec 2026

## 1. Users and roles
| Role | Who | Can see | Can edit / approve |
|---|---|---|---|
| Costing engineer | R&D | every product folder, run summaries, MBF outputs | product files, resolutions, causes.csv; runs the engine |
| Engine owner | [name] | everything | `engine_settings.json`, rule tiers (through `ladder.learn approve`), baselines (`ladder.regress --save`) after review |
| R&D lead | [name] | everything | house rules, buyer and collection tables, price books; approves tier promotions |
| Claude Code session | - | the repository | code and docs on a branch, through pull requests only; never production, never secrets |

## 2. Steps, in ITG's own words
1. A buyer DWG arrives. The costing engineer creates `engine/products/<name>/` with the DWG in `dwg/` and a `product.json` (buyer table, price book).
2. Stage 0: the engine converts the DWG and lists every note, list, label and picture. Each must-read item is acknowledged in the parts file (`notes_ack`) before anything else runs.
3. A reader (today a Claude Code session, using `docs/engine/READER_GUIDE.md`) writes the parts file: every part with its role, costing size and NET boxes as drawn, plus the views file.
4. Stages 1-2: rules size and dress each part, gated by the rulebook tiers.
5. Stage 3-4: the parts are drawn back over the DWG. Every unexplained cluster of lines, hatched section or X-box must be explained by a part, a fastener, or a written resolution, otherwise costing is blocked.
6. Stage 5: buyer habits (Tier 2, from the buyer table), cost rules, MBF build and recalculation, as-drawn sheet.
7. Optional: the open flags go to Claude (`--llm`); its answers are saved as proposals for a person.
8. When R&D's costing exists: the prediction is written first, then the run is scored line by line; the engineer codes the cause of each difference in `causes.csv`; `ladder.learn collect` stores the evidence.
9. The engine owner reviews tier suggestions, approves changes into a new rulebook version, runs `ladder.regress`, and records the decision.

## 3. Rules
- Rung 0 BLOCKS until every must-read note and embedded picture is acknowledged.
- Rulebook tiers: Tier 1 applies; Tier 2 applies only when the buyer or collection table covers the rule, otherwise it FLAGS; Tier 3 only FLAGS and never changes a number.
- A size measured on the drawing and labelled (overall size, drawer face) is locked: rules may flag it, never change it (A16, A19).
- Stage 4 BLOCKS costing while any line cluster >= `reconcile.closure_block_min_mm` or any hatched section / X-box below `conventions.section_min_cover` is unexplained.
- Buyer habits apply only when seen on >= `habits.min_products` of the buyer's products with >= `habits.min_agreement` agreement; otherwise they flag.
- Claude's answers never change a locked size, never touch fields other than T / W / L / qty / mat, and are applied only when `llm.auto_apply` is true; every applied change is logged.
- Predictions are written before R&D's sheet is opened. Runs after seeing the sheet are in-sample and excluded from learning and accuracy reports.
- A rule's tier changes only through `ladder.learn approve`, which writes a new rulebook version; earlier runs keep the version they used (its sha is in each run summary).
- Every settings file is checked (`ladder.tune check-all`) before a run; values outside the safe range stop the run with a plain-language message.

## 4. Screens
The platform screens are in section 7.2. Outputs per run (in `engine/products/<name>/out/` on the command line, or as run files on the platform):
| Output | Who uses it | What it shows |
|---|---|---|
| `run_summary.md` / `.json` | everyone | each stage's result, the block reason if any, rulebook and settings used, score and price vs R&D |
| `MBF_costing.xlsx` | costing engineer, R&D | the filled MBF, recalculated, with a "DWG net (as drawn)" sheet |
| `redraw_vs_dwg.png`, `redraw.dxf`, `stage4_clusters.png`, `hatch_sections.png` | costing engineer | the parts drawn over the DWG, unexplained lines, section coverage |
| `ladder_report.xlsx`, `changes.json` | engine owner | every pass, rule change and open flag |
| `score.json`, `causes.csv` | engine owner, R&D lead | line-by-line comparison with R&D and the coded causes |
| `llm_proposals.json` | costing engineer | Claude's proposed changes, rejected proposals with reasons, and questions |

## 5. Done when (engine v1.0)
- [x] With no settings file, v1.0 gives the same parts, flags, clusters and totals as v0.9 on the NI1 and DR1 inputs (`docs/TEST.md` T-01).
- [x] A settings value outside its safe range, a wrong type or an unknown key stops the run with a plain-language message (T-02).
- [x] A product with unexplained drawing lines is blocked at stage 4 and runs to the MBF once they are resolved in writing (T-03).
- [x] Without an API key the reviser returns the questions for a person; with a key, unsafe proposals (locked size, unknown part or field, wrong type) are rejected with a reason (T-04).
- [x] `ladder.regress` lists every part and price difference a trial setting causes, without overwriting anything (T-05).
- [ ] First blind product run on a colleague's computer from these docs alone (owner to do).

## 5b. Accuracy aim for an AI costing (owner, 17 Dec 2026)
The aim is to understand the drawing first, then measure it, then let the AI resolve what it missed. Three levels, each measured on every run:

| Level | What it measures | Measured by | Target |
|---|---|---|---|
| 1. Understand the drawing | views separated and placed; every drawn member is a part; every piece of every part is placed | "vs drawing": drawn lines explained, parts on drawn lines, pieces drawn (all three) | 95 % each |
| 2. Resolve, do not doubt | what level 1 finds missing is worked by the inspector (add, extend, place copies, measure) before anything is asked | the inspector log: problems before and after | every item worked; questions only for what the drawing cannot settle |
| 3. Agree with R&D | R&D's lines found, and all five fields (material, T, W, L, qty) agree | Compare with R&D, sizes as costed and as drawn | 95 % on products nobody has opened (blind) |

- Confidence is strict: "high" means on drawn lines in two views, every piece drawn, every size sourced and nothing open (`ladder/studio.py`, top of file). A part that is not certain shows as medium, with the reason.
- The breakdown and its sizes come from the drawing only (D-60). No rule learnt from R&D's costings of particular products or buyers runs on an AI costing; the only additions are those every costing needs and that leave the breakdown as drawn (board thickness to one the price list stocks, veneer rows, finishing, packing). R&D's general allowances (+10 on skins, net cross strips, pallet skids) are added only when the "R&D sizing rules" switch is on (off for new costings).
- The comparison with R&D is code only (`ladder/score.py`, `ladder/compare.py`): no AI call.
- Level 1 is measured by "Proven 1:1" (D-62): the share of part sizes the drawing itself proves (a dimension on both edges, edges drawn in two views, a line drawn edge to edge, or the part's own outline). A size it does not prove is settled by the inspector with evidence or asked; never guessed.
- In-sample numbers (a product whose R&D sheet was opened) are never reported as level 3 (CLAUDE.md).
- Done when: 3 blind products from at least 2 buyers each reach 95 % at levels 1 and 3.

## 6. Data
No personal data. Inputs and outputs are files, not database tables (a database comes with the platform slice).

### Files
| File | Meaning | Example | Confidential? |
|---|---|---|---|
| `products/<name>/product.json` | which inputs and tables a run uses | see `products/_example_synthetic/` | no |
| `products/<name>/dwg/*.dwg` | buyer drawing | - | yes, not committed |
| `products/<name>/bom_reader*.json` | reader's parts file | `products/ni1_06261/bom_reader_p3.json` | company |
| `products/<name>/views.json` | view positions on the DWG | | no |
| `products/<name>/resolutions.json`, `conv_resolutions.json` | written reasons for unexplained clusters / sections | | no |
| `standards/*.json` | settings, rulebook versions, house rules, buyer tables | | company |
| `standards/price_books/*.json` | price months | | company |
| `standards/learning/evidence.json`, `rule_ideas.json` | rule evidence from scored runs | | company |
| R&D costing workbook | answer key for scoring | | yes, kept in `products/<name>/rnd/`, not committed |

### Where data comes from
| Data | Source |
|---|---|
| Drawings, material and hardware lists | buyer, through R&D |
| House rules, buyer tables | mined from R&D costing sheets (15 sheets, 6 buyer families, 27 Nov 2026), maintained by R&D |
| Prices | price books from purchasing / R&D; the MBF form's Master Harga |
| Item, BOM and vendor codes | ITG master data only (none invented) |

### Statuses
| Status | Meaning | Who moves it |
|---|---|---|
| run BLOCKED (rung 0) | a note or picture is not acknowledged | costing engineer acknowledges it |
| run BLOCKED (stage 4) | unexplained drawing items | costing engineer adds the part or writes a resolution |
| run done | MBF written and recalculated | - |
| rule Tier 3 → 2 → 1 | evidence from other buyers | engine owner + R&D lead (`ladder.learn approve`) |

## 7. Platform (draft v0.1, 8 Dec 2026: waiting for owner answers and approval)
Architecture: `docs/ARCHITECTURE.md`. Same engine, rules and statuses as sections 2-3; the platform adds screens, a database and runs the engine in GitHub Actions.

### 7.1 Roles
| Role | Can see | Can do |
|---|---|---|
| viewer | products, runs, MBF downloads | nothing else |
| engineer | everything a viewer sees, plus resolutions and scores | create products, upload files, start runs, acknowledge notes, write resolutions, write predictions, code causes |
| rnd_lead | everything | all an engineer does; upload R&D workbooks; approve tier promotions with the engine owner |
| engine_owner | everything, including tuning and users | edit settings, approve rule versions, manage users and roles |
Every screen and every API request checks the role. A person with no role sees nothing.

### 7.2 Screens
| Screen | Who | What it shows / does |
|---|---|---|
| Login | everyone | test login now (D-11); Google login from P1b |
| Products | everyone | list with status of the latest run; engineers create products |
| Product | everyone; engineers edit | files, buyer table, price book, runs, prediction |
| Run | everyone; engineers act | stage table, block reason, notes to acknowledge, stage-4 pictures with a resolution form, outputs, "unvalidated" banner |
| Blind test | engineer, rnd_lead | prediction (locked), R&D upload, scores, causes per line |
| Tuning | engine_owner | settings with meanings and safe ranges, regression result, rule suggestions to approve |
| Users | engine_owner | people and roles |
| Admin | engine_owner | database space, GitHub minutes, failed runs |

### 7.3 Rules (in addition to section 3)
- A run starts only for a product that has a DWG and a parts file; it runs the frozen standards versions shown on the screen.
- A prediction can be written or changed only while no R&D workbook is uploaded for that product; its lock time is stored.
- An R&D workbook can be uploaded only by rnd_lead, and only after a prediction exists (or the run is marked in-sample).
- Every upload stores its sha256; the same file twice is not stored twice.
- Nothing confidential (drawing, workbook, price) is sent to GitHub; the workflow receives the run id only.
- Results are labelled "unvalidated" until the decision gate is passed.
- Only the newest 3 runs per product keep output files.

### 7.4 Data
Tables in `docs/ARCHITECTURE.md` section 3. Personal data: users' work email and name only, visible to the engine owner.

### 7.5 Done when (platform)
- P-01 A person without a role cannot see any product (screen and API).
- P-02 Every create, change and approval appears in the audit log with who and when.
- P-03 A 20 MB DWG uploads and its sha256 matches the original.
- P-04 A viewer cannot upload or start a run (screen hidden and API refuses).
- P-05 Starting the synthetic example on the preview gives the same totals as `run_product` on a computer (selling 88.08 USD).
- P-06 A blocked run shows the stage and the reason in plain words.
- P-07 After writing the missing resolutions on screen, a rerun reaches the MBF.
- P-08 The MBF downloaded from the platform opens in Excel with 0 formula errors.
- P-09 Output files of runs older than the newest 3 are removed and the run summary stays.
- P-10 A prediction cannot be edited after the R&D workbook is uploaded.
- P-11 A setting outside its safe range is refused with the same message as `ladder.tune check`.
- P-12 Claude's proposals appear on the run screen and are never applied without a person (unless `llm.auto_apply`).

### 7.6 Platform questions (answered by the owner, 8 Dec 2026)
- Q1 Company login: **Google**. For now a **test login** (email + one shared password), refused in production (D-11); Google login is slice P1b.
- Q2 Roles at the start: **admin only**. The other roles exist and are checked, but are not given out yet.
- Q3 Tunable files: **git is the master copy**, one pull request per approval (D-13).
- Q4 Drawings and R&D workbooks are **kept until someone deletes them** (D-12).

## Open questions
- Target engine (D-14): approve the design? Approve D-15 (cost tracking in Neon, no Langfuse for now)?
- May drawing notes, embedded pictures and small crops be sent to Anthropic (D-02 amendment)? Needs the DX lead too.
- Merge gate numbers: development-set mean part and size may fall at most 2 points, any single product at most 5 points? Budget per run in USD, and the token cap per run?
- Which holdout products go to the sealed test set (at least 3)?
- Who are the owner and the named reviewer?
- MBF columns D / E / F: should they show the size as drawn or as cut (drawn + 10, R&D practice)? (open since v0.9)
- Does the DX lead approve the stack exception (Python engine, LibreOffice, LibreDWG, run locally or in WSL) and the Anthropic API as a paid vendor? (`docs/DECISIONS.md` D-01, D-02)
- Which 8-10 products (DWG + MBF from the same revision, mixed buyers) can R&D give for the blind holdout set?
- Where should buyer drawings and R&D workbooks live for the team (a shared drive path), since they stay out of GitHub?
