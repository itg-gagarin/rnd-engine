# Integra MBF costing engine v1.0

Turns a buyer DWG plus a reader's parts file into a checked parts breakdown and a recalculated Integra Material Breakdown Form (MBF), and scores it against R&D's costing when one exists.

The team-facing guides are in `../docs/engine/`: start with `HOW_TO_RUN.md`, then `TUNING.md`.

## Run a product

```
python -m ladder.run_product products/<name>/product.json          # full run: stages 0-5, MBF, reports
python -m ladder.run_product products/<name>/product.json --llm    # + Claude reviser on the open flags (needs ANTHROPIC_API_KEY)
python -m ladder.regress                                           # what a change does to every stored product
python -m ladder.tune check-all                                    # check every file the team edits
python -m ladder.learn causes|collect|suggest|approve              # evidence -> tier suggestions -> approved rulebook version
python -m ladder.llm ping                                          # check the Claude API key
```

## Stages

| Stage | What | Gate |
|---|---|---|
| 0 | Read everything: notes, material and hardware lists, labels, pictures (`inventory.py`), hatched sections and X-boxes (`conventions.py`) | every must-read note and picture acknowledged |
| 1-2 | Parts and sizes, material (`checks.py` rungs 1-2, rulebook gate `rulebook.py`) | |
| 3 | Redraw the breakdown on the DWG views (`redraw.py`) | |
| 4 | Reconcile with the DWG: part support, unexplained lines, cost vs net, hatched sections, drawn fasteners (`reconcile.py`, `conventions.py`, `hardware_detect.py`) | every cluster >= 80 mm and every section explained |
| 5 | Buyer habits (`rnd_layout.py`, `offcut.py`), cost rung, MBF + recalculation (`mbf.py`), as-drawn sheet (`asdrawn.py`) | |
| score | Match R&D's lines and score (`score.py`); only after the costing exists | prediction written first |

## Where the tunable values live

| File | Holds | Who changes it |
|---|---|---|
| `standards/engine_settings.json` | thresholds: when the engine blocks, flags, matches or applies a habit (`ladder/settings.py` lists every key, its default and safe range) | engine owner, after `regress` |
| `standards/rulebook_v*.json` | tier of every rule (1 apply, 2 buyer table, 3 flag only); new versions only through `ladder.learn approve` | engine owner + R&D |
| `standards/house_rules.json` | R&D house construction values (carcass +10, drawer offsets, klos, stock thickness, prices) | R&D |
| `standards/buyer_*.json`, `collection_*.json` | Tier 2 values and buyer habits, each with the products it was seen on | R&D |
| `standards/price_books/*.json` | a price month | purchasing / R&D |
| `products/<name>/product.json` | which files and tables one product run uses | whoever runs it |

Nothing in `ladder/` needs editing to tune the engine. A new kind of rule does need code: write it in a Claude Code session, add it as Tier 3, prove it on another buyer's product, then promote it.

## v1.0 compared with v0.9

Same results: v0.9 and v1.0 were run side by side on the NI1 and DR1 parts files and on synthetic drawing geometry for both. Every output was identical (parts, flags, clusters, fasteners, X-boxes, habits, costing totals: DR1 DM 182.67 in both). The only exception is the wording of one flag message. Intended changes:
- every threshold read from `standards/engine_settings.json` (defaults = v0.9 values);
- one run command (`run_product.py`) instead of a script per product; the old `products/*/run_v*.py`, `make_bom*.py` and `run_demo.py` are kept as history and use paths from the original workspace;
- the MBF keeps its calculated values after the as-drawn sheet is added (v0.9 saved the file without them, so some viewers showed blank totals);
- scoring pairs an engine line with an R&D line of exactly the same name (v0.9 could leave them unmatched, e.g. "klos 350" with a different quantity);
- flag text says "the buyer table does not cover this rule" when a buyer table is loaded;
- Claude reviser: key from the environment or `.env` only, proposals saved for review, safe-apply checks;
- learning (`learn.py`) and regression (`regress.py`) commands; portable paths.
