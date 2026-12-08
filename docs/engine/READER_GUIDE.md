# Reader guide: writing the parts file and the views file

The reader turns the DWG into two files. Today the reader is a Claude Code session (or a person). Work through `DRAWING_AUDIT_CHECKLIST.md` while reading. Worked examples: `engine/products/ni1_06261/bom_reader_p3.json` (nightstand) and `engine/products/dr1_06261/bom_reader_p2.json` (dresser, two drawer types).

## Before reading
Write `product.json` with the `dwg` (no parts file yet) and list everything that must be read:
```
python -m ladder.run_product products/<name>/product.json --until 0
```
Open `out/notes_to_read.md` and the pictures in `out/work/img/`. Every must-read note and picture needs an entry in `notes_ack`. The material list and the hardware list are the authority for visible materials and hardware.

## Parts file (`bom_reader.json`)
Top-level keys:

| Key | Meaning |
|---|---|
| `product`, `buyer`, `series` | names |
| `size` | `{"W", "D", "H"}` overall, mm |
| `carton` | `{"L", "W", "H"}`; the engine corrects it (W + 95, D + 95, H + 120) |
| `layout` | the numbers every size hangs on: `top_T`, `feet_H`, `feet_kd`, `W_in`, `D_in`, `Hc` (carcass height), `front_frame_T`, `top_side_frame_W`, `drawers[]` (`face_W`, `face_H`, `box_depth`, `n`, optional `box_W_confirm`, `box_H_confirm`), `source` (`drawing` or `rnd`), `evidence` (where each number was measured) |
| `spec_boards` | the boards the material list names, e.g. `["MDF 6", "PB 9", "LVL 12"]` |
| `notes_ack` | `{"N007": "material list applied line by line", "OLE1": "buyer sheet read: ..."}`, one entry per must-read note and picture |
| `parts` | the parts (below) |
| `hardware` | `[[item, qty, price IDR or null, source], ...]` |
| `veneer`, `veneer_codes` | the engine regenerates veneer rows; give the face / back / edge codes |
| `packing`, `hw_block`, `price_factors`, `finishing`, `finishing_system`, `material_note` | copied into the form; buyer tables override them |

Each part:

| Field | Meaning |
|---|---|
| `id` | P01, P02 ... (assemblies A1, A2 ...) |
| `asm` | the assembly name (RAKITAN ...) |
| `name` | the line name as R&D writes it (e.g. `panel samp`, `frame depan tegak`) |
| `role` | what the part is; rules size parts by role, never by name (list below) |
| `T`, `W`, `L`, `qty` | costing size: net + Tier 1 spares only (board skins and faces +10; solids net). Do not apply buyer habits by hand: the engine does that in stage 5 |
| `mat` | `M` mahogany solid, `MX` mixwood solid, `m` MDF, `p` PB, `l` LVL, `y` plywood, `asm` for assembly rows |
| `visible` | true for visible solids and skins |
| `evidence` | `H` two views or a label, `M` one view, `L` assumption, `ML` material list, `G` measured on geometry |
| `note` | where each number comes from |
| `geo` | NET boxes as drawn: `[[x0, x1, y0, y1, z0, z1], ...]` in product mm. X = width from the left outside, Y = depth from the front face, Z = height from the floor. One box per drawn piece |
| `locked` | `{"L": "geo 350"}`: a size measured on the drawing that rules may only flag |
| `shape` | `box` (default) or e.g. `turned` for parts whose outline is not a rectangle |
| `no_geo` | true for parts that are not drawn (habit parts, hardware-like blocks); they are listed as NOT DRAWN |
| `offcut` | true when R&D takes it from another line's offcut (the engine's offcut model may change it) |
| `dw` | drawer type index into `layout.drawers` (several drawer sizes) |
| `veneer` | `[face sides, backer sides]` per piece |

Assembly rows: `role: "assembly"`, `mat: "asm"`, `T W L` = finished assembly size from the drawing, `fin` = finishing code (bc, c, cd, d).

Roles in use today: assembly, back_frame_h, back_frame_v, back_panel, back_panel_low, base_back, base_core_cross, base_core_long, base_front, base_side, base_skin, counterweight_cover, counterweight_frame, drawer_bottom, drawer_face, drawer_front, drawer_klos, drawer_klos150, drawer_profile, drawer_side, drawer_support, dust_panel, foot, foot_cleat, front_mullion, front_rail, front_rail_bottom, front_rail_top, front_stile, front_stile_low, inner_front_rail, kd_cleat, klos_small, klos_v, ledge_back, ledge_front, ledge_side, leg_post, leg_support, leg_support_c, leg_support_frame, post, runner_block, runner_holder, runner_holder_c, shelf_core_cross, shelf_core_long, shelf_skin, side_frame_h, side_frame_long, side_frame_low_long, side_frame_low_short, side_frame_short, side_frame_v, side_skin, side_skin_low, skid_long, skid_short, top_back_frame, top_core_cross, top_core_long, top_side_frame, top_skin. A new role needs code before rules can use it; until then it is costed as written.

## Views file (`views.json`)
Where each view sits on the DWG, so the redraw lands exactly on the drawing:
```json
{"views": {
  "front":     {"axes": ["X", "Z"], "origin": [1241.3, -63023.6], "sign": [1, 1], "box": [1180, -63060, 1900, -62330]},
  "side":      {"axes": ["Y", "Z"], "origin": [2149.0, -63023.6], "sign": [1, 1], "box": [2100, -63060, 2760, -62330]},
  "plan_case": {"axes": ["X", "Y"], "origin": [1241.3, -62137.6], "sign": [1, 1], "box": [1180, -62180, 1900, -61640], "zrange": [0, 572]}
}}
```
`origin` = drawing coordinates of product point 0 on that view; `sign` = -1 where the view runs the other way; `box` = the view's area on the sheet; `zrange` = for plan sections, only parts in that height band are drawn.

## Resolutions
`resolutions.json`: `[{"view": "side", "at": {"Y": 201, "Z": 449}, "kind": "hardware", "note": "drawer slide profile"}]`. Kinds: hardware, detail, outline, part, template leftover, drilling / machining.
`conv_resolutions.json`: `[{"view": "plan_top", "at": {"X": [3, 10], "Y": [18, 495]}, "reason": "..."}]` for hatched sections or X-boxes.
A resolution explains lines that are not a part. If the lines are a part, add the part.
