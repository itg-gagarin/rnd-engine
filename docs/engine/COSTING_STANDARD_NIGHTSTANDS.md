# Nightstand R&D costing standard (v2.7, 27 Nov 2026)

> **History and evidence, read with the rulebook.** This is the working log behind the engine, copied from the project on 8 Dec 2026. Lessons learned on one product (mostly AW and NI2) are superseded by their tier in `RULEBOOK_AND_TEST_PROTOCOL.md`. Workbook passwords were removed from this copy (CLAUDE.md section 5); file paths such as `src/out/...` and `scripts/...` refer to the original working folder.

Workbook: Nightstand_RnD_Costing_Standard.xlsx (parametric: Input -> generated BOM -> Price List -> Summary).

## Goal (from user, 19 Nov 2026)
R&D wants AI to do the material/component breakdown and pricing, and find the most optimized costing, from the buyer's DWG only (old or new buyers) plus supporting context. The R&D costing of that product will NOT be provided (it is the target). Proposed context package: costing rule book mined from past costings, current price master + form, stock/hardware/packing catalogs, buyer profiles, a short per-product intake form, drawing conventions, and a review/feedback loop with blind back-testing on past products.

## Key rule (learned on Lucian + Nantes)
The team's costing follows production conventions, not the drawing, for hidden/structural parts. Drawing governs visible geometry (skins, overall sizes, counts, veneer faces). For hidden parts cost the team standard and show the drawing value beside it. Measured on Nantes: my costing followed the DWG on 96% of 27 checkable facts, the team's on 52%; my component score vs the team was 67%.

## Sources learned
- Uttermost 3699-033 (3) drawer, 711x432x711, pine + quarter-cut oak. Material list PDF (27 Aug 2026).
- AW #1110-430 Fluted 3 drawer, 660x432x705. BOM FU.AWC.0018.0005.00001 rev 30 Oct 2026.
- Coaster Roots 212432, 660x457x610. BOM 02.014.0015.0011.00001 rev 6 Aug 2024.
- User's costing 3699-031: "5. UT 3699-031 1 DRAWER NIGHT STAND 26 Okt 2026 Rev. 4 Opt With Mahogany.xlsx" (password-protected).
- CB2 647336 Davison Fluted Nightstand 610x381x584, BOM FU.CB2.0001.0019.00001 & FU.CB2.0004.0013.00001 rev 21 Sep 2026.
- Lucian / BurlWood nightstand 609x458x560, DWG Rev May 25 2026; user's costing test_cb_ns.xlsx (C&B, Rev 16 form, 27 Apr 2026).
- Nantes open nightstand CB2 (24481) DWG (several revisions; latest material list 12 Oct 2026 with counterweight; detailed dims in "UNTUK PLOTTER SAMPLE (TERBARU)" 5 Feb 2026). User form "Format Costing RnD Fix (rev 30-10-26)". User's costing: "16. CB2 SP27 - NANTES OPP COLLECTION CBSP27-083 to 091 15 Apr 2026 Rev. 15.xlsx" (password-protected), sheet "NANTES OPEN NIGHT STAND-" dated 12 Feb 2026 (other Nantes pieces in same file: dresser, side table, console, coffee tables).
- Packaging department packing BOMs + packing DWGs (23 Nov 2026): 559289 24" NS (Lucian, CB2 FU.CB2.0005.0005.00001), 562689 NS (Nantes, FU.CB2.0007.0001.00001), 647388 Isla NS (CB2 FU.CB2.0002.0003.00001), 223252 NS (Coaster Roots, brick + coaster versions), AWC 1110-430 3-drawer NS. The 559289 DWG is the packing drawing only (no construction).
- R&D working folder "NIGHTSTAND 24 INCH - REV AFTER REVIEW 08-08-2026" (RAR, 23 Nov 2026): BOM MENTAH NS.xlsx (Inventor parts list: assemblies A-G, 34 parts at net size; top 19 = MDF 9.5 skin + PB 9.5 strips 60), BurlWood 24" PROPOSE PDF 8 Aug 2026 (removes solid strip on back panel), explode views, Inventor .ipt/.iam names. 29 files failed to extract (HW MINTA KODE xls 0 bytes + 28 ipt/iam) - ask for ZIP.

## Input pipeline
- DWG: LibreDWG 0.13.3. If dwg2dxf drops ENTITIES ("BLOCK_HEADER *D first_owned_entity missing"), use `dwgread -O JSON` and scripts/jrender.py (model space + block inserts; DIMENSION act_measurement + xline points). Otherwise dwg2dxf + dxf_fix.py + ezdxf recover. Evidence crops: scripts/nantes_evidence.py.
- Some DWGs give empty entity names and empty text in JSON: run scripts/dwgprep.sh (jfix.py fills names from type numbers; dxftext.py injects text from the DXF by handle). Then dtxt.py / ddump.py list text and dimensions per region.
- MBF parsing + rule tests: scripts/mbf_parse.py (any Integra MBF -> JSON lines: assemblies, children, veneer, hardware, packing), scripts/rule_test.py (16 rules, pass/total + evidence), scripts/replay.py (leave-one-product-out re-scoring of earlier component tables). Work files /home/claude/work (rd.json 41 R&D sheets, rd_base.json 8 base products, mine.json).
- One DWG may hold many revisions: pick by material-list date; crossed-out sets obsolete. Confirm with user which revision the costing must follow.

## Standard rules (production BOM)
- Solid/mixwood: T+0.5, L+0.5, P+10. Laminated panels premill L+10, P+10; veneer = premill + 20. Thin MDF: net size. Kelipatan: blank x qty / N.

## Costing conventions (Integra Material Breakdown Form)
- Fill a copy of the user's own form; formulas price everything. Compare only on the same price basis.
- Form rev 30-10-26: Master Harga -> Matrix Price by month of V2 (exact month; Sep/Oct 2026 only). Wood slot index 15 = MF mahoni FSC $519; board selector m1 MDF CARB P2 FSC, p1 PB IMPORT FSC (15 $7.14, 18 $8.57), l = LVL (J2 must read "LVL SENGON CARB P2 NON FSC"). Veneer 10 MAHONY 0.6 FSC 24,375; 23 POPLAR 0.5 FSC rotary 46,812.5. Finishing bc = 3.0 x1.15. Price = DM / 0.58. V6/V7 must be filled.
- Rev 15 collection file (Nantes, Feb 2026): FX 16,000; MDF FSC 6/4.75/3/15 = $6.26/4.88/3.13/14.70; PB CARB P2 FSC 15/18 = $10.01/12.02; LVL 12 $23.22; mahoni FSC $675, mixwood $500; veneer 7 mahony 25,000, 52 poplar rotary 15,000; finishing NC Stn 4-Stp High A 4.5 B 4 C 3 D 2 (bc 3.5, c 3, cd 2.5) x1.2; price = DM / 0.605.
- Rev 16 (Lucian): FSC MDF 9 $9.10, PB p1 18 $12.02, LVL $23.22, mixwood $600, mahoni FSC $825; M1/P1 x0.95, veneer x0.9.

## C&B / CB2 team conventions (confirmed on Lucian and Nantes)
- Strips/frames: standard width 80 (Nantes) / 100 (Lucian), 3 cross strips, regardless of drawn width.
- Drawer box height = opening - ~20 (Nantes 171 -> 150, Lucian 122 -> 105); drawer face = opening - 2 x 3 (165); box depth = rev depth + 10.
- Offcut rules: secondary parts priced $0 from named offcuts (side frames + face in MDF 15 from skid sheet; back and drawer bottom from dust panel; bottom strips from top strips).
- Hidden/painted solid = mixwood (base frame 25x35, klos 300 18x18 x4, glide blocks 40x40x35, drawer klos, centre support 12x50); visible solid = mahoni FSC (profiles 25x26, dust/front/back rails 18x40 and 26x50).
- Drawer: LVL 12, corner klos 12x40x60 x8, klos 12x12x150 x4, centre support.
- Veneer: mahogany outside, poplar on every inside face incl. hollow side skins; strips poplar 1 side.
- Finishing per rakitan: visible bc, bottom+base c, inner frames cd, back c, dust c, drawer c.
- Hardware: handle pull 28,000 (Nantes) / 19,200 (Lucian); undermount SH-ABC single 350 = 39,744 or Hettich 105,000; mur nanas 4 @2,500; adj glide 4 @3,500; sekrup 150 @150; name plate 20,000; anti tipping 24,000.
- Packing: see "Packing rules" below.
- Other buyers: Uttermost 3699-031 (pine profiles 20x25, back frame 18x40, klos 15x15x350, styrofoam set); CB2 Davison (pine framing, skid 80 + ply klos).

## R&D breakdown logic and rule book v1 (23 Nov 2026) - doc "R&D costing logic, patterns & back-test projection - nightstands"
Chain: proposal material list -> Inventor model -> raw BOM (net sizes) -> MBF (RAKITAN rows at finished size with finishing type; child rows at cut size; offcut notes "AMBIL SISA POTONGAN"; veneer; hardware + packing house sets; price DM/0.605 or /0.58) -> PROPOSE value-engineering revisions.
Rule hit rates (8 base products / all 40 sheets): P01 carton 8/8, 40/40; H01 hardware set 40/40; F01 visible bc 14/14; D01 box = face-15 4/4, 13/13; D02 sides = depth-6..-10 4/4, 13/13; D03 LVL12 + MDF3 bottom 12/12; B06 skid 15x100 16/16, 74/80; V01 veneer +20 49/52, 240/256; P02 C&B packing set 35/35 C&B; B03 long strip = skin L, cross = skin W - 2 x strip 37/43, 208/224; F02 bottom/base/frames c/cd 25/29; B04 offcut $0 31/37, 147/169; B01 skin = finished +10 27/32, 124/157; B02 one strip width per collection 40/50, 152/238; B05 edging full skin length 16/21; D04 8 corner klos + 4 klos150 per drawer 6/8 (dresser 12+6).
Collection standards (NOT rules): strip 80 Nantes / 100 Lucian; edging 25x26 Nantes / 5x20 Lucian; corner klos 18x18x300 mixwood Nantes / 15x15x350 Lucian & Uttermost; rails 18x40 + 26x50 L = W-40 (Nantes); drawer box height face-25 Nantes / -22 Lucian / -16 Uttermost.
My earlier costings vs rules: B02 0/7, B04 0/9, D01+D02 0/4, B01 3/10, P02 4/15, H01 12/15, F02 4/8, B06 4/6; passed D03, V01, F01, P01.
Replay projection (rules applied, leave-one-product-out): Nantes (collection known) component part score 66% -> 89% (mat 84, T 84, W 84, L 94, qty 97, identified 100); Lucian (new collection) 65% -> 76% (mat 94, T 81, W 48, L 69, qty 89, identified 97). Cost-weighted re-priced: Lucian 75% -> ~91%, Nantes 70% -> ~92%. Packing ~97%, hardware ~98-100%. Chance of >=90% on every factor next round ~1 in 5; needs per-collection construction standard sheet + locked price basis.
Every new costing must pass rule_test.py (fix High-rule fails, flag Medium ones), recalc with zero errors, price basis check, and category-share plausibility (C&B NS: packing 28-33% of DM, hardware 14-18%).

## Packing rules (v1.5, 23 Nov 2026) - doc "Packing logic & patterns - nightstands"
Packing set is chosen by BUYER, never by form default (my Lucian/Nantes error: used form defaults; packing ~30% of DM, largest re-priced gap).

A. How R&D costs packing (36 C&B/CB2 sheets, 8 products, Rev 15+16; 3 Uttermost sheets):
- Carton FA = product +95/+95/+120 (36/36 + 3/3). Cost = (2L+2W+100)(W+H)/1e6 m2 x 25,000 (C&B) / 25,080 (Rev 16 Uttermost).
- C&B/CB2 set: aksesoris by product length (<=610 -> 50,000; ~660 -> 60,000; 1,140-1,270 -> 70,000; >=1,390 -> 90,000); polyfoam/stiker 20 @600; corner honeycomb 8 @8,500; middle honeycomb 16 (18-20 when length >=1,390; 14 once) @8,500; pengikat straping 1 @500. Skid (component section) MDF 15x100: 2 long at carton L + 2 short at carton W (4-5 short when L >=1,200).
- Uttermost set (= Rev 16 form default): styrofoam 0.2 x carton surface 2(LW+LH+WH) m2 @20,000; polyfoam/stiker/plakban 10 x that @1,000; corner styrofoam 8 + middle 12 @5,500; printing/hand tag/brosur/superdry/AI 20,000.
- New form 30-10-26 built-in packing (honeycomb by area 30,000/m2, 4 corners @5,000, printing 5,000) is NOT what R&D used on C&B.
- Leave-one-product-out on 36 sheets: packing cost accuracy mean 98.5%, worst 90.2%; aksesoris exact 31/36, middle exact 26/36.

B. How the packaging department actually packs (5 packing BOMs + DWGs):
- Packed = product +56-64 (W, D); carton = product +65-74 (W, D), +94-122 (H). Lucian 682x531x665, Nantes 728x525x732, Isla 573x522x704, Coaster 734x531x705, AWC 726x513x775. RSC D/W A1 glue, bursting >=275 lbs (CB2); blank 2(L+W)+60 x (H+W).
- CB2: 8 corners (D/W outer + S/W inner layer, bottom sometimes honeycomb), honeycomb middles 4-14, D22/D30 2 cm pads 16-30, economy fillers in voids, polyfoam 1 mm body wrap ~2(W+D)+250, 2 mm 300x300 covers, labels COO 1 / PO 1 / TSCA 2 / EDI 2 / FSC hangtag (+Prop 65, tip-over warning, two-man lift when applicable), silica 50 g box + 25 g per drawer, inner skid 15x80 (2 long at packed L, 2 short at packed D - 160) + 8 ply klos 3 mm.
- AWC: 8 outer + 4 inner corners, V-board edges 8, D22 pads 22, economy fillers 5, hotmelt, EN/FR labels, AI, hardware hangtag + red ribbon. Coaster: brick corners 8 + moulded D22 corners 8, D22 1 cm sheets, E40 bottom fillers, manufacture sticker 3, warranty card, brochure.
- Gap: R&D carton board is 7-10% above the real pack on all 5; R&D costs 16-20 middles vs 4-14 real. +70/+70/+105 would track the real carton within ~2%.

## Accuracy log
- 3699-031: line match 57%, cost-weighted 87%, net -12%.
- Fluted 30" vs CB2 Davison: line match 60%, cost-weighted 47%, net +14.5%.
- Lucian: line match 64%; component 65%; cost 58% as sent, 75% re-priced. With packing rules A: packing 65% -> 97%, cost-weighted re-priced ~84%.
- Nantes (vs sheet 12 Feb 2026): component 67% (identified 97%, qty 91%, material 69%, thickness 59%, width 48%, length 67%, precision 79%); line match 64%; cost 70% as sent (net -14%), 70% re-priced (net -3%); hardware items 7/7. Drawing fidelity: mine 96%, team 52%. Lost points: ~73% team standards not on drawing, ~27% hidden frames not dimensioned. With packing rules A: packing 62% -> 97%, cost-weighted re-priced ~82%.
- Projection next C&B/CB2 back-test (v1.6, all rules): cost-weighted re-priced ~91-92%; packing ~97%; component score ~89% on a known collection, ~76% on a new one. Blockers: collection construction standards (strip, edging, rails, base frame, drawer box height, mixwood vs mahoni), price basis lock, finishing area method.

- Back-test #1 Hollan House Curated Craftsman NS (24 Nov 2026, REV 1 mock-up DWG + user spec Rev 11): built in form 30-10-26, Oct-2026 prices, FX 17,500, non-FSC CARB P2, NC Stn 4-Stp Low, styrofoam packing set. DM 52.24 USD, selling 90.08. Pre-registered projection before seeing R&D sheet: component part score 65-75% (new buyer, new collection, mock-up only), cost-weighted at R&D prices 75-85%. Known risks: finishing 19% of DM vs Uttermost 31%; USB unpriced; top / side construction; drawer box MDF vs plywood; knob vs pull. Script scripts/hh_mbf.py + hh_selftest_sheet.py; output src/out/HH_Curated_Craftsman_NS_Costing.xlsx.
- Back-test #1 RESULT vs R&D "NIGHT STAND" (Rev 11, 18 Nov 2026; file "12. HOLLAN HOUSE - CURATED CRAFTSMAN BEDROOM 18 N.xlsx", password-protected): parts identified 77% (30/39), precision 83%, material 64%, T 21%, W 32%, L 40%, size score 31%, qty 65%, part score 44% (predicted 65-75%: over-confident). Vs "NIGHT STAND (2)" Rev 1 15 Sep: id 78%, size 36%, part 47%. R&D product size 711 x 420 x 703 in both sheets; mock-up says 711 x 432 x 711. Size waterfall: stock thickness +6 pts, net solid lengths +2, R&D size +2 -> 41%; rest = R&D build method. Causes of 39 lines: construction standard 20, visible-but-misread 5, spec->assembly 3, my size convention 6, OK 5. Output src/out/HH_NS_Backtest1_AI_vs_RnD.xlsx.
- New rules from back-test #1: N2 solid frame lengths = clear spans, no +10 / tenon (+10 only on board skins and faces); N3 imperial drawn thickness -> metric stock (19.1->18, 22.2->20, 4.7->3); N4 Hollan House Rev 11 build: L-legs from 20 mm boards (90 + 55), top MDF 6 + 2 x PB 15 strips 100 (37 mm), centre strip 60; N5 one solid profile 40 x 54 = top edge + cove; N6 side-mount: frame peluncur 18 x 50 x depth x2/drawer + klos penahan 18 x 50 x 40 x2/frame; N7 counterweight in spec -> RAKITAN PANEL PEMBERAT (2 x MDF 6 covers + MDF 21 frame); N8 drawer box LVL (D03 41/41): front/back LVL 9, sides LVL 12, height = face - 20, front/back = face - 25, sides = drawer depth - 15, bottom = box - 12; N9 drawer-face bands = tempelan MDF 3 x 80, 2 per drawer, face PB 15; N10 klos 350 15x15x350 x4 in sides (3 buyers) = rule; N11 back verticals 18 x 40 x clear height + datar 18 x 50, back MDF 3 = clear opening; N12 skid material follows sheet board family (PB here); N13 high rule beats paraphrased spec; N14 drawing revision must match costing size.
- Mock-up reading: hidden lines inside a member outline = built-up walls; X boxes = solid blocks; every visible face line = part edge / groove / overlay.
- Form trap: wood slots B15 / I15 must not both point to the same species (slot 3 default = MAHONI NON FSC double-counts solid when slot 1 = MAHONI NON FSC).
- Tester fixes 24 Nov: B05 accepts either skin edge (R&D 19/21), F02 skips KAKI/PROFIL/COVE/TOP (R&D 25/27).
- Back-test #2 AW #4050-4010 Laurel Hills NS (24 Nov 2026; NS_3_DRAWER.dwg = buyer views + Integra construction sheets 1/3 front section, 2/3 side section, 3/3 top / bottom body / bottom base, drawer box confirmation; user spec 16 Nov 2026): 712 x 457 x 737, carton 807 x 552 x 857, NON FSC, NC Stn 4-Stp High, codes cd / d, V. Oak 0.6 = RED OAK 0.6 PA Crown (code 25) face + MAHONY Grade C backer. 51 component lines in 9 assemblies: top 6 + 2 x MDF 15 strips (spec lists no PB 15), solid edge 38 x 18; framed sides (stiles 75, rails 75 / 80 / 75, 4 MDF 6 panels); 4 solid octagon posts 89 x 89 x 699; front rails 18 x 55 x 509 x3; top / base molding bands; base apron 57; back frame 654 + MDF 3; dust panel 652 x 355.5 + klos 200 / 250; counterweight box (PB 9 covers, frame 22 x 50); 2 drawers face MDF 15 213.5 x 478, box LVL 9 445 / LVL 12 307 x 188.5. DM 57.36 (hardware 9.67 in hardware block), selling 98.90. Plausibility vs Hollan R&D: solid wood 15.4 vs 6.9 (posts = ~2/3 of mahogany) - top risk. Pre-registered prediction: identified 75-85%, material 70-80%, size 50-65%, part score 50-60%. Scripts aw_mbf.py + aw_selftest_sheet.py; output src/out/AW_4050-4010_NS_Costing.xlsx.
- Observation 24 Nov: Hollan R&D Rev 11 lists hardware in ADDED COST (20.17 USD, outside DM), not the hardware block. Confirm which block R&D uses per buyer.
- Back-test #2 PASSES 2 + 3 (24 Nov 2026), run with the new drawing audit checklist v1 (Parts -> Material -> Cost, codes A1-A10, B1-B7, C1-C8). Pass 1 errors found: 4 full-height 89 x 89 posts (drawing: 2 front half-octagon pilasters 89 x 46 x 585 + 4 separate octagon feet 89 x 114, screwed) = -6.6 USD mahogany; missed front stiles 18 x 40 x 528, frieze 18 x 57 x 473, drawer-face band 38 wide (noted, never costed), face layer 2 (edge measures 23 = MDF 15 + 6), top-fixing klos, power-hub board; back frame is 451 high with 3 rails 40 (not 528 / 2 x 50); back panel 471 x 654; counterweight box 24 x 305 x 473 (MDF 21 blocks 50, cover MDF 3, 2 plates 200 x 200 ~9 mm = 5.6 kg); side panels are PB 9 (drawn 9.5; spec PB 9 had no other use); base rails 25 x 33 (base view) with sides 379.5; klos 200 x4 not x2. 15 dimension chains all close. Pass 3: 62 part lines (42 [H], 18 [M], 2 [L]), DM 54.12, selling 93.32. Prediction: identified 80-90%, material 75-85%, size 55-70%, part 55-65%. Output src/out/AW_4050-4010_NS_Costing_Pass3.xlsx (sheets Audit, Change log, Self-test, Score vs R&D template, Gambar). Scripts aw_build.py + aw_p1/p2/p3.py specs + aw_run.sh + aw_top.py + aw_final.py.
- Caution rules from AW passes: (1) never decide posts/legs from a buyer elevation - check plan + side section; (2) every note must become a line; (3) count klos/braces on bottom views; (4) reconcile spec board list both ways; (5) sum measured layers to drawn thickness; (6) second look at the 5 dearest lines.
- Back-test #2 PASS 4 (24 Nov 2026): user asked whether all DWG notes were read - they were NOT. Missed until pass 4: material list block "NS NOV 14" (14 Nov 2026) placed beside the top view on sheet 3/3 (outside my render box; dtxt dump also skipped it), sample notes left of sheet 1 (USB cut-out +3 mm top/bottom, top back thickening >= 70 mm), note "all frame solid mahoni light wire brush / all panel veneer knotty oak mix grain", MULTILEADER notes FELT LINED x2 (top drawer) + COAKAN BOX LACI ATAS, title block ATTRIBs (Laurel Hills, 28x18x29H, Solids/Veneers TBD, 9-16-26, no revisions), embedded OLE photo (bar pulls). Material list applied: top = MDF 6 core + SOLID MIXWOOD frame 31 (95 front / 70 back / 50 sides / 2 x 20 centre) + knotty-oak veneer edging; side = MDF 6 core panels + PB 9 frame (sengon 1 side) + solid mahogany accent 7; posts, V/H frame, base, bun feet = solid mahogany; back frame mixwood, back panel MDF 3 sengon 2 sides; counterweight MDF 6 core + MDF 21 frame; drawer face = solid mahogany frame 38 x 29 + MDF 12 core; drawer box LVL 9/12, base MDF 3 sengon 2 sides; runner code 44100110701070. Veneer face KNOTTY OAK 0.6 Grade A Crown (code 8), backer SENGON 0.6 Grade C (31). Pass 4: 62 lines, DM 53.86, selling 92.85. Prediction: identified 85-92%, material 85-93%, size 55-70%, part 60-70%. Output src/out/AW_4050-4010_NS_Costing_Pass4.xlsx.
- New checklist item A0 (text completeness, runs before everything): count entities by type; read all MTEXT/TEXT incl. outside sheet frames and in blocks (no de-dup), ATTRIBs, MULTILEADER, OLE images, underlays. A material list / sample note beats rules and spec paraphrase. Reader script must not depend on a render box.
- Back-test #2 RESULT vs R&D "NIGHT STAND" (file "1. AW - 4050-4010 BEDROOM 16 Nov 2026", password-protected; 37 component lines, 4 assemblies; DM 49.03 + added cost 22.47, price 96.76 = DM / 0.66 + added cost). Scores pass 1 / 2 / 3 / 4: identified 86 / 97 / 97 / 97%; material 73 / 84 / 84 / 92%; size 46 / 54 / 54 / 53%; qty 70 / 84 / 84 / 81%; part 57 / 66 / 66 / 66%; precision 74 / 71 / 69 / 69%. Pass 4 prediction (identified 85-92, material 85-93, size 55-70, part 60-70) was calibrated (size 2 pts under). Pass 5 = pass 4 + only rules seen in both Hollan and AW R&D sheets, values from the drawing: material 97%, size 65%, qty 89%, part 77% = realistic level for the next product. Missed line: molding wraps round posts (24 x 10 x 20 x 40). Size gap causes: R&D layout differs from the DWG construction sheets (carcass height 585 + 10 = 595 for every vertical, inner width 648, inner depth 400 + 10, drawer face 427 / box 412 x 360 vs DWG 468 / 445 x 325, dust 410 vs label 355.5), full-back counterweight, blank sizes for shaped solids (post 52 x 100, feet 90 x 90 x 120), R&D standard widths (penebal 130 / 80, stiles 90, rails 70, skid 80). Material misses only where I followed the DWG material list for hidden cores (top frame solid mixwood -> R&D MDF 15 x 2; face core MDF 12 -> R&D MDF 15). Output src/out/AW_NS_Backtest2_AI_vs_RnD.xlsx (Summary, Line by line, Pass evolution, Assumption check, Cost compare, Rules learned); scripts aw_score.py, aw_p5.py, aw_compare_xlsx.py.
- Rules from back-test #2 (see sheet Rules learned): N15 counterweight = full back, 2 x MDF 6 + MDF 21 frame (Hollan + AW); N16 one carcass height for all verticals (AW = H - top - feet + 10); N17 one inner width for back / dust / middle rails; N18 top MDF 6 skin + 2 x 15 core strips in sheet board family even if list says solid frame; N19 drawer box front = face - 15, height = face - 10, bottom = (side - 12) x (front - 12); N20 drawer face = full 15 board + applied band; N21 hardware in ADDED COST, price = DM / 0.66 + added; N22 4 corner blocks at base, small klos 15 x 15, klos 350 x 4; N23 shaped solids at blank size (AW only); N24 molding wraps as short pieces (AW only); N25 no base frame on sides/back when side runs to the feet (AW only); N26 material list = authority for visible materials only; N27 costing layout can differ from DWG construction sheets - ask first; N28 V-board 50 x 50 at length, price = length x 8.5 IDR; N29 tekel by weight ~1.4 kg each @ 4,000; N30 R&D hardware prices Nov 2026: knob HOONE 26,250, runner 45 x 300 40,775, glide 500, felt 45,000 / m2 (0.4), power hub VANTAGE 148,750, name plate / anti tipping 21,875, sekrup 80.
- Questions for R&D from back-test #2: drawer face 427 / box 412 x 360 vs DWG confirmation 468 / 445 x 325 - which is current? tempelan muka laci datar 135 long (expected ~357-437) - slip? Was the costing done before the construction sheets?
- ENGINE v0.1 (25 Nov 2026). The pass ladder is in the engine:
  - ladder.inventory: A0 reads every DWG note, including blocks, attributes, multileaders and OLE pictures.
  - ladder.checks: rung 0 read everything, rung 1 parts/sizes, rung 2 material + veneer rows, rung 3 cost (ADDED COST, DM/0.66, R&D prices, V-board).
  - ladder.ladder: applies FIXes, repeats each rung until clean, logs every change.
  - ladder.score: auto-matches R&D lines (reproduced the manual pass-4 score).
  - ladder.mbf: builds the MBF.
  - ladder.llm: Claude API reviser for FLAGs.
  - standards/house_rules.json: rules seen in 2+ R&D sheets.
  - standards/collection_*.json: per-collection widths and blanks; R&D fills it once.
- AW results (report AW_engine_ladder_report.xlsx):
  - Pass 4 as sent: size 53%, part 66%.
  - Run A, ladder + house rules: size 68%, part 78%, material 97%; DM 50.94 vs R&D 49.03.
  - Run B, + 5 R&D layout numbers: size 74%, part 81%.
  - Run C, + collection standard (in-sample ceiling): size 95%, part 96%.
- Why size was low (pass 4, 47 size points lost):
  - 45% R&D convention not on the drawing (one carcass height, inner width/depth, standard member widths).
  - 15% followed the material list for hidden cores.
  - 11% R&D layout differs from the DWG construction sheets.
  - 10% blank sizes for shaped solids.
  - 9% my misreads; 6% missed line; 4% likely R&D slip.
  - About 85% of the size gap is "R&D sizes differently from the drawing", not reading error.
- Fix: size from a layout block (5 numbers) plus the collection standard, not from the drawing.
- Annotated drawing (25 Nov 2026): AW_4050-4010_NS_annotated.dxf + .pdf.
  - Rebuilt from the whole DWG vector data: 16,948 segments, 177 dimensions, all blocks resolved. Not a screenshot.
  - Layers: ANNO_DWG green, ANNO_AI blue, ANNO_ENGINE teal, ANNO_RND red, ANNO_WHY brown; numbered balloons.
  - 34 callouts on sheets 1-3, a proof panel per sheet, and a table of all 37 R&D lines.
- CORRECTION: LibreDWG JSON truncated the material-list MTEXT, so A0 missed the hardware list until the repaired DXF was read.
  - Full list: HANDLE KNOP; RAIL DRAWER DOUBLE EXT SIDE MOUNT SOFT CLOSE 300 mm (SH-ABC); INSERT NUT M6; ADJUSTABLE LEVELLER M6; FLOOR GLIDE; ASSEMBLY SCREW; T NUT 5/16"; HANGERBOLT 5/16" x 50 mm; USB PORT.
  - "44100110701070" (quoted earlier as a runner code) was a truncation artefact.
  - Bun feet are fixed by hanger bolt + T-nut, not screws.
  - R&D did not cost insert nut, leveller, T-nut or hanger bolt.
  - Engine A0 now takes the DXF to complete long MTEXT (inventory(json, img, dxf)).
- R&D SHEET FORMULAS READ (26 Nov 2026, AW NIGHT STAND). The R&D sheet is parametric: sizes are formulas from the header W/D/H. Engine standards/house_rules.json "rnd_sheet_formulas".
  - Spares:
    - Board skins and faces +10 both sides (panel top E18+10/F18+10; panel samp (450-50)+10 x 585+10; face 215 x 437).
    - Verticals = side skin height 595 = (H - 38 - 114) + 10.
    - Inner width = W - 64 = 648; top rail = W - 240.
    - Side frame datar = skin W - 2 x 80.
    - Drawer box front = (face W - 25) + 10, H = (face H - 20) + 10, side = (depth - 15) + 10, bottom = (side - 12) x (front - 12).
    - Veneer +20 both sides; carton +95/+95/+120.
    - RAKITAN LACI 205 x 365 x 427 is typed (not linked).
  - Cost formulas:
    - Solid volume = ROUNDUP(net m3, 5), no waste %.
    - Boards: sheet 1225 x 2445, 4 mm kerf, best of 2 orientations + leftover strip; R&D types better yields by hand (panel samp 7, face 23). Cost = ROUNDUP(price/sheet / pcs x qty, 2).
    - Offcut lines have L/O deleted (cost 0).
    - Finishing = k x (T+W) x L x rate x qty; k = 1.5 RAKITAN TOP/SAMP, 1 skins, 2 others; rate = average of the two code letters; total x 1.10.
    - Hardware in ADDED COST, USD x FX, x 1.05.
    - Price = DM/0.66 + added. Counterweight kg = 1.4 x tekel.
    - Nov 2026 Matrix: mahoni non-FSC 380 USD/m3, mixwood 257.
  - Slips:
    - tempelan muka laci datar = face HEIGHT - 80 = 135 (should be face width - 80 = 357).
    - Z19 refers to row 18.
- PRICE in R&D's own workbook (same Matrix month and formulas; LibreOffice recalculation of R&D's file reproduces DM 49.03 / total 96.76):
  - Pass 5 parts only: DM 51.91 (+5.9%), total 101.13 (+4.5%).
  - Pass 5 as built: total 85.07 (-12.1%; hardware proxies low, tekel 2).
  - Engine run A: DM 52.28 (+6.6%), total 101.50 (+4.9%).
  - Main material driver is offcut choice (which line pays a board sheet: MDF +2.28), then extra assemblies' finishing (+0.55), mahogany +0.68.
- ENGINE RUN #1 on a new product: NI2-01041 NIGHTSTAND - BJS COLLECTION (gambar mockup DWG, 27 Nov 2026). No R&D costing yet.
  - A0 read everything:
    - 313 texts; 5 must-read notes: material list 8 Apr 2026 (+ copy), hardware list (+ copy), template leftover "Plat Connector Hutch".
    - 15 labelled dimensions (drawer face 434 x 151, drawer box 413 x 115, drawer base 399 x 349, side panel 396 x 185, back panel 560 x 183, dust panel 560 x 317, shelf 610 x 457, bunfeet 175).
    - 1 embedded picture (buyer sheet: HOONE hardware, single-travel ball-bearing slides, mahogany solids + veneer, finish "Modern Java", knob A4238 Ø25 x H22, 24 x 18 x 24).
    - Orphan *D dimension texts (13, 195, 1400...) are leftovers.
    - Control run with nothing acknowledged stops at rung 0 (6 BLOCKs).
  - Build: top / shelf 26 = MDF 6 + PB 18 frame (1 layer, bow front); body 185 (side MDF 6 + PB 12 = 20); 4 turned posts (Ø60 body zone 185 + Ø60 / rings Ø66 open zone 221); bunfeet Ø66 x 175; mahogany front frame; mixwood back; laminated bow face 5 x MDF 3; LVL 12 box 413 x 115 x 351.
  - Ladder: 4 passes, 8 fixes, 7 FLAGs.
  - Engine rows: DM 32.21, added 2.12 (5 hardware items unpriced), price 50.92 USD (Oct-2026 template prices).
- ENGINE v0.2 changes from this run:
  - A0 reads OLE pictures stored as CONTENTS (DIB) and treats an unread picture as BLOCK.
  - Dimension-block texts split out as labelled_dims.
  - Top-core thickness guard (2 x 15 only when top - skin = ~30).
  - Drawer drawer_from = label mode with slide-clearance check.
  - A listed (ML) thickness is never overwritten by a rule.
  - base_corner_blocks flag.
  - Part-level veneer sides + veneer_extra; veneer comparison bug fixed.
  - A12 fixes over labelled sizes are Medium confidence.
  - Price rule matches "floor glide" only.
  - Builder header (product, size, carton, buyer, finishing system) from the BOM.

### NI2-01041 run 2 (27 Nov 2026) - sizes re-measured, April price book
- Geometry recheck of every member on the DWG (front, side, plan sections): 15 confirmed, 6 changed, 2 reverted, 1 open (bow rail blank).
  Changed: side stiles / rails 80 -> 45 wide; spacer 16 -> 15; klos 350 x 4 + 200 x 4 -> 250 x 4 (and no house klos 350); back bottom rail 18 x 25 -> 25 x 40.
  Reverted: back panel 195 -> 183 and dust 406 -> 317 (A12 had overridden labelled sizes).
- Engine: A16 lock (measured + labelled sizes can only be flagged), N22 klos rule yields to drawn klos, price-book step (pricebook.py), template hygiene (assembly-row #N/A, AN285/286 text x FX), Matrix Price FX fix.
- Totals (USD): run 1 / Oct-26 DM 32.21, price 50.92 -> run 2 / Oct-26 DM 31.89, price 50.43 -> run 2 / April book DM 40.69, price 64.12.
  April drivers: veneer +2.70 DM (Mahony 0.6 18,750 vs 7,500 IDR/m2 - check whether April already includes yield), finishing +1.78 (4-Stp High 4.5/4/3/2), packing +2.30 (Oct IDR at FX 15,000, not an April price), mahogany 470 vs 380, boards +20-25% in USD.

### NI2-01041 back-test vs R&D (27 Nov 2026) - sheet "NI2-01041 NIGHT STAND (SIDE)", file "2. BJS - NI2-01041 NIGHT STAND 30 Juli 2026 Rev. 1" (password-protected), costing date 28 Feb 2026
- R&D: 31 component lines, 5 assemblies (top, side, shelf, drawer + loose frames / legs). Price 105.29 = (DM 27.10 + hardware 19.56 + packing 17.04) / 0.605 (FOH 10, DLC 17, margin 12.5); FX 16,000; Cost sheet = the April price sheet; mahoni 425 / mixwood 350 typed in the sheet; veneer area x price, no /80%.
- Scores run 1 / run 2: identified 90 / 90, precision 90 / 97, material 68 / 68, size 57 / 61, qty 82 / 82, part 64 / 67%. The geometry recheck moved size only +4 pts: most of the gap is R&D build, not reading.
- Price: engine 64.12 vs 105.29. Decomposition: price structure / basis +7.07; hardware + labour not costed +26.66 (ongkos bubut 8 x 10,000, ongkos HF 50,000, name plate, anti tipping, 5 unpriced items, minus K/D carton); parts breakdown +7.45 (finishing -4.68 from cd vs bc codes, mahogany -0.95). In R&D's own workbook my run-2 parts price 97.84 (-7.1%).
- Wrong: drawer box from the label (R&D: face rule, height 147, one back board - R5 ignored); 4 body posts (R&D: 2 front applied profiles 35 x 75 x 196); missed inner front rail 18 x 90 x 570, side inner rails 25 x 50 x 350 x 2, back stiles 18 x 40 x 186 x 2; PB cores per list (R&D MDF); mixwood back per list (R&D mahogany 25 x 50 x 570 x 2); R&D widths 50 (side frame, runner frame), stile 70, strips 100, blanks 75 x 75, feet 151 visible, net cross strips; inner width 570 (W - 2 x 20); K/D legs -> carton 430.
- Revision risk: R&D sheet 28 Feb 2026 predates the DWG material list 8 Apr 2026; dust 365 x 495 and back 196 x 580 match no drawn size. Ask R&D.

### Rulebook v1 (27 Nov 2026) - all samples re-tested for overfitting
- 15 R&D sheets, 6 buyer families (C&B incl. CB2, Uttermost, Hollan, AW, BJS / Twigs Road, Moonsonblue), 7 collections; 6 drawings re-read. Rules: 32 Tier 1 / 8 Tier 2 / 1 Tier 3 + 14 per-buyer values. See `RULEBOOK_AND_TEST_PROTOCOL.md`.
- Engine gate ladder/rulebook.py: Tier 3 = FLAG only, Tier 2 = only with a buyer / collection table. The earlier AW- and NI2-only lessons in this doc and in the checklist are superseded by their tier in the rulebook.

### NI1-06261-2 NIGHTSTAND (BJS) - first 6-stage run (27 Nov 2026)
- DWG material list 2 Apr 2026 (11 items) + hardware list (7) + buyer picture (note: "reduce the size as per final production - sample was developed wider").
- Build: 610 x 457 x 610 waterfall top 38 (MDF 6 skin + PB 9 frame + MDF 15 x 2 side frames + mixwood back frame), case 192 with 17 side panels (MDF 6 + PB 9), drawer 511 x 185 with PB 12 face + mahogany profile, mid ledge 18, K/D bottom (side panels MDF 4.75 x 2 + PB 6, base MDF 6 + PB 9, rails 23), turned bunfeet Ø70 x 152.
- Engine: BJS buyer table (standards/buyer_BJS.json, price book april_2025_bjs). Price 94.92 USD (DM 57.43, hardware 8.43, packing 17.04, finishing 15.43). Prediction vs the future R&D sheet: part score 68-78%, price +/-12%. Engine v0.5.

### NI1-06261-2 blind test vs R&D (27 Nov 2026) - sheet "NI1-06261-2 NIGHT STAND (SIDE)-" 3 Mar 2026 (file 30 Juli 2026 Rev. 1, 4 NS sheets; this one matches the drawing's PB + MDF list and non-soft-close slide)
- Pre-registered prediction vs actual (final, after stage 5): identified 85-92 -> 89%, material 75-85 -> 78%, size 60-72 -> 63%, part 68-78 -> 70%, price +/-12 -> +1.6%. All in range. Stage 5 added +4 pts part score (66 -> 70).
- Price: engine 94.92 vs R&D 93.46, but two errors cancel: template + basis +10.31 (R&D divisor 0.625 here, not NI2's 0.605; finishing method; carton 20,000 + styrofoam corners), hardware -8.01 (JCBC 20 not 8, cross dowel 4 missed, mur nanas 16). In R&D's own workbook my parts price 92.62 (-0.9%).
- R&D sizes the case from overall dimensions (top 440 x 610, side 440 x 250, base 580, dust 450 x 600), not the panel labels; back frame mahogany again (list: mixwood); top side frames PB 15 (list: MDF 15); back width 632 on a 610 product (wider sample? ask).
- buyer_BJS.json updated: divisor 0.625 default + flag, flat-face drawer front = face - 5, NI1 hardware prices and K/D habit, back frame wood note.

## Deliverables made
- Deck "AI vs R&D Costing Accuracy Review - Nightstands" (12 slides).
- Shared sheet "R&D Costing Questionnaire" (30 questions, 10 MUST).
- Nantes_AI_vs_RnD_Comparison.xlsx (line by line with DWG evidence crops, flags, verdicts, questions for 85%).
- Sheet "R&D Sample Request - AI Costing Back-test" (one row per sample; row 1 = 559289 packing drawing only).
- Doc "Packing logic & patterns - nightstands" (23 Nov 2026).
- Doc "R&D costing logic, patterns & back-test projection - nightstands" (23 Nov 2026) + scripts mbf_parse.py / rule_test.py.

## Open items
- Paver price; confirm whether Nantes lower shelf has a back panel; confirm counterweight (Oct 2026) in the costing.
- Rule library from past costings / ERP export; blind back-test on past products (e.g. other Nantes pieces in the collection file).
- Next test: blind DRAWER CHEST / DRAWER DRESSER of Curated Craftsman (same file) with their drawings, using a nightstand-derived template. For new collections ask 5 build answers: top build, leg build, side build, drawer box material + height rule, strip width.
- Before deployment: per-collection construction standard sheet; locked price basis per test; 20-30 matched pairs (DWG + BOM MENTAH + MBF, same revision); finishing area method + grade table; packaging/hardware price lists; revision lock; 1-2 costings per other buyer; golden set of 10 + pass bars; reviewer reason codes; re-send failed RAR files as ZIP.
- Packing: which template next round (buyer house set vs new form built-in); what drives aksesoris; middle count rule; packaging unit prices for real-pack items; one R&D costing each for AWC and Coaster.
