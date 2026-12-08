# Run summary: DR1-06261-1 WIDE DRESSER - BJS COLLECTION
Started 2026-12-08 15:07 · engine 1.0 · rulebook 1.0 (8e13d66eb02f) · buyer table buyer_BJS.json · price book price_books/april_2025_bjs.json · IN-SAMPLE
Settings: /home/claude/v10/engine/standards/engine_settings.json; changed from v0.9: none

| Stage | Result |
|---|---|
| 0 read | {"skipped": "NO DWG: notes, lists and pictures were NOT read (allowed only for regression checks)"} |
| 1-2 parts and material | {"passes": 3, "fixes": 35, "flags": 22} |
| 3-4 redraw and reconcile | {"skipped": "no views file or no DWG: the parts were NOT checked against the drawing"} |
| 5 cost | {"recalc": "success", "formula_errors": 0, "totals": {"dm": 187.448, "price": 299.9168, "added": 0, "selling": 299.9168, "fx": 16000}, "flags": 43, "rule_changes": 72} |

Files: MBF_costing.xlsx, bom_final.json, changes.json, ladder_report.xlsx, product.json
