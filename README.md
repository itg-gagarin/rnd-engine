# Integra MBF costing engine
Claude Code keeps this file current.

- **What it does:** reads a buyer's DWG and a parts file, checks every part against the drawing, applies R&D's costing rules, and writes a recalculated Integra Material Breakdown Form (MBF) with the parts breakdown and the price. When R&D's costing exists, it scores itself against it.
- **Level:** 2 for the planned platform; today a command-line engine (no screens, no database) · **Owner / reviewer:** [to confirm]
- **Hosted in the accounts of:** [builder's name] (GitHub repository only; no Vercel or Neon project yet)
- **Live at:** not deployed · **Database:** none (files in `engine/standards/` and `engine/products/`)
- **How to run it on your computer:** Ubuntu or WSL2 Ubuntu on Windows. Run `engine/setup_ubuntu.sh` once, copy `.env.example` to `.env` and fill in `LIBREDWG_HOME`, put the Claude API key in with `python -m ladder.setkey` (hidden prompt, from `engine/`), then from `engine/`: `python -m ladder.run_product products/<name>/product.json`. Full steps: `docs/engine/HOW_TO_RUN.md`.
- **Tuning:** `docs/engine/TUNING.md` (thresholds in `engine/standards/engine_settings.json`, rule tiers, house rules, buyer tables, price books).
- **Scheduled jobs:** none
- **Secrets it needs:** see `.env.example` (names only)
- **Last session:** see `HANDOFF.md`

## Folders
| Folder | What |
|---|---|
| `engine/ladder/` | the engine (Python) |
| `engine/standards/` | everything the team tunes: settings, rulebook versions, house rules, buyer and collection tables, price books, learning evidence |
| `engine/products/<name>/` | one folder per product: `product.json`, the reader's parts file, views, resolutions, baselines; DWG in `dwg/` (not committed) |
| `engine/templates/` | the MBF form (rev 30-10-26) |
| `engine/tools/` | DWG conversion (LibreDWG), recalculation (LibreOffice), research scripts |
| `docs/` | brief, spec, plan, decisions, test log |
| `docs/engine/` | how to run, tuning, reader guide, Claude API, rulebook and test protocol, drawing audit checklist, costing standard |
| `docs/reference/` | related decisions from earlier work (SG standard list audit) |
