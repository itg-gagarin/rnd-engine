# Handoff: Integra MBF costing engine
Written: 9 Dec 2026, late evening · Branch: claude/eloquent-heisenberg-qnqrce · Step: 4 (Build) → 5 (Test) · Slice: M6 drafter accuracy (new), after the screen work of 1.7

## Where we are
Production (https://rnd-engine.vercel.app, demo per D-23) deploys from this branch automatically. The latest screens are live there: tables with frozen headers, filters, sorting and pages; time per step; run details as cards; the manual Excel upload on the Compare page. The AI drafter's sizing is much better (costing sizes within 5 mm: 20 of 39 parts → 31 of 37), but the price effect has **not been measured yet**: the last live trial stopped at the token cap before costing. That stop is fixed now (D-27).

## Done this session
- Screens (CHANGELOG 1.7):
  - every table has a frozen header, a filter, sortable columns and pages of 10/20/50/100;
  - parts list folds by assembly, with a full parts table grouped by assembly under the drawing;
  - one progress design without coloured bullets;
  - Run details as cards;
  - Compare page: choose a costing, the sheet name, then upload the manual Excel (tested end to end locally).
- Time per step: the engine records seconds per step. The progress card and run details show each step's time, the slowest step and the total. Runs from before this change show no times.
- Drafter accuracy, using only what is already in the drawing and the rulebook:
  - Diagnosis from 3 live trials: the drafter reads the drawing well (drawn boxes right for 37 of 39 parts). The loss came from its instruction: "sizes are net, the rulebook adds spares". But the spare rules (S01-S10) only check, so every board skin was costed 10 mm short on each side.
  - Fix: drafter-7 writes costing sizes by the rulebook's spare rules (D-26). It also allows a part with no assembly, because one live answer was refused for that.
  - A "measure" step that snaps parts onto drawn lines was built and tried. It made the real draft worse, so it is **off** (D-25, kept for later).
  - At the token cap, the resolver and reviser stop asking and the draft is still costed (D-27).
  - The trial now pairs parts by box overlap and prints the worst-sized parts and the draft's costing totals.

## Not finished
- The price of a drafter-7 draft against R&D is unknown: trial 3 stopped before costing.
- The trial's own "selling price vs R&D" figure came out empty in trials 1 and 3. The new line "costing of the draft" will show the totals. R&D's synthetic price is 94.24 USD.

## Next steps (in order)
1. With the owner's OK (about 1.5-2 USD), run Actions > agent-trial, live, same-buyer. Read "by box, draft", "costing of the draft" and "score vs R&D" in the log.
2. If unexplained items stay high (trial 3: 29, earlier 2-6), find which parts the draft leaves out. Trial 3 missed: drawer-face strips, the base side frame, klos. Also decide whether the resolver should only take the longest items.
3. Remaining size misses in trial 3:
   - dust panel (thin MDF got +10);
   - drawer box parts;
   - base strips;
   - base front and back frames read as 483 instead of 516 (trial 1).
4. Ask R&D for holdout drawings: every result so far is on one in-sample synthetic product.

## Decisions made
- D-25: measuring onto drawn lines was built, measured on a live draft, found worse, and switched off.
- D-26: the drafter writes costing sizes with the rulebook's spares (prompt drafter-6, then drafter-7).
- D-27: at the token cap, the optional AI steps stop and the draft is still costed.

## Open questions for the owner
- OK to spend about 1.5-2 USD per live trial to measure each drafter change?
- Who reviews pull requests? This branch is also production: every push deploys.

## Watch out
- Live trial spend this session: 1.40 + 1.04 + 2.03 = about 4.5 USD.
- All results are on the synthetic NI1, which is in-sample: never report them as a blind test.
- Engine tests must run with `engine/.venv/bin/python -m unittest discover -s tests` (the system Python lacks the packages).
- The worker is always on (D-21): watch Neon's monthly compute allowance.

## Uncommitted work
- none

## Links
- Production: https://rnd-engine.vercel.app · Pull request: none · Trials: GitHub Actions runs 48365867511, 48368695279, 48370241082
