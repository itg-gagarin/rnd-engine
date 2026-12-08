"""Reader pass 1 for NI1-06261-2 NIGHTSTAND (BJS COLLECTION), DWG 'NI1-06261-2 - NIGHTSTAND.dwg' (material list 'APRIL 2, 206' = 2 Apr 2026).
GEOMETRY FIRST: every part carries its NET boxes (as drawn) in product coordinates
  X = width from the left outside (front view x - 1241.3), Y = depth from the drawer-face front (side view x - 2149),
  Z = height from the floor (y + 63023.6). Costing sizes (T, W, L) are derived from the net size with the R&D spare rules
  (Tier 1: skin +10, long strip = skin L, cross strip net, solids net; BJS table: drawer box L - 25, H = face - 5, sides = slide + 10).
Evidence: [H] two views or label, [M] one view, [L] assumption, [ML] DWG material list N007, [G] measured on geometry."""
import json, os
A = 'assembly'; P = []; n = 0
W0 = 610


def asm(name, T, W, L, q, fin, note):
    P.append(dict(id=f'A{len([p for p in P if p["role"] == A]) + 1}', asm=name, name=name, role=A, T=T, W=W, L=L, qty=q, mat='asm', fin=fin, note=note))
    return name


def part(a, name, role, T, W, L, q, mat, vis, ev, note, geo=None, **kw):
    global n
    n += 1
    P.append(dict(id=f'P{n:02d}', asm=a, name=name, role=role, T=T, W=W, L=L, qty=q, mat=mat, visible=vis, evidence=ev, note=note,
                  offcut=kw.pop('offcut', False), geo=geo or [], **kw))


def mx(b):  # mirror in X
    return [W0 - b[1], W0 - b[0]] + b[2:]


def both(b): return [b, mx(b)]


# ---------------- 1 TOP (waterfall top, 38 = skin 7 + PB 9 frame 9.5 + MDF 15 x 2 side frames / mixwood back frame)
a = asm('RAKITAN PANEL TOP', 38, 432, 568, 1, 'bc', '[G] top Z 572-610, skin X 21-589, Y 25-457')
part(a, 'panel top', 'top_skin', 6, 442, 578, 1, 'm', True, 'ML', '[ML] CORE PANEL MDF 6 + mahogany top / sengon bottom; [G] 568 x 432 net +10', geo=[[21, 589, 25, 457, 603, 609]], veneer=(1, 1))
part(a, 'penebal top bawah (depan - blk)', 'top_core_long', 9, 45, 516, 2, 'p', False, 'ML', '[ML] TOP BOTTOM FRAME PB 9 + sengon bottom; [G] strips 45 at Y 25-70 / 412-457; PASS 2 (reconcile R3): runs between the MDF 15 side frames, so L = 516 net, not skin L (S05 applies only when the strip runs full length)',
     geo=[[47, 563, 25, 70, 593.5, 603], [47, 563, 412, 457, 593.5, 603]], veneer=(0, 1))
part(a, 'penebal top bawah (samp)', 'top_core_cross', 9, 45, 352, 2, 'p', False, 'ML', '[ML] PB 9; [G] X 47-92 / 518-563; L = skin W - 2 x 45 (S04 net)',
     geo=[[47, 92, 70, 412, 593.5, 603], [518, 563, 70, 412, 593.5, 603]], veneer=(0, 1), offcut=True)
part(a, 'penebal top bawah (tgh)', 'top_core_cross', 9, 50, 352, 1, 'p', False, 'ML', '[ML] PB 9; [G] centre strip X 280-330 ("50")', geo=[[280, 330, 70, 412, 593.5, 603]], veneer=(0, 1), offcut=True)
part(a, 'penebal top samping (MDF 15 x 2)', 'top_side_frame', 15, 40, 442, 4, 'm', False, 'ML', '[ML] TOP SIDE FRAME MDF 15 (2 x) + sengon 2 sides; [G] X 7-47, Z 572-587.5 + 587.5-603 ("15.5" x 2), full depth 432 + 10',
     geo=both([7, 47, 25, 457, 572, 587.5]) + both([7, 47, 25, 457, 587.5, 603]), veneer=(0, 2))
part(a, 'frame top belakang', 'top_back_frame', 22, 45, 516, 1, 'MX', False, 'ML', '[ML] TOP BACK FRAME MIXWOOD; [G] Y 412-457, Z 572-593.5 ("21.5"), between the side frames', geo=[[47, 563, 412, 457, 572, 593.5]])
# ---------------- 2 FRONT FRAME (solid mahogany, waterfall front)
a = asm('RAKITAN FRAME DEPAN', 18, 230, 596, 1, 'bc', '[G] front frame Y 7-25 around the drawer opening 516 x 192')
part(a, 'frame depan tegak', 'front_stile', 18, 40, 230, 2, 'M', True, 'H', '[ML] FRONT FRAME SOLID MAHOGANY; [G] X 7-47 ("40"), Y 7-25 ("18"), Z 380-610', geo=both([7, 47, 7, 25, 380, 610]))
part(a, 'frame depan datar atas', 'front_rail_top', 18, 40, 516, 1, 'M', True, 'H', '[G] X 47-563 ("516"), Z 570-610 (front of the top; PASS 2: opening top line at Z 570, was 572)', geo=[[47, 563, 7, 25, 570, 610]])
part(a, 'frame depan tegak bawah', 'front_stile_low', 18, 40, 210, 2, 'M', True, 'G', '[G] PASS 2 (reconcile R2): lines at Y 7 / 25 (side) and X 7 / 47 (front) over Z 152-362 = lower front stiles of the K/D bottom part', geo=both([7, 47, 7, 25, 152, 362]))
# ---------------- 3 CASE SIDE PANELS (x 2)
a = asm('RAKITAN PANEL SAMP', 17, 432, 199, 2, 'bc', '[H] case side panel 432 x 199 (labels); 17 = MDF 6 + PB 9 + veneers ("17")')
part(a, 'panel samp', 'side_skin', 6, 442, 209, 2, 'm', True, 'ML', '[ML] CORE PANEL MDF 6 + mahogany out / sengon in; [H] 432 x 199 + 10', geo=both([7, 14, 25, 457, 380, 579]), veneer=(1, 1))
part(a, 'penebal samp datar (panjang)', 'side_frame_long', 9, 55, 442, 4, 'p', False, 'ML', '[ML] BUILT-UP FRAME PB 9 + sengon 2 sides; [G] rails 55 at Z 380-435 / 524-579, full depth (L = skin L)',
     geo=both([14, 24, 25, 457, 380, 435]) + both([14, 24, 25, 457, 524, 579]), veneer=(0, 2))
part(a, 'penebal samp tegak (pendek)', 'side_frame_short', 9, 65, 99, 4, 'p', False, 'ML', '[ML] PB 9; [G] stiles 65 at Y 25-90 / 392-457 (plan "65 / 302 / 65"), between the rails: 209 - 2 x 55 (net)',
     geo=both([14, 24, 25, 90, 435, 524]) + both([14, 24, 392, 457, 435, 524]), veneer=(0, 2), offcut=True)
part(a, 'klos peluncur blk', 'runner_block', 23, 25, 45, 2, 'MX', False, 'G', '[G] PASS 3 (stage-4 closure): block X 24-47, Y 392-417, Z 409.5-454.5 behind the slide (side section), seen in stage 0 but not modelled before', geo=both([24, 47, 392, 417, 409.5, 454.5]))
part(a, 'klos 350', 'klos_small', 15, 15, 350, 4, 'MX', False, 'H', '[G] X-boxes X 24-39 at Z 557-572 and 380-395; side section Y 49-399 = 350',
     geo=both([24, 39, 49, 399, 557, 572]) + both([24, 39, 49, 399, 380, 395]), locked=dict(L='geo 350'))
part(a, 'frame peluncur laci', 'runner_holder', 23, 45, 392, 2, 'MX', False, 'H', '[G] spacer X 24-47 ("23"), Z 409.5-454.5 (45), Y 25-417 (392); NI2 R&D costed 15 x 50 - one product, not applied',
     geo=both([24, 47, 25, 417, 409.5, 454.5]))
# ---------------- 4 CASE BACK (mixwood frame + MDF 6)
a = asm('RAKITAN BELAKANG', 25, 190, 562, 1, 'c', '[H] case back panel 190, back panel 560 (labels); rails 32 ("32 / 128 / 32")')
part(a, 'frame belakang datar', 'back_frame_h', 18, 32, 562, 2, 'MX', False, 'ML', '[ML] BACK ASSEMBLY MIXWOOD; [G] Y 431-449, Z 380-412 / 540-572, X 24-586', geo=[[24, 586, 431, 449, 380, 412], [24, 586, 431, 449, 540, 572]], fin='d')
part(a, 'frame belakang tegak', 'back_frame_v', 18, 15, 128, 2, 'MX', False, 'H', '[G] plan "15" at X 24-39 / 571-586, Z 412-540 ("128")', geo=both([24, 39, 431, 449, 412, 540]), fin='d')
part(a, 'dinding belakang', 'back_panel', 6, 200, 570, 1, 'm', False, 'ML', '[ML] CASE BACK PANEL MDF 6 + sengon 2 sides; [H] 560 x 190 + 10 (BJS: frame + 10)', geo=[[25, 585, 449, 456, 381, 571]], veneer=(0, 2))
# ---------------- 5 MID LEDGE (case bottom frame + dust panel) - K/D joint to the lower part
a = asm('RAKITAN FRAME TENGAH (LEDGE)', 18, 457, 610, 1, 'bc', '[G] ledge Z 362-380 across X 3-607 (rounded ends), rails 40 front / back ("40 / 377 / 40"), 55 sides ("55 / 500 / 55")')
part(a, 'frame tengah depan', 'ledge_front', 18, 40, 610, 1, 'M', True, 'H', '[G] Y 0-40, X 0-610 (PASS 2: plan line X 0 / overall 610 at Z 377 = rounded ledge ends); visible rounded front edge -> mahogany (B4); not in the material list', geo=[[0, 610, 0, 40, 362, 380]])
part(a, 'frame tengah belakang', 'ledge_back', 18, 40, 610, 1, 'MX', False, 'H', '[G] Y 417-457; back, hidden -> mixwood', geo=[[0, 610, 417, 457, 362, 380]])
part(a, 'frame tengah samp', 'ledge_side', 18, 55, 377, 2, 'M', True, 'H', '[G] X 0-55 / 555-610 ("55"), Y 40-417 ("377"); ends visible -> mahogany', geo=both([0, 55, 40, 417, 362, 380]))
part(a, 'dust panel', 'dust_panel', 3, 397, 520, 1, 'm', False, 'ML', '[ML] DUST PANEL MDF 3 + sengon 2 sides; [H] 520 x 397 (labels, includes the rebate)', geo=[[45, 565, 30, 427, 375, 378]], veneer=(0, 2), fin='d')
part(a, 'klos K/D (bolt cleat)', 'kd_cleat', 18, 23, 417, 2, 'MX', False, 'M', '[G] PASS 2 (reconcile R2): line Z 344 over Y 25-442 under the ledge = cleat taking the JCBC bolts; X 23.5-47 assumed', geo=both([23.5, 47, 25, 442, 344, 362]))
# ---------------- 6 DRAWER
a = asm('RAKITAN LACI', 185, 370, 511, 1, 'bc', '[H] drawer face 511 x 185 (labels), box depth 350 + face 20')
part(a, 'panel muka laci', 'drawer_face', 12, 195, 521, 1, 'p', True, 'ML', '[ML] DRAWER FACE PB 12 + mahogany front / sengon back; [H] 511 x 185 + 10; [G] 13 thick incl. veneer', geo=[[49.5, 560.5, 7, 20, 382.5, 567.5]], veneer=(1, 1))
part(a, 'lis muka laci datar', 'drawer_profile', 7, 8, 511, 2, 'M', True, 'H', '[ML] DRAWER FACE PROFILE SOLID MAHOGANY; [G] 8 wide ("8"), 7 proud ("7"), top + bottom', geo=[[49.5, 560.5, 0, 7, 382.5, 390.5], [49.5, 560.5, 0, 7, 559.5, 567.5]])
part(a, 'lis muka laci tegak', 'drawer_profile', 7, 8, 169, 2, 'M', True, 'H', '[G] ends between the datar profiles ("169")', geo=[[49.5, 57.5, 0, 7, 390.5, 559.5], [552.5, 560.5, 0, 7, 390.5, 559.5]])
part(a, 'papan muka - blk laci', 'drawer_front', 12, 180, 486, 2, 'l', False, 'ML', '[ML] DRAWER BOX LVL SENGON 12; cost: BJS rule L = 511 - 25, H = 195 - 15 (D3: drawn box label 489 x 160 is NOT used by R&D)',
     geo=[[60.5, 549.5, 20, 32, 388.5, 548.5], [60.5, 549.5, 358, 370, 388.5, 548.5]])
part(a, 'papan samp laci', 'drawer_side', 12, 180, 360, 2, 'l', False, 'ML', '[ML] LVL 12; cost: slide 350 + 10 (BJS)', geo=[[60.5, 72.5, 20, 370, 388.5, 548.5], [537.5, 549.5, 20, 370, 388.5, 548.5]])
part(a, 'papan dasar laci', 'drawer_bottom', 3, 348, 474, 1, 'm', False, 'ML', '[ML] DRAWER BASE MDF 3 + sengon 2 sides; cost (side - 12) x (front - 12) (S10); drawn 475 x 336', geo=[[67.5, 542.5, 27, 363, 402, 405]], veneer=(0, 2))
part(a, 'klos segitiga laci', 'drawer_klos', 12, 40, 60, 8, 'MX', False, 'M', '[ML] DRAWER CLEATS MIXWOOD; S11 8 per drawer (511 < 650)', no_geo=True)
part(a, 'klos 150 laci', 'drawer_klos150', 15, 15, 150, 4, 'MX', False, 'M', 'S12 half the corner klos; BJS 15 x 15', no_geo=True)
part(a, 'frame support tengah laci', 'drawer_support', 12, 50, 360, 1, 'MX', False, 'H', '[G] plan: centre member X 280-330 ("50") front to back under the base', geo=[[280, 330, 32, 358, 390, 402]])
# ---------------- 7 BOTTOM SIDE PANELS (K/D) x 2
a = asm('RAKITAN PANEL SAMP BAWAH (K/D)', 16.5, 432, 210, 2, 'bc', '[H] bottom side panel 432 x 210 (labels); 16.5 ("16.5") = MDF 4.75 + PB 6 + MDF 4.75')
part(a, 'panel samp bawah luar', 'side_skin_low', 4.75, 442, 220, 2, 'm', True, 'ML', '[ML] BOTTOM SIDE CORE PANEL MDF 4.75 + mahogany outside; [H] 432 x 210 + 10', geo=both([7, 12.2, 25, 457, 152, 362]), veneer=(1, 0))
part(a, 'panel samp bawah dalam', 'side_skin_low', 4.75, 442, 220, 2, 'm', True, 'G', '[G] second skin X 18.2-23.5 (plan "4 / 6 / 4") - NOT in the material list; inside faces the open shelf -> veneer assumed', geo=both([18.2, 23.5, 25, 457, 152, 362]), veneer=(1, 0))
part(a, 'penebal samp bawah datar', 'side_frame_low_long', 6, 55, 442, 4, 'm', False, 'ML', '[ML] BUILT-UP FRAME PB 6 - PRICED AS MDF 6: no PB 6 price in the template or the April sheet (flag); [G] rails 55 ("55 / 100 / 55")', geo=both([12.2, 18.2, 25, 457, 152, 207]) + both([12.2, 18.2, 25, 457, 307, 362]))
part(a, 'penebal samp bawah tegak', 'side_frame_low_short', 6, 55, 110, 4, 'm', False, 'ML', '[ML] PB 6 (priced as MDF 6, see above); [G] stiles 55 ("55 / 322 / 55"); 220 - 2 x 55 net', geo=both([12.2, 18.2, 25, 80, 207, 307]) + both([12.2, 18.2, 402, 457, 207, 307]), offcut=True)
# ---------------- 8 BASE (K/D)
a = asm('RAKITAN BASE (K/D)', 40, 432, 563, 1, 'bc', '[H] base panel 563 (label) x 432; 40 = panel 17 ("7 / 10") + base rails 23 ("23")')
part(a, 'panel base', 'base_skin', 6, 442, 573, 1, 'm', True, 'ML', '[ML] BASE CORE PANEL MDF 6 + mahogany top / sengon bottom; [H] 563 x 432 + 10', geo=[[23.5, 586.5, 25, 457, 185, 192]], veneer=(1, 1))
part(a, 'penebal base (depan - blk)', 'base_core_long', 9, 45, 573, 2, 'p', False, 'ML', '[ML] BUILT-UP FRAME PB 9 + sengon 2 sides; [G] Y 25-63 / 412-457, Z 175-185', geo=[[23.5, 586.5, 25, 63, 175, 185], [23.5, 586.5, 412, 457, 175, 185]], veneer=(0, 2))
part(a, 'penebal base (samp)', 'base_core_cross', 9, 45, 352, 2, 'p', False, 'ML', '[ML] PB 9; [G] X 23.5-68.5 / 541.5-586.5 ("45"); 442 - 2 x 45 net', geo=both([23.5, 68.5, 63, 412, 175, 185]), veneer=(0, 2), offcut=True)
part(a, 'penebal base (tgh)', 'base_core_cross', 9, 50, 352, 1, 'p', False, 'ML', '[ML] PB 9; [G] X 280-330 ("50")', geo=[[280, 330, 63, 412, 175, 185]], veneer=(0, 2), offcut=True)
part(a, 'frame base depan', 'base_front', 23, 45, 516, 1, 'M', True, 'M', '[G] front rail Z 152-175 ("23"), X 47-563, Y 18-63; visible between the legs -> mahogany', geo=[[47, 563, 18, 63, 152, 175]])
part(a, 'frame base samp', 'base_side', 23, 40, 432, 2, 'MX', False, 'M', '[G] X 23.5-63.5 ("40"), Y 25-457; behind the bottom side panels -> mixwood', geo=both([23.5, 63.5, 25, 457, 152, 175]))
part(a, 'frame base belakang', 'base_back', 23, 40, 516, 1, 'MX', False, 'L', '[L] back rail assumed (not clearly drawn) - reconcile to confirm', geo=[[47, 563, 412, 452, 152, 175]])
# ---------------- 9 BOTTOM BACK PANEL (visible from the open shelf)
a = asm('RAKITAN PANEL BELAKANG BAWAH', 7, 180, 573, 1, 'bc', '[H] bottom back panel 573 x 180 (labels)')
part(a, 'panel belakang bawah', 'back_panel_low', 6, 190, 583, 1, 'm', True, 'ML', '[ML] BOTTOM BACK PANEL MDF 6 + mahogany front / sengon back; [H] 573 x 180 + 10; cord management hole (no cost)', geo=[[18.5, 591.5, 440, 447, 187, 367]], veneer=(1, 1))
# ---------------- 10 BUNFEET
a = asm('RAKITAN KAKI (BUNFEET)', 70, 70, 152, 4, 'bc', '[H] bunfeet 152 (label), Ø70 ("70")')
part(a, 'kaki bunfeet', 'foot', 75, 75, 152, 4, 'M', True, 'H', '[ML] BUNFEET SOLID MAHOGANY; [H] Ø70 x 152; blank 75 (BJS NI2 used 75 for Ø66 - Tier 3 allowance, flag)', shape='turned', dia=70,
     geo=[[1, 71, 17, 87, 0, 152], [539, 609, 17, 87, 0, 152], [1, 71, 384, 454, 0, 152], [539, 609, 384, 454, 0, 152]])
# ---------------- packing
part(None, 'pallet skid panjang', 'skid_long', 15, 100, 705, 2, 'm', False, 'M', 'S15 carton L', no_geo=True)
part(None, 'pallet skid pendek', 'skid_short', 15, 100, 552, 2, 'm', False, 'M', 'S15 carton W', no_geo=True, offcut=True)

bom = dict(product='NI1-06261-2 NIGHTSTAND - BJS COLLECTION', source_pass='engine reader pass 3 after the closed reconcile (27 Nov 2026) from "NI1-06261-2 - NIGHTSTAND.dwg", geometry first',
           size=dict(W=610, D=457, H=610), carton=dict(L=705, W=552, H=430),
           layout=dict(source='drawing', case_label=248, front_frame_T=18, top_side_frame_W=40, top_T=38, feet_H=380, Hc=192, W_in=562, D_in=432, n_posts=0, drawer_from='rule', base_corner_blocks=False,
                       drawers=[dict(face_W=511, face_H=185, box_depth=360, n=1, box_W_confirm=489, box_H_confirm=160)],
                       evidence={'Hc': 'case 192 between ledge and top (Z 380-572)', 'W_in': '562 between case sides', 'D_in': 'case side 432',
                                 'drawer': 'face 511 x 185 (labels); box label 489 x 160 x 350 = drawing only (D3); slides 35 x 350 single ext (hardware list)'}),
           spec_boards=['MDF 3', 'MDF 4.75', 'MDF 6', 'MDF 15', 'PB 6', 'PB 9', 'PB 12', 'LVL 12'],
           notes_ack={'N002': 'template leftover "Plat Connector Hutch" (also in the NI2 file) - not costed',
                      'N007': 'material list (2 Apr 2026) applied line by line (11 items)', 'N306': 'copy of N007',
                      'N008': 'hardware list applied (7 items)', 'N307': 'copy of N008',
                      'N010': 'label "MDF" on the top side frame (front section)', 'N011': 'label "MDF" (top side frame, layer 2)', 'N012': 'label "MDF" (top skin)',
                      'OLE1': 'buyer sheet read: Integra-supplied hardware, mahogany solids + veneer, finish "Modern Java", antique-brass knob, 24W x 18D x 24H, '
                              'NOTE "reduce the size as per final production - sample was developed wider" (2/23/2026)'},
           notes_also=['N001 / N129 "Grain", "PB" labels', 'N009 "cord management holes" (bottom back panel, Ø ~50) - drilling, not costed'],
           parts=P, veneer=[], veneer_codes=dict(face=9, back=31, edge=9),
           hardware=[['drawer handle knob (antique brass, buyer picture)', 1, None, 'Hardware list 6 + picture'],
                     ['peluncur side mount single ext. 35 x 350 non soft close', 1, None, 'Hardware list 7; 1 pair'],
                     ['baut JCBC M6 x 35 mm + washer', 8, None, 'Hardware list 1; K/D joints: 2 per side at the ledge + 2 per side at the base (side section)'],
                     ['kunci L4 (ballpoint)', 1, None, 'Hardware list 2'],
                     ['insert nut M6 x 12 mm full drat', 12, None, 'Hardware list 3; 8 for the JCBC bolts + 4 for the levelers'],
                     ['adjustable leveler M6', 4, None, 'Hardware list 4; under the 4 feet'],
                     ['sekrup (assembly screw 40 mm)', 150, 150, 'Hardware list 5'],
                     ['name plate', 1, None, 'H01 Tier 1 (6 of 6 buyers)'], ['anti tipping', 1, None, 'H02 Tier 1 (6 of 6 buyers)']],
           packing=dict(styro_factor=0.4, middle=12, vboard=None, set='C&B type (BJS table)'), hw_block='hardware', price_factors=None,
           finishing='NC Stn 4-Stp High (finish "Modern Java")', finishing_system='NC Stn 4-Stp High',
           buyer='BJS', series='BJS COLLECTION', material_note='NON FSC - Solid Mahogany + MDF / PB, mahogany veneer 0.6')
os.makedirs('/home/claude/engine/products/ni1_06261', exist_ok=True)
json.dump(bom, open('/home/claude/engine/products/ni1_06261/bom_reader_p3.json', 'w'), indent=1)
print(len([p for p in P if p['role'] != A]), 'parts in', len([p for p in P if p['role'] == A]), 'assemblies')
