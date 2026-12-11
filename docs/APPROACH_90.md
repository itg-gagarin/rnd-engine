# Toward 90 % - against the drawing (owner, 11 Dec 2026)

**Target changed (owner): accuracy against the drawing itself, not against R&D's costing.** The right parts at the sizes
the drawing shows; nothing from R&D's conventions. Section 0 is the current plan; sections 1-4 below it are the earlier
R&D-based exploration, kept for the record.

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
