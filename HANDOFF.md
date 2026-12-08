# Handoff: Integra MBF costing engine
Written: 8 Dec 2026, 08:45 UTC · Branch: claude/eloquent-heisenberg-qnqrce · Step: 3 (Plan) for the platform · Slice: P0 prerequisites (engine slice 1 built)

## Where we are
Engine v1.0 from the starter kit is in the repository and runs end to end in the Claude Code cloud workspace: the synthetic example goes through all 6 stages, builds the MBF (0 formula errors, 88.08 USD) and scores itself. The regression check shows 0 differences. The Claude API key can be entered, but no real key has been tested yet.

## Done this session
- Imported engine v1.0 (it already contains v0.9; only the DWG tools moved to `engine/tools/dwg/`).
- Built the DWG reader (LibreDWG 0.13.3) and installed everything; synthetic run, `tune check-all` and `regress` all pass (TEST.md T-07).
- New command `python -m ladder.setkey`: paste the Claude API key at a hidden prompt; it goes into `.env` (your user only, ignored by git) and is checked with one short call. 10 automatic tests (TEST.md T-08).
- New cloud environment `rnd-engine` (personal): new sessions get the DWG reader and Python packages installed by its setup script.
- Pushed the branch to GitHub.

## Platform (added later this session)
- Owner lifted the platform hold (D-08), chose GitHub Actions for engine runs (D-09) and Neon for files (D-10). The API key comes later.
- Written, not built: `docs/ARCHITECTURE.md`, SPEC section 7, PLAN slices P0-P8. **No platform code until the owner approves the plan.**

## Not finished
- Real API key not tested (`python -m ladder.llm ping`).
- The cloud environment's setup script is unproven until a fresh session starts on it (its steps were run by hand here and worked).
- Full baselines for NI1 / DR1 still need their DWGs (slice 2).

## Next steps (in order)
1. Owner: answer SPEC 7.6 Q1-Q4 (company login, first roles, git or database as master for tunable files, how long files are kept) and approve PLAN P-slices.
2. Owner: make the repository private (blocks slice P3: GitHub Actions logs are public on a public repository), record it under D-07.
3. Build slice P1 (skeleton, login, roles) on its own branch with a Vercel preview link.
4. Later: API key (GitHub Actions secret and `ladder.setkey` locally), `ladder.llm ping`, slice P8.
5. Engine: NI1 / DR1 DWGs for full baselines; R&D holdout products for the decision gate.

## Decisions made
- D-08 to D-10: platform hold lifted (plan first), engine in GitHub Actions, files in Neon.
- D-07: the repository is public, by the builder's choice, against CLAUDE.md section 4 (docs/DECISIONS.md).
- A Claude API key cannot be stored as a cloud "network secret"; in the cloud it goes in an environment variable on the personal `rnd-engine` environment (docs/engine/CLAUDE_API.md).

## Open questions for the owner
- Owner and reviewer names for CLAUDE.md and the README.
- MBF columns D / E / F: as drawn or as cut?
- Where do buyer DWGs and R&D workbooks live for the team?
- Open a pull request into `main` now? (none opened; `main` has no commits yet)

## Watch out
- **The repository `itg-gagarin/rnd-engine` is public.** Buyer names, price books, R&D price formulas and engine outputs for NI1 / NI2 / DR1 / AW are readable by anyone. Making it private later does not remove copies already taken.
- In the cloud, the key in an environment variable is readable by every command in that environment's sessions: keep the environment personal.
- Accuracy figures still rest on 2 blind tests (NI1, DR1): about ±10 points.
- Old per-product scripts (`products/*/run_v*.py`, `make_bom*.py`, `run_demo.py`) are history; use `run_product`.

## Uncommitted work
- none

## Links
- Preview: none (no Vercel project) · Pull request: none
