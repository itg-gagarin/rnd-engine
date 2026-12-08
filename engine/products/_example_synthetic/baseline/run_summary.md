# Run summary: SYNTHETIC TEST - NI1 parts drawn back as a DWG (pipeline check only, not an accuracy test)
Started 2026-12-08 15:06 · engine 1.0 · rulebook 1.0 (8e13d66eb02f) · buyer table buyer_BJS.json · price book price_books/april_2025_bjs.json · IN-SAMPLE
Settings: /home/claude/v10/engine/standards/engine_settings.json; changed from v0.9: none

| Stage | Result |
|---|---|
| 0 read | {"notes": 3, "must_read": 2, "pictures": 0, "segments": 1113} |
| 1-2 parts and material | {"passes": 3, "fixes": 5, "flags": 16} |
| 3 redraw | {"parts": 43, "missing_geo": []} |
| 4 reconcile | {"explained": {"front": 0.993, "side": 1.0, "plan_case": 1.0, "plan_base": 1.0}, "clusters": 2, "unresolved": 0, "sections": 0, "sections_uncovered": 0, "bolts_drawn": 0} |
| 5 cost | {"recalc": "success", "formula_errors": 0, "totals": {"dm": 55.0476, "price": 88.0761, "added": 0, "selling": 88.0761, "fx": 16000}, "flags": 39, "rule_changes": 42} |

Prediction (written before the R&D sheet): {'identified': 95, 'mat': 95, 'size': 90, 'part': 90, 'price_pct': 5}

Score vs R&D: identified 100%, material 100%, size 89%, qty 99%, part 93%, precision 100%
Price: {'dm': {'engine': 55.0476, 'rnd': 58.8991, 'diff_pct': -6.5}, 'selling': {'engine': 88.0761, 'rnd': 94.2385, 'diff_pct': -6.5}}

Files: MBF_costing.xlsx, bom_final.json, changes.json, hatch_sections.png, ladder_report.xlsx, product.json, redraw.dxf, redraw_vs_dwg.png, stage4_clusters.png
