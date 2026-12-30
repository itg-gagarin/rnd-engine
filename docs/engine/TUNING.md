# Tuning the engine (v1.0)

Everything the team adjusts is a file in `engine/standards/`. No code changes. This guide says what each file holds, what each setting does, and the safe way to change one.

## On the platform: the Engine settings page (16 Dec 2026, D-46)
The page saves a value the moment it is changed: it is checked against its safe range (the same check as `ladder.tune check`),
logged with who, what and the optional "why", and used from the next costing (the worker writes the saved file into
`engine/standards/engine_settings.json` before every run). The worker then runs `ladder.regress` with the saved settings and
the page shows how many differences it found on the stored products ("Saved changes" lists each save with its report).
A saved value that should stay is copied into the repository file later, with a line in `docs/DECISIONS.md` and `CHANGELOG.md`.

## The safe way to change anything (on a computer)

1. **Copy, don't edit:** copy `engine/standards/engine_settings.json` to a trial file, e.g. `trial_settings.json`, and change the value there.
2. **Check it:** `python -m ladder.tune check trial_settings.json`. A value outside its safe range, text where a number belongs, or a misspelt name stops here with a plain message.
3. **See what it does:** `python -m ladder.regress --settings trial_settings.json`. Every stored product is re-run into a temporary folder and compared with its baseline: blocks, stage-4 counts, each part's size / qty / material, DM and selling price, and the score where R&D's sheet exists. Nothing is overwritten.
4. **Decide:** a difference is not wrong by itself. Ask whether it moves the engine towards R&D on products it was not tuned on. Write the decision in `docs/DECISIONS.md` (what, why, which products moved).
5. **Apply:** put the value in `engine/standards/engine_settings.json`, run `python -m ladder.tune check-all`, run `python -m ladder.regress --save` to make the new results the baselines, add a line to `CHANGELOG.md`, and open a pull request.

Never tune on the product you are about to test. A change made after seeing a product's R&D sheet makes that product in-sample.

## What lives where

| File | Holds | Changed by | How |
|---|---|---|---|
| `engine_settings.json` | thresholds: when the engine blocks, flags, matches or trusts something (table below) | engine owner | the 5 steps above |
| `rulebook_v*.json` | the tier of every rule code (`engine_gate`) and the evidence behind it | engine owner + R&D lead | only through `python -m ladder.learn approve CODE TIER "why"`, which writes the next version |
| `house_rules.json` | R&D house construction values used by the rules | R&D | edit, then `tune check-all` and `regress` |
| `buyer_*.json`, `collection_*.json` | Tier 2 values per buyer or collection, buyer layout habits with the products they were seen on, price lists, packing set | R&D | edit; a habit needs `seen_on` with real product codes |
| `price_books/*.json` | one price month | purchasing / R&D | add a new file per month; pick it in `product.json` |
| `learning/` | evidence from scored runs, rule ideas | written by `ladder.learn` | do not edit by hand |
| `products/<name>/product.json` | which tables and files one product uses | whoever runs it | edit |

## Settings in `engine_settings.json`

Defaults are the engine v0.9 values: with no file, v1.0 behaves exactly like v0.9. `python -m ladder.tune show` prints the same table with the current values and marks changed ones.

### `ladder`
The pass ladder.

| Setting | Default | Safe range | What it does |
|---|---|---|---|
| `max_passes_per_rung` | 4 | 1 to 10 | How many times a rung is re-run while rules still find fixes. |

### `checks`
Small tolerances inside the rules.

| Setting | Default | Safe range | What it does |
|---|---|---|---|
| `drawer_box_confirm_tol_mm` | 5 | 0 to 50 | A drawn drawer-box size that differs from "face minus offset" by more than this is flagged. |
| `top_core_tol_mm` | 3 | 0 to 20 | Top core rule (2 x 15) only runs when top minus skin is within this of the core thickness. |
| `carton_tol_mm` | 0.5 | 0 to 20 | Carton size differences below this are ignored. |

### `reconcile`
Stage 4: how the redraw is compared with the DWG lines, and what blocks costing.

| Setting | Default | Safe range | What it does |
|---|---|---|---|
| `line_tol_mm` | 1.0 | 0.1 to 10 | A part edge "sits on" a DWG line when it is within this distance. |
| `min_line_mm` | 4.0 | 0 to 50 | DWG lines shorter than this are ignored (hatch ticks, arrow heads). |
| `sample_step_mm` | 2.0 | 0.5 to 20 | Edges are tested every this many mm. |
| `cluster_cell_mm` | 25.0 | 5 to 200 | Unexplained lines are grouped into squares of this size. |
| `cluster_report_min_mm` | 40 | 0 to 1000 | A square with less unexplained line length than this is not reported. |
| `clusters_per_view` | 15 | 1 to 200 | At most this many clusters are reported per view (longest first). |
| `part_support_flag_below` | 0.3 | 0 to 1 | A part whose outline is less than this share on DWG lines is flagged (R1). |
| `r2_flag_min_mm` | 80 | 0 to 1000 | Unexplained clusters at least this long become an R2 flag. |
| `r2_flags_per_view` | 6 | 1 to 100 | At most this many R2 flags per view. |
| `cost_vs_net_tol_mm` | 25 | 0 to 500 | Costing size more than this above or below the drawn size is flagged (R3). |
| `closure_block_min_mm` | 80 | 0 to 1000 | Stage-4 gate: an unexplained cluster at least this long BLOCKS costing until resolved. |
| `closure_hardware_near_mm` | 20 | 0 to 200 | A cluster this close to a detected fastener counts as explained by hardware. |
| `resolution_match_mm` | 30 | 0 to 200 | A written resolution covers a cluster within this distance. |
| `crop_half_size_mm` | 70 | 10 to 500 | Half the width of each cluster picture. |

### `hardware`
Stage 4 hardware layer: finding bolts and screws drawn as thread marks.

| Setting | Default | Safe range | What it does |
|---|---|---|---|
| `slanted_max_mm` | 14.0 | 1 to 100 | Short slanted lines up to this length are read as thread marks. |
| `cluster_eps_mm` | 5.0 | 0.5 to 50 | Thread marks closer than this belong to one fastener. |
| `min_marks` | 10 | 1 to 100 | A fastener needs at least this many thread marks. |
| `bolt_min_mm` | 25 | 1 to 200 | A threaded item at least this long is a bolt; shorter = small item (screw, dowel). |
| `band_mm` | 15 | 1 to 100 | Fasteners at the same height within this band are one row when counting in 3-D. |
| `gap_mm` | 20 | 1 to 200 | Gap used when counting fastener rows in 3-D. |
| `suggest_band_mm` | 12 | 1 to 100 | Band used for the bolt-count suggestion. |

### `conventions`
Stage 0b / 4: hatched sections and X-boxes.

| Setting | Default | Safe range | What it does |
|---|---|---|---|
| `xbox_tol_mm` | 1.0 | 0.1 to 10 | Tolerance when finding X-boxes (rectangle + both diagonals). |
| `xbox_min_mm` | 6 | 1 to 100 | Smallest X-box side. |
| `section_min_cover` | 0.6 | 0 to 1 | Stage-4 R6: a hatched section or X-box must be covered this much by one part, else it BLOCKS. |
| `resolution_match_mm` | 6 | 0 to 100 | A written section resolution covers a section within this distance. |

### `habits`
Stage 5: when a buyer layout habit from the buyer table is applied instead of flagged.

| Setting | Default | Safe range | What it does |
|---|---|---|---|
| `min_products` | 2 | 1 to 20 | A buyer layout habit is applied only when seen on at least this many of the buyer's products. |
| `min_agreement` | 0.75 | 0 to 1 | and when seen / (seen + contradicted) is at least this. |
| `ignore_below_mm` | 0.5 | 0 to 20 | Habit sizes this close to the current size are not a change. |

### `score`
Scoring against R&D. Changing these changes every score: compare old and new results only with the same values.

| Setting | Default | Safe range | What it does |
|---|---|---|---|
| `T_tol_mm` | 0.5 | 0 to 10 | Thickness counts as right within this. |
| `size_full_mm` | 5 | 0 to 50 | W / L count as right (1 point) within this. |
| `size_half_pct` | 0.1 | 0 to 1 | W / L get half a point within this share of R&D's size. |
| `qty_half_pct` | 0.5 | 0 to 1 | Quantity gets half a point within this share. |
| `match_min` | 0.45 | 0 to 1 | An engine line and an R&D line are paired only above this similarity. |

### `llm`
The Claude reviser. See CLAUDE_API.md.

| Setting | Default | Safe range | What it does |
|---|---|---|---|
| `model` | "claude-opus-5-5" |  | Claude model used by the reviser (API model string). |
| `max_tokens` | 4000 | 256 to 32000 | Longest answer the reviser may return. |
| `timeout_s` | 120 | 10 to 900 | Seconds to wait for Claude before giving up. |
| `auto_apply` | false |  | false = Claude's answers are saved as proposals for a person to accept. true = applied (still logged). |

### Which settings matter most

- `reconcile.closure_block_min_mm` (80): lower it and smaller unexplained details block the costing (safer, more resolutions to write); raise it and real missing parts can slip through.
- `conventions.section_min_cover` (0.6): how much of a hatched section one part must cover. Raising it catches section sizes that are a little off; too high blocks on drawing noise.
- `habits.min_products` (2) and `habits.min_agreement` (0.75): the main overfitting guard for buyer habits. On DR1, raising min_products to 3 changed 18 parts and DM +2.4%, because most BJS habits are seen on 2 products.
- `score.*`: change these only when R&D agrees a new definition of "right"; old and new scores are then not comparable.
- `llm.auto_apply` (false): keep false until Claude's proposals have been reviewed on several products.

## Prove every size: settings to start with (D-62, 18 Dec 2026)
For the first platform tests of "Proven 1:1". Change them on the Engine settings page; each save runs the regression check.

| Setting | Value | Why |
|---|---|---|
| AI agents > Model (default) | claude-opus-5-5 | "same" then means Opus for planner, builder and inspector |
| AI agents > Model reader | claude-sonnet-5-5 | readers only quote notes; cheaper |
| AI agents > Model planner / builder / inspector | same (Opus) | the inspector now makes the judgement calls (joints, labels, repeated drawers); try Sonnet only after Opus results exist |
| AI agents > Effort | medium | high spent more with no measured gain (Sonnet trial, D-58) |
| AI agents > Crew turns (builder) | 16 | room to finish on a dense drawing |
| AI agents > Crew inspect rounds | 1 | then compare 2 on one dense drawing (DR1) before raising it |
| AI agents > Crew inspect turns | 12 | the work list is longer now (dense drawings: 20-30 sizes to check) |
| AI agents > Budget (USD) per run | 5 | an Opus run cost about 3.4 USD before; the inspector's extra turns need room |
| Prove every size > On / Snap on / Inspector list | on / on / on | the new step; switch "Inspector list" off to see the code proof alone at no extra AI cost |
| Prove every size > tolerances | 1 mm, 0.8, 12 mm, 0.5, 1.5, 30 mm (defaults) | set on four drawings; change one at a time |
| Product > R&D sizing rules | off | 1:1 with the drawing; the comparison still scores the sizes as drawn |

What to read after a run: "Proven 1:1" and its hover list on the Costing page, `proof.json` (every size, how it is proven,
the boxes moved), and `inspector_log.json` (what the inspector changed and why). A size left "to check" is a question the
drawing does not settle: answer it, do not tune it away.

## PDF drawing sets: settings (D-67, 18 Dec 2026)
| Setting | Default | What it does |
|---|---|---|
| `pdf.on` | true | Cost an R&D working-drawing PDF by code (no AI). |
| `pdf.size` | finished | `premilling` costs the cut size written next to "Premilling" instead of the bold finished size. |
| `pdf.qty_is_total` | true | QTY / UNIT on a component sheet is per product; off multiplies it by the assembly sheet's SET quantity. |
| `pdf.materials` | MDF=m, MAHONI=M, ... | Material words on the sheets and their MBF codes. A word not listed is not costed and is asked. Add e.g. `SUNGKAI=M` here, not in code. |
| `pdf.assembly_words` | RAKITAN, ASSY, ASSEMBLY | Sheet names that are assembly sheets. |
| `pdf.check_drawn`, `pdf.drawn_tol_mm` | true, 1 | Check every bold size against its own dimension line. |
| `pdf.page_pictures` | true | Keep a grey picture of every page (about 1 MB for 43 pages; kept for the newest 3 costings of a product) for the Costing page. |
| `pdf.dwg_sheets` | true | D-78: an R&D DWG (AutoCAD Mechanical, one paper-space layout per sheet) is read layout by layout by code like the PDF: title block, parts-list objects, bold dimensions, notes. Off: a DWG always goes to the AI drawing flow. |
| `pdf.dwg_size_style` | bsr | In an R&D DWG, dimensions whose style name contains this are the sizes (R&D's bold style "KD bsr"). |
| `pdf.bought_words` | SINK, TOP STONE, STONE, KACA, HANDLE, ALUMUNIUM ... | D-79: a sheet whose material is not a wood or board the form prices, and whose name or material has one of these words, is a bought-in item: listed with the hardware for a price, not costed as wood. |
| `pdf.ai_check` | true | D-77: when the costing asks for AI, the sheets code could not complete (empty title block, no quantity, no material written) go to Claude with the sheet's picture and its assembly sheet's; it proposes name, quantity and material with where it saw them. A person accepts each on the Costing page (unless `llm.auto_apply`). Sheets read in full are never sent. |
| `pdf.ai_max_sheets` | 20 | At most this many sheets per costing go to the AI check (Haven: 14, about $0.25-0.30 on Sonnet, an estimate; the run's USD cap still applies). |
| `llm.model_pdf_sheet` | claude-sonnet-5-5 | Model for the AI check of PDF sheets. |

## House rules (`house_rules.json`)

R&D construction values seen on at least two R&D sheets. Keys today: `carcass_plus`, `skin_plus`, `verticals_use_carcass_height`, `cross_members_use_inner_width`, `depth_members_use_inner_depth_plus`, `counterweight_full_back`, `counterweight_cover_qty`, `counterweight_cover_T`, `counterweight_frame_T`, `drawer_front_minus`, `drawer_height_minus`, `drawer_side_minus_depth`, `drawer_bottom_minus`, `drawer_corner_klos_per_drawer`, `drawer_klos150_per_drawer`, `drawer_face_T`, `top_skin_T`, `top_core_T`, `top_core_layers`, `small_klos_section`, `klos350_qty`, `corner_blocks_at_base`, `visible_solid`, `hidden_solid`, `hidden_core_board`, `hardware_block`, `price_factors`, `tekel_kg_each`, `tekel_price`, `vboard_price_per_mm`, `material_list_scope`, `stock_T`, `prices_idr`, `rnd_sheet_formulas`.
Each rule that uses them has a code (A12, N15-N30, B4 ...) whose tier is set in the rulebook. A value changed here applies to every buyer without a buyer table that overrides it.

## Buyer and collection tables (`buyer_*.json`)

Tier 2 values for one buyer. In `buyer_BJS.json` today: `name`, `kind`, `source`, `price_structure`, `hardware_block`, `price_factors`, `fx`, `wood_usd_m3`, `price_book`, `veneer_yield`, `prices_idr`, `sekrup_qty`, `packing_set`, `finishing`, `drawer`, `vboard`, `labour_lines`, `tier2_rules`, `drawer_num`, `hardware_habit`, `back_frame_wood`, `kd_carton_height`, `layout_habit`, `habit_parts`, `side_frame_layout`, `prices_idr_source`, `skid`, `offcut_model`, `finish_per_member`, `finishing_uplift`.

A **layout habit** is a size R&D derives from the overall product size instead of the drawn panel:
```json
{
 "role": "top_skin",
 "field": "W",
 "expr": "D - front_T + 10",
 "text": "top depth from the overall depth minus the front frame, +10",
 "seen_on": [
  "NI2-01041 (457+10)",
  "NI1-06261-2 (458-18+10)",
  "DR1-06261-1 (495-18+10)"
 ],
 "contra": []
}
```
- `role` and `field`: which parts and which size (T, W, L or qty). `expr`: the formula; names available: W, D, H (overall), top_W, front_T, case_label, side_strip_W, `p` (the part), `skin(role)` (another part).
- `seen_on`: the products whose R&D sheet shows it; `contra`: products where R&D did otherwise. It is applied only when seen on >= `habits.min_products` with >= `habits.min_agreement` agreement; otherwise it is flagged.
- Add a product to `seen_on` only from an R&D sheet, never from a drawing.

## Rule tiers (`rulebook_v*.json`)

Tier 1 applies everywhere; Tier 2 applies only when the buyer table covers it (`tier2_rules` or member widths), otherwise flags; Tier 3 only flags. The criteria and the evidence are in `RULEBOOK_AND_TEST_PROTOCOL.md`.

```
python -m ladder.learn causes products/<name>/out      # after a scored run: fill causes.csv in Excel
python -m ladder.learn collect products/<name>/out     # store the evidence (in-sample runs are kept but not used)
python -m ladder.learn suggest                         # suggestions from out-of-sample evidence only
python -m ladder.learn approve A12 3 "why"             # writes rulebook_v2.json; new runs use it, pinned products keep theirs
```
A suggestion needs at least 5 rule changes on 2 different products. A rule that keeps hitting is never demoted just because few buyers have been seen. Buyer habits (L1-L5) are tuned in the buyer table, not here.

## When a change needs code

A new kind of check, a new part role, or a new product family (tables, chairs, beds) needs code. Do it in a Claude Code session on a branch, following `CLAUDE.md`: the new rule enters as Tier 3, gets a test, and `ladder.regress` shows its effect.
