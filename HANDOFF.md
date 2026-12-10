# Handoff: Integra MBF costing engine
Written: 10 Dec 2026 · Branch: claude/eloquent-heisenberg-qnqrce (also production) · Step: 4 (Build) → 5 (Test) · Slice: M7 done, D-36 done, M6 drafter accuracy in progress

## Where we are
Production (https://rnd-engine.vercel.app, demo per D-23) runs the owner's AI flow on real buyer drawings (D-34).
The dashboard now has an **Accuracy tracker**: every costing's "vs drawing" score and every R&D comparison
(breakdown found, sizing agreed) on one chart against the 90 % target, with one row per drawing and a CSV record.
A comparison page has **Download Excel** (differences in red). Latest: D-36 (commits 66a0bae to 824516e, deploy READY):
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
1. The drawing that failed (step 0, then 5a, then the MBF step 6) is fixed as of 824516e (last: "merged B293", hardware beyond the 12-row ADDED COST block): ask the owner to press Run again and
   report. If it fails again, the screen now shows the real message (the MBF builder's own error is no longer hidden).
2. Ask for run 9's result and R&D's Excel for it; upload it on Compare: the tracker's first real vs R&D point, and the
   Confidence vs R&D card shows whether the new rating predicts errors on a real drawing (on the synthetic one it does not).
3. Sizing "as costed" about 74 % on the synthetic product: check the layout numbers (Hc, W_in, D_in) against the drawing in code.
4. Remaining misses: runner block, back ledge rail, hardware low (5.53 vs 10.16 USD). Packing out of scope (owner).
5. Ask R&D for holdout drawings: every accuracy number so far is in-sample.

## Decisions made
- D-36: confidence rating revised and damaged DWG reader output repaired (docs/DECISIONS.md). D-33 to D-35 earlier today.

## Open questions for the owner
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
