"""Reader output for NI2-01041 NIGHTSTAND (BJS COLLECTION) - from gambar mockup DWG (27 Nov 2026).
Every part carries its role, evidence tag and the view / label / note it comes from. [H] labelled or two views, [M] one view or R&D pattern, [L] assumption, [ML] DWG material list N137."""
import json
A = 'assembly'
P = []
n = 0


def asm(name, T, W, L, q, fin, note):
    P.append(dict(id=f'A{len([p for p in P if p["role"] == A]) + 1}', asm=name, name=name, role=A, T=T, W=W, L=L, qty=q, mat='asm', fin=fin, note=note))
    return name


def part(a, name, role, T, W, L, q, mat, vis, ev, note, **kw):
    global n
    n += 1
    P.append(dict(id=f'P{n:02d}', asm=a, name=name, role=role, T=T, W=W, L=L, qty=q, mat=mat, visible=vis, evidence=ev, note=note, offcut=kw.pop('offcut', False), **kw))


a = asm('RAKITAN PANEL TOP', 26, 457, 610, 1, 'cd', '[H] 610 x 457 x 26 (front / side section chains 26 / 185 / 221 / 26 / 152 = 610)')
part(a, 'panel top', 'top_skin', 6, 467, 620, 1, 'm', True, 'ML', '[ML] TOP CORE PANEL MDF 6 + mahogany veneer top / sengon bottom; +10', veneer=(1, 1))
part(a, 'penebal top (depan - blk)', 'top_core_long', 18, 95, 620, 2, 'p', False, 'ML', '[ML] BUILT-UP FRAME PB 18 + sengon 2 sides; [H] front 70 + bow 25, back 95 (shelf plan, same build)', veneer=(0, 2))
part(a, 'penebal top (samp - tgh)', 'top_core_cross', 18, 80, 277, 3, 'p', False, 'ML', '[ML] PB 18; [H] sides 75, centre 80 (front section / plan); 467 - 2 x 95', veneer=(0, 2), offcut=True)
a = asm('RAKITAN PANEL SAMP', 20, 396, 185, 2, 'cd', '[H] "396 side panel" x "185 side panel"; 20 thick (4 / 20 / 562 / 20 / 4)')
part(a, 'panel samp', 'side_skin', 6, 406, 195, 2, 'm', True, 'ML', '[ML] SIDE CORE PANEL MDF 6 + mahogany outside / sengon inside; +10')
part(a, 'penebal tegak', 'side_frame_v', 12, 45, 195, 4, 'p', False, 'ML', '[ML] BUILT-UP FRAME PB 12 + sengon 2 sides; [G] stiles 45 wide (plan section: 58.8-103.8 front, 409.8-454.8 back); was 80 assumed', veneer=(0, 2), locked=dict(W='geo plan 45'))
part(a, 'penebal datar', 'side_frame_h', 12, 45, 316, 4, 'p', False, 'ML', '[ML] PB 12; [G] rails 45 wide (front section 439.5-484.5 / 579.5-624.5); length 396 - 2 x 45 + 10', veneer=(0, 2), offcut=True, locked=dict(W='geo front section 45'))
part(a, 'ganjal peluncur', 'runner_holder', 15, 45, 367, 2, 'MX', False, 'H', '[G] spacer 15 thick (plan 69.3-84.3; front section 70.3-85.3), 45 high, 367 long (side section 139.8-506.8). The "16" label is the drawer-face thickness, not the spacer', locked=dict(W='geo 45', L='geo 367'))
part(a, 'klos samp (top + dust support)', 'klos_small', 15, 15, 250, 4, 'MX', False, 'H', '[G] 15 x 15 X-boxes, 1 per side at the top (609.5-624.5) and 1 per side under the dust (447.5-462.5); 250 long (side section 189.3-439.3); was 350 x 4 + 200 x 4', locked=dict(L='geo side section 250'))
a = asm('RAKITAN TIANG', 60, 60, 406, 4, 'cd', '[H] turned posts at 4 corners: body zone 185 + open zone 221 (ring 13 + shaft 195 + ring 13); Ø60 / rings Ø66')
part(a, 'tiang atas (body zone)', 'post', 65, 65, 195, 4, 'M', True, 'M', '[ML] POST SOLID MAHOGANY; [H] Ø60 x 185 (front section 197 -> 327 px = 60); blank Ø + 5 [L]; joint by hanger bolt at the body bottom', shape='turned')
part(a, 'tiang bawah (with rings)', 'leg_post', 70, 70, 231, 4, 'M', True, 'H', '[ML] POST SOLID MAHOGANY; [H] 221 = ring 13 + Ø60 x 195 + ring 13, rings Ø66; blank 70 [L], +10', shape='turned')
a = asm('RAKITAN BUNFEET', 66, 66, 175, 4, 'cd', '[H] "175 bunfeet", Ø66 at the top, 152 visible, taper; leveller M6 in the foot')
part(a, 'bunfeet', 'foot', 70, 70, 181, 4, 'M', True, 'H', '[ML] BUNFEET SOLID MAHOGANY; [H] Ø66 x 175; blank 70 x 70, + 6 (AW pattern) [L]', shape='turned')
a = asm('RAKITAN FRAME DEPAN', 25, 185, 482, 1, 'cd', '[H] between the front posts 482 (4 / 60 / 482 / 60 / 4); opening 440 (21 / 440 / 21); bow front')
part(a, 'frame depan tegak', 'front_stile', 18, 21, 195, 2, 'M', True, 'H', '[ML] FRONT FRAME SOLID MAHOGANY; [H] 21 wide ("21 / 440 / 21"); [G] 18 thick (plan 58.8-76.8), 21 wide (front section 64.3-85.3)', locked=dict(T='geo 18', W='geo 21'))
part(a, 'frame depan datar bwh (bow)', 'base_front', 25, 75, 482, 1, 'M', True, 'M', '[ML] solid mahogany; [H] rail 25 high (side chain 157 / 25 / 3); bow front 25 deep -> blank 75 wide [M]')
a = asm('RAKITAN BELAKANG', 18, 185, 560, 1, 'd', '[H] "560 back panel" x "183 back panel"; rails 32 top / 25 bottom (side section)')
part(a, 'frame belakang datar atas', 'back_frame_h', 18, 32, 560, 1, 'MX', False, 'H', '[ML] BACK ASSEMBLY MIXWOOD; [H] "32" top rail')
part(a, 'frame belakang datar bwh', 'back_frame_h', 25, 40, 560, 1, 'MX', False, 'M', '[ML] mixwood; [H] "25" high; [G] 40 deep in the side section (469.8-509.8) - was 18 assumed')
part(a, 'dinding belakang', 'back_panel', 6, 183, 560, 1, 'm', False, 'ML', '[ML] BACK PANEL MDF 6 + sengon 2 sides; [H] 560 x 183 labelled', locked=dict(W='label 183'))
a = asm('RAKITAN DASAR', 3, 317, 560, 1, 'de', '[H] "560 dust panel" x "317 dust panel"')
part(a, 'dust panel', 'dust_panel', 3, 317, 560, 1, 'm', False, 'ML', '[ML] DUST PANEL MDF 3 + sengon 2 sides; [H] 317 labelled; [G] side section 151.8-468.8 = 317', locked=dict(W='label + geo 317'))
a = asm('RAKITAN PANEL RAK (shelf)', 26, 457, 610, 1, 'cd', '[H] "610 shelf" x "457 shelf", 26 thick; plan: strips back 95, front 70 + bow 25, sides 75, centre 80')
part(a, 'panel rak', 'shelf_skin', 6, 467, 620, 1, 'm', True, 'ML', '[ML] SHELF CORE PANEL MDF 6 + mahogany outside / sengon inside; +10', offcut=True)
part(a, 'penebal rak (depan - blk)', 'shelf_core_long', 18, 95, 620, 2, 'p', False, 'ML', '[ML] SHELF BUILT-UP FRAME PB 18 + sengon 2 sides; [H] shelf plan', offcut=True)
part(a, 'penebal rak (samp - tgh)', 'shelf_core_cross', 18, 80, 277, 3, 'p', False, 'ML', '[ML] PB 18; [H] sides 75, centre 80', offcut=True)
a = asm('RAKITAN LACI', 151, 351, 434, 1, 'cd', '[H] "434 drawer face" x "151 drawer face" (bow chord); box "413 drawer box" x "115 drawer box" x 351 deep')
part(a, 'panel muka laci (HF lapis MDF 3)', 'drawer_face', 3, 161, 448, 5, 'm', True, 'ML', '[ML] DRAWER FACE HF T=15 (MDF 3 x 5) bent; bow chord 434 -> arc ~438 + 10', laminated=True, veneer_total=(1, 1))
part(a, 'papan muka - blk laci', 'drawer_front', 12, 115, 413, 2, 'l', False, 'ML', '[ML] DRAWER BOX LVL SENGON 12; [H] "413 drawer box" x "115 drawer box"')
part(a, 'papan samp laci', 'drawer_side', 12, 115, 351, 2, 'l', False, 'ML', '[ML] LVL 12; [H] depth 351 (side section "16 / 351")')
part(a, 'papan dasar laci', 'drawer_bottom', 3, 349, 399, 1, 'm', False, 'ML', '[ML] DRAWER BASE MDF 3 + sengon 2 sides; [H] "399 drawer base" x "349 drawer base"')
part(a, 'klos corner laci', 'drawer_klos', 12, 40, 60, 8, 'MX', False, 'H', '[ML] DRAWER CLEATS MIXWOOD; [H] corner triangles in plan x 4 (+4 under)')
part(a, 'klos 150 laci', 'drawer_klos150', 12, 12, 150, 4, 'MX', False, 'M', '[M] house rule 4 per drawer')
part(a, 'frame support tengah laci', 'drawer_support', 12, 40, 351, 1, 'MX', False, 'H', '[H] centre member 40 wide under the base (plan)')
part(None, 'pallet skid panjang', 'skid_long', 15, 100, 705, 2, 'm', False, 'M', '[M] B06 carton length 610 + 95')
part(None, 'pallet skid pendek', 'skid_short', 15, 100, 552, 2, 'm', False, 'M', '[M] carton width 457 + 95', offcut=True)

bom = dict(product='NI2-01041 NIGHTSTAND - BJS COLLECTION', source_pass='engine reader pass 2 - sizes re-measured on geometry (27 Nov 2026) from "NI2-01041 - NIGHTSTAND gambar mockup.dwg"',
 size=dict(W=610, D=457, H=610), carton=dict(L=705, W=552, H=730),
 layout=dict(source='drawing', top_T=26, feet_H=152, Hc=185, W_in=560, D_in=396, n_posts=4, drawer_from='label', base_corner_blocks=False,
             drawers=[dict(face_W=434, face_H=151, box_depth=351, n=1, box_W_confirm=413, box_H_confirm=115, slide_clear=440 - 2 * 12.7)],
             evidence={'Hc': 'body 185 (side panel label)', 'W_in': '560 back panel / dust panel labels', 'D_in': '396 side panel label',
                       'drawer': '434 x 151 face, 413 x 115 box, 351 deep; slides 35 x 300 single ext (hardware list)'}),
 spec_boards=['MDF 3', 'MDF 6', 'PB 12', 'PB 18', 'LVL 12'],
 material_list={'material': 'SOLID MAHOGANY', 'top': 'core MDF 6 + built-up frame PB 18', 'side': 'core MDF 6 + built-up frame PB 12', 'dust': 'MDF 3', 'back panel': 'MDF 6',
                'drawer face': 'HF 15 = MDF 3 x 5', 'drawer box': 'LVL sengon 12', 'drawer base': 'MDF 3', 'cleats': 'mixwood', 'shelf': 'core MDF 6 + built-up frame PB 18',
                'bunfeet': 'solid mahogany', 'front frame': 'solid mahogany', 'back assembly': 'mixwood', 'post': 'solid mahogany'},
 notes_ack={'N001': 'template leftover (also in AW file): model space (3, 194), far from the views - not costed',
            'N137': 'material list (8 Apr 2026) applied: visible materials; built-up frames are boards (PB 18 / 12) as listed',
            'N201': 'copy of N137 inside block A$C58C8492E', 'N138': 'hardware list applied (6 items)', 'N202': 'copy of N138',
            'OLE1': 'buyer reference sheet read: HOONE (or same) hardware, single-travel ball-bearing slides, mahogany solids + veneer, finish "Modern Java", knob A4238 Ø25 x H22, 24W x 18D x 24H, dated 2/23/2026'},
 parts=P,
 veneer_extra=[['edging panel top (depan - blk, bow)', 46, 650, 0, 0, 2], ['edging panel top (samp)', 46, 487, 0, 0, 2],
               ['edging panel rak (depan - blk, bow)', 46, 650, 0, 0, 2], ['edging panel rak (samp)', 46, 487, 0, 0, 2]],
 veneer=[], hardware=[
  ['drawer handle knob A4238 (HOONE) Ø25 x H22', 1, None, 'Hardware list 5 + picture: knob A4238. Price: house HOONE knob.'],
  ['drawer glides single ext. 35 x 300 mm non soft close (ball bearing)', 1, None, 'Hardware list 6 + picture "single travel ball bearing slides". 1 pair. NO PRICE.'],
  ['hanger bolt M8 x 2"', 8, None, 'Hardware list 2; drawn at body-post and post-shelf-foot joints (4 + 4). NO PRICE.'],
  ['mur payung (T-nut)', 8, None, 'Hardware list 1; one per hanger bolt. NO PRICE.'],
  ['insert nut M6 x 12 mm full drat', 4, None, 'Hardware list 3; in the 4 feet. NO PRICE.'],
  ['adjustable leveler M6', 4, None, 'Hardware list 4; drawn under the 4 feet. NO PRICE.'],
  ['sekrup', 60, 150, 'House quantity.']],
 packing=dict(styro_factor=0.4, middle=8, vboard=None), hw_block='hardware', price_factors=None,
 veneer_codes=dict(face=9, back=31, edge=9), finishing='NC Stn 4-Stp High (finish "Modern Java" - system to confirm)',
 buyer='BJS (buyer to confirm)', series='BJS COLLECTION', material_note='NON FSC - Solid Mahogany + MDF / PB, mahogany veneer 0.6', finishing_system='NC Stn 4-Stp High')
json.dump(bom, open('/home/claude/engine/products/ni2_01041/bom_reader.json', 'w'), indent=1)
print(len([p for p in P if p['role'] != A]), 'parts in', len([p for p in P if p['role'] == A]), 'assemblies')
