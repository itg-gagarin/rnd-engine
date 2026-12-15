# Handoff: Integra MBF costing engine
Written: 10 Dec 2026 · Branch: claude/eloquent-heisenberg-qnqrce (also production) · Step: 4 (Build) → 5 (Test) · Slice: M7 done, D-36 done, M6 drafter accuracy in progress

## Where we are
Production (https://rnd-engine.vercel.app, demo per D-23) runs the owner's AI flow on real buyer drawings (D-34).
The dashboard now has an **Accuracy tracker**: every costing's "vs drawing" score and every R&D comparison
(breakdown found, sizing agreed) on one chart against the 90 % target, with one row per drawing and a CSV record.
A comparison page has **Download Excel** (differences in red). Latest: D-36 (commits 66a0bae to b35cda1) D-37 (R&D sizing off = drawn sizes) and D-38 (5702d01: drawing as read, fairer pairing, Excel downloads), deploy READY:
revised confidence rating and repair of damaged DWG reader output.

## Done this session (10 Dec, latest first)
- D-36: confidence rating revised (round parts by their box, written dimensions make a part high, open questions shown
  apart as "? n open"); a costing that failed at step 0 on damaged LibreDWG output now repairs it and continues.
- Accuracy tracker on the Costing studio dashboard (chart, per-drawing table, "Download record" CSV). API `GET /api/studio/accuracy`.
- Comparison download: the compare job writes `compare.xlsx` (Summary, Where it went wrong, All lines, Only in the engine).
  Comparisons made before today download as CSV; upload R&D's file again to get the Excel.
- A comparison now scores the engine's confidence per level against R&D ("Confidence vs R&D" card, column in All lines).
- Answered the owner: what the confidence rating measures (see Open questions).
- Earlier today: real drawings to the AI (D-34); an unread picture no longer stops an AI costing (D-35); run 8 requeued as run 9;
  tables in cards, pop-up forms, spend line chart, no D-numbers on screens; R&D sizing switch, vs drawing / vs R&D, supplier list (D-33).

## Not finished
- Run 9 (real drawing NI1-06261-2): its result can't be seen from this session (production is not reachable from here). The owner checks it.

## Next steps (in order)
- 15 Dec: the CREW is merged to production and is the default flow (owner runs the next live costing, DR1 wide dresser);
  spend cap 10 USD per costing (owner); the token cap applies only without a USD cap. First DR1 run stopped on the old
  200k token cap at 1.53 USD; requeued as run 23: vs drawing 64 % (old plain view average), against DR1's cut pieces 72 % / 85 %.
  Fixed after it: MBF #N/A (assembly headings), vs drawing weighted by drawn length, builder-3. engine-show.yml prints a run.
- Branch claude/approach-90-1796954173: the CREW (D-44, llm.flow = "crew"): code measures cut pieces, tool-using builder +
  inspector agents, every size sourced. ONE live run on NS 3 DRAWER ($2.78): 14/36 parts fully right (old flow 7/36), sizes
  65 % (60 %), 11 extra parts (6). Inspector added extras, fixed nothing; MBF step failed (91 formula errors). See
  docs/APPROACH_90.md 0c. No further live run without the owner's yes.
  15 Dec (offline, no AI): views lined up before measuring, mitres read, inspector off, MBF failure fixed. Replay 73 % of
  sizes on the 31 drawn parts (target 80 %). Waiting on the team: pallet / counterweight / 5 size disagreements (APPROACH_90 0c).
  15 Dec, owner: score against the DRAWING, not the team. Live crew run vs the DWG's own pieces: 83 % of pieces fully right, 93 %
  of sizes (old flow 3 % / 47 %). Reference and limits in docs/APPROACH_90.md 0d. Scorer: scratchpad score_dwg.py (not in repo).
  NI1 offline: hatch loops split, symbol fills dropped; old flow run 9 vs NI1 drawing 3 % / 45 %; crew never run on NI1.
- Same branch (D-40, docs/APPROACH_90.md): R&D example library + analog costing, experimental.
  Needs 3-5 more R&D costings (Excel) + DWGs per buyer for the same-buyer leave-one-out (free, no AI).
0. Real drawings (D-39, 9c92f04): reading fixed (views split, dimensions to their view); snapping built, OFF (no gain offline).
   Biggest lever found offline: R&D sizing ON + the right buyer table (NS 3 DRAWER with the AW Laurel Hills table: sizing
   45 -> 64 %, in-sample). Ask the owner to rerun NS 3 DRAWER with buyer table collection_AW_LaurelHills.json and R&D
   sizing on, and NI1 with sizing on (full paid runs now: the reading change invalidates the cached AI answers).
1. A real costing's MBF had formula errors in its totals; "#VALUE!" stored as the price emptied the dashboard list (fixed in
   b35cda1). Ask the owner to Run again on it: the costing page now names the error cells - find why the MBF breaks there.
2. Ask for run 9's result and R&D's Excel for it; upload it on Compare: the tracker's first real vs R&D point, and the
   Confidence vs R&D card shows whether the new rating predicts errors on a real drawing (on the synthetic one it does not).
3. Sizing "as costed" about 74 % on the synthetic product: check the layout numbers (Hc, W_in, D_in) against the drawing in code.
4. Remaining misses: runner block, back ledge rail, hardware low (5.53 vs 10.16 USD). Packing out of scope (owner).
5. Ask R&D for holdout drawings: every accuracy number so far is in-sample.

## Decisions made
- D-39: reading step fixed; dimension snapping off (no gain); draft_from_file to re-cost a saved draft.
- D-37: R&D sizing off now costs the drawn box sizes (D-33 only locked the parts file's costing sizes: no effect on AI costings).
- D-36: confidence rating revised and damaged DWG reader output repaired (docs/DECISIONS.md). D-33 to D-35 earlier today.

## Open questions for the owner
- With R&D sizing off, every rule that would resize a part adds a "?" note (expected, not an error). Collapse them into one
  line per part, or hide them when the switch is off?
- To score real drawings like the synthetic one, R&D's parts list or MBF for real products is needed (upload on Compare).
- Hidden parts (drawer box behind the face) and thin boards in grooves can still rate medium or low: the rating checks the
  drawing, and the drawing hides them. A written dimension on them now makes them high.
- Should a supplier choose its own price book? (stored and shown, not priced yet)
- Who reviews pull requests? This branch is production.

## Watch out
- **No live AI tests from Claude's side** (owner, 10 Dec 2026): the test budget is 25 USD in total and nearly used. Test with
  local, scripted or hand-written-parts runs only (unset ANTHROPIC_API_KEY when running the worker locally).
- D-36 added engine settings, so the AI answer cache key changed: Run again on a costing made before 66a0bae calls the
  agents again (about 1-1.75 USD); new costings are unaffected.
- Engine tests: `engine/.venv/bin/python -m unittest discover -s tests` (from engine/, PYTHONPATH=.). Worker tests need
  TEST_DATABASE_URL pointing at a local database whose name ends in `_test`.
- The worker relay depends on `actions: write` in engine-poller.yml. If the chain breaks: Actions > engine-poller > Run workflow.
- The local dev database (mbf_dev) has made-up vs drawing scores added for the browser check. It is local only.

## Uncommitted work
- none

## Links
- Production: https://rnd-engine.vercel.app · Requeue a costing: Actions > engine-requeue
