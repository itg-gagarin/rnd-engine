# Handoff: Integra MBF costing engine
Written: 10 Dec 2026 · Branch: claude/eloquent-heisenberg-qnqrce (also production) · Step: 4 (Build) → 5 (Test) · Slice: M6 drafter accuracy

## Where we are
Production (https://rnd-engine.vercel.app, demo per D-23) runs the owner's AI flow:
- extract;
- reader agents, planner and drafter;
- redraw and reconcile (code);
- one drafter revision, with a missing-parts checklist;
- draft check (code), R&D's rules, then costing.

A costing can be paused, resumed and cancelled. On the synthetic test drawing, the latest live run (all Opus, 1.20 USD, 6 min) scored:
- **breakdown 96 %**;
- **sizing 87 %** as read from the drawing;
- price −10 % vs R&D (the hand-written parts file gets −6.5 %).

## Done this session (10 Dec)
- Latest (D-34, D-35):
  - real buyer drawings go to the AI (owner = DX lead approved; the shared-login exception is recorded, review 10 Jan 2027);
  - the first real costing (NI1-06261-2, run 8) stopped on an embedded picture (rung 0): an AI draft now turns it into a question for R&D;
  - run 8 was queued again as **run 9** with Actions > engine-requeue (check its result on the platform);
  - screens: tables in cards without inner scroll, pop-up forms for people and products, a line chart for spend per day, no D-numbers on screens.
- Latest (D-33):
  - R&D sizing rules switch (product setting, studio start, costing page, product page);
  - "vs drawing" and "vs R&D" scores, and an Accuracy card on the dashboard;
  - supplier master data (Standards) with a Supplier dropdown that keeps None;
  - the 18.17 USD of earlier live trials loaded into the platform's AI spend;
  - Standards form overlap fixed.
  All pushed to production (deploy READY, worker on the new code).
- Worker:
  - GitHub never ran the schedule, so the worker now restarts itself (relay);
  - it hands over to a fresh job when new code is pushed;
  - a run waiting over 2 minutes says "no engine worker is running".
- An AI costing of a drawing that may not go to the AI now stops at once with the reason. Before, it fell into the notes form and looked "stuck at the planner".
- The notes form now:
  - asks one question per distinct note, with one-click answers;
  - is not shown for AI costings;
  - shows errors next to the button and explains Run again.
- Flow D-28:
  - one drafter revision over every mismatch, instead of one resolver call per item;
  - reviser off for drafts;
  - a model per agent (`llm.model_reader` etc.).
- AI spend per step is shown in the progress card.
- Draft check D-29/D-30 (code):
  - only costable materials, stocked board thicknesses, sane sizes and quantities, veneer sides 0-2;
  - S04 cross strips for every skin.
- drafter-9 prompt: costing sizes with spares, finishing codes and the hardware rules, the role names list.
- Pause, Resume and a Cancel that really stops the worker (D-31, migration 008).
- Scenarios:
  - a Sonnet planner breaks the draft;
  - Sonnet readers and revision cost a little less at about the same quality;
  - the default stays all Opus.
- Trial measures: breakdown and sizing "as read" and "as costed", cost blocks vs the hand-written file, costliest lines.

## Next steps (in order)
1. Sizing "as costed" is about 74 %. R&D's layout habits size side frames and runner rails from the drafter's layout numbers (Hc, W_in, D_in), which nothing checks against the drawing. Check them in code against the planner's dimensions and the drawn boxes.
2. Remaining misses:
   - runner block (`klos peluncur blk`);
   - the back ledge rail in some runs;
   - misreads: panel top 606 vs 578, base side frame 349 vs 432.
   If single drafts plateau, try two drafts and keep parts both agree on (about 0.85 USD more per run).
3. Hardware is still 5.53 vs 10.16 USD. Packing is out of scope for now (owner).
4. Take screenshots of the new notes form, the progress card with spend, and Pause/Resume.
5. Ask R&D for holdout drawings: every number above comes from one in-sample synthetic product.

## Decisions made
- D-28 flow, D-29 draft check, D-30 finishing/hardware/veneer, D-31 pause, D-32 target about 90 % breakdown and sizing (all in docs/DECISIONS.md).

## Open questions for the owner
- The supplier is stored and shown, but prices do not use it yet. Should a supplier choose its own price book?
- Did the costings that stopped quickly use the synthetic test drawing, or another DWG? With the new code, a drawing that may not go to the AI says so.
- Who reviews pull requests? This branch is production.

## Watch out
- My live-test budget: 22 USD in total (owner); about 18.2 USD used by trials, plus run 9's revision. The owner runs further costings himself on production.
- Live trial spend this session: about 12 USD (each run 1.0-1.4 USD).
- Engine tests: `engine/.venv/bin/python -m unittest discover -s tests`. Worker tests: TEST_DATABASE_URL pointing at a local database ending in `_test`.
- The worker relay depends on `actions: write` in engine-poller.yml. If the chain breaks, start it with Actions > engine-poller > Run workflow.

## Uncommitted work
- none

## Links
- Production: https://rnd-engine.vercel.app · Last trial: GitHub Actions run 48463972393
