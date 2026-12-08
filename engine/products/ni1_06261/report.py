import json, pickle, openpyxl, sys
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.drawing.image import Image as XLImage
sys.path.insert(0, '/home/claude/engine')
D = '/home/claude/engine/products/ni1_06261/'
d = pickle.load(open(D + 'run_all.pkl', 'rb')); p1, p2, r5 = d['p1'], d['p2'], d['r5']
inv = json.load(open('/home/claude/src/ni1/inventory.json')); final = json.load(open(D + 'bom_final.json'))
wv = openpyxl.load_workbook(D + 'NI1-06261-2_NS_engine.xlsx', data_only=True)['Tgl - Ket']
T = {k: round(wv[c].value or 0, 2) for k, c in (('Mahogany', 'Z264'), ('Mixwood', 'Z265'), ('MDF', 'W268'), ('PB', 'W269'), ('LVL', 'W271'), ('Veneer', 'W272'), ('Finishing', 'W273'),
                                                ('Hardware (in DM)', 'W274'), ('Packing', 'W275'), ('DM', 'W277'), ('PRICE = DM / 0.605', 'W285'))}
A = Font(name='Arial', size=9); B = Font(name='Arial', size=9, bold=True); H = Font(name='Arial', size=12, bold=True); I = Font(name='Arial', size=9, italic=True, color='595959')
HD = PatternFill('solid', fgColor='D9E1F2'); G = PatternFill('solid', fgColor='E2EFDA'); Y = PatternFill('solid', fgColor='FFF2CC'); R = PatternFill('solid', fgColor='FCE4D6')
th = Side(style='thin', color='BFBFBF'); BD = Border(top=th, bottom=th, left=th, right=th); WR = Alignment(wrap_text=True, vertical='top')


def table(ws, r0, head, rows, widths=None, fills=None, fmt=None):
    for j, h in enumerate(head, 1):
        c = ws.cell(r0, j, h); c.font = B; c.fill = HD; c.border = BD; c.alignment = WR
    for i, row in enumerate(rows, r0 + 1):
        for j, v in enumerate(row, 1):
            c = ws.cell(i, j, v if not isinstance(v, (list, dict)) else json.dumps(v)); c.font = A; c.border = BD; c.alignment = WR
            if fmt and j in fmt and isinstance(v, (int, float)): c.number_format = fmt[j]
        if fills and fills[i - r0 - 1]:
            for j in range(1, len(head) + 1): ws.cell(i, j).fill = fills[i - r0 - 1]
    if widths:
        for j, w in enumerate(widths, 1): ws.column_dimensions[get_column_letter(j)].width = w
    return r0 + len(rows) + 1


wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'Summary'
ws['A1'] = 'NI1-06261-2 NIGHTSTAND (BJS COLLECTION) - engine run with 6 stages (27 Nov 2026)'; ws['A1'].font = H
ws['A2'] = 'DWG "NI1-06261-2 - NIGHTSTAND.dwg", material list 2 Apr 2026. Rulebook v1 frozen; BJS buyer table (Tier 2) for price structure, hardware prices, packing set and drawer offsets. No R&D sheet yet.'; ws['A2'].font = I
v1, v2 = p1['reconcile']['views'], p2['reconcile']['views']
st = [
 ['0 Read everything', f"{inv['summary']['n_notes']} texts, {inv['summary']['n_must_read']} must-read notes (material list, hardware list, MDF / PB labels, template leftover), 1 picture, 20 labelled dimensions", 'Control run with nothing acknowledged stops with 9 BLOCKs; all acknowledged in the breakdown'],
 ['1 Parts and sizes', '44 parts in 10 assemblies, each with its NET boxes (as drawn) + costing size from the spare rules', 'Tier 1 applied; Tier 2 AW rules (A12 carcass height, N18 top core, B8) gated -> FLAG only, BJS has no table for them'],
 ['2 Material', 'Material list (11 items) applied line by line; hidden solids mixwood, visible solids mahogany (B4); veneer rows regenerated (face / backer per the list)', 'PB 6 has no price -> priced as MDF 6 (flag)'],
 ['3 Redraw', 'Breakdown drawn back into the 4 DWG views (front section, side section, plan at case level, plan at base level) on the DWG coordinates; DXF + side-by-side PNG', 'NI1_redraw_pass1/2.dxf, NI1_redraw_vs_dwg_pass1/2.png'],
 ['4 Reconcile', 'Part support (outline on DWG lines), DWG lines explained by a part, 19 labels vs net size, costing vs net size',
  f"pass 1 explained: front {v1['front']['explained']:.0%}, side {v1['side']['explained']:.0%}, plan case {v1['plan_case']['explained']:.0%}, plan base {v1['plan_base']['explained']:.0%}; {len(p1['findings'])} findings"],
 ['5 Adjust + final cost', '5 adjustments from the stage-4 findings (see sheet), then the cost stage with the BJS table and the April price sheet as BJS R&D uses it',
  f"pass 2 explained: front {v2['front']['explained']:.0%}, side {v2['side']['explained']:.0%}, plan case {v2['plan_case']['explained']:.0%}, plan base {v2['plan_base']['explained']:.0%}; 19 of 19 labels = net size; price {T['PRICE = DM / 0.605']} USD"],
]
r = table(ws, 4, ['Stage', 'What was done', 'Result'], st, [24, 90, 80])
r += 1; ws.cell(r, 1, 'COST (USD, FX 16,000, April price sheet as BJS R&D uses it, mahoni 425 / mixwood 350)').font = B
r = table(ws, r + 1, ['Line', 'USD'], [[k, v] for k, v in T.items()], None, None, {2: '0.00'})
r += 1; ws.cell(r, 1, 'PREDICTION (written before any R&D sheet, protocol step 2)').font = B
r = table(ws, r + 1, ['Measure vs the future R&D sheet', 'Predicted', 'Why'], [
    ['Parts identified', '85-92%', 'every labelled part redrawn and on the DWG; risk = R&D lines for parts drawn as one (side frames) or not drawn (klos, cleats)'],
    ['Material', '75-85%', 'material list followed (Tier 2 says BJS used MDF cores on NI2 where the list said PB - this list names PB 9 / PB 6 explicitly)'],
    ['Size (T, W, L)', '60-72%', 'net sizes match all 19 labels; R&D BJS member widths (50 on NI2) may replace drawn 45 / 55 / 65'],
    ['Part score', '68-78%', 'NI2 run 2 was 67% before the rulebook / redraw stages'],
    ['Price', '+/-12% of R&D', 'same price structure and price sheet as the BJS R&D sheet; open: JCBC bolts and kunci L4 unpriced, labour lines (Tier 3) not added, carton height 430 estimated (K/D)'],
], [30, 16, 110])
r += 1; ws.cell(r, 1, 'OPEN QUESTIONS for R&D / purchasing').font = B
qs = ['JCBC M6 x 35 + washer and kunci L4: price', 'Ongkos bubut (4 turned feet) - BJS costed turning labour on NI2 (Tier 3, not added: confirm)',
      'Bottom side panel inner skin (2nd MDF 4.75) drawn but not in the material list', 'PB 6 price (frame of the bottom side panels) - priced as MDF 6',
      'Mid ledge and base rails are not in the material list: mahogany visible / mixwood hidden assumed', 'Carton height for the K/D pack (430 assumed, as NI2)',
      'Picture note: "reduce the size as per final production - sample was developed wider" - DWG size 610 x 457 x 610 used', 'Bunfeet blank 75 for Ø70 (BJS NI2 used 75 for Ø66)']
for i, q in enumerate(qs, r + 1):
    c = ws.cell(i, 1, f'{i - r}. {q}'); c.font = A

# notes
ns = wb.create_sheet('0 Notes read')
rows = [[n['id'], n['text'][:900], final['notes_ack'].get(n['id'], '')] for n in inv['must_read']] + [[p['id'], 'embedded picture', final['notes_ack'].get(p['id'], '')] for p in inv['pictures']]
rows += [['labels', ', '.join(inv['labelled_dims']), 'each compared with the redrawn part in sheet 4b']]
table(ns, 1, ['Id', 'Text on the DWG', 'How the engine used it'], rows, [8, 110, 70])

# breakdown
bk = wb.create_sheet('1-2 Breakdown')
rows = []; fills = []
for p in final['parts']:
    if p['role'] == 'assembly':
        rows.append([p['id'], p['name'], '', '', '', f"{p['T']} x {p['W']} x {p['L']}", p['qty'], p.get('fin'), p.get('note')]); fills.append(HD); continue
    net = ''
    if p.get('geo'):
        g = p['geo'][0]; net = ' x '.join(f'{x:g}' for x in sorted([round(g[1] - g[0], 1), round(g[3] - g[2], 1), round(g[5] - g[4], 1)]))
    rows.append([p['id'], p['name'], p['mat'], p.get('evidence'), net, f"{p['T']:g} x {p['W']:g} x {p['L']:g}", p['qty'], 'offcut' if p.get('offcut') else '', p.get('note')]); fills.append(None)
table(bk, 1, ['Id', 'Part', 'Mat', 'Evidence', 'NET size drawn (T x W x L)', 'COSTING size', 'Qty', 'Fin / offcut', 'Source and rule'], rows, [6, 34, 6, 8, 18, 16, 5, 8, 110], fills)

# reconcile
rc = wb.create_sheet('4 Reconcile')
rc['A1'] = 'Stage 4 - redraw vs DWG, view by view (pass 1 = first breakdown, pass 2 = after the stage-5 adjustments)'; rc['A1'].font = H
r = table(rc, 3, ['View', 'DWG line length (mm)', 'Explained by a part - pass 1', 'pass 2', 'Parts drawn (pass 2)'],
          [[k, v2[k]['drawing_len'], float(v1[k]['explained']), float(v2[k]['explained']), v2[k]['parts']] for k in v2], [18, 16, 18, 12, 14], None, {3: '0%', 4: '0%'})
r += 1; rc.cell(r, 1, 'Remaining unexplained DWG lines (pass 2) and what they are').font = B
KNOWN = {('side', 449): 'drawer slide drawing (35 x 350) - hardware, not a part', ('side', 424): 'drawer slide drawing - hardware',
         ('front', 149): 'turned feet profile / leveler / leg top collar (feet are redrawn as boxes)', ('front', 174): 'leg fixing bolt + insert nut drawing',
         ('front', 349): 'JCBC bolts + insert nuts at the ledge joint', ('plan_case', 238): 'drawer slides + side frame edges at 1 mm offsets (24 / 25)',
         ('plan_case', 188): 'drawer slide in plan', ('plan_base', 5): 'ledge / lower stile front outline seen in plan (rounded)', ('plan_base', 455): 'base back edge drawn at 455 (2 mm)'}
rows = []
for vn, regs in p2['reconcile']['unexplained'].items():
    for g in regs[:6]:
        k2 = [v for k, v in g.items() if k not in ('length',)]
        note = next((t for (vv, z), t in KNOWN.items() if vv == vn and any(abs(x - z) <= 30 for x in k2)), 'check')
        rows.append([vn, ', '.join(f'{k}={v}' for k, v in g.items() if k != 'length'), g['length'], note])
r = table(rc, r + 1, ['View', 'Where (product mm)', 'Line length', 'Reading'], rows, [18, 22, 12, 80])
r += 1; rc.cell(r, 1, 'Part support (share of the part outline lying on a DWG line, per view) - pass 2').font = B
rows = [[x['id'], x['name'], x['shape'], x['best']] + [x['support'].get(k) for k in ('front', 'side', 'plan_case', 'plan_base')] for x in p2['reconcile']['parts']]
fills = [G if x['best'] >= 0.8 else Y if x['best'] >= 0.4 else R for x in p2['reconcile']['parts']]
table(rc, r + 1, ['Id', 'Part', 'Shape', 'Best', 'front', 'side', 'plan case', 'plan base'], rows, [6, 34, 8, 8, 8, 8, 10, 10], fills, {j: '0%' for j in range(4, 9)})

lb = wb.create_sheet('4b Labels')
lb['A1'] = 'Every labelled dimension on the DWG vs the redrawn (net) part and the costing size'; lb['A1'].font = H
table(lb, 3, ['DWG label', 'Part', 'Drawn', 'Net (redraw)', 'Costing', 'Net - label', 'Costing - label', 'Why the costing differs'],
      [[l['label'], l['part'], l['drawn'], l['net'], l['cost'], l['net_minus_label'], l['cost_minus_label'],
        'D3: drawer box from the face rule (BJS: L - 25, H = face - 5, sides = slide + 10), label not used by R&D' if 'drawer box' in l['label'] or 'drawer base' in l['label']
        else 'S01 skin +10' if l['cost_minus_label'] == 10 else 'as drawn' if l['cost_minus_label'] == 0 else 'rule'] for l in p2['labels']], [22, 26, 8, 10, 9, 10, 12, 80])

ad = wb.create_sheet('5 Adjustments')
ad['A1'] = 'Stage 5 - adjustments made because of the stage-4 reconcile (pass 1 -> pass 2)'; ad['A1'].font = H
table(ad, 3, ['#', 'Stage-4 finding (pass 1)', 'Adjustment', 'Cost effect'], [
    [1, 'R2 side: 420 mm of lines at Y 7 / 25, Z 152-362; front: line X 47 over Z 152-362', 'ADD frame depan tegak bawah 18 x 40 x 210 x 2, mahogany (lower front stiles of the K/D part)', '+ mahogany, + finishing'],
    [2, 'R2 side: line Z 344 over Y 25-442 under the ledge (bolts land there)', 'ADD klos K/D (bolt cleat) 18 x 23 x 417 x 2, mixwood', '+ mixwood'],
    [3, 'R2 front: 516 mm line at Z 570 (drawer-opening top)', 'frame depan datar atas 18 x 38 -> 18 x 40 (Z 570-610)', 'small'],
    [4, 'R3: top bottom-frame long strips costed 578 (skin length) vs drawn 516', 'L 578 -> 516: they run between the MDF 15 side frames, so S05 (strip = skin length) does not apply', '- PB'],
    [5, 'R2 plan: lines at X 0 / 610 over Y 40-457 (overall 610 dimension at Z 377)', 'ledge rails X 3-607 -> 0-610 (rounded ends reach the overall width)', 'small'],
    ['kept', 'R3: drawer support costed 360 vs drawn 326', 'kept: S13 Tier 1 (support = side length, 6 of 6 buyers)', '-'],
], [6, 70, 80, 16])

op = wb.create_sheet('Open flags')
rows = [[f['code'], f['sev'], f['msg']] for f in p2['ladder']['open']] + [[f['code'], f['sev'], f['msg']] for f in r5['open']] + [[f['code'], f['sev'], f['msg']] for f in p2['findings']]
table(op, 1, ['Code', 'Severity', 'Message'], rows, [8, 8, 160])

im = wb.create_sheet('Redraw vs DWG')
im['A1'] = 'Pass 2: original DWG | redraw from the breakdown | overlay (front, side, plan at case level, plan at base level)'; im['A1'].font = H
img = XLImage(D + 'NI1_redraw_vs_dwg_pass2.png'); img.width, img.height = 1540, 2053; im.add_image(img, 'A3')
wb.save(D + 'NI1-06261-2_engine_6stage_report.xlsx'); print('saved', T)
