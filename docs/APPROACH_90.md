# Toward 90 % - against the drawing (owner, 11 Dec 2026)

**Target changed (owner): accuracy against the drawing itself, not against R&D's costing.** The right parts at the sizes
the drawing shows; nothing from R&D's conventions. Section 0 is the current plan; sections 1-4 below it are the earlier
R&D-based exploration, kept for the record.

## 0d. Against the DRAWING itself (owner, 15 Dec 2026: "focus on the drawing of that dwg", the team's check set aside)
Reference = what NS 3 DRAWER's DWG draws: every cut (hatched) solid as code reads it with the 15 Dec rules, checked by eye
on the rendered sections where two views disagreed (top skin 457, side panel 398.5, dust panel 333.5, counterweight covers 305 /
265, base side 379.5 and back 649, both drawer panels 412, side frame rails 255.5 by dimension D117), plus the 4 bun feet
(dimensioned 89 x 89 x 114): 78 pieces counting quantities, 39 distinct. 77 % of its sizes are also written as dimensions.

| | pieces with all 3 sizes right | sizes right | rows that pair with nothing drawn |
|---|---|---|---|
| old flow, run 19 | 2 / 78 (3 %) | 47 % | 5 (pallet, leg support, klos) |
| **crew, live run (builder)** | **65 / 78 (83 %)** | **93 %** | 2 |
| crew, live run (after inspector) | 67 / 78 (86 %) | 95 % | 4 |

Limits: the reference covers cut solids and the feet only (the back panel, klos and post caps the crew wrote are drawn but not
cut, so they show as "pairing with nothing"); the live builder copied many sizes from the same code reading, so agreement is
partly by construction (a replay on the current board scores 99 % and is NOT a result). One drawing only.

New reading rules (15 Dec, general): a hatch under 2 mm is a symbol; a thin piece's hatch that stops short follows its own face
lines; a length is read along the piece's own faces before lines it shares with neighbours; one solid cut in two views is one
piece and each hatch's own extent wins; a "length" under 10 mm is rejected.

### DR1-06261-1 WIDE DRESSER, first crew costing on the platform (run 23, 15 Dec 2026; run 22 stopped on the old token cap)
- Builder: 9 calls, 1.11 USD (readers and planner reused from run 22's cache); 53 parts, almost every size sourced.
- Platform "vs drawing" 64 % = (lines explained 29 % + parts backed ~99 %) / 2. The 29 % was a plain average over views, and one
  view the planner added (G12, an outline with 12 lines) scored 0.6 %. Weighted by drawn length it is about 45 % (score ~72 %);
  the score is computed that way from 15 Dec (the plain average stays visible as lines_explained_view_average).
- Against DR1's own cut wood pieces (read with run 23's views; slide profiles and concrete tiles left out): 132 / 183 pieces
  fully right (72 %), 85 % of sizes. Still wrong: the side frame (the builder assumed rails between stiles, 347; the drawing cuts
  them 477, full depth), the counterweight (612 / 286 vs 692 / 246 / 200), drawer face thickness (14.9 vs 13), drawer front /
  back height (180 vs 160), drawer side (326 vs 342, the dovetail ambiguity), back panel (4 x 1578 vs 4.9 x 1584).
- The MBF had 40 #N/A cells: assembly headings with sizes 0 were priced by the form; headings without a size are now blank.
- builder-3: a measured length decides which member runs through a joint (never an assumed joint layout).
- Run 25 (rerun with builder-3): blocked, "no accepted answer after 12 turns": one answer refused for wrong sources, then the
  builder kept looking and never resubmitted (1.14 USD). Fixed: the last well-formed answer is taken at the turn limit (wrong
  sources become unsourced); 20 turns; the answer is asked for two turns before the end.

### DR1 run 27 and the snap to measured pieces (15 Dec 2026)
- Run 27 (builder-3, 20 turns allowed): 12 turns, 1.67 USD, 0 MBF errors; against DR1's wood pieces 139 / 183 (76 %), 86 % of
  sizes. The builder still shortened pieces the drawing cuts at full length (side rails 347 for 477; counterweight rails 612 for
  692 and end blocks 286 for 200) although builder-3 told it not to.
- Seen by eye on the side view: the counterweight cover is 3 x 286 x 692 (written 3 / 286; the builder had it right, the
  reference's hatch reading 246 was wrong), its rails 18 x 40 run the full 692 (written), the end blocks are 200 between them.
- Code step after the builder (crew/team.py snap_to_pieces): a part whose box overlaps a fully measured piece (IoU >= 0.3) with the
  same cross-section (1 mm in total) takes the piece's length and box; a length citing a written dimension is kept. Replayed on
  run 27's answer: 6 lengths changed, 148 / 183 (81 %), 89 % of sizes (partly by construction: same reading as the reference).

### Run 28 and making the snap safe (15 Dec 2026)
- Run 28 (run 27 again, all AI answers cached, 0.00 USD): the snap fixed the side rails only. Cause: on the planner's views one
  plan section sits ~2 mm off in depth, and code read the counterweight rails 612 there (692 on aligned views). A first replay on
  aligned views had overstated the gain, and a check against the final order showed a wrong snap (the cover 692 -> 612).
- Fixes: the snap now runs after the views are fitted to the draft, on a reading of the final views, and only to a length that a
  dimension measures exactly at that piece; a view whose group is exactly the product's size is still fine-tuned by up to 3 mm.
  A "written length wins" rule in the reading was tried and dropped (on NS 3 DRAWER it took the openings' dimensions: 473, 392).
- Simulated on the platform's order: run 27's answer 76 % -> 83 % of DR1's wood pieces (86 -> 89 % of sizes), run 23's 70 -> 77 %;
  NS 3 DRAWER's code reading 14 / 36 (was 13), live crew vs its drawing 83 % / 93 % (unchanged); NI1 unchanged.

### Run 29: the breakdown is the best yet, the view placement was not (15 Dec 2026)
- Run 29 (1.17 USD, 10 builder turns): against DR1's wood pieces 154 / 183 (84 %), 90 % of sizes - the builder read the side
  rails 477 and the counterweight 692 / 200 itself from the improved reading. Platform "vs drawing" 68 %.
- The board lined the views up for itself but the rest of the run kept the planner's views: the builder's boxes and the redraw
  disagreed, the draft fitting then moved a plan section 18 mm, and that view explained 22 %. From now on the board's views are
  the run's views: on run 29's breakdown the plan sections explain 50 % / 46 % (were 29 % / 22 %), all views 42 % (was 35 %).

### The redraw showed one copy of each part (15 Dec 2026, owner: "looks so much worse than its real DWG")
- The builder writes one box per part row: run 29 had 53 boxes for 206 pieces, so the redraw showed one drawer of seven, one side
  rail, one runner, and "lines explained" counted everything else as unexplained.
- Code now places every copy: missing boxes come from measured pieces with the same sizes that no other part covers (the drawing's
  own copies), then from the mirror across the width. Run 29's breakdown: 53 -> 122 boxes; lines explained (weighted) 42 % -> 66 %
  (front 69 %, side 67 %, plan sections 76 % / 80 %); platform score would be about 83 % (was 68 %).

### Run 30: every copy placed, live (16 Dec 2026)
- Platform "vs drawing" 83 % (was 68 %): lines explained 66 % weighted (front 69 %, side 68 %, plan sections 76 % / 80 %, top plan
  1 %), parts backed 100 %. 66 copies placed by code, 3 lengths snapped to measured pieces.
- Against DR1's wood pieces 152 / 183 (83 %), 89 % of sizes - the same as run 29 within one answer's variation.
- AI 1.56 USD, not 0: the board's lined-up views now go to the builder, so its input changed and the cached answer did not apply.
- Still wrong: drawer front height 180 (drawn 160); the small drawer panel cited the big panel's piece (733.5, drawn 473.5) and the
  length snap followed it; the drawer face 7 x 494 x 724 and the inner frame 15 x 32 x 659 are not listed; the counterweight
  panels read 40 wide (drawn 200); the builder again lists side stiles 731 long that the drawing does not cut.

### Blind test 1: NI2-01041 nightstand - prediction written BEFORE the run (16 Dec 2026)
Why: every result above is in-sample (NS 3 DRAWER, NI1 and DR1 were all used to write the reading rules). NI2 (collection 01041,
the owner's upload of 16 Dec) has never been read by the engine. It looks like the same drafting style as NI1 (four views: front
and side sections, two plans; 60 hatched cuts), so it tests a new PRODUCT more than a new drafter.
- Code frozen at e906249 (production). No change to the engine, prompts or settings until the run is scored.
- Reference: 46 wood pieces (23 rows), written by eye from the drawing's lines and dimensions, NOT from the engine's reading;
  where the drawing leaves a joint open (side-frame rails / uprights, stile lengths, leg blanks 60 or 66) both sizes are accepted.
  Kept out of the public repository (buyer sizes); its fingerprint: sha256 5d78cb92871988bbf88b999347a106478fc8e85c7a90a3a82adf601b12080624.
  Scorer (one-to-one, all three sizes within 1 mm, fully right pairs first): sha256 9e0f7f5ef539a351a7302d48be1c4f88288f2cb6980e9162907e1792b1aabdea.
- Prediction (low confidence: one unseen drawing, a different structure - two-piece legs, a 7 + 19 top and lower shelf, a curved
  drawer front, legs not hatched):
  pieces fully right 60 % (range 45-75 %); sizes right 78 % (65-88 %); platform "vs drawing" 70 (55-82);
  AI spend 1.2 USD (0.8-2.0); about 1 in 6 that the run stops or blocks before costing.
- Whatever the result, it is reported as is. Any fix made after seeing it makes NI2 a tuning drawing from then on.

### NI2 against R&D's costing, tested locally (16 Dec 2026; R&D's workbook and run 31's MBF attached by the owner, kept out of the repo)
- Read correctly, R&D's file shows the engine about two-thirds BELOW R&D on the selling price, not 166 % above.
- Cause 1 (fixed, 1.19): 17 of the 30 parts never reached the MBF (assembly headings named differently from their parts).
  Run 31's sheet with those parts added and recalculated here: the engine's selling price rises by 28 % (35.04 -> 44.85 USD).
- Cause 2 (open): finishing is 0 - no finishing code on any line of the crew draft (the October NI2 costing had 'cd', 'd', 'de'
  on its assemblies). Likely on every crew costing since 15 Dec, DR1 included - to check.
- Cause 3 (open): hardware is 0 - the 11 hardware lines carry no price.
- Smaller: R&D's blanks and allowances (turned-leg blanks, +10 mm panels) on solid wood and veneer. Packing is within a few %.

### Blind test 1: NI2 result (run 31, 16 Dec 2026) - reported as is
| | Predicted | Result |
|---|---|---|
| Drawn wood pieces fully right (frozen by-eye reference, 46) | 60 % (45-75) | 74 % (34 / 46) |
| Sizes right | 78 % (65-88) | 88 % |
| Platform "vs drawing" | 70 (55-82) | 88 (above the range) |
| AI spend | 1.2 USD (0.8-2.0) | 1.25 USD |
| Stopped / blocked | 1 in 6 | finished |
- R&D's own costing of NI2 was uploaded (comparison 32): an independent check, not written by me or by the engine. It agrees with
  the reference where the engine was wrong (the top and shelf frame's short members run between the long rails, as drawn; the
  engine made them full depth). It also shows that two choices the reference accepted both ways were wrong in the engine (the side
  frame's short members and the bun foot length), so a strict count is about 26 / 46 (57 %). And the reference missed drawn parts
  the engine and R&D both list (drawer runners, fixing blocks): the reference was not complete either.
- Against R&D's list: 26 of R&D's 31 rows found (84 %), 87 % of the engine's rows are in R&D's list; sizes match 45 %, as expected
  while R&D adds its allowances (about +10 mm on panels, 75 mm blanks for turned legs) and builds the drawer and back from its own
  standard (no BJS construction standard in the engine yet).
- "Price vs R&D +166 %" is not a real result: R&D's totals were misread from this sheet (its selling price came out below its own
  material cost). Corrected the same day: I first also called the engine's packing an error; it is not - it is within a few
  percent of R&D's. Fix: the summary is found by its labels, and totals that cannot be a costing show no price difference (1.19).
- Reading of the question "is it overfitted?": on one unseen drawing of the same drafting style the drawing reading held up better
  than predicted, so it is not tuned to DR1 alone. Still open: a different drafter; which member runs through a joint when the
  drawing does not say (wrong 3 times here); and the costing chain (packing) - drawing accuracy is not price accuracy.

### Run 30's misses, checked offline (16 Dec 2026, no AI calls)
- My DR1 reference (the drawing's own pieces) had been built on the run 23 views, where the two plan sections sat 17 mm apart in
  depth. It counted the front and back stiles twice (4 each, drawn 2), read the side panel 494 (drawn 477) and took several
  lengths from the wrong plan section (a 160 x 727.5 drawer back, a 343 drawer side, a 159 x 733.5 face: none is drawn).
  Rebuilt on run 30's lined-up views: 170 drawn wood pieces (was 183). Left out: the side-frame upright cuts (no view shows the
  side frame face-on, so their height cannot be read; dimensions D059 / D479 say 731 from 152 to 883) and the side view's cut of
  the counterweight squares (the squares themselves are counted). Accepted both ways: side-frame rails 477 or 347, back rails
  1578 (lines) or 1580 (dimensions D175 / D189). Scoring now pairs fully right pieces first.
- On the rebuilt reference: run 23 81 %, run 27 86 %, run 29 94 %, run 30 92 % of drawn pieces right (95 / 94 % of sizes).
- Two real reading errors, fixed: (1) a cut took its length from a plan section at another height (the top-row drawer face read
  733.5, the wide drawers' length, and the length snap copied it onto the part); a cut now uses only the plan section whose
  height band it lies in or touches. (2) The bottom plan, drawn almost only as hatches, could not be lined up and sat 6 mm off
  (its pieces appeared twice); a view with too few lines is now lined up by its hatch edges. NS 3 DRAWER and NI1 read the same.
- Replaying run 30's answer through the new code: 160 / 170 (94 %): the drawer face 473.5, back panel 1578. Still missing: the
  counterweight's six 200 x 200 x 18 squares (material not written: concrete or wood?) and four 3 x 60 x 120 plates at the feet;
  builder-4 asks the builder to list such pieces with a question. Measured only by the next live run.

### NI1-06261-2 offline check (15 Dec 2026, no AI calls)
- NI1 (W 610 x D 457 x H 610, one sheet: front section, side section, two plans) found a new reading problem: one hatch can fill
  several solids (the top skin, core and mitred corners read as one 35 x 568 block). Hatches are now split into their boundary
  loops (holes skipped, mitred / chamfered loops marked "shaped"); the top reads 7 x 432 x 568 in both sections. Solid fills are
  symbols (dropped); AR-CONC = concrete (NS 3 DRAWER's counterweight fill), ANSI32 = another material (NS 3 DRAWER's top core).
- Code reads 87 cut wood regions on NI1, 80 with all three sizes; checked by eye: top skin, bottom panel, side panels, base rails.
- Old flow, run 9, against NI1's drawing: 2 / 78 pieces fully right (3 %), 45 % of sizes: it wrote R&D costing sizes (442, 578)
  where the drawing draws 432, 568. No crew run exists for NI1, so the crew's NI1 accuracy is NOT known yet.
- Open: dovetailed drawer sides (NI1): the hatch overlaps the front / back boards; drawn length 326 between boards or ~348 over
  the joints (350 written nearby). Drawer slides are hatched like wood (2.5 x 350): excluded from the reference by size.
- NS 3 DRAWER unchanged with the new reading: live crew 83 % of pieces, 93 % of sizes against the drawing.

## 0c. The crew (D-44): multi-agent, tool-using - built, not yet tried live
| Who | Does | Replaces |
|---|---|---|
| code: measurer (`crew/board.py`) | every hatched cut in every view = a piece with its exact cross-section; length where both long edges run in another view; dimensions and texts in product mm | the drafter guessing sizes from raw lines |
| AI: readers, planner | unchanged | - |
| AI: builder (`builder-1`, tools) | names and assembles the measured pieces, measures what code could not (hidden pieces, split pieces, parts never cut), cites a source for every size | drafter |
| code: verifier | redraw; unexplained drawn lines + unsourced sizes + unused measured pieces = one count | resolve, revision gate |
| AI: inspector (`inspector-1`, tools) | proposes fixes for that list; each kept only if the count drops | revision |

Offline on NS 3 DRAWER (views placed as the planner would, no AI): 95 measured pieces; the team's parts with all three sizes among
them 13 / 36 (section reading alone: 11), cross-section 25 / 36. Generous count: one piece may match several parts (the three
front rails). What the agents add on top is unmeasured. Next: `agent-trial` workflow with scenario `llm.flow=crew` on the
synthetic drawing (~$1), then one NS 3 DRAWER run scored with the team's check.

**One live run, 11 Dec 2026 (GitHub Actions run 48757005864, owner's request), scored against the team's hand check**
(same one-to-one pairing, names + sizes, for both rows):

| | parts with all 3 sizes right | sizes right | parts not on the drawing | AI spend | time |
|---|---|---|---|---|---|
| old flow, run 19 | 7 / 36 (19 %) | 60 % | 6 | ~$1.2 | ~7 min |
| crew, after the builder | 14 / 36 (39 %) | 65 % | 9 | | |
| crew, after the inspector | 14 / 36 (39 %) | 65 % | 11 | $2.78 | ~8 min |

The builder used its tools (10 turns: 10 measurements, 6 line look-ups, 5 dimension searches); 121 of 156 sizes cite a
measured piece, 9 a dimension, 5 a measurement, 29 none. The inspector lowered the code's issue count (107 -> 98) by adding
parts, which made 2 more extra parts and no part more correct: the verifier's count rewards explaining lines, not being
right. Still wrong: lengths of rails behind others (back frame 654 read as 528 / 545), the counterweight assembly, the
pallet, the corner klos. The MBF step failed on this run (91 formula errors, no totals): to fix before any production use.

**Offline tuning, 15 Dec 2026 (no AI calls, real DWG only; scored on NS 3 DRAWER = in-sample):**
- Reading: views are lined up with each other before measuring (only views whose group is larger than the product move, e.g. the
  front elevation by -65 mm = the pallet drawn under it); mitred frame members take their outer edge; 81 / 81 cut pieces now have
  all three sizes (was 76 / 95, duplicates merged). A "closing lines" fallback for broken edges was tried and left OFF (it gave
  686 for a 473 rail).
- Replay of the live builder answer on the improved measurements (same parts, only piece-copied sizes re-read): 15 / 36 parts,
  sizes 67 % (live 14 / 36, 65 %); on the 31 parts the DWG draws: 15 / 31, sizes 73 % (live 72 %, old flow 60 %).
- Not drawn in the DWG as the team counts them: the pallet (807 appears nowhere in the file), the counterweight (sections draw it
  471 x 305 with 21 x 50 rails; the team has 654 x 574 and 624 / 305). The 5 PDF underlays are leftovers from another project.
- Where the DWG geometry and the team's numbers differ (to agree with the team before tuning further): back panel 471 x 652 x 4
  drawn vs 477 x 654 x 3; drawer face 147.5 (the raised panel) vs 203.5 (the whole face); drawer box 184.1 / 185.8 vs 186 / 184;
  post 46 x 89 drawn vs 52 x 102 (team merged post + stile); base front drawn as 4 hatched pieces vs one 57 x 71.5.
- Inspector OFF by default (added 2 drawn pieces the team does not count, fixed none). MBF failure fixed: with no price book
  the draft check now uses the template month's stocked thicknesses (7 -> 6 MDF, 9.5 -> 9 PB, drawn value kept); the crew's
  breakdown now costs with 0 formula errors.

## 0b. Section-first reading (D-43), measured against the team's check of NS 3 DRAWER
| | parts with all 3 sizes right | parts with the cross-section right |
|---|---|---|
| AI draft, run 19 | 7 / 36 | - |
| code only, hatched sections (`ladder/section_read.py`) | **11 / 36** | **24 / 36** |
Code-only corrections of the AI draft (faces onto lines, snapping, dropping parts) did not help. Next: lengths from the
plan section at each piece's depth; then the AI names the pieces and adds what is never cut (panels seen only in front).

## 0a. The team's hand check of NS 3 DRAWER (run 19), 11 Dec 2026
5 of 36 drawn parts fully right (14 %), 54 % of sizes right, 5 parts not on the drawing. Most corrections came from R&D
logic the drafter was told to apply (rules, stock thickness, habit parts); the rest from joint reading (which piece runs
through), solid depths taken from the material list or the wrong view, and piece structure. Change: the AI drafts as
drawn (`llm.draft_mode` = as_drawn, D-42); R&D logic stays in code. The team's check is the scoring truth for the next run.

## 0. Against the drawing

Measured automatically on any drawing, no R&D needed, per view the AI used:
* **lines explained**: drawn lines (of at least 15 mm) that a part edge explains - nothing drawn is missing
* **parts on drawn lines**: parts whose outline lies on drawn lines - nothing invented
* **dimensions edge to edge**: drawing dimensions whose two ends sit on one part's edges - sizes as dimensioned

| | lines explained | parts on lines | dims edge to edge |
|---|---|---|---|
| NI1 AI draft (run 9), as costed | 59 % | 100 % | 48 % |
| NI1, with the two code fixes below | **82 %** (front 85, side 73, plans 86 / 70) | 94 % | 44 % |
| NS 3 DRAWER AI draft (run 19) | 39 % | 78 % | 32 % |
| NS 3 DRAWER, with the fixes | 47 % | 78 % | 32 % |
| synthetic hand file (truth) | 100 % | 100 % | - |

Code fixes on this branch (no AI, no cost):
1. **Section plans** (`redraw.in_view`): a plan with a height band is a horizontal section - it shows the cut parts
   AND everything seen below. Drawing only the cut band made correct parts look missing (NI1 plans 58 -> 86 %,
   42 -> 70 %) and sent the AI's revision step wrong mismatches to "fix".
2. **View registration** (`reconcile.register_views`, settings `register.*`): the planner placed two of seven views
   24-32 mm off (NI1 side, NS 3 DRAWER front). After the draft, a view moves (at most 40 mm) when that explains at
   least 5 points more of its lines; before the revision step, so its mismatch list is right.
3. (Earlier today, D-39) views joined by center lines or borders are split; NS 3 DRAWER's run 19 was drafted before
   that, from a front view mixed with the plan's lines - only a new AI run shows that gain.

What is left on NI1 (18 % of long lines) are edges no drafted part explains: missed parts or edges. That is the AI
revision step's job, which now gets a correct list. Next: one real AI run per drawing with all fixes, measured with the
three numbers above; then, if long lines stay unexplained, a code step that proposes the missing rectangles (closed boxes
of drawn lines no part covers, with their depth from the other views) for the revision to accept or reject.

Owner's request: reach about 90 % on breakdown and sizing against R&D, even if the flow must be restructured.
Everything below was measured offline (no AI calls) on the two real drawings with R&D's real costing:
NI1-06261-2 (BJS, run 9) and NS 3 DRAWER (AW Laurel Hills, run 19). Two products: treat every number as a first signal.

## 1. Where the gap is (measured)

| What | NI1 | NS 3 DRAWER |
|---|---|---|
| R&D widths and lengths that are a dimension on the drawing (or + 10 / + 20) | 81 % | 59 % |
| AI draft (your run, R&D sizing off): breakdown found / sizing | 84 % / 58 % | 92 % / 45 % |
| Same draft, R&D sizing on, right table | 60 % (BJS) | 47 % (BJS), **64 % (AW table, in-sample)** |
| Hand-built parts file (person + engine, R&D rules) | 91 % / **71 %** | - |
| Snapping the draft to the dimensions | no gain | no gain |

* Reading is no longer the main loss: the drafter's boxes sit within a few mm of the drawn dimensions.
* R&D costs many parts at **gross** sizes (tenons, grooves, cutting allowance): dust panel 450 x 600 where the
  drawing shows 397 x 520; back rails 632 where the inner width is 562; front stiles 250 where the opening is 230.
  Our patterns (hand-built files) use net sizes, so the drafter copies our convention, not R&D's.
* Conventions differ by buyer: of 58 sizes on lines both products have, 26 % are the same standard, 21 % follow the same
  key number + allowance, 53 % differ (BJS top strips 50 wide, AW 130).

So 90 % cannot come from reading the drawing better (at most 81 % / 59 % of R&D's sizes are written on it). It has to
come from R&D's own conventions, per buyer and product type, applied to what the drawing shows.

## 2. The new approach: R&D example library + analog costing

1. **Library**: every R&D costing uploaded on Compare becomes an R&D example: R&D's lines (name, material, T, W, L, qty)
   plus the key numbers read from that product's drawing (W, D, H, case height, inner width and depth, top thickness,
   feet height, drawer face, box depth). Built on this branch: the compare job writes `rnd_example.json` (kept in the
   database, never in the repository).
2. **Analog draft** (`engine/ladder/analog.py`): for a new drawing, the closest example of the same buyer and type gives
   the part list; each width and length keeps R&D's allowance against the key number it follows (`transfer`); where two
   or more examples agree, that is a learned convention (`learn`).
3. **The AI's job shrinks**: the planner reads the key numbers (dimension-checked, which it does well); the drafter
   only changes what differs from the example (an extra drawer, an open shelf, a different base), citing the drawing.
4. **Rules and costing as today**; the learned conventions enter as Tier 3 proposals for the owner to accept
   (CLAUDE.md: nothing promotes a rule automatically).

First measurement (one-shot, **across buyers**, the hardest case - the only pairing two products allow):

| Target | From R&D's costing of | Sizing | AI draft today |
|---|---|---|---|
| NS 3 DRAWER (AW) | NI1 (BJS) | 48.7 % | 45.0 % |
| NI1 (BJS) | NS 3 DRAWER (AW) | 39.2 % | 57.8 % |

A hybrid (AI structure, analog sizes where a part clearly matches) moved NS 3 DRAWER 45.0 -> 47.8 % and NI1 57.8 -> 57.0 %:
across buyers the conventions differ too much. The deciding test is **within one buyer**, which needs more R&D sheets.

## 3. What is needed to show (or rule out) 90 %

* R&D's costing Excel and the DWG of **3-5 more products per buyer** (BJS nightstands / dressers; AW Laurel Hills
  pieces). Upload each pair: drop the DWG (a costing), then R&D's Excel on Compare - each becomes an example.
* Then `python -m ladder.analog <library folder>` runs the leave-one-out: each product predicted from the others of the
  same buyer, no AI needed. Gate: same-buyer sizing well above today's 45-60 % before any change to the live flow.
* Only then: wire the analog draft into the run (after the planner, before the drafter), measured on holdout drawings.

## 4. On this branch
* `engine/ladder/analog.py` (+ `tests/test_analog.py`): examples, transfer, learn, leave-one-out evaluation.
* The compare job writes `rnd_example.json`, so the library grows from every R&D upload.
* Nothing in the live costing flow changes on this branch yet.
