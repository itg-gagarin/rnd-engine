# Handoff: Integra MBF costing engine
Written: 8 Dec 2026 · Branch: main (first commit not made yet) · Step: 4 (Build) · Slice: 1 Engine v1.0

## Where we are
Engine v1.0 is built and checked in a cloud workspace. It gives the same results as v0.9, and the team can now tune it through files in `engine/standards/` without touching code. All project documents are in this Starter Kit layout. Nothing is committed or pushed yet: the owner creates the private GitHub repository from this folder.

## Done this session
- One settings file for every threshold (`engine/standards/engine_settings.json`, defaults = v0.9), with `python -m ladder.tune check-all`.
- One run command for any product (`python -m ladder.run_product`), with a run summary, `--until 0` to list the notes for the reader, and product files for NI1, DR1 and a synthetic example.
- Regression check (`python -m ladder.regress`) and baselines (partial for NI1 / DR1, because their DWGs were not in the upload).
- Learning with approval (`python -m ladder.learn`): causes sheet, evidence, tier suggestions, new rulebook version only when a person approves.
- Claude API reviser: key from `.env` only, proposals saved for review, unsafe ones rejected. Tested with a fake reply, not yet with the real key.
- Fixes: MBF keeps its totals after the as-drawn sheet; same-name line matching in scoring; flag wording; portable paths.
- Docs: BRIEF, SPEC, PLAN, DECISIONS, TEST, CHANGELOG, and `docs/engine/` (how to run, tuning, reader guide, Claude API, rulebook, checklist, costing standard). Workbook passwords removed from the copied costing standard.

## Not finished
- Full baselines for NI1 and DR1 need their DWGs in `engine/products/<name>/dwg/` (then `python -m ladder.regress --save`).
- The real Claude API key has not been tested (`python -m ladder.llm ping`).

## Next steps (in order)
1. Owner: create the private repository in your own GitHub account, add the DX lead, commit this folder. Do not commit `.env` or any DWG.
2. Set up WSL + `engine/setup_ubuntu.sh` (docs/engine/HOW_TO_RUN.md section 1), put the key in `.env`, run `python -m ladder.llm ping`.
3. Put the NI1 and DR1 DWGs in their `dwg/` folders, run `python -m ladder.regress`, then `--save` to make full baselines (plan slice 2).
4. Ask the DX lead to approve D-01 (Python stack exception) and D-02 (Anthropic API).
5. Ask R&D for the 8-10 blind holdout products (plan slice 4).

## Decisions made
- D-01 to D-06 in docs/DECISIONS.md (stack exception and Anthropic API pending DX lead; tuning through files; no automatic learning; drawings out of GitHub; platform on hold).

## Open questions for the owner
- Owner and reviewer names for CLAUDE.md and the README.
- MBF columns D / E / F: as drawn or as cut?
- Where do buyer DWGs and R&D workbooks live for the team (shared drive path)?

## Watch out
- The project doc "Nightstand costing standard" in the claude.ai project still contains the R&D workbook password in plain text; remove it there.
- Accuracy figures rest on 2 blind tests (NI1, DR1): treat them as about ±10 points.
- Old per-product scripts (`products/*/run_v*.py`, `make_bom*.py`, `run_demo.py`) use paths from the original workspace; they are history, use `run_product`.

## Uncommitted work
- everything (new repository)

## Links
- Preview: none (no Vercel project) · Pull request: none yet
