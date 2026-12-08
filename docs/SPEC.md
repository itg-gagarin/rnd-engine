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
None yet. Outputs per run, in `engine/products/<name>/out/`:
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

## Open questions
- Who are the owner and the named reviewer?
- MBF columns D / E / F: should they show the size as drawn or as cut (drawn + 10, R&D practice)? (open since v0.9)
- Does the DX lead approve the stack exception (Python engine, LibreOffice, LibreDWG, run locally or in WSL) and the Anthropic API as a paid vendor? (`docs/DECISIONS.md` D-01, D-02)
- Which 8-10 products (DWG + MBF from the same revision, mixed buyers) can R&D give for the blind holdout set?
- Where should buyer drawings and R&D workbooks live for the team (a shared drive path), since they stay out of GitHub?
