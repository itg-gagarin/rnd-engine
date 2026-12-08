# Brief: Integra MBF costing engine
Owner: [R&D costing lead - to confirm] · Date: 8 Dec 2026 · Level: 2 (CRUD app) for the planned platform; today a command-line engine

## The problem
R&D costs every new product by hand: read the buyer's drawing, break it into parts, size each part the way production cuts it, pick materials, and fill the Integra Material Breakdown Form (MBF). It takes a costing engineer hours per product, and two people can cost the same drawing differently. Many of R&D's habits (one carcass height for all uprights, +10 on board skins, the drawer box from the face, the offcut lines) live in people's heads, not on the drawing.

Example (no personal data): on the AW #4050-4010 nightstand, about 85% of the size difference between a careful reading of the drawing and R&D's costing came from R&D conventions that the drawing does not show, not from reading errors.

## Who uses it
| Role | Needs |
|---|---|
| R&D costing engineer | a first costing from the drawing in minutes, with every assumption visible and every unclear point asked as a question |
| Engine owner | to tune thresholds, rule tiers and buyer tables without code, and to see what a change does before accepting it |
| R&D lead | to trust the numbers: blind tests against R&D's own sheets, with predictions written first |
| Claude Code session | a clear contract for the parts file it writes, and checks that catch its mistakes |

## What changes when it works
- Out-of-sample size score at least 75% on products from collections R&D has already standardised (decision gate in `docs/engine/RULEBOOK_AND_TEST_PROTOCOL.md`).
- Selling price within ±10% of R&D's in R&D's own workbook on blind products.
- Time to a first costing for a nightstand-class product: from hours to under one hour, including a person's review.

## Out of scope
- Replacing R&D's sign-off: the engine drafts and checks, R&D approves.
- Writing anything to SAP, the ERP or the production BOM.
- Product families not yet taught (tables, chairs, beds, sofas, doors and glass) until each has its own template and 5-10 matched drawing + R&D costing pairs.
- ~~A web platform, until the decision gate is passed~~: hold lifted on 8 Dec 2026 (D-08); planned in `docs/PLAN.md` and `docs/ARCHITECTURE.md`, results shown as unvalidated until the gate is passed.

## Related systems
- Integra MBF Excel form (rev 30-10-26): the output.
- R&D costing workbooks (per buyer and collection): the answer key for blind tests; read-only.
- Buyer DWGs and material / hardware lists: the input; company-confidential.
- Price books (supplier price months), Master Harga in the form.
- SAP B1: not used; read-only if it ever is.
