# Handoff: Integra MBF costing engine
Written: 10 Dec 2026 · Branch: claude/eloquent-heisenberg-qnqrce (also production) · Step: 4 (Build) → 5 (Test) · Slice: M7 done, M6 drafter accuracy in progress

## Where we are
Production (https://rnd-engine.vercel.app, demo per D-23) runs the owner's AI flow on real buyer drawings (D-34).
The dashboard now has an **Accuracy tracker**: every costing's "vs drawing" score and every R&D comparison
(breakdown found, sizing agreed) on one chart against the 90 % target, with one row per drawing and a CSV record.
A comparison page has **Download Excel** (differences in red). Deploy of commit 6421ea1: READY.

## Done this session (10 Dec, latest first)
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
1. Ask the owner for run 9's result and R&D's Excel for it; upload it on Compare so the tracker gets its first real vs R&D point.
2. If the owner agrees, fix the confidence rating (proposal below), with a test, then check it on the Confidence vs R&D card.
3. Sizing "as costed" about 74 % on the synthetic product: check the layout numbers (Hc, W_in, D_in) against the drawing in code.
4. Remaining misses: runner block, back ledge rail, hardware low (5.53 vs 10.16 USD). Packing out of scope (owner).
5. Ask R&D for holdout drawings: every accuracy number so far is in-sample.

## Decisions made
- No new decision record this round (the tracker and download only read existing results). D-33 to D-35 earlier today.

## Open questions for the owner
- Confidence rating: today it is "share of the part's outline on drawn lines in its best view", lowered one step by any open flag.
  It marks round parts (bun feet), hidden parts (drawer box behind the face) and thin boards in grooves (3-6 mm back, drawer bottom)
  medium or low even when they are clear. On the synthetic comparison, high parts were exactly right 72 %, low 75 %: it does not
  predict errors. Proposal: judge round parts by their bounding box, count a match with a drawn dimension label as high, and show
  "open question" separately instead of lowering the level. Go ahead?
- Should a supplier choose its own price book? (stored and shown, not priced yet)
- Who reviews pull requests? This branch is production.

## Watch out
- My live-test budget: 22 USD total (owner); about 18.2 USD used, plus run 9's revision. The owner runs further costings on production.
- Engine tests: `engine/.venv/bin/python -m unittest discover -s tests` (from engine/, PYTHONPATH=.). Worker tests need
  TEST_DATABASE_URL pointing at a local database whose name ends in `_test`.
- The worker relay depends on `actions: write` in engine-poller.yml. If the chain breaks: Actions > engine-poller > Run workflow.
- The local dev database (mbf_dev) has made-up vs drawing scores added for the browser check. It is local only.

## Uncommitted work
- none

## Links
- Production: https://rnd-engine.vercel.app · Requeue a costing: Actions > engine-requeue
