# Engine architecture and flow: before and after the crew (D-44)

Written 15 Dec 2026, when the crew went live on production. **Before** is the AI flow that ran on the platform until
15 Dec (D-20 / D-28: one drafter call, then one revision). **After** is the multi-agent crew (D-44). The older documents are
unchanged: `docs/ARCHITECTURE.md` sections 9-10 describe the gateway and the first multi-agent run; `docs/APPROACH_90.md`
holds every measurement behind this page.

## 1. What runs where (unchanged)

| Part | Where | Role |
|---|---|---|
| Screens | Vercel, React (`web/`) | upload a DWG, watch the steps, read the costing, download Excel |
| API | Vercel Functions (`api/`, `server/`) | log in, store files, queue a run, show results |
| Database | Neon PostgreSQL (`db/migrations/`) | products, files (in 1 MB pieces), runs, outputs, AI calls (`llm_call`), cached answers (`llm_answer`), settings uploads |
| Worker | GitHub Actions `engine-poller.yml` (a relay: each job starts the next, a new job takes over when new code is pushed) | takes a queued run, runs the Python engine, stores the outputs |
| Engine | Python (`engine/ladder/`) | reads the DWG, drafts the breakdown, applies the rules, fills R&D's MBF form |
| AI | Claude API, only through `engine/ladder/gateway.py` | answers, logged and capped per run |

No new table, no new host, no new vendor. The crew is engine code and two instruction files.

## 2. One AI costing, step by step

| Step | Before (until 15 Dec 2026) | After (crew, live 15 Dec 2026) |
|---|---|---|
| 0 read | code: LibreDWG converts the DWG; damaged values repaired | same |
| 1 extract | code: lines grouped into views, dimensions and texts given to their view | same |
| 2 readers | AI, one call per sheet: facts from the notes, each must quote a drawing text | same (instructions unchanged) |
| 3 planner | AI, one call: which group is which view, the overall size | same; code then **lines the views up with each other** (a view drawn with a pallet or a label inside its group is shifted onto the others) |
| 3b measure | - | **code**: every hatched region (each outline loop on its own) is a cut solid with its exact cross-section; its length is read along its own faces in another view; one solid cut in two views is one piece; solid fills are symbols, pieces under 3 mm are marked metal (drawer slides), concrete / other-material hatches are named |
| 4 draft | AI **drafter**, one call: the whole breakdown guessed from every drawn line (about 80k tokens in) | AI **builder**, a tool-using agent: starts from the measured pieces, can call `list_pieces`, `find_dims`, `measure`, `lines_in`, `find_texts`; **every size cites its source** (piece, dimension, measurement, text) and code refuses a wrong citation (twice, then the size is marked "no source"); asked for its answer near its last turn or 0.60 USD before the cap |
| 4a snap | - | **code**: a part sitting on a measured piece with the same cross-section takes the piece's full length (the builder kept shortening rails to fit an assumed joint layout); a length from a written dimension stays |
| 4b register | code: views moved to fit the draft | same |
| 5 check and fix | code redraw + AI **revision** (one call; a change kept only if the drawing check improves) | code **verifier** (unexplained lines + unsourced sizes + unused pieces); the AI **inspector** exists but is OFF (on NS 3 DRAWER it added parts and fixed none) |
| 5c draft check | code: only costable values go to the MBF (material codes, stocked thickness, sane sizes) | same, plus: with no price book on the product, stocked thicknesses come from the template month, so drawn 7 / 9.5 / 13 mm boards cost at 6 / 9 / 12 (the drawn value stays on the part) |
| rules, redraw, reconcile, cost | code (rulebook, R&D sizing switch, MBF form, LibreOffice) | same; the one-size and counterweight rules skip (with a flag) when the breakdown has no carcass height / inner sizes |

## 3. The flow as a picture

```
BEFORE  DWG -> read -> extract -> [AI readers] -> [AI planner] -> [AI drafter: one big guess] -> redraw -> [AI revision] -> check -> rules -> MBF
AFTER   DWG -> read -> extract -> [AI readers] -> [AI planner] -> line views up -> MEASURE cut pieces (code)
               -> [AI builder <-> tools on the drawing; every size sourced; code refuses wrong sources] -> verifier (code) -> check -> rules -> MBF
```

## 4. Settings that changed (`engine/standards/engine_settings.json`, also the coded defaults)

| Setting | Before | After |
|---|---|---|
| `llm.flow` | `revise` | `crew` (`revise` still works) |
| `llm.budget_usd_per_run` | 0 (no cap) | 10: no AI call starts above 10 USD (owner, 15 Dec 2026; first set to 2.4) |
| `llm.crew_turns` | - | 20 builder turns at most (was 12 until run 25); at the limit the last complete answer is used |
| `llm.crew_inspect_rounds` | - | 0 (inspector off) |
| token cap (`llm.max_tokens_per_run`) | counted every token | applies only when no USD cap is set (DR1, 15 Dec: a 200k-token cap stopped the builder at 1.53 USD); 5,000,000 |

Prompt files added: `standards/prompts/builder.json` (builder-2), `standards/prompts/inspector.json` (inspector-1).

## 5. What it costs and what it gets (measured, with limits)

| | Before | After |
|---|---|---|
| AI spend per costing | about 1.2 USD (NS 3 DRAWER, run 19) | 2.78 USD on NS 3 DRAWER (11 Dec, inspector on, no cap); now capped at 10 USD per costing, estimate about 2-3 USD for DR1 |
| AI calls | about 6 | readers + planner + up to 12 builder turns |
| vs the drawing itself, NS 3 DRAWER (cut pieces with all three sizes within 1 mm) | 2 / 77 (3 %), 47 % of sizes | 64 / 77 (83 %), 93 % of sizes (one live run) |
| vs the drawing itself, NI1 | 2 / 78 (3 %), 45 % of sizes (run 9) | not run yet |

Limits: one live crew run on one drawing; the drawing reference is the code's own reading, checked by eye where views
disagreed, so agreement is partly by construction; the earlier flow scores low mainly because it wrote R&D costing sizes
(with spares) where the drawing draws net sizes. Against R&D's costing the crew is not measured.

## 6. Known open points after go-live
- Dovetailed drawer sides: drawn length between the boards or over the joints (NI1, DR1) is ambiguous by about 25 mm.
- Parts that are drawn but never cut by a section (feet, back panels seen only in elevation, klos) depend on the builder measuring them.
- The verifier's count rewards explaining lines, not being right: that is why the inspector is off.
- A settings file uploaded on the Standards screen replaces the repository's; one that sets `llm.flow` to `revise` turns the crew off.
