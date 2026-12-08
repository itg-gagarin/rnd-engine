# Rulebook v1 and test protocol (27 Nov 2026)

Engine file: `standards/rulebook_v1.json`; gate: `ladder/rulebook.py` (on by default, `use_rulebook=False` for the old behaviour). Report: `Rule_patterns_all_samples.xlsx`.

## Evidence base
- 15 R&D product sheets: 7 nightstands, 3 chests, 4 dressers, 1 side table. Variant sheets of one product are not counted twice.
- 6 buyer families, 7 collections: C&B (Nantes and Lucian, with CB2 and Crate & Barrel counted as one buyer), Uttermost 3699-031, Hollan House Curated Craftsman, AW Laurel Hills, BJS / Twigs Road NI2-01041, Moonsonblue Modern Bedroom.
- 6 nightstand drawings re-read: Nantes, Lucian, Uttermost (PDF), Hollan, AW, NI2. Moonsonblue has no drawing in the project.
- Production BOM file (116 nightstands, 17 buyers) used only as a weak cross-check. The item names carry no sizes.
- Rates are averaged per product, then per buyer.

## Tiers
- **Tier 1, apply:** at least 3 buyers, at least 80% hit, no buyer below 50%. A named structural exception (bent HF face, K/D legs) is allowed and is flagged when that construction is present.
- **Tier 2, look up:** stable inside a buyer but different between buyers. Applied only when a buyer or collection table exists; otherwise FLAG.
- **Tier 3, flag only:** seen on 1 buyer. It never changes a number.

## Result
41 rules tested: 32 Tier 1, 8 Tier 2, 1 Tier 3. On top of those, 14 per-buyer values (all Tier 2).

### Tier 1 (apply)
- **Board and veneer sizes:** skin +10, veneer +20.
- **Core strips:** long strips run the full skin length; cross strips are net.
- **Cross members** are derived from the overall W. The deduction itself is a collection value.
- **Carton** +95 / +95 / +120. Exception: K/D product.
- **Skid** 15 thick × carton L / W.
- **Drawer:**
  - face = drawer assembly +10;
  - box front / back = L − 25 + 10;
  - box height = face − 15 to 25 (exact offset per buyer);
  - sides = depth − 12 to 26 + 10;
  - bottom = box − 12 on both sides;
  - box in LVL, bottom MDF 3;
  - 8 corner klos + 4 klos 150 + 1 support per drawer, or 12 + 6 + 2 when the drawer is wider than ~650 (this threshold was fitted on this data).
- **Drawer box from the face rule.** The drawn box label is never used: 5 of 5 drawings that have one.
- **From the drawing:** overall size (5 of 6) and drawer face (4 of 5).
- **Back stiles** exist on framed backs.
- **Chests and dressers** always carry a counterweight, bought as tekel pieces.
- **Material:** hidden solids mixwood, visible solids in the face species.
- **Hardware:** name plate, anti tipping, 4 glides, 1 slide set per drawer.
- **Packing:** 8 corners.
- **Finishing:** back panel c; inner frames d / cd.

### Tier 2 (per buyer or collection)
- **Price structure:**
  - C&B, BJS: (DM + hw + packing) / 0.605;
  - Moonsonblue: / 0.625;
  - Uttermost: DM / 0.58;
  - Hollan, AW: DM / 0.66 + ADDED COST.
- **Exchange rate.**
- **Packing set and middle count.**
- **Finishing code on visible assemblies:** bc, except AW cd and Hollan b.
- **Core board:** MDF for BJS and Moonsonblue; PB for C&B and Hollan; mixed for AW.
- **Back frame wood:** mixwood, except C&B Nantes and BJS mahogany.
- **Back panel:** frame +10, except Hollan and AW, where it equals the frame.
- **Nightstand counterweight:** Hollan and AW only.
- **One carcass height:** AW, Hollan and BJS only.
- **Strip widths, klos length, skid width, drawer face board, screws.**

### Tier 3 (flag only)
- Labour lines (ongkos bubut / HF): BJS only.
- AW-only lessons: molding wraps, no base frame, V-board.
- Blank allowances for turned parts.
- The "klos 350 × 4" rule.

## Lessons that were overfitted
35 lessons re-tested: 17 kept, 7 demoted, 2 narrowed, 1 split, 1 reversed, 6 flag only, 1 lookup.

- **Reversed:** "hidden cores are MDF even when the list says PB" (from AW and NI2). The data says to follow the material list: 3 of 5 buyers cost PB cores.
- **Demoted to Tier 2:**
  - nightstand counterweight;
  - one carcass height;
  - hardware in ADDED COST and the / 0.66 price;
  - visible assemblies = bc;
  - back frame mahogany;
  - face bands;
  - skid board family.
- **Narrowed:** the A16 lock. It now covers only overall size and drawer face. R&D overrides hidden-part labels (box, dust, back).

## Test protocol (from now on)
1. Freeze the rulebook version before a test (`rulebook_v1.json`, git or zip).
2. Write the predicted scores (identified, material, size, part score, price ±%) before opening R&D's sheet.
3. Run the engine with the gate on. Tier 2 rules apply only if that buyer has a table.
4. Score against R&D. Report only out-of-sample products, i.e. products whose sheet was not used to set any tier.
5. Then update. A new rule enters as Tier 3. It is promoted only when it would have helped a product from another buyer (leave-one-buyer-out).
6. Rerunning a product after seeing its sheet is not a test. Label it "in-sample".

## Next samples to ask R&D for
8–10 products with the DWG and the MBF from the same revision, mixing buyers. Start with:
- the Moonsonblue nightstand drawing (its sheet is already in the BJS file);
- one more Uttermost, AW and Hollan piece each;
- 2–3 new buyers.

Keep 3 for development and run the rest blind, one at a time.

Decision gate: if out-of-sample size is at least 75% on known collections, build around the R&D template. If it is lower, collect collection standards and layout numbers from R&D.

## The 6 engine stages (from 27 Nov 2026)
| Stage | What | Engine |
|---|---|---|
| 0 | **Read everything:** all notes, the material and hardware lists, labels and embedded pictures. Anything not acknowledged is a BLOCK. | `ladder` rung 0, `inventory.py` |
| 1 | **Parts and sizes:** every part gets its NET boxes (as drawn, in product X/Y/Z mm) plus a costing size from the spare rules. | rung 1 + rulebook gate |
| 2 | **Material:** the material list line by line, hidden / visible solids, veneer rows. | rung 2 |
| 3 | **Redraw:** the breakdown is drawn back into the DWG views, on the DWG coordinates (DXF + a side-by-side PNG). | `redraw.py` |
| 4 | **Reconcile** the redraw with the DWG. | `reconcile.py` |
| 5 | **Adjust and final costing:** every R1/R2/R3 finding is either fixed in the breakdown (with a change log) or kept with a rule reason; then the cost stage runs with the buyer table, then the MBF. | rung 3 + `mbf.py` |

Stage 4 runs these checks:
- **R1 part support:** how much of a part's outline lies on a DWG line.
- **R2 unexplained lines:** DWG lines that no part explains, i.e. a part may be missing.
- **R3 costing vs net:** the costing size is too far from the drawn size plus a known spare.
- **Labels:** each labelled dimension is compared with the redrawn part.

First product: NI1-06261-2 (BJS).
- **Pass 1 → pass 2:** share of drawing lines explained by a part went from 87 / 71 / 77 / 74% to 90 / 74 / 82 / 78% (front / side / plan case / plan base).
- **Labels:** 19 of 19 labels equal the net size.
- **Adjustments (5):** added lower front stiles and K/D bolt cleats; the top front rail is 40 high; the top strips are 516 net; the ledge runs the full 610.
- **What is left unexplained:** drawings of hardware (slides, bolts) and the turned-leg profiles.

## Blind test log
| Product | Rulebook | Predicted part score / price | Actual | In range |
|---|---|---|---|---|
| NI1-06261-2 (BJS) | v1 + 6 stages | 68-78% / +/-12% | 70% / +1.6% (in R&D workbook: parts -0.9%, full -9.5%) | yes |
| DR1-06261-1 WIDE DRESSER (BJS) | v1 + engine v0.7 | 62-75% / R&D price 300-345 USD (Low confidence: 4 hardware lines unpriced) | 67.2% (identified 94%, material 94%, size 54%) / R&D 286.49 USD; my breakdown in R&D's workbook +2.7% (parts), -8.4% (full, 4 lines unpriced) | part score yes; price no (below) |

Note: the price was right partly by luck (template +10.3, hardware -8.0). Score price in the R&D workbook as well as on the engine's own sheet.

## Engine v0.6 (27 Nov 2026) - stage 4 must close, hardware layer, second redraw
- **Stage 4 closure gate** (`reconcile.closure`): every unexplained DWG-line cluster of 80 mm or more must be resolved before stage 5 can run. It is resolved by a part, a detected fastener, a turned profile, or a written reason in `resolutions.json` with a crop. Any cluster left UNRESOLVED blocks stage 5.
- **Hardware layer** (`hardware_detect.py`): finds threaded fasteners drawn on the DWG, ignores turned-leg profiles, and counts them in 3-D from the front and side views. If the drawn count is higher than the costed bolts, it is flagged and the bolt line is raised. Small drawn items (dowels, screw heads) are flagged against the hardware list.
- **Second redraw "as R&D costs it"** (`rnd_layout.py`):
  - Buyer layout habits are sizes R&D takes from the overall product size. A habit seen on 2 or more of the buyer's products is applied as Tier 2, and the drawn size is kept in a dual table.
  - A habit seen once is flagged only.
  - Habit parts (undrawn klos) are always flagged, never costed silently.
- **Result:** NI1 in-sample rerun (not a test):
  - part score 70 -> 73%, identified 89 -> 91%, size 63 -> 66%;
  - price in R&D's workbook: -9.5% -> -6.1% with my hardware.
- **Still out of reach from the drawing:** R&D member widths, R&D material swaps, undrawn klos. These need more R&D sheets per buyer.

## Engine v0.7 (27 Nov 2026) - read how the drawing is drawn; price block cleaned
- **Drawing-convention reader** (`ladder/conventions.py`, stage 0b):
  - Every HATCH (ANSI31 on layer "Hidden" in BJS drawings) is a **cut section of one part**. Its boundary gives that part's section (T x W) in the view. The **colour** separates neighbouring parts; the **angle** is grain. Colour is NOT a material code (c30 is both mahogany front rails and mixwood back frame) - material always comes from the material list.
  - An **X-box** (rectangle with both diagonals) is a solid block cut across (klos, spacer, cleat).
  - A hatch outside the product outline is a **detail** drawn beside a view - evidence, not a part.
  - **Stage-4 rule R6:** every hatched section and X-box must be covered (>= 60%) by one part rectangle, or carry a written resolution in `conv_resolutions.json`; otherwise stage 5 is blocked. Check image `conventions.draw` (sections filled by colour, uncovered ones in red).
- **Drawer rule for several drawer types:** a drawer part carries `dw` (index into the layout drawers); each type is sized from its own face; wide drawers (> 650) get 12 corner klos + 6 klos 150 + 2 supports (S11-S13).
- **Listed materials are locked:** a part the material list names (e.g. LEG SUPPORT solid mahogany) is not changed by B4 (hidden -> mixwood).
- **Layout habit "top width + 10"** now uses the TOP width (`layout.top_W`), not the overall width; same result on NI1 / NI2, correct on DR1 where the feet are wider than the top.
- **Price block:** for every product the MBF no longer carries Total Test Cost Forecast (row 289), Total Transport & Custom & Shipping (row 290), SELLING PRICE khusus HNM (row 291) or their calculation blocks (B296:H323). The price is SELLING PRICE (W288). W264:W288 never referenced them, so prices are unchanged (NI1 rerun: same flow, 0 formula errors).
- **DR1-06261-1 (first dresser, blind):** 55 part lines in 11 assemblies; 102 sections + X-boxes all covered (98) or resolved in writing (4); 71 line clusters all resolved; selling price 282.59 USD on priced lines (DM 176.62 / 0.625). Unpriced: handle VNA10891S x 11, full-ext slide 45 x 350 x 4, t-nut x 6, concrete tile x 6. Stage 4 changed the breakdown three times (continuous back rail, drawer supports 12 x 40 at their drawn positions, counterweight tiles).

## DR1 result and engine v0.8 (27 Nov 2026)
R&D file "BJS - DR1-06261-1 WIDE DRESSER 26 Okt 2026 Rev. 2 add counter weight", sheet "(SIDE-" (BJS, side mount non soft close = the drawing hardware list).
- **Blind v0.7:** part score 67.2% (predicted 62-75%), identified 94%, material 94%, size 54% (predicted 55-70%). Price: R&D 286.49 USD, below the predicted 300-345.
- **The R&D sheet is an older layout than the drawing:** drawer depth 420 (drawing 350 box), wide faces 740 x 219 (drawing 749.5 x 208.5), counterweight 795 x 270 (drawing 692 x 286), top strips 5 x 40 (drawing note N486: 6 x 60). 12 of 53 R&D lines differ for this reason only; they are not learned from.
- **v0.8 (in-sample, NI1 + DR1 evidence):** part score 67.2 -> 79.1%, size 54 -> 72%. NI1 rerun 72.9 -> 76.7%. In R&D's own workbook (R&D 286.49): v0.7 parts 294.34 (+2.7%) -> v0.8 281.18 (-1.9%); v0.8 full 291.17 (+1.6%) - hardware +6.2 USD (drawing counts JCBC 16 / insert nut 22 / cross dowel 16 / hanger bolt 5 vs R&D 10 / 6 / 5 / 1) offsets parts -5.3 USD. Engine's own MBF 300.38 (+4.8%, price book vs R&D Cost sheet).
- **Changes:**
  - v0.7 "top width" change reverted: R&D uses the OVERALL width (1626 + 10). Only R&D sheets may change a buyer habit.
  - Habits need >= 2 products and >= 75% agreement (side skin W and front stile L now flagged).
  - New BJS habits: top side frame 45, top long strips = skin L - 2 x side frame, top front rail = overall W, drawer profile 10 x 20, drawer klos 150 = 12 x 12, drawer support 12 x 50, frame peluncur 18 x 50 x side skin W, back frame members 40.
  - Side frame layout (BJS): 2 full-length stiles per panel, rails between.
  - Habit part "klos peluncur blk" costed (one per side runner frame).
  - Solid sections written T <= W; carton W+95 / D+95 / H - K/D feet + 120; short skids ceil(L / 400).
  - Offcut model (`ladder/offcut.py`): 38 of 44 R&D lines agree (in-sample fit).
  - Open frames finished per member; BJS finishing uplift 0 (template +15%).
  - Hardware price table extended; longest price key wins.
- **Not learned (one product or contradicted):** klos in 350 pieces, back frame copying the front frame, foot blank = diameter, profile L = face + 10, R&D hardware counts.

## Engine v0.9 (30 Nov 2026) - team recheck of DR1 against the DWG
The team checked the v0.8 MBF against the DWG and marked 35 fields with a corrected value.
- **MBF v0.8 matched 3 of 35.** The MBF shows COSTING sizes (drawn + 10, buyer habits, BJS drawer formula, board stock thickness 6 / 9 / 15 instead of drawn 7 / 9.5 / 15.5). The blind pass had already extracted 16 of the 35 correctly from the DWG, but the MBF did not show them.
- **Real reading errors (fixed in reader pass 2):** label used where the hatched section disagrees (side panel 731 vs 724); drawer box sides from labels (160 / 180) instead of the side section (157 / 177); front rails from the plan stile (1540) instead of the front section (1534); drawer klos and supports never measured (60 / 336 assumed, drawn 40 / 326); joint direction of side frame and drawer profiles guessed the wrong way.
- **v0.9 DWG net = team on 26 of 35.** Of the 9 left: 3 where the DWG shows another value (top strips and top back frame 1534, not 1580; wide drawer side 350), 2 within 1-2 mm, 4 need a convention (face board at full face or between the profiles; note N486 60 vs drawn 50; "125").
- **New rules:** A19 a size measured in the view where the part edges are drawn beats a label and a rule (a disagreeing label is flagged); A20 every part in the as-drawn list must have measured geometry, otherwise it is marked NOT DRAWN.
- **New output:** `ladder/asdrawn.py` adds sheet "DWG net (as drawn)" to the MBF: drawn T / W / L / qty beside the costing size and the reason they differ.
- **Open:** which size the team wants in the costing sheet columns D / E / F - as drawn, or as cut (drawn + 10, R&D practice).

## Engine v1.0 (8 Dec 2026) - tunable from the team's side, one run command, Starter Kit
- **Same results as v0.9:** run side by side on the NI1 and DR1 parts files and synthetic drawing geometry, every output was identical except the wording of one flag message (`docs/TEST.md` T-01).
- **Thresholds in a file:** `engine/standards/engine_settings.json` holds every threshold that was hard-coded: stage-4 block size, line tolerance, cluster size, section cover, fastener detection, habit `min_products` / `min_agreement`, scoring tolerances, Claude model. Defaults = v0.9. `python -m ladder.tune check-all` validates every team-edited file; `python -m ladder.regress` shows a change's effect on every stored product before it is accepted. Guide: `docs/engine/TUNING.md`.
- **One run command:** `python -m ladder.run_product products/<name>/product.json` replaces the per-product `run_vXX.py`. The run summary records the rulebook version and sha, the settings file and every setting changed from v0.9, and the prediction when given. `--until 0` lists the notes for the reader.
- **Learning with a gate (protocol steps 4-5 in code):** `python -m ladder.learn causes | collect | suggest | approve`. Evidence = each rule change compared with R&D's value; in-sample runs are stored but not used; suggestions need 5 changes on 2 products; a person approves a tier change into `rulebook_v<N+1>.json`. Buyer habits (L1-L5) are tuned in the buyer table, not the rulebook.
- **Claude reviser:** key only from the environment or a local `.env`; proposals saved to `llm_proposals.json`; unsafe proposals (locked size, unknown part or field, wrong type) rejected; `llm.auto_apply` false by default. `docs/engine/CLAUDE_API.md`.
- **Fixes:** the MBF keeps its calculated values after the as-drawn sheet is added; scoring pairs lines with exactly the same name; flag text when a buyer table is loaded but does not cover a Tier 2 rule; portable paths.
- **Open (from v0.9):** which size the team wants in the costing sheet columns D / E / F - as drawn, or as cut.
