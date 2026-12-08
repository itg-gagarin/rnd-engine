"""Annotated drawing for AW #4050-4010 NIGHT STAND: whole-DWG vector geometry (LibreDWG JSON, all blocks resolved)
+ annotation layers: what the DWG says (green), AI pass 4 and engine run A (blue), R&D 16 Nov 2026 costing (red), cause (brown).
Outputs: AW_4050-4010_NS_annotated.dxf (opens in AutoCAD) and AW_4050-4010_NS_annotated.pdf (vector plot of the same data)."""
import sys, json, re
sys.path.insert(0, '/home/claude/scripts')
from jrender import load, walk, model, I
import ezdxf
from ezdxf.enums import TextEntityAlignment
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.backends.backend_pdf import PdfPages

OUT = '/home/claude/src/out/AW_4050-4010_NS_annotated'
objs, byh, owned = load('/home/claude/src/aw/aw.json')
segs, texts, dims = [], [], []
walk(model(objs), I, byh, owned, segs, texts, dims)
VAL = {v['rd']: v for v in json.load(open('/home/claude/work/aw_annot_vals.json'))}
ML_FULL = open('/home/claude/work/aw/material_list_full.txt').read()

X1, FL = -43493.0, -4765.5          # sheet 1/3: left of top, floor
XF2 = -42494.5                       # sheet 2/3: front of top
COL = {'dwg': ('#1a7f37', 3), 'ai': ('#1f4e9e', 5), 'eng': ('#0b7a8a', 4), 'rnd': ('#c00000', 1), 'why': ('#8a5a00', 30), 'ttl': ('#000000', 7), 'lead': ('#b0008a', 6)}
f = lambda v: f'{v[1]:g} x {v[2]:g} x {v[3]:g}  q{v[4]:g}' if v else 'nothing'


def C(rd, sheet, ax, ay, dwg, why, extra_rd=None, title=None):
    v = VAL[rd]
    return dict(sheet=sheet, at=(ax, ay), title=title or rd, dwg=dwg, ai=f(v['p4_v']), eng=f(v['eA_v']), rnd=f(v['rd_v']) + (f'  {extra_rd}' if extra_rd else ''), why=why)


def K(sheet, ax, ay, title, dwg, ai, eng, rnd, why):
    return dict(sheet=sheet, at=(ax, ay), title=title, dwg=dwg, ai=ai, eng=eng, rnd=rnd, why=why)


CALL = [
 # ---- sheet 1/3 front section
 C('frame depan datar atas', 1, -43137, FL + 670, 'frieze 38 + band 19 = 57 high, 473 long (119.7 -> 592.3); thickness not dimensioned', 'RC: R&D standard 25 thick; height and length match the drawing'),
 C('frame depan datar tgh', 1, -43137, FL + 406, 'rail 18 high x 38.5 deep, runs 82.7 -> 629.3 = 547 (3 rails)', 'RC: R&D rails 70 deep x inner width 648, 2 pcs'),
 C('frame depan datar bwh', 1, -43137, FL + 142, 'base band 57 = bead 12 + apron 33 + bead 12; 509 between posts', 'RC: R&D one rail 25 x 76 (band + beads)'),
 C('profil depan tegak', 1, -43437, FL + 430, 'post octagon facets 11.7 / 24.7 / 56.2 / 87.6 / 100.7 = 89 wide; 46 deep (top view); 113 -> 698', 'BL: R&D costs blank 52 x 100; RC: length = carcass height 595', title='profil depan tegak (front post)'),
 C('frame depan tegak', 1, -43394, FL + 320, 'stile 78.7 -> 118.7 = 40 wide (plan 79.5 -> 119.5) x 18, 528 high', 'RC: R&D stile 90 wide, 595 long'),
 C('bunfeet', 1, -43437, FL + 57, '"114" + "89" octagon taper, hanger bolt 5/16" x 50 (material list)', 'BL: R&D blank 90 x 90 x 120'),
 C('tempelan profil tiang tegak depan', 1, -43487, FL + 650, 'top band 19 + 2 base beads 12 wrap the post octagon (top view outline)', 'MR: I flagged the wrap but never costed it; R&D 3 moldings x 4 faces x 2 posts = 24 pcs', title='molding wraps round posts'),
 C('panel muka laci', 1, -43137, FL + 520, '"203.5 - DRW FACE", top view 38 / 392 / 38 = 468; list: core MDF 12', 'RL: R&D face 427 wide; ML: R&D MDF 15 full face, not the list MDF 12'),
 C('tempelan muka laci tegak', 1, -43330, FL + 520, 'band 38 wide (38 / 392 / 38), mitred; ridge 29 thick (side section)', 'BL: R&D solid 18 x 40; datar 135 long looks like an R&D slip', extra_rd='| datar ' + f(VAL['tempelan muka laci datar']['rd_v'])),
 C('papan muka - blk laci', 1, -42980, FL + 266, '"445 - DRAWER BOX", 421 inside, "188.5 - DRW BOX"', 'RL: R&D box = face 427 - 15 = 412, height 205 - 10 = 195'),
 # ---- sheet 2/3 side section
 C('panel top', 2, -42266, FL + 733, 'top 712 x 457 x 38 = skin 7 + core 31 ("7", "31")', 'OK: skin MDF 6 + 10'),
 C('penebal (depan - blk)', 2, -42450, FL + 712, 'core zones 95 / 262 / 60 / 40, 31 thick; list: FRAME SOLID MIXWOOD', 'ML: R&D MDF 15 x 2 layers, 130 wide (not the list solid frame)'),
 C('penebal (samp - tgh)', 2, -42160, FL + 712, 'front section: 50 / 216 / 180 / 216 / 50 (sides 50, centre strips 20)', 'ML + RC: R&D MDF 15, 80 wide, 3 per layer'),
 C('panel samp', 2, -42266, FL + 420, '"405.5 - SIDE PANEL" x "528 - SIDE PANEL"; 2 panels 149 x 255.5 in frame', 'RC: R&D ONE skin per side 400 x 585 + 10 = 410 x 595'),
 C('penebal tegak', 2, -42405, FL + 300, 'stiles 75 (chain 75 / 255.5 / 75), 528 high', 'RC: carcass height 737 - 38 - 114 = 585, + 10 = 595; width 80'),
 C('penebal datar', 2, -42266, FL + 210, 'rails 75 / 80 / 75 high, 255.5 long', 'RC: R&D 80 wide, 250 = 400 - 2 x 80 + 10, 4 per side'),
 C('tempelan profil datar samp', 2, -42200, FL + 650, 'side band 19 high + beads 12 x 2, 451 long', 'MR: section 10 x 20; RC: length = inner depth 400 + 10'),
 C('frame peluncur', 2, -42245, FL + 516, 'runner frame 75.9 -> 418.4 = 342.5 x 50; runner 300', 'RC: R&D = inner depth 400 + 10 = 410'),
 C('ganjal peluncur', 2, -42415, FL + 530, 'not dimensioned', 'RC: R&D 72 long x 4 (Hollan 40 x 8) - collection standard'),
 C('papan samp laci', 2, -42256, FL + 300, '"325 - DRW BOX" = 9 + 307 + 9', 'RL: R&D sides run full box depth 360 (drawer 365 deep)'),
 C('papan dasar laci', 2, -42300, FL + 220, 'not dimensioned; rule (side - 12) x (front - 12)', 'RL: rule right, inputs differ (412 x 360 box)', extra_rd='| support ' + f(VAL['frame support tgh laci']['rd_v'])),
 C('frame belakang tegak', 2, -42050, FL + 600, 'back frame 451 high: chain 40 / 64 / 40 / 267 / 40', 'RC: R&D 595 (carcass height + 10)', extra_rd='| datar ' + f(VAL['frame belakang datar']['rd_v'])),
 C('dinding belakang', 2, -42040, FL + 400, 'back face 170.4 -> 641.4 = 471 high, "654 - BACK FRAME"', 'RC: carcass height 595 x inner width 648'),
 C('panel tutup', 2, -42070, FL + 340, 'counterweight bay "267": blocks 21 x 50, cover 3 mm, 473 wide; list: core MDF 6 + frame MDF 21', 'RC: R&D full back 595 x 648, 2 covers (same as Hollan)', extra_rd='| frame ' + f(VAL['frame rangka tegak']['rd_v']), title='panel tutup (counterweight)'),
 # ---- sheet 3/3 plan views
 C('dust panel', 3, -43138, -5850, '"652 - DUST PANEL" x "355.5 - DUST PANEL" (labels)', 'RL: R&D 410 x 648 = inner depth + 10 x inner width; label not used'),
 C('klos 200', 3, -43273, -5915, '"200 - KLOS", section 15 x 30 ("30")', 'MR: R&D small klos 15 x 15'),
 C('klos corner bunfeet', 3, -43440, -6215, 'corner braces "60" / "90" in base view', 'RC: R&D corner blocks 30 x 50 x 100 at the feet'),
 C('klos 350', 3, -43457, -5060, 'vertical corner klos (X boxes) 18 x 18 front, 15 x 30 back', 'OK: R&D house klos 350 x 4'),
 K(3, -43138, -5062, 'INNER WIDTH (one number for all cross members)', '"654 - BACK FRAME", "652 - DUST PANEL", rails 547', 'pass 4: 654 / 652 / 547', 'engine A: 654 everywhere (drawing value)',
   '648 for back rails, back panel, dust panel, middle rails, counterweight', 'RC: R&D uses one inner width; 6 mm under the drawing'),
 K(3, -43138, -5300, 'DRAWER LAYOUT', '"445 - DRAWER BOX", "325 - DRAWER BOX", 421 / 307 inside; face 38 / 392 / 38 = 468', 'pass 4: box 445 x 325 x 188.5, face 468', 'engine A: box 453 x 325 (face 468 - 15)',
   'face 427 x 205, box 412 x 360 x 195, RAKITAN LACI 205 x 365 x 427', 'RL: R&D costed a different drawer layout from the drawing confirmation - ask which is current'),
 K(3, -43440, -5482, 'FRONT POST IN PLAN', 'half octagon 89 wide x "46" deep, front corners only', 'pass 4: 46 x 89 x 585, 2 pcs', 'engine A: 46 x 89 x 595',
   'profil depan tegak 52 x 100 x 595, 2 pcs', 'two-view rule right (2 front posts); BL: R&D costs the blank'),
 K(3, -43474, -5250, 'SIDE / INNER DEPTH', '"405.5 - SIDE PANEL", "398.5", runner frame 342.5', 'pass 4: 405.5 / 342', 'engine A: 398.5 + 10 = 408.5',
   'inner depth 400: side skin 410, runner frame 410, dust 410', 'RC: R&D uses one inner depth + 10'),
 K(3, -42549, -4955, 'MATERIAL LIST (block NS NOV 14, 14 Nov 2026)', 'top FRAME solid mixwood; drawer face CORE MDF 12; side FRAME PB 9; counterweight MDF 6 + MDF 21',
   'pass 4: followed the list for all of them', 'engine A: hidden cores back to R&D standard (rule B8)', 'top core MDF 15 x 2 layers; face MDF 15; PB 9 frame, MDF 6 / 21 counterweight as list',
   'ML: R&D follows the list for VISIBLE materials, keeps its standard for hidden cores'),
 K(2, -41992, -4331, 'CARCASS HEIGHT (one number for all verticals)', '"528 - SIDE PANEL" (side), back frame 451, back panel 471', 'pass 4: 528 / 451 / 471 (drawing)', 'engine A: 737 - 38 - 114 + 10 = 595',
   '595 on side skin, side frame, stiles, posts, back frame, back panel, counterweight', 'RC: 737 - 38 top - 114 feet = 585, + 10 = 595'),
]
PROOF = {
 1: ['WHAT THIS SHEET PROVES', 'Front parts were all found (stiles, rails, frieze, posts, feet, face, band).',
     'R&D sizes are not the drawn sizes: rails 70 vs 38.5 deep, stile 90 vs 40, post blank 52 x 100 vs 46 x 89,',
     'feet 90 x 90 x 120 vs 89 x 114, drawer face 427 vs DRW 468.'],
 2: ['WHAT THIS SHEET PROVES', 'ONE CARCASS HEIGHT: 737 - 38 top - 114 feet = 585; R&D adds 10 -> 595 on EVERY vertical:',
     'side skin, side frame, stiles, posts, back frame, back panel, counterweight. The drawing says 528 (side) and 451 / 471 (back).',
     'ONE INNER DEPTH: R&D 400 (+10 = 410) for side skin, runner frames, dust panel. Drawing: 405.5 / 342.5 / 355.5.'],
 3: ['WHAT THIS SHEET PROVES', 'ONE INNER WIDTH: R&D 648 for back rails, back panel, dust panel, middle rails, counterweight. Drawing: "654 - BACK FRAME", "652 - DUST PANEL".',
     'DRAWER: drawing confirms box 445 x 325 x 188.5; R&D costed face 427 x 205, box 412 x 360 x 195 (a different layout).',
     'MATERIAL LIST (block NS NOV 14, 14 Nov 2026): R&D followed it for visible materials but NOT for hidden cores:',
     'top FRAME "SOLID MIXWOOD" -> R&D MDF 15 x 2 layers; drawer face CORE "MDF 12" -> R&D MDF 15.'],
}
SHEET = {1: (-43625, -4841, -42725, -3941), 2: (-42725, -4841, -41825, -3941), 3: (-43630, -6707, -42730, -4907)}
COLX = {1: ('L', -44420), 2: ('R', -41760), 3: ('L', -44420)}
TH = 8.0; LS = 11.5; BOXW = 700

# ---------- number callouts (balloons on the drawing, numbered notes beside the sheet)
_n = 0
for s_ in (1, 2, 3):
    for c in sorted([c for c in CALL if c['sheet'] == s_], key=lambda c: -c['at'][1]):
        _n += 1; c['n'] = _n
# ---------- layout callouts in columns beside each sheet
for s in (1, 2, 3):
    cs = sorted([c for c in CALL if c['sheet'] == s], key=lambda c: -c['at'][1])
    x0, y0, x1, y1 = SHEET[s]
    side, cx = COLX[s]
    y = y1 - 10; ncol = 0
    for c in cs:
        c['lines'] = [('ttl', f"[{c['n']}] " + c['title'].upper()), ('dwg', 'DWG: ' + c['dwg']), ('ai', 'AI pass 4: ' + c['ai']), ('eng', 'Engine run A: ' + c['eng']),
                      ('rnd', 'R&D 16 Nov: ' + c['rnd']), ('why', 'WHY: ' + c['why'])]
        if y - len(c['lines']) * LS < y0 - 20:
            ncol += 1; y = y1 - 10
        c['col'] = ncol
        c['box'] = (cx - ncol * (BOXW + 40) if side == 'L' else cx + ncol * (BOXW + 40), y)
        y -= len(c['lines']) * LS + 12

# ---------- DXF
doc = ezdxf.new('R2018', setup=True); doc.units = 4
msp = doc.modelspace()
for name, col in (('DWG_GEOMETRY', 8), ('DWG_TEXT', 7), ('DWG_DIM_VALUES', 2), ('DWG_NOTES', 7), ('ANNO_DWG', 3), ('ANNO_AI', 5), ('ANNO_ENGINE', 4), ('ANNO_RND', 1), ('ANNO_WHY', 30), ('ANNO_LEADER', 6), ('ANNO_TITLE', 7), ('ANNO_TABLE', 7)):
    doc.layers.add(name, color=col)
for a, b in segs:
    msp.add_line(a, b, dxfattribs={'layer': 'DWG_GEOMETRY'})
for p, s, h in texts:
    msp.add_text(str(s)[:200], dxfattribs={'layer': 'DWG_TEXT', 'height': max(1.5, float(h or 2))}).set_placement(p)
for p, m, ut in dims:
    t = (ut or '').replace('<>', f'{m:g}' if m is not None else '') if ut else (f'{m:g}' if m is not None else '')
    if t: msp.add_text(re.sub(r'\\[A-Za-z][^;]*;', '', t)[:60], dxfattribs={'layer': 'DWG_DIM_VALUES', 'height': 4}).set_placement(p, align=TextEntityAlignment.MIDDLE_CENTER)
msp.add_mtext(ML_FULL, dxfattribs={'layer': 'DWG_NOTES', 'char_height': 4.5}).set_location((-42549, -4955))
LAYER = {'ttl': 'ANNO_TITLE', 'dwg': 'ANNO_DWG', 'ai': 'ANNO_AI', 'eng': 'ANNO_ENGINE', 'rnd': 'ANNO_RND', 'why': 'ANNO_WHY'}
for c in CALL:
    bx, by = c['box']
    for i, (k, t) in enumerate(c['lines']):
        msp.add_text(t, dxfattribs={'layer': LAYER[k], 'height': TH * (1.15 if k == 'ttl' else 1), 'color': 256}).set_placement((bx, by - i * LS))
    side = COLX[c['sheet']][0]
    ex = bx + BOXW if side == 'L' else bx - 6
    ey = by - 2
    msp.add_circle(c['at'], 9, dxfattribs={'layer': 'ANNO_LEADER'})
    msp.add_text(str(c['n']), dxfattribs={'layer': 'ANNO_LEADER', 'height': 8}).set_placement(c['at'], align=TextEntityAlignment.MIDDLE_CENTER)
for s, lines in PROOF.items():
    x0, y0, x1, y1 = SHEET[s]
    px, py = (x0, y0 - 18) if s != 3 else (x0, y0 - 18)
    for i, t in enumerate(lines):
        msp.add_text(t, dxfattribs={'layer': 'ANNO_TITLE' if i == 0 else 'ANNO_WHY', 'height': 9 if i == 0 else 7}).set_placement((px, py - i * 12))
# legend
lg = [('ttl', 'LEGEND (layers ANNO_*)'), ('dwg', 'DWG = what the drawing labels or measures'), ('ai', 'AI pass 4 = the costing I sent'), ('eng', 'Engine run A = pass ladder + house rules'),
      ('rnd', 'R&D 16 Nov = R&D NIGHT STAND sheet'), ('why', 'WHY: RC = R&D convention | RL = R&D layout differs | BL = blank size | ML = material list not followed by R&D | MR = my misread')]
for i, (k, t) in enumerate(lg):
    msp.add_text(t, dxfattribs={'layer': LAYER[k], 'height': 7}).set_placement((-44420, -3860 - i * 11))
# full table below sheet 3
ty = -6800
hdr = ['#', 'R&D line', 'DWG says', 'AI pass 4', 'Engine run A', 'R&D 16 Nov', 'Cause']
cx = [-44420, -44380, -44100, -43420, -43030, -42640, -42250]
for j, h in enumerate(hdr):
    msp.add_text(h, dxfattribs={'layer': 'ANNO_TABLE', 'height': 6}).set_placement((cx[j], ty))
dwgref = {c['title']: c['dwg'] for c in CALL}
rows = []
EXTRA = {'frame belakang datar': ('"654 - BACK FRAME", 3 rails 40 (chain 40/64/40/267/40)', 'RC: inner width 648; count 3 and section 40 right'),
 'frame rangka tegak': ('counterweight bay blocks 21 x 50 (side section)', 'RC: R&D full-back counterweight frame'),
 'frame rangka datar': ('counterweight bay blocks 21 x 50 (side section)', 'RC: R&D full-back counterweight frame'),
 'tempelan muka laci datar': ('band 38 wide, mitred, 468 long', 'R&D?: 135 long does not fit a 427 face'),
 'klos corner laci': ('not drawn', 'OK: house rule 8 per drawer'), 'klos 150 laci': ('not drawn', 'OK: house rule 4 per drawer'),
 'frame support tgh laci': ('not drawn', 'RL: = side length (R&D 360)'),
 'pallet skid panjang': ('packing - not in the DWG', 'RC: skid 80 wide here (Hollan 100)'), 'pallet skid pendek': ('packing - not in the DWG', 'RC: skid 80 wide')}
for i, (k, v) in enumerate(VAL.items(), 1):
    c = next((cc for cc in CALL if cc['title'] == k or cc['title'].startswith(k + ' (') or (k == 'tempelan profil tiang tegak depan' and cc['title'] == 'molding wraps round posts')), None)
    ex = EXTRA.get(k, ('-', ''))
    rows.append((i, k, (c['dwg'] if c else ex[0])[:70], f(v['p4_v']), f(v['eA_v']), f(v['rd_v']), (c['why'] if c else ex[1])[:75]))
for i, r in enumerate(rows, 1):
    y = ty - i * 9
    for j, t in enumerate(r):
        lay = ['ANNO_TABLE', 'ANNO_TABLE', 'ANNO_DWG', 'ANNO_AI', 'ANNO_ENGINE', 'ANNO_RND', 'ANNO_WHY'][j]
        msp.add_text(str(t), dxfattribs={'layer': lay, 'height': 5}).set_placement((cx[j], y))
doc.saveas(OUT + '.dxf')

# ---------- PDF (vector, same data)
def page(pdf, box, title, calls=(), proof=None, table=False):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    fig = plt.figure(figsize=(16.54, 16.54 * h / w if h / w < 0.707 else 11.69 * 1.0))
    if h / w > 0.707: fig.set_size_inches(11.69 * w / h, 11.69)
    ax = fig.add_axes([0.01, 0.01, 0.98, 0.95]); ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_aspect('equal'); ax.axis('off')
    fig.suptitle(title, fontsize=11, fontweight='bold', x=0.01, ha='left')
    inb = lambda p: x0 - 50 <= p[0] <= x1 + 50 and y0 - 50 <= p[1] <= y1 + 50
    ax.add_collection(LineCollection([s for s in segs if inb(s[0]) or inb(s[1])], linewidths=0.25, colors='#555555'))
    upi = w / fig.get_size_inches()[0]
    fs = lambda hh: max(2.2, hh * 72 / upi)
    for p, m, ut in dims:
        if inb(p) and m is not None:
            ax.text(p[0], p[1], (ut or '').replace('<>', f'{m:g}') if ut else f'{m:g}', fontsize=fs(4), color='#b8860b', ha='center', va='center')
    for p, s, hh in texts:
        if inb(p): ax.text(p[0], p[1], str(s)[:60], fontsize=fs(float(hh or 3)), color='#333333')
    for c in calls:
        bx, by = c['box']
        for i, (k, t) in enumerate(c['lines']):
            ax.text(bx, by - i * LS, t, fontsize=fs(TH * (1.15 if k == 'ttl' else 1)), color=COL[k][0], fontweight='bold' if k == 'ttl' else 'normal', va='baseline')
        side = COLX[c['sheet']][0]
        ex = bx + BOXW if side == 'L' else bx - 6
        ax.add_patch(plt.Circle(c['at'], 9, fill=True, fc='white', ec=COL['lead'][0], lw=0.9, zorder=5))
        ax.text(c['at'][0], c['at'][1], str(c['n']), fontsize=fs(8.5), color=COL['lead'][0], ha='center', va='center', fontweight='bold', zorder=6)
    if title.find('sheet 3/3') >= 0:
        for i, ln in enumerate(ML_FULL.split('\n')):
            ax.text(-42549, -4962 - i * 8.2, ln, fontsize=fs(5.2), family='monospace', color='#333333')
    if proof:
        for i, t in enumerate(proof[1]):
            ax.text(proof[0][0], proof[0][1] - i * 12, t, fontsize=fs(9 if i == 0 else 7), color='#000' if i == 0 else COL['why'][0], fontweight='bold' if i == 0 else 'normal')
    pdf.savefig(fig); plt.close(fig)


with PdfPages(OUT + '.pdf') as pdf:
    legend_lines = lg
    for s in (1, 2, 3):
        x0, y0, x1, y1 = SHEET[s]
        side, cx_ = COLX[s]
        nc = max(c['col'] for c in CALL if c['sheet'] == s)
        bx0 = min(x0, cx_ - nc * (BOXW + 40)) - 10 if side == 'L' else x0 - 10
        bx1 = (x1 + 10 if s != 3 else -42050) if side == 'L' else cx_ + nc * (BOXW + 40) + BOXW + 30
        ylow = y0 - 80
        page(pdf, (bx0, ylow, bx1, y1 + 30), f'AW #4050-4010 NIGHT STAND - sheet {s}/3 with DWG vs AI vs R&D annotations (green DWG, blue AI pass 4, teal engine run A, red R&D, brown why)',
             [c for c in CALL if c['sheet'] == s], ((x0, y0 - 18), PROOF[s]))
    # table page
    fig = plt.figure(figsize=(16.54, 11.69)); ax = fig.add_axes([0.01, 0.01, 0.98, 0.94]); ax.axis('off')
    fig.suptitle('All 37 R&D component lines: DWG vs AI pass 4 vs engine run A vs R&D (16 Nov 2026)', fontsize=11, fontweight='bold', x=0.01, ha='left')
    xs = [0.0, 0.025, 0.2, 0.45, 0.58, 0.71, 0.84]
    for j, hd in enumerate(hdr): ax.text(xs[j], 0.985, hd, fontsize=7.5, fontweight='bold', transform=ax.transAxes)
    colr = ['#000', '#000', COL['dwg'][0], COL['ai'][0], COL['eng'][0], COL['rnd'][0], COL['why'][0]]
    for i, r in enumerate(rows, 1):
        for j, t in enumerate(r):
            ax.text(xs[j], 0.985 - i * 0.0262, str(t)[:62 if j == 2 else (75 if j == 6 else 45)], fontsize=6.0, color=colr[j], transform=ax.transAxes)
    pdf.savefig(fig); plt.close(fig)
print('ok', len(segs), 'segments', len(CALL), 'callouts')
