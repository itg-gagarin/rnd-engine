# SG Standard List (FU) – audit decisions, 21 Oct 2026

> Reference from earlier work in the same project (product classification for the standard list). Not used by the engine; kept here so all project documents sit in one place.

Source: testinggggg.xlsx (FU_Std_Hand, 1,920 rows), cross-checked against BOM_2024_2025_Classified.xlsx.
Output: testinggggg_AUDITED.xlsx (1,884 rows) with change log, FG reclassification, and findings.

## Taxonomy decisions
- "Other Furniture" removed (user decision: redistribute).
  - Mirrors -> Storage & Casegoods > Mirrors (MIR-xx)
  - Monsoonblue "Wall Divider" (BOM = shelf unit) -> Storage & Casegoods > Bookcases (merged into BKC)
  - Bath mats -> NON FURNITURE > Bath Accessories
  - FD folding screens / partitions -> NON FURNITURE > Room Dividers & Partitions (low confidence, to confirm)
- "Please specify" removed everywhere. New sub-categories: Seating > Sofas & Sectionals, Office & School Chairs, Ottomans; Tables > Game Tables; NON FURNITURE > Samples & Swatches, Building Components, Factory Equipment, Home Accessories, Boards & Wall Panels.
- Meeting tables and kindergarten tables -> Work Tables / Desks (matches Dubai Meja Rapat / Meja Siswa).
- Spelling fixed: Extention -> Extension; Entertaiment -> Entertainment.

## Open issues
- Tables > Accent Tables SG rows (ACT-xx) come from the RTG pedestal desk (x2) and an Alpine "Accent Table" whose BOM is an accent cabinet. Re-map at source before using them as a cost standard.
- Keyword classifier mis-filed 24 FGs; 18 of them carried "High" confidence and were never flagged for review. Example: "Antique Coffee" (a colour) was read as Coffee Table.
- Naming: 13 self-referencing L2; Rangka/Frame, Lis/List, Tonggak/Tiang/Pilar synonyms; position words applied inconsistently (56 cases).
- Counts now come from live formulas on an in-file "Hand Lines (Source)" sheet. The old external link to D:\ returned #VALUE everywhere.
