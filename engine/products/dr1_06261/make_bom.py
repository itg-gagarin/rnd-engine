"""Reader pass 1 for DR1-06261-1 WIDE DRESSER (BJS COLLECTION), DWG 'DR1-06261-1 - WIDE DRESSER.dwg' (material list 'APRIL 6, 2026', note N486 15-09-2026).
GEOMETRY FIRST, drawing set A (x 4900-8000; set B at x 21000-24000 is an older copy without the Sep-2026 note):
  X = width from the left outside (front section x - 5086.8), Y = depth from the front (side section x - 7021.8),
  Z = height from the floor (y + 63594.9). Every part carries its NET boxes [x0, x1, y0, y1, z0, z1].
NEW in v0.7 - drafting conventions read (ladder/conventions.py): every ANSI31 hatch on layer 'Hidden' is a CUT SECTION of one part;
  the hatch COLOUR separates neighbouring parts and gave most sections below (marked [S] = section measured on the hatch boundary);
  an X-box (rectangle with both diagonals) is a solid block cut across (klos, cleat) [X].
Evidence: [H] two views or label, [M] one view, [L] assumption, [ML] DWG material list N178, [N] dated note, [S] hatch section, [X] X-box, [G] measured line."""
import json, os
A = 'assembly'; P = []; n = 0
W0 = 1626


def asm(name, T, W, L, q, fin, note):
    P.append(dict(id=f'A{len([p for p in P if p["role"] == A]) + 1}', asm=name, name=name, role=A, T=T, W=W, L=L, qty=q, mat='asm', fin=fin, note=note))
    return name


def part(a, name, role, T, W, L, q, mat, vis, ev, note, geo=None, **kw):
    global n
    n += 1
    P.append(dict(id=f'P{n:02d}', asm=a, name=name, role=role, T=T, W=W, L=L, qty=q, mat=mat, visible=vis, evidence=ev, note=note,
                  offcut=kw.pop('offcut', False), geo=geo or [], **kw))


def mx(b): return [W0 - b[1], W0 - b[0]] + b[2:]
def both(b): return [b, mx(b)]


# ---------------- 1 TOP (38 = skin 7 + PB 9 frame 9.5 + MDF 15 x 2 side frames / mixwood back frame); front edge = front frame rail
a = asm('RAKITAN PANEL TOP', 38, 477, 1614, 1, 'bc', '[H] top 1614 x 495 ("1614", "495"), 38 thick ("38"); [S] skin c3 7 thick, strips c6 9.5, side frames c1 15.5 x 2, back frame c30 21.5')
part(a, 'panel top', 'top_skin', 6, 487, 1596, 1, 'm', True, 'ML', '[ML] CORE PANEL MDF 6 + mahogany top / sengon bottom; [S] skin X 20-1606, Y 18-495 (1586 x 477) + 10',
     geo=[[20, 1606, 18, 495, 907, 914]], veneer=(1, 1))
part(a, 'penebal top bawah (depan - blk)', 'top_core_long', 9, 45, 1596, 2, 'p', False, 'ML', '[ML] TOP BOTTOM FRAME PB 9 + sengon bottom; [S] c6 strips 45 at Y 18-63 / 450-495, Z 897.5-907; L = skin L (S05)',
     geo=[[46, 1580, 18, 63, 897.5, 907], [46, 1580, 450, 495, 897.5, 907]], veneer=(0, 1))
part(a, 'penebal top bawah (melintang)', 'top_core_cross', 9, 60, 387, 6, 'p', False, 'N', '[N] N486 15-09-2026: "penebalan top lebar diganti dgn 60, jumlah menjadi 6 pcs" (core top 6 mm, dresser normally 9) '
     '- OVERRIDES the drawn 5 strips 45/50 ([S] c6 X 46-91 / 414-464 / 788-838 / 1161-1211 / 1535-1580); L = skin W - 2 x 45 net',
     geo=[[46, 106, 63, 450, 897.5, 907], [347, 407, 63, 450, 897.5, 907], [648, 708, 63, 450, 897.5, 907], [918, 978, 63, 450, 897.5, 907], [1219, 1279, 63, 450, 897.5, 907], [1520, 1580, 63, 450, 897.5, 907]],
     veneer=(0, 1), offcut=True, drawn_alt='5 strips: 45 / 50 / 50 / 50 / 45')
part(a, 'penebal top samping (MDF 15 x 2)', 'top_side_frame', 15, 40, 487, 4, 'm', False, 'ML', '[ML] TOP SIDE FRAME MDF 15 (2 x) + sengon 2 sides; [S] c1 X 6-46, Z 876-891.5 + 891.5-907 (15.5 x 2), depth 477 + 10',
     geo=both([6, 46, 18, 495, 876, 891.5]) + both([6, 46, 18, 495, 891.5, 907]), veneer=(0, 2))
part(a, 'frame top belakang', 'top_back_frame', 22, 45, 1534, 1, 'MX', False, 'ML', '[ML] TOP BACK FRAME MIXWOOD; [S] c30 Y 450-495, Z 876-897.5 (21.5), X 46-1580 ("1534")', geo=[[46, 1580, 450, 495, 876, 897.5]])
# ---------------- 2 FRONT FRAME (solid mahogany)
a = asm('RAKITAN FRAME DEPAN', 18, 762, 1620, 1, 'bc', '[H] front frame Y 0-18 / 3-43, stiles 40, rails 25 between the drawers, top-front edge 40 ("40")')
part(a, 'frame depan atas (lis top depan)', 'front_rail_top', 18, 40, 1614, 1, 'M', True, 'S', '[S] side section c30 Y 0-18, Z 874-914 (18 x 40) = front edge of the top; L = top width 1614 (mitre / return not drawn - flag)', geo=[[6, 1620, 0, 18, 874, 914]])
part(a, 'frame depan tegak', 'front_stile', 18, 40, 722, 2, 'M', True, 'S', '[ML] FRONT FRAME SOLID MAHOGANY; [S] plan c30 X 3-43, Y 0-18 (40 x 18); Z 152-874', geo=both([3, 43, 0, 18, 152, 874]))
part(a, 'frame depan datar (antar laci)', 'front_rail', 40, 25, 1540, 2, 'M', True, 'S', '[S] side section c30 Y 3-43, Z 430.5-455.5 / 669-694 (40 deep x 25); X 43-1583 between the stiles',
     geo=[[43, 1583, 3, 43, 430.5, 455.5], [43, 1583, 3, 43, 669, 694]])
part(a, 'frame depan bawah (apron)', 'front_rail_bottom', 15, 65, 1540, 1, 'M', True, 'S', '[S] side section c30 Y 3-18, Z 152-217 (15 x 65); visible between the feet', geo=[[43, 1583, 3, 18, 152, 217]])
part(a, 'frame depan tegak tengah (laci besar)', 'front_mullion', 40, 25, 214, 2, 'M', True, 'S', '[S] plan c30 X 800.5-825.5, Y 3-43 (25 x 40); front Z 217-430.5 / 455.5-669',
     geo=[[800.5, 825.5, 3, 43, 217, 430.5], [800.5, 825.5, 3, 43, 455.5, 669]])
part(a, 'frame depan tegak (laci atas)', 'front_mullion', 40, 25, 180, 2, 'M', True, 'S', '[S] plan c30 X 540.5-565.5 / 1060.5-1085.5, Y 3-43; front Z 694-874 ("180")',
     geo=[[540.5, 565.5, 3, 43, 694, 874], [1060.5, 1085.5, 3, 43, 694, 874]])
a = asm('RAKITAN FRAME DEPAN DALAM', 18, 32, 1580, 1, 'c', '[ML] INNER FRONT FRAME MIXWOOD')
part(a, 'frame depan dalam', 'inner_front_rail', 18, 32, 1580, 2, 'MX', False, 'ML', '[ML] INNER FRONT FRAME MIXWOOD; [S] c3 Y 43-61, Z 423.5-455.5 / 662-694 (18 x 32), X 23-1603 between the side panels',
     geo=[[23, 1603, 43, 61, 423.5, 455.5], [23, 1603, 43, 61, 662, 694]])
# ---------------- 3 CASE SIDE PANELS (x 2)
a = asm('RAKITAN PANEL SAMP', 17, 477, 731, 2, 'bc', '[H] side panel 731 (label, Z 152-883) x 477; 17 = skin 7 ([S] c30 X 6-13) + PB 9 frame 10 ([S] c6 X 13-23)')
part(a, 'panel samp', 'side_skin', 6, 487, 741, 2, 'm', True, 'ML', '[ML] CORE PANEL MDF 6 + mahogany out / sengon in; [H] 731 x 477 + 10', geo=both([6, 13, 18, 495, 152, 883]), veneer=(1, 1))
part(a, 'penebal samp datar', 'side_frame_long', 9, 70, 487, 4, 'p', False, 'ML', '[ML] BUILT-UP FRAME PB 9 + sengon 2 sides; [S] c6 rails 70 at Z 371-441 / 594-664, full depth (L = skin L)',
     geo=both([13, 23, 18, 495, 371, 441]) + both([13, 23, 18, 495, 594, 664]), veneer=(0, 2))
part(a, 'penebal samp datar (atas / bawah)', 'side_frame_long', 9, 65, 487, 4, 'p', False, 'ML', '[S] c6 rails 65 at Z 152-217 / 818-883',
     geo=both([13, 23, 18, 495, 152, 217]) + both([13, 23, 18, 495, 818, 883]), veneer=(0, 2))
part(a, 'penebal samp tegak', 'side_frame_short', 9, 65, 154, 12, 'p', False, 'ML', '[S] plan c6 stiles 65 at Y 18-83 / 430-495 between the rails (3 gaps 154 / 153 / 154 per side)',
     geo=[g for z0, z1 in ((217, 371), (441, 594), (664, 818)) for y0, y1 in ((18, 83), (430, 495)) for g in both([13, 23, y0, y1, z0, z1])], veneer=(0, 2), offcut=True)
# ---------------- 4 RUNNERS / KLOS (case)
a = asm('RAKITAN PELUNCUR & KLOS', 25, 45, 440, 1, 'd', '[X] side spacers 8 x 45, [S] centre holders 25 x 45 (c1), [X] klos 15 x 15 top / bottom')
part(a, 'frame peluncur samping', 'runner_holder', 8, 45, 440, 6, 'MX', False, 'X', '[X] front X-boxes 8 x 45 at X 23-31, Z 253-298 / 492-537 / 730-775, both sides; L = Y 18-458 (back frame)',
     geo=[g for z0, z1 in ((253, 298), (492, 537), (730, 775)) for g in both([23, 31, 18, 458, z0, z1])])
part(a, 'frame peluncur tengah', 'runner_holder_c', 25, 45, 440, 4, 'MX', False, 'S', '[S] c1 X 800.5-825.5, Z 253-298 / 491.5-536.5 (wide drawers); [G] mullions 544-562 Z 730-775 (top drawers, one each side of the 3 top drawers)',
     geo=[[800.5, 825.5, 43, 458, 253, 298], [800.5, 825.5, 43, 458, 491.5, 536.5], [540.5, 565.5, 43, 458, 730, 775], [1060.5, 1085.5, 43, 458, 730, 775]])
part(a, 'klos 15 x 15 samping', 'klos_small', 15, 15, 440, 4, 'MX', False, 'X', '[X] front X-boxes X 23-38, Z 861-876 / 197-212, both sides (top + bottom along the depth)',
     geo=both([23, 38, 33, 457, 861, 876]) + both([23, 38, 33, 457, 197, 212]))
part(a, 'klos 15 x 15 depan / belakang', 'klos_small', 15, 15, 1580, 3, 'MX', False, 'X', '[X] side X-boxes Y 18-33 Z 883-898 (top front), Y 18-33 / 457-472 Z 197-212 (bottom front / back), along the width',
     geo=[[23, 1603, 18, 33, 883, 898], [23, 1603, 18, 33, 197, 212], [23, 1603, 457, 472, 197, 212]])
part(a, 'klos tegak belakang', 'klos_v', 8, 25, 666, 2, 'MX', False, 'X', '[X] plan X-boxes 8 x 25 at X 23-31, Y 430-455 in both plan cuts -> vertical cleat Z 217-883 (length assumed)', geo=both([23, 31, 430, 455, 217, 883]))
# ---------------- 5 BACK ASSEMBLY (mixwood frame + MDF 3)
a = asm('RAKITAN BELAKANG', 22, 724, 1580, 1, 'c', '[ML] BACK ASSEMBLY MIXWOOD; [G] side section rails 85 / 32 / 32 / 32 with openings 248 / 147.5 / 147.5 ("248", "147.5")')
part(a, 'frame belakang datar bawah', 'back_frame_h', 18, 85, 1580, 1, 'MX', False, 'S', '[G] Z 152-237 ("85"); [S] base plan c6 ONE section X 23-1603, Y 472-490 -> continuous rail, not split', geo=[[23, 1603, 472, 490, 152, 237]], fin='d')
part(a, 'frame belakang datar', 'back_frame_h', 18, 32, 1580, 3, 'MX', False, 'G', '[G] Z 485-517 / 664.5-696.5 / 844-876 ("32"), continuous like the bottom rail',
     geo=[[23, 1603, 472, 490, z0, z1] for z0, z1 in ((485, 517), (664.5, 696.5), (844, 876))], fin='d')
part(a, 'frame belakang tegak (248)', 'back_frame_v', 18, 40, 248, 3, 'MX', False, 'M', '[G] opening 248 ("248") between the rails; stiles 40 at both ends + centre (centre post carries the centre runner holders) - width assumed',
     geo=[[x0, x0 + 40, 472, 490, 237, 485] for x0 in (23, 793, 1563)], fin='d')
part(a, 'frame belakang tegak (147.5)', 'back_frame_v', 18, 40, 147.5, 6, 'MX', False, 'M', '[G] openings 147.5 ("147.5") x 2', geo=[[x0, x0 + 40, 472, 490, z0, z1] for z0, z1 in ((517, 664.5), (696.5, 844)) for x0 in (23, 793, 1563)], fin='d')
part(a, 'dinding belakang', 'back_panel', 3, 732, 1588, 1, 'm', False, 'ML', '[ML] BACK PANEL MDF 3 + sengon 2 sides; [H] 1578 x 722 (labels) + 10; [S] c3 Y 490-494', geo=[[24, 1602, 490, 494, 153, 875]], veneer=(0, 2))
# ---------------- 6 DUST PANELS (bottom only - no dust panel hatched at the rail levels)
a = asm('RAKITAN DUST PANEL', 4, 452, 771.5, 2, 'd', '[H] dust panel 771.5 x 452 (labels, front + side section); [S] c1 4 thick, two panels split at the centre')
part(a, 'dust panel', 'dust_panel', 3, 462, 781.5, 2, 'm', False, 'ML', '[ML] DUST PANEL MDF 3 + sengon 2 sides; [H] 771.5 x 452 + 10', geo=[[24, 795.5, 19, 471, 212, 216], [830.5, 1602, 19, 471, 212, 216]], veneer=(0, 2), fin='d')
# ---------------- 7 DRAWERS: type 1 = 3 top (face 489.5 x 175), type 2 = 4 wide (749.5 x 208.5)
for k, (nm, fW, fH, q, xs, zs, bx, bh, base) in enumerate([
        ('LACI ATAS', 489.5, 175, 3, [(48.5, 538), (568.5, 1058), (1088, 1577.5)], [(696.5, 871.5)], 467.5, 160, 453.5),
        ('LACI BESAR', 749.5, 208.5, 4, [(48.5, 798), (828, 1577.5)], [(219.5, 428), (458, 666.5)], 727.5, 180, 713.5)]):
    a = asm(f'RAKITAN {nm}', fH, 373, fW, q, 'bc', f'[H] drawer face {fW} x {fH} (labels), box {bx} x {bh} x 350, base {base} x 336')
    g = lambda dx0, dx1, y0, y1, dz0, dz1: [[x0 + dx0, x1 - dx1, y0, y1, z0 + dz0, z1 - dz1] for x0, x1 in xs for z0, z1 in zs]
    part(a, 'panel muka laci', 'drawer_face', 12, fH + 10, fW + 10, q, 'p', True, 'ML', f'[ML] DRAWER FACE PB 12 + mahogany front / sengon back; [S] c6 13 thick (Y 10-23) inside the profile frame', geo=g(8, 8, 10, 23, 8, 8), veneer=(1, 1), dw=k)
    part(a, 'lis muka laci datar', 'drawer_profile', 20, 8, fW, 2 * q, 'M', True, 'S', '[ML] DRAWER FACE PROFILE SOLID MAHOGANY; [S] c1 Y 3-23, 8 high ("8"), top + bottom', geo=g(0, 0, 3, 23, 0, fH - 8) + g(0, 0, 3, 23, fH - 8, 0), dw=k)
    part(a, 'lis muka laci tegak', 'drawer_profile', 20, 8, fH - 16, 2 * q, 'M', True, 'S', f'[S] ends between the datar profiles ("{fH - 16}")', geo=g(0, fW - 8, 3, 23, 8, 8) + g(fW - 8, 0, 3, 23, 8, 8), dw=k)
    part(a, 'papan muka - blk laci', 'drawer_front', 12, bh, bx, 2 * q, 'l', False, 'ML', f'[ML] DRAWER BOX LVL SENGON 12; [H] box label {bx} x {bh}; [S] c3 Y 23-35 / 361-373', geo=g(11, 11, 23, 35, 5.5, fH - bh - 5.5) + g(11, 11, 361, 373, 5.5, fH - bh - 5.5), dw=k)
    part(a, 'papan samp laci', 'drawer_side', 12, bh, 350, 2 * q, 'l', False, 'ML', '[ML] LVL 12; [H] 350 ("350 drawer box")', geo=g(11, fW - 23, 23, 373, 5.5, fH - bh - 5.5) + g(fW - 23, 11, 23, 373, 5.5, fH - bh - 5.5), dw=k)
    part(a, 'papan dasar laci', 'drawer_bottom', 3, 336, base, q, 'm', False, 'ML', f'[ML] DRAWER BASE MDF 3 + sengon 2 sides; [H] {base} x 336 (labels); [S] c30 4 thick', geo=g(18, 18, 30, 366, 19.5, fH - 23.5), veneer=(0, 2), dw=k)
    part(a, 'klos segitiga laci', 'drawer_klos', 12, 40, 60, 8 * q, 'MX', False, 'M', '[ML] DRAWER CLEATS MIXWOOD; S11 count by width', no_geo=True, dw=k)
    part(a, 'klos 150 laci', 'drawer_klos150', 15, 15, 150, 4 * q, 'MX', False, 'M', 'S12 klos 150; BJS 15 x 15', no_geo=True, dw=k)
    if k == 1:   # wide: 2 supports per drawer at X 279.5-319.5 / 527-567 of the left drawer (plan_low lines + drawer-bottom detail), mirrored for the right drawer
        sg = [[x0, x0 + 40, 30, 366, z0 + 7.5, z0 + 19.5] for z0, z1 in zs for x0 in (279.5, 527, W0 - 319.5, W0 - 567)]
    else:        # top: 1 centre support per drawer
        sg = [[(x0 + x1) / 2 - 20, (x0 + x1) / 2 + 20, 30, 366, z0 + 7.5, z0 + 19.5] for x0, x1 in xs for z0, z1 in zs]
    part(a, 'frame support laci', 'drawer_support', 12, 40, 350, q, 'MX', False, 'S', 'S13 support under the base; [S] drawer-bottom detail under the base plan: base c32 713.5 x 4 + supports c6 40 x 12 at X 279.5 / 527 -> 12 x 40 (not the 50 used on NI1); [G] plan_low lines X 279.5-319.5 / 527-567', geo=sg, dw=k)
# ---------------- 8 COUNTERWEIGHT (2 boxes, 3 concrete tiles each)
a = asm('RAKITAN COUNTER WEIGHT', 24, 286, 692, 2, 'd', '[H] counter weight 286 (label), 692 wide ([G] X 75-767 / 859-1551); 24 = MDF 3 + PB 18 + MDF 3 ("3 / 18 / 3"); Y 460-484')
part(a, 'cover counter weight', 'counterweight_cover', 3, 286, 692, 4, 'm', False, 'ML', '[ML] COVER PANEL MDF 3; [H] 692 x 286, 2 covers per box (net - R&D sizing not known for this buyer, flag)',
     geo=[[x0, x1, y0, y1, 218, 504] for x0, x1 in ((75, 767), (859, 1551)) for y0, y1 in ((460, 463), (481, 484))])
part(a, 'frame counter weight datar', 'counterweight_frame', 18, 40, 692, 4, 'p', False, 'ML', '[ML] BUILT-UP FRAME PB 18; [G] rails 40 at Z 218-258 / 464-504', geo=[[x0, x1, 463, 481, z0, z1] for x0, x1 in ((75, 767), (859, 1551)) for z0, z1 in ((218, 258), (464, 504))])
part(a, 'frame counter weight tegak', 'counterweight_frame', 18, 40, 206, 4, 'p', False, 'ML', '[G] stiles 40 at X 75-115 / 727-767 between the rails (206)', geo=[[x0, x0 + 40, 463, 481, 258, 464] for x0 in (75, 727, 859, 1511)], offcut=True)
# ---------------- 9 BASE: leg supports, frame leg support, corner cleats, bunfeet
a = asm('RAKITAN KAKI & SUPPORT', 47, 470, 1626, 1, 'bc', '[G] base zone Z 152-199 under the bottom dust panel')
part(a, 'leg support sudut', 'leg_support', 47, 110, 110, 4, 'M', False, 'G', '[ML] LEG SUPPORT SOLID MAHOGANY; [G] corner blocks X 23-132.7, Y 21-130.7 / 359.3-469, Z 152-199; JCBC bolts drawn',
     locked=dict(mat='material list N178 names SOLID MAHOGANY'), geo=both([23, 132.7, 21, 130.7, 152, 199]) + both([23, 132.7, 359.3, 469, 152, 199]))
part(a, 'leg support tengah', 'leg_support_c', 40, 40, 189, 1, 'M', False, 'H', '[ML] LEG SUPPORT; [H] centre post X 793-833 (front) / Y 295-335 (side) ("40", "192"), Z 10-199 + leveler', locked=dict(mat='material list N178 names SOLID MAHOGANY'), geo=[[793, 833, 295, 335, 10, 199]])
part(a, 'frame leg support', 'leg_support_frame', 47, 55, 454, 1, 'MX', False, 'G', '[ML] FRAME LEG SUPPORT MIXWOOD; [G] plan X 785.5-840.5, Y 18-472 under the centre (carries the centre post and the front centre foot)', geo=[[785.5, 840.5, 18, 472, 152, 199]])
part(a, 'bunfeet corner cleat', 'foot_cleat', 15, 45, 60, 8, 'M', False, 'S', '[ML] BUNFEET CORNER CLEAT SOLID MAHOGANY; [S] plan c1 15 x 45 at X 31-46 (+ c8 13.5 x 45) per corner foot, 2 per corner; length assumed 60',
     locked=dict(mat='material list N178 names SOLID MAHOGANY'), geo=both([31, 46, 18, 63, 152, 199]) + both([31, 46, 432, 477, 152, 199]))
part(a, 'kaki bunfeet', 'foot', 75, 75, 152, 5, 'M', True, 'H', '[ML] BUNFEET SOLID MAHOGANY; [H] Ø70 x 152 (Z 0-152); plan: 4 corners + front centre (X 778-848); blank 75 (BJS)', shape='turned', dia=70,
     locked=dict(mat='material list N178 names SOLID MAHOGANY'), geo=[[0, 70, -2, 68, 0, 152], [1556, 1626, -2, 68, 0, 152], [0, 70, 422, 492, 0, 152], [1556, 1626, 422, 492, 0, 152], [778, 848, -2, 68, 0, 152]])
# ---------------- packing
part(None, 'pallet skid panjang', 'skid_long', 15, 100, 1700, 2, 'm', False, 'M', 'S15 carton L', no_geo=True)
part(None, 'pallet skid pendek', 'skid_short', 15, 100, 565, 3, 'm', False, 'M', 'S15 carton W (3 skids for a 1.7 m carton)', no_geo=True, offcut=True)

bom = dict(product='DR1-06261-1 WIDE DRESSER - BJS COLLECTION', source_pass='engine v0.7 reader pass 1 (27 Nov 2026) from "DR1-06261-1 - WIDE DRESSER.dwg" set A, geometry + hatch sections first',
           size=dict(W=1626, D=495, H=914), carton=dict(L=1700, W=565, H=830),
           layout=dict(source='drawing', case_label=731, front_frame_T=18, top_side_frame_W=40, top_T=38, feet_H=152, feet_kd=True, Hc=724, W_in=1580, D_in=477, n_posts=0, drawer_from='rule',
                       base_corner_blocks=True,
                       drawers=[dict(face_W=489.5, face_H=175, box_depth=360, n=3, box_W_confirm=467.5, box_H_confirm=160),
                                dict(face_W=749.5, face_H=208.5, box_depth=360, n=4, box_W_confirm=727.5, box_H_confirm=180)],
                       evidence={'Hc': 'case Z 152-876', 'W_in': '1580 between the side panels (X 23-1603)', 'D_in': 'side panel 477 behind the front frame',
                                 'drawer': 'labels: 3 top faces 489.5 x 175, box 467.5 x 160 x 350; 4 wide faces 749.5 x 208.5, box 727.5 x 180 x 350; slides single ext 35 x 350 + full ext 45 x 350'}),
           spec_boards=['MDF 3', 'MDF 6', 'MDF 15', 'PB 9', 'PB 12', 'PB 18', 'LVL 12'],
           notes_ack={'N178': 'material list (6 Apr 2026) applied line by line (13 items)', 'N404': 'copy of N178 (set B)',
                      'N179': 'hardware list applied (11 items)', 'N405': 'copy of N179 (set B)',
                      'N486': 'dated note 15-09-2026 (Yuli): top thickening strips 60 wide x 6 pcs (core top 6 mm) - applied, overrides the drawn 5 strips; "+$1 difference, checked with P. David"',
                      'N002': 'label "MDF" (template block SKGPSH)', 'N003': 'label "MDF" (template block)', 'N004': 'label "MDF" (template block)',
                      'N014': 'label 175 drawer face -> drawer type 1', 'N101': 'label 180 drawer box -> type 2', 'N127': 'label 467.5 drawer box -> type 1', 'N128': 'label 350 drawer box (depth)',
                      'N129': 'label 1578 back panel', 'N130': 'label 350 drawer box (depth)', 'N229': 'label 453.5 drawer base -> type 1', 'N231': 'label 453.5 drawer base -> type 1',
                      'OLE1': 'buyer sheet read: hardware HOONE, mahogany solids + veneer, finish "Modern Java", pull VNA10891S L158 (red box) / A14 finish; 64W x 19.5D x 36H; 11 pulls (1 per top drawer, 2 per wide drawer); rounded top corners; turned tapered feet',
                      'OLE2': 'hardware crop of OLE1: VNA10891L / M / S, knob A14 - S selected', 'OLE3': 'copy of OLE1', 'OLE4': 'copy of OLE2', 'OLE5': 'copy of OLE1', 'OLE6': 'copy of OLE1',
                      'OLE7': 'front photo: 3 + 2 + 2 drawers, 11 pulls, 3 front feet + 2 back corner feet visible (back centre hidden) - drawing plan shows 5 bunfeet + centre post',
                      'N001': 'template leftover "Plat Connector Hutch" - not costed', 'N002-N004': 'labels "MDF" in a template block'},
           parts=P, veneer=[], veneer_codes=dict(face=9, back=31, edge=9),
           hardware=[['drawer handle VNA10891S finish A14', 11, None, 'Hardware list 5; 11 pulls (buyer picture: 1 per top drawer, 2 per wide drawer) - the section shows 1 plate per wide drawer: confirm'],
                     ['peluncur side mount single ext. 35 x 350 non soft close', 3, None, 'Hardware list 6; top drawers (box 160), 3 pairs'],
                     ['peluncur full ext. 45 x 350 non soft close', 4, None, 'Hardware list 7; wide drawers (box 180, "45"), 4 pairs'],
                     ['baut JCBC M6 x 60 mm + washer', 16, None, 'Hardware list 1; leg supports to the case: 2 per corner block x 2 directions (drawn in front + side sections)'],
                     ['kunci L4 (ballpoint)', 1, None, 'Hardware list 2'],
                     ['insert nut M6 x 12 mm full drat', 22, None, 'Hardware list 3; 16 for the JCBC bolts + 6 for the levelers'],
                     ['adjustable leveler M6', 6, None, 'Hardware list 4; 5 bunfeet + centre post'],
                     ['cross dowel', 16, None, 'Hardware list 8; with the JCBC bolts'],
                     ['t-nut', 6, None, 'Hardware list 9; leveler seats'],
                     ['hanger bolt', 5, None, 'Hardware list 10; bunfeet K/D'],
                     ['sekrup (assembly screw 40 mm)', 400, 150, 'house allowance for a dresser'],
                     ['name plate', 1, None, 'H01 Tier 1 (6 of 6 buyers)'], ['anti tip kit', 1, None, 'Hardware list 11 (= H02)'],
                     ['concrete tile 200 x 200 (counter weight)', 6, None, 'Material list 6: CONCRETE TILES 6 PCS; [G] 3 per counter-weight box, 200 x 200 cells (front section)']],
           packing=dict(styro_factor=0.4, middle=12, vboard=None, set='C&B type (BJS table)'), hw_block='hardware', price_factors=None,
           finishing='NC Stn 4-Stp High (BJS collection finish)', finishing_system='NC Stn 4-Stp High',
           buyer='BJS', series='BJS COLLECTION', material_note='NON FSC - Solid Mahogany + MDF / PB, mahogany veneer 0.6')
json.dump(bom, open('/home/claude/engine/products/dr1_06261/bom_reader_p1.json', 'w'), indent=1)
print(len([p for p in P if p['role'] != A]), 'parts in', len([p for p in P if p['role'] == A]), 'assemblies')
