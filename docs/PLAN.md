# Plan: Integra MBF costing engine
Written by Claude Code · Approved by: [owner] on [date]

## Slices (each one a user can try within a day or two)
| # | Slice | Screens | Tables / files | Done-when checks covered | Status |
|---|---|---|---|---|---|
| 1 | Engine v1.0: tunable settings file, one run command, regression check, learning with approval, Claude API wired, Starter Kit docs | none (command line) | `standards/engine_settings.json`, `rulebook_v*.json`, `learning/` | SPEC 5: all except the colleague run | built; runs end to end in the cloud workspace (T-07) - waiting for owner review |
| 2 | Colleague run: a second person sets up WSL from `HOW_TO_RUN.md` and runs NI1 and DR1 with their DWGs; saves full baselines (`ladder.regress --save`) | none | `products/*/baseline/` | SPEC 5: colleague run | planned |
| 3 | Claude API live check: `ladder.llm ping`, then `--llm` on DR1's open flags; review proposals; record cost per run | none | `llm_proposals.json` | reviser answers are reviewed, never silently applied | key entry ready (`ladder.setkey`, T-08); live ping not done: no key yet; needs D-02 approval |
| 4 | Blind holdout set: 8-10 products from R&D (DWG + MBF of the same revision, mixed buyers); 3 for development, the rest blind one at a time with predictions written first | none | `products/<name>/`, `learning/evidence.json` | decision gate: out-of-sample size >= 75% on known collections | planned (needs R&D samples) |
| 5 | Reader assistant: Claude drafts the parts file and views file from the reader pack (notes, labels, dimensions, view pictures); a person reviews; the stage-4 gate checks it | none | `products/<name>/bom_reader_draft.json` | reader draft passes stage 4 with fewer than 5 written resolutions on 2 products | idea |
| 6 | R&D formula generator: 10-15 key numbers from the drawing + R&D's sheet formulas + buyer table -> parts list, verified by the redraw | none | `standards/templates/<product type>.json` | size score on the holdout set improves vs slice 4 | idea |
| 7 | Platform (Level 2): upload DWG, review notes and clusters, costing, R&D reconcile, rule approval screens | 5 screens | Neon tables for jobs, runs, evidence | to be specified after the decision gate | on hold until slice 4 passes the gate |

## Risks and free-plan limits
- The engine needs LibreOffice and LibreDWG and runs for 20-120 s per product: it cannot run as a Vercel Function. Today it runs on the builder's computer (WSL); later as a GitHub Actions job or a small server (decision needed before slice 7).
- LibreDWG can drop entities or truncate long text on some DWGs; the engine reads the DXF as a second source and blocks on unread notes, but a person should open the DWG in CAD when a block looks wrong.
- Claude API cost per run is not yet measured (slice 3).
- Two blind tests so far (NI1, DR1): every accuracy figure is roughly ±10 points until the holdout set is run.

## Questions for the owner
- Who reviews pull requests for this repository?
- Approve slices 2 and 3 now, and ask R&D for the slice 4 samples?
