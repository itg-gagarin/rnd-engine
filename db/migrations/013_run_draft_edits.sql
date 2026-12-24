-- D-73 (24 Dec 2026): edits typed on the Costing page (part sizes, quantity, material, hardware, %, finishing) saved as a draft
-- on the run, so a page refresh or another computer keeps them. "Save and cost again" makes a new run from them as before.
-- {"parts": {"S05": {"qty": "1", "mat": "m"}}, "hardware": {...}, "factors": {"MARGIN": "7"}, "finishing": "none",
--  "saved_by": 3, "saved_at": "2026-12-24T..."}
ALTER TABLE run ADD COLUMN draft_edits jsonb;
