# Toward 90 % breakdown and sizing against R&D (branch `claude/approach-90-…`, 11 Dec 2026)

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
