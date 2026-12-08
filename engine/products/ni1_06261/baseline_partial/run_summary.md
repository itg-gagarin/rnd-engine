# Run summary: NI1-06261-2 NIGHTSTAND - BJS COLLECTION
Started 2026-12-08 15:07 · engine 1.0 · rulebook 1.0 (8e13d66eb02f) · buyer table buyer_BJS.json · price book price_books/april_2025_bjs.json · IN-SAMPLE
Settings: /home/claude/v10/engine/standards/engine_settings.json; changed from v0.9: none

| Stage | Result |
|---|---|
| 0 read | {"skipped": "NO DWG: notes, lists and pictures were NOT read (allowed only for regression checks)"} |
| 1-2 parts and material | {"passes": 3, "fixes": 5, "flags": 16} |
| 3-4 redraw and reconcile | {"skipped": "no views file or no DWG: the parts were NOT checked against the drawing"} |
| 5 cost | {"recalc": "success", "formula_errors": 0, "totals": {"dm": 55.0476, "price": 88.0761, "added": 0, "selling": 88.0761, "fx": 16000}, "flags": 36, "rule_changes": 42} |

Files: MBF_costing.xlsx, bom_final.json, changes.json, ladder_report.xlsx, product.json
