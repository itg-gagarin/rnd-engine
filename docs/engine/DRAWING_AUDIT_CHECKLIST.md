# Drawing audit checklist before a costing is final (v1.3, 27 Nov 2026)

> **Read with the rulebook (8 Dec 2026).** Several items below were learned on one product and were later re-tested on 15 R&D sheets from 6 buyer families. Where this checklist and `RULEBOOK_AND_TEST_PROTOCOL.md` disagree, the rulebook wins:
> - **B8 / R1 (hidden cores = R&D standard MDF) is reversed:** follow the material list; 3 of 5 buyers cost PB cores.
> - **Demoted to Tier 2 (only with that buyer's table):** A12 / R2 one carcass height, R6 nightstand counterweight, R9 / C9 hardware in ADDED COST and DM / 0.66, visible assemblies = bc, back frame mahogany, face bands, skid board family.
> - **Tier 3 (flag only):** A13 / R4 blank allowances for turned parts, A14 / R8 molding wraps, A15 no base frame, V-board, "klos 350 x 4".
> - **A16 narrowed:** the lock covers overall size and drawer face; R&D overrides hidden-part labels (box, dust, back).
> - **Added in v0.9:** A19 a size measured in the view where the part's edges are drawn beats a label and a rule; A20 every part must have measured geometry or is marked NOT DRAWN.

Run in this order: **Parts → Material → Cost**. Every item gets PASS / FIX / FLAG and the view or cell it rests on.
Origin = the past mistake that created the check.

## Part 0 - Read everything first

| Code | Check | How | Origin |
|---|---|---|---|
| A0 | Text completeness | Count DWG entities by type. Read ALL MTEXT/TEXT anywhere in the file (also outside the sheet frames and inside blocks, with no de-duplication), block ATTRIB values (title block), MULTILEADER text, OLE / embedded images, PDF and image underlays. A material list / sample note is the authority for VISIBLE materials (species, veneer, visible frames, drawer box, counterweight boards); hidden cores stay on the R&D standard (MDF 15 two-layer top core, full 15 drawer face) - back-test #2 (N26). Template leftovers (other products' underlays, images, texts) are listed and ignored on purpose | AW p1-p3: a material list block dated 14 Nov 2026 beside the top view, sample notes left of sheet 1, 3 leader notes, title block values and an embedded photo were never read; render boxes cut them off |

## Part 1 - Parts (what exists, how many, what size)

| Code | Check | How | Origin |
|---|---|---|---|
| A1 | Revision and size lock | Drawing revision/date matches the costing; overall W x D x H from drawing = spec; carton derived from it | Hollan #1: used mock-up 432/711 vs R&D 420/703 |
| A2 | View inventory | List every sheet and view (buyer views, sections, plan/top/bottom/base, details, confirmation sheets) and every label text. Each labelled part must become a line | AW p1: never opened the bottom/base views at full size |
| A3 | Chains close | Every dimension chain (height, width, depth) adds up to the overall size; write the sum | AW p1: back chain 40/64/40/267/40 = 451 read as 528 |
| A4 | Two-view rule | A member's shape, count and extent is decided only after seeing it in two views (elevation + plan or section). Critical on posts, legs, back corners | AW p1: 4 full-height octagon posts from the buyer elevation; plan shows 2 front half-octagon pilasters 89 x 46 x 528 + 4 separate feet |
| A5 | Hidden structure sweep | Front stiles, rails, frieze; runner frames + holders; corner / top / base klos; bottom (dust) panel; back frame rails (count them); counterweight box; centre supports | Hollan #1: missed runner frames, klos 350, counterweight; AW p1: missed front stiles and frieze |
| A6 | Overlays and applied parts | Moldings and their wraps around posts, drawer-face tempelan / lists, top edging on shaped corners, base beads | Hollan #1: missed tempelan; AW p1: face band written in a note but no line |
| A7 | Note → line | Every construction fact written in a note or comment must exist as a costing line (or be marked "not costed" with reason) | AW p1: "+ mitred list" noted, never costed |
| A8 | Count from plan views | Quantities of klos, braces, glides, legs, panels are counted on plan / bottom / base views, not assumed | AW p1: klos 200 drawn x4, costed x2 |
| A9 | Solid lengths | Solid frame lengths = clear span or drawn length; no +10 and no tenon allowance. +10 only on board skins and faces | Hollan #1 (N2) |
| A11 | Costing layout question | Before sizing, ask: does the costing follow the DWG construction sheets or an R&D layout? Back-test #2: R&D costed drawer 427 / 412 x 360 while the DWG confirms 468 / 445 x 325 | Back-test #2 (N27) |
| A12 | R&D size conventions | Size all verticals from one carcass height (H - top - feet + 10), all cross members from one inner width, depth members = inner depth + 10; counterweight = full back | Back-test #2 (N15-N17) |
| A13 | Shaped solids at blank size | Posts, bun feet, turned / tapered parts: cost the blank, not the finished section (AW: 46 x 89 -> 52 x 100; 89 x 114 -> 90 x 90 x 120) | Back-test #2 (N23) |
| A14 | Molding wraps | Moldings that turn round posts = short pieces (moldings x faces x posts) | Back-test #2 missed line (N24) |
| A15 | Precision: no parts R&D builds from panels | Do not add base frame sides/back, front molding bands, overlay accents when the side panel / front rails already cover the zone | Back-test #2: 16 extra lines (N25) |
| A10 | Assembly rows | Each RAKITAN row = finished assembly size from the drawing; children sum back to it | Hollan #1 (N1) |

## Part 2 - Material (what each line is made of)

| Code | Check | How | Origin |
|---|---|---|---|
| B1 | Spec board list reconciled both ways | Every board / thickness in the spec is used somewhere; every board used is in the spec or flagged | AW p1: PB 9 put on counterweight; drawn 9.5 side panels were the PB 9 |
| B2 | Layer sums | Measured layers add to the drawn thickness (top 7 + 31; face 23 + 6; side 16.5 frame / 9.5 panel) | Hollan #1: drawn imperial thickness used as-is |
| B3 | Stock thickness | Drawn thickness → stock (19.1→18, 22.2→20, 16.5→18, 4.7→3) | Hollan #1 (N3) |
| B4 | Visible vs hidden solid | Visible solid = mahogany; hidden / painted solid = mixwood | Nantes / Lucian convention |
| B5 | House patterns | Drawer box LVL 9 / 12, bottom MDF 3; counterweight MDF 21 frame; skid follows sheet board; offcut lines at $0 named | Hollan R&D (N7, N8, N12, B04) |
| B6 | Spec beats paraphrase only when explicit | Use a high-confidence rule over a loose spec phrase; use an explicit spec list over a rule | Hollan #1 (N13) |
| B8 | Hidden cores = R&D standard | Top core MDF 15 x 2 layers (sheet board family); drawer face full 15 board + applied band; even when the list says solid frame or MDF 12 | Back-test #2 (N18, N20) |
| B7 | Veneer coverage | Veneer lines exist for every face the spec names (top, sides, back, dust, drawer front, drawer bottom) + applied bands; size = board +20 | Spec + V01 |

## Part 3 - Cost

| Code | Check | How | Origin |
|---|---|---|---|
| C1 | Rule test | rule_test.py; each fail fixed or explained | Rule book v1 |
| C2 | Recalc | No new formula errors; inherited errors listed | xlsx gate |
| C3 | Wood slots | B15 / D15 / I15 not pointing at the same species | Hollan #1 double count +6.49 |
| C4 | Price basis | V2 month exists in Master Harga; FX; same month as the R&D sheet if known | Nantes / Lucian price drift |
| C5 | Top-5 cost lines second look | The five most expensive lines are re-checked against two views | AW p1: posts were 2/3 of mahogany and wrong |
| C6 | Category shares vs closest R&D sheet | Solid, boards, veneer, finishing, hardware, packing share of DM; hardware block vs ADDED COST | Plausibility gate |
| C7 | Hardware / packing from spec | Every spec item has a line; unpriced = yellow; packing set chosen by buyer | Lucian / Nantes packing error |
| C9 | Price structure | Hardware in ADDED COST; price = DM / 0.66 + added cost; tekel by weight (~1.4 kg each); V-board = length x 8.5 IDR; use the R&D hardware price list | Back-test #2 (N21, N28-N30) |
| C8 | Confidence and prediction | Each line tagged H / M / L with its view; score predicted before the R&D sheet is seen; range set from the last miss | Hollan #1 predicted 65-75%, got 44% |

## Part 4 - R&D convention cautions (learned from back-test #2 vs R&D AW sheet, 16 Nov 2026)

Run after Parts and Material, before Cost. Each one is a place where I followed the drawing and R&D did not.

| Code | Caution | Do this | Evidence |
|---|---|---|---|
| R1 | Material list vs R&D template | Material list sets the VISIBLE material families. Hidden cores (top core, drawer-face core) follow the R&D template; show the list version beside it as a flag | AW: 16 of 18 list items held; top core R&D MDF 15 strips (list: solid mixwood), face core MDF 15 (list: MDF 12) |
| R2 | Full-height convention | Carcass verticals (side skin, side frame, post, front stile, back stile, back panel, counterweight) = height - top - feet + 10, through the base band. Depth members = carcass depth + 10 | AW: 585 + 10 = 595 on 7 lines; 400 + 10 = 410 on 3 lines |
| R3 | +10 on full-length members | +10 on full-length boards and solids; clear-span rails stay net (opening - 1) | AW: 595 / 410 with +10; rails 472 for opening 473 (revises N2) |
| R4 | Shaped solids at blank size | Cost the rough blank of profiled / shaped solids, not the finished section | AW: post 52 x 100 for 46 x 89; feet 90 x 90 x 120 for 89 x 89 x 114 |
| R5 | Drawer box from R&D rules | Box front = face - 15, sides = drawer depth - 5, height = face - 10, bottom = box - 12. A drawn "confirmation" size that differs is a revision flag, not an override | AW: 412 / 360 / 195 / 348 x 400 from rules; drawn 445 / 325 / 188.5 ignored |
| R6 | Counterweight template | Full back size: 2 x MDF 6 covers + MDF 21 frame (N7), whatever bay is drawn | Hollan + AW |
| R7 | Consolidate like R&D | Merge drawn members into R&D-style lines (front = 3 rails carrying frieze, bands and base; top frame = 2 lines). Extra lines cut precision | AW precision 69%: 16 of 52 lines had no R&D twin |
| R8 | Small pieces around shaped posts | Molding wraps round shaped posts = small profile pieces (AW 10 x 20 x 40 x 24) | AW only line I missed |
| R9 | Hardware in ADDED COST | Hardware outside DM, +5%; use the buyer price list | Hollan + AW |
| R10 | Count purchased units, not drawn shapes | Tekel = pieces (~1.4 kg each), felt = m2, V-board = mm of length | AW tekel 4 (I drew 2 plates), felt 0.4 m2, V-board 8.5 IDR/mm |
| R11 | Same geometry? | Before scoring size, confirm the costing used the same drawing revision; a different revision caps size at ~55-60% | AW drawer 427 vs 468, side 585 vs 528 |

## Part 5 - Measure before convention (NI2-01041 run 2, 27 Nov 2026)

| Code | Caution | Do this | Evidence |
|---|---|---|---|
| A16 | A drawing size measured on geometry AND labelled is locked | Measure every member on 2 views (geo.py) before any convention rule runs. Locked fields: rules may FLAG, never FIX. AW-learned rules (side frame 80, klos 350 x 4, carcass +10 on back / dust) are defaults only when the drawing has no size | NI2 run 1: side frame 80 (drawn 45), back panel 183 -> 195 and dust 317 -> 406 by A12, klos 350 x 4 + 200 x 4 (drawn 250 x 4) |
| A17 | Labels name the thing they touch, not the nearest part | Read each dim's extension points before using its value | NI2: "16" was the drawer-face thickness, the spacer measures 15; "351" runs from the face back to the box back |
| C10 | Price book | A supplier price list goes in as a new Master Harga month (copy previous, change listed items, V2 = book date). List carried items. IDR items carried from another month are distorted by a new FX - say how much | NI2 April: packing / hardware carried at FX 15,000 add ~3.8 to price |
| C11 | Template FX bug | Matrix Price boards divide IDR by $D$5 (first month's FX) for every month: correct to the column's own FX before costing a month with a different FX | April FX 15,000 would understate boards by 14% |
| C12 | Labour + house hardware | Add ongkos bubut (10,000 x turned pieces), ongkos HF (50,000 per bent face), name plate, anti tipping; no hardware line may stay unpriced at pricing time | NI2 vs R&D: 26.7 USD of price missing |
| C13 | Price structure per buyer | BJS: (DM + hw + packing) / 0.605, FX 16,000; AW: DM / 0.66 + hw x 1.05. Take it from the buyer's last R&D sheet, never from another buyer | NI2 vs R&D |
| A18 | Applied profile vs post | A round section in one view may be a front applied profile; confirm back corners in plan before costing 4 posts | NI2: R&D 2 profiles 35 x 75, engine 4 posts |
