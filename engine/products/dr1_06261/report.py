import json, pickle, openpyxl, sys
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.drawing.image import Image as XLImage
from PIL import Image
sys.path.insert(0, '/home/claude/engine')
D = '/home/claude/engine/products/dr1_06261/'
d = pickle.load(open(D + 'run_v07.pkl', 'rb')); final = json.load(open(D + 'bom_final_v07.json')); pred = json.load(open(D + 'prediction_v07.json'))
inv = json.load(open('/home/claude/src/dr1/inventory.json')); RES = json.load(open(D + 'resolutions.json')); CRES = json.load(open(D + 'conv_resolutions.json'))
wv = openpyxl.load_workbook(D + 'DR1-06261-1_WD_engine_v07.xlsx', data_only=True)['Tgl - Ket']
T = [(k, round(wv[c].value or 0, 2)) for k, c in (('Mahogany (solid)', 'Z264'), ('Mixwood', 'Z265'), ('MDF', 'W268'), ('PB', 'W269'), ('LVL', 'W271'), ('Veneer', 'W272'), ('Finishing', 'W273'),
                                                  ('Hardware (priced lines only)', 'W274'), ('Packing', 'W275'), ('DM', 'W277'), ('DLC 16%', 'W279'), ('FOH 9%', 'W280'), ('Margin 12.5%', 'W281'), ('SELLING PRICE = DM / 0.625', 'W288'))]
A = Font(name='Arial', size=9); B = Font(name='Arial', size=9, bold=True); H = Font(name='Arial', size=12, bold=True); I = Font(name='Arial', size=9, italic=True, color='595959')
HD = PatternFill('solid', fgColor='D9E1F2'); G = PatternFill('solid', fgColor='E2EFDA'); Y = PatternFill('solid', fgColor='FFF2CC'); R = PatternFill('solid', fgColor='FCE4D6')
th = Side(style='thin', color='BFBFBF'); BD = Border(top=th, bottom=th, left=th, right=th); WR = Alignment(wrap_text=True, vertical='top')


def table(ws, r0, head, rows, widths=None, fills=None, fmt=None):
    for j, h in enumerate(head, 1):
        c = ws.cell(r0, j, h); c.font = B; c.fill = HD; c.border = BD; c.alignment = WR
    for i, row in enumerate(rows, r0 + 1):
        for j, v in enumerate(row, 1):
            c = ws.cell(i, j, v if not isinstance(v, (list, dict, tuple)) else json.dumps(v)); c.font = A; c.border = BD; c.alignment = WR
            if fmt and j in fmt and isinstance(v, (int, float)): c.number_format = fmt[j]
        if fills and fills[i - r0 - 1]:
            for j in range(1, len(head) + 1): ws.cell(i, j).fill = fills[i - r0 - 1]
    if widths:
        for j, w in enumerate(widths, 1): ws.column_dimensions[get_column_letter(j)].width = w
    return r0 + len(rows) + 1


def pic(ws, path, cell, width):
    im = Image.open(path); x = XLImage(path); x.width = width; x.height = int(width * im.size[1] / im.size[0]); ws.add_image(x, cell)


clo, rows6, conv = d['clo'], d['rows6'], d['conv']
parts = [p for p in final['parts'] if p['role'] != 'assembly']
wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'Summary'
ws['A1'] = 'DR1-06261-1 WIDE DRESSER (BJS COLLECTION) - engine v0.7, six stages + drawing-convention reader (27 Nov 2026)'; ws['A1'].font = H
ws['A2'] = 'BLIND run: no R&D sheet for DR1 seen. DWG set A (material list 6 Apr 2026 + note N486 15 Sep 2026). Rulebook v1 frozen; BJS buyer table; April price sheet as BJS R&D uses it.'; ws['A2'].font = I
nh = sum(len(v['hatches']) for v in conv['per_view'].values()); nx = sum(len(v['xboxes']) for v in conv['per_view'].values())
st = [['0 Read everything', f"{inv['summary']['n_must_read']} must-read notes + 7 pictures (3 unique) acknowledged one by one; material list 13 items, hardware list 11 items; dated note N486 applied (top strips 60 x 6 pcs)", 'Control: before acknowledging, stage 0 stopped with 18 BLOCKs'],
      ['0b Drawing conventions (NEW)', f"{conv['n_hatch']} HATCH entities read: all ANSI31 on layer 'Hidden' = cut sections; colour separates neighbouring parts, angle 0 / 90 = grain; {nh} sections + {nx} X-boxes inside the 5 views of set A",
       'Gave the section (T x W) of 20+ parts directly: top layers 7 / 9.5 / 15.5 x 2, side 7 + 10, front rails 40 x 25, inner rails 18 x 32, profiles 20 x 8, drawer supports 12 x 40, back rail continuous'],
      ['1 Parts and sizes', f"{len(parts)} part lines in {len([p for p in final["parts"] if p["role"] == "assembly"])} assemblies, each with NET boxes; v0.7 drawer rule handles 2 drawer types (3 top 489.5 x 175, 4 wide 749.5 x 208.5)", 'Wide drawers > 650: 12 corner klos + 6 klos 150 + 2 supports each (S11-S13, Tier 1)'],
      ['2 Material', 'Material list applied line by line; listed solid-mahogany base parts LOCKED (B4 would have made them mixwood because they are hidden)', 'Counterweight: PB 18 frame + MDF 3 covers + 6 concrete tiles (list)'],
      ['3 Redraw', 'Breakdown drawn back into front section, side section, two plan cuts and the base plan on DWG coordinates', 'DR1_redraw_v07.dxf, DR1_redraw_vs_dwg_v07.png'],
      ['4 Reconcile', f"Lines: {len(clo)} unexplained clusters, all resolved (part / hardware / written reason, crops). Sections: {len(rows6)} hatches + X-boxes, {sum(1 for r in rows6 if r['part'] and not str(r['part']).startswith('RESOLVED'))} covered by a part, {sum(1 for r in rows6 if str(r['part']).startswith('RESOLVED'))} resolved in writing, 0 open",
       'Gate passed -> stage 5 allowed. 3 corrections came from stage 4: back rail continuous (not split), drawer supports 12 x 40 + their positions, counterweight tile cells'],
      ['5 Adjust + cost', 'BJS layout habits seen on >= 2 products applied (top skin, front stile, top strips); habit parts flagged; cost with BJS factors (DLC 16 / FOH 9 / margin 12.5 -> / 0.625)', f"Selling price {T[-1][1]} USD (priced lines). Test cost / transport / HNM lines REMOVED from the price block"]]
r = table(ws, 4, ['Stage', 'What was done', 'Result'], st, [26, 95, 80])
r += 1; ws.cell(r, 1, 'COST (USD, FX 16,000, mahoni 425 / mixwood 350 per m3)').font = B
r = table(ws, r + 1, ['Line', 'USD'], T, None, [G if 'SELLING' in k else None for k, _ in T], {2: '0.00'})
ws.cell(r, 1, 'Not in the price (unpriced, ask purchasing): drawer handle VNA10891S x 11, full-ext slide 45 x 350 x 4 pairs, t-nut x 6, concrete tile x 6. Each +10,000 IDR per handle adds 11.0 USD to the price; per slide pair 4.0 USD.').font = I
r += 2; ws.cell(r, 1, 'PREDICTION (written before any R&D sheet - protocol step 2)').font = B
r = table(ws, r + 1, ['Measure vs the future R&D sheet', 'Predicted', 'Why'], [[x['measure'], x['range'], x['why']] for x in pred['predicted_vs_RnD']])
r += 1; ws.cell(r, 1, 'OPEN QUESTIONS for R&D / purchasing').font = B
qs = ['Prices: handle VNA10891S (A14), full-ext slide 45 x 350, t-nut, concrete tile 200 x 200',
      'N486 top strips: are the 6 x 60 the cross strips (engine) or do they replace the front / back strips too?',
      'Back zone: a line at Y 458 runs full width and height - is the back frame 32 deep above the bottom rail? Costed 18 (back stiles 40 wide at ends + centre assumed)',
      'Feet: the drawing plan shows 5 bunfeet (4 corners + front centre) + a 40 x 40 centre post; the photo cannot show the back centre - confirm 5 + post (not 6 bunfeet)',
      'Top front edge 18 x 40 mahogany costed full width 1614 (return / mitre at the rounded corners not drawn)',
      'Drawer boxes: BJS rule face - 5 used (484.5 x 170 / 744.5 x 203.5); the drawing labels say 467.5 x 160 / 727.5 x 180',
      'R&D habit parts not drawn: klos 350 under the base, klos peluncur blk - add?',
      'Counterweight covers MDF 3 (list) at 692 x 286 net: no BJS sizing habit yet']
r = table(ws, r + 1, ['#', 'Question'], [[i + 1, q] for i, q in enumerate(qs)])
# conventions
w2 = wb.create_sheet('Drawing conventions')
w2['A1'] = 'How this drawing is drawn - read by ladder/conventions.py (new in v0.7)'; w2['A1'].font = H
r = table(w2, 3, ['Convention', 'Meaning applied by the engine'], [
    ['HATCH ANSI31, layer "Hidden"', 'a cut section of ONE part; its boundary rectangle = the part section in that view (T x W)'],
    ['Hatch colour (ACI 1 / 2 / 3 / 6 / 8 / 23 / 30 / 32)', 'separates neighbouring parts in a section (not a material code on this drawing: c30 is both mahogany front rails and mixwood back frame) - material always from the material list'],
    ['Hatch angle 0 / 90', 'grain direction of the cut part (record only)'],
    ['X-box (rectangle with both diagonals)', 'solid block cut across: klos 15 x 15, slide spacers 8 x 45, back cleats 8 x 25'],
    ['Hatch outside the product outline', 'a DETAIL drawn beside a view (DR1: drawer-bottom detail under the base plan) - read as evidence, not as a part'],
    ['Stage-4 rule R6', 'every hatch and X-box must be covered >= 60% by one part rectangle or carry a written resolution; otherwise stage 5 is blocked']], [40, 110])
r += 1; w2.cell(r, 1, 'Legend found on DR1 (all hatches in the file, sets A + B)').font = B
r = table(w2, r + 1, ['Pattern', 'Colour (ACI)', 'Angle', 'Layer', 'Count'], [[x['pattern'], x['color'], x['angle'], x['layer'], x['count']] for x in conv['legend']])
r += 1; w2.cell(r, 1, 'Every section in set A and the part that explains it').font = B
r = table(w2, r + 1, ['View', 'Kind', 'At (mm, product axes)', 'Size', 'Colour', 'Covered', 'Part / resolution'],
          [[x['view'], x['kind'], x['at'], x['size'], x['color'], x['covered'], x['part']] for x in rows6], [12, 8, 34, 16, 8, 9, 70],
          [Y if str(x['part']).startswith('RESOLVED') else None for x in rows6])
pic(w2, D + 'DR1_hatch_sections.png', f'I3', 1100)
# stage 4
w3 = wb.create_sheet('Stage 4 closure')
w3['A1'] = 'Stage 4 closure gate - every unexplained line cluster resolved'; w3['A1'].font = H
r = table(w3, 3, ['View', 'At', 'Total line length', 'Resolved as', 'Note'], [[c['view'], c['at'], c['length'], c['resolved'], c.get('note', '')] for c in clo], [10, 22, 12, 12, 110])
pic(w3, D + 'DR1_stage4_clusters.png', 'G3', 700)
# stage 5
w4 = wb.create_sheet('Stage 5 adjust')
w4['A1'] = 'Stage 5 - drawn size vs R&D-style size (BJS layout habits) and flags'; w4['A1'].font = H
r = table(w4, 3, ['Part', 'Field', 'Drawn-based', 'R&D style', 'Habit', 'Seen on'], [[x['part'], x['field'], x['drawn_cost'], x['rnd_style'], x['habit'], x['seen_on']] for x in d['dual']], [34, 7, 12, 12, 70, 40])
r += 1; w4.cell(r, 1, 'Findings left open (rulebook gate: Tier 2 without a BJS table and Tier 3 are flagged, not applied)').font = B
fs = [(f.get('code'), f.get('sev'), f.get('msg')) for f in d['r5']['open']] + [(f['code'], f['sev'], f['msg']) for f in d['fl'] + d['f5'] if f['sev'] != 'FIX']
r = table(w4, r + 1, ['Code', 'Severity', 'Message'], [list(x) for x in fs])
# bom
w5 = wb.create_sheet('Final breakdown')
w5['A1'] = 'Final breakdown (as costed in the MBF)'; w5['A1'].font = H
r = table(w5, 3, ['ID', 'Assembly', 'Part', 'Role', 'T', 'W', 'L', 'Qty', 'Mat', 'Evidence', 'Note'],
          [[p['id'], p['asm'], p['name'], p['role'], p['T'], p['W'], p['L'], p['qty'], p['mat'], p.get('evidence'), p.get('note', '')] for p in parts], [6, 26, 30, 18, 6, 7, 8, 6, 5, 8, 120])
r = table(w5, r + 1, ['Hardware', 'Qty', 'Unit IDR', 'Source'], [[h[0], h[1], h[2], h[3]] for h in final['hardware']])
w6 = wb.create_sheet('Redraw')
pic(w6, D + 'DR1_redraw_vs_dwg_v07.png', 'A1', 1150)
for w in wb.worksheets: w.sheet_view.showGridLines = False
wb.save('/home/claude/src/out/dr1/DR1-06261-1_engine_v07_report.xlsx'); print('ok')
