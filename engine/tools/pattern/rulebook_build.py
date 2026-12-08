"""Build rulebook_v1.json (engine) + Rule_patterns_all_samples.xlsx (report) from rules_eval.json, draw_vs_rnd.json and the lesson audit."""
import json, datetime
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
W = '/home/claude/work/pattern/'
EV = json.load(open(W + 'rules_eval.json')); DV = json.load(open(W + 'draw_vs_rnd.json'))
BP = json.load(open(W + 'bom_presence_drawer.json'))
BUY = ['C&B', 'Uttermost', 'Hollan House', 'AW', 'BJS / Twigs Road', 'Moonsonblue']

# structural exceptions seen on one buyer, with the reason (kept separate from the hit rate)
EXC = {'S03': 'BJS: K/D legs -> carton 430 high', 'S07': 'BJS: bent HF face is the drawer front; back board = drawer L - 25',
       'S09': 'BJS: sides = slide 350 + 10, not from drawer depth', 'S13': 'BJS: support runs across (12 x 50 x box width)',
       'S14': 'BJS: one back board, the HF face is the front', 'S16': 'C&B Nantes: 18 x 18 klos', 'S17': 'C&B Nantes NS: back rails only',
       'S19': 'Uttermost: no dust panel', 'S18': 'Hollan, AW: back panel = frame size (no +10)', 'S21': 'Uttermost, Moonsonblue, part of C&B: stiles shorter than the side skin'}
# drawing-based rules (from draw_vs_rnd + labelled drawer data)
DRAW = [
 dict(code='D1', cat='drawing', text='R&D product size = drawing overall size', buyers={'C&B': 1.0, 'Uttermost': 1.0, 'Hollan House': 0.0, 'AW': 1.0, 'BJS / Twigs Road': 1.0}, n_buyers=5, overall=0.8, worst_buyer=0.0,
      tier=1, why='5 of 6 drawings (C&B x2, Uttermost, AW, BJS); Hollan R&D 711 x 420 x 703 vs mock-up 711 x 432 x 711', src='A1'),
 dict(code='D2', cat='drawing', text='Drawer assembly (face opening) = drawn drawer face', buyers={'C&B': 1.0, 'Hollan House': 1.0, 'AW': 0.0, 'BJS / Twigs Road': 1.0}, n_buyers=4, overall=0.75, worst_buyer=0.0,
      tier=1, why='Nantes 603 vs 602, Lucian 566 = 566, Hollan 448 x 213, NI2 435 x 152 vs 434 x 151; AW 427 vs drawn 468 (R&D costed another layout - revision question)', src='A11 / R11'),
 dict(code='D3', cat='drawing', text='Drawer BOX is built from the face rule; the drawn drawer-box label is NOT used', buyers={'C&B': 1.0, 'Uttermost': 1.0, 'AW': 1.0, 'BJS / Twigs Road': 1.0}, n_buyers=4, overall=1.0, worst_buyer=1.0,
      tier=1, why='5 drawings with a box label, 0 matches: Nantes 597 x 150 x 390 vs 592 / 129-135 / 353-403; Lucian 561 / 372 vs 555 / 362; Uttermost 563 x 165 x 356 vs 544 x 145 x 359; AW 412 x 195 x 360 vs 445 x 188.5 x 325; NI2 410 x 147 x 360 vs 413 x 115 x 351', src='N19 / R5'),
]
# lesson audit: (code, lesson, learned on, verdict, tier, evidence)
AUD = [
 ('B01 / S01', 'Board skin = finished size +10 both sides', 'rule book v1 (C&B)', 'KEEP', 1, 'S01 91%, 6 buyers'),
 ('V01 / S02', 'Veneer = board +20', 'rule book v1', 'KEEP', 1, 'S02 93%, 6 buyers'),
 ('P01 / S03', 'Carton +95 / +95 / +120', 'rule book v1', 'KEEP + exception', 1, '5 of 6 buyers; K/D product (BJS) -> ask'),
 ('B03 / S04-S05', 'Long strips full skin length, cross strips net', 'rule book v1', 'KEEP', 1, 'S04 98%, S05 97%'),
 ('N2', 'Solid frame lengths = clear spans, no +10', 'Hollan #1', 'NARROW', 2, 'cross strips net (T1); rails come from W - k (S22); +10 on full-length solids varies by buyer'),
 ('N3', 'Imperial drawn thickness -> metric stock (19.1 -> 18 ...)', 'Hollan #1', 'KEEP (stock table)', 1, 'physical stock list, not a habit'),
 ('N7 / N15', 'Nightstand counterweight = full back', 'Hollan + AW', 'DEMOTE', 2, 'S20n: only Hollan and AW cost one on a nightstand (2 of 6); chests / dressers always (S20, 4 of 4)'),
 ('N8 / D01-D03', 'Drawer box LVL, front = L - 25 + 10, H = face - 20, sides = depth - x + 10, bottom - 12', 'Hollan #1', 'KEEP (offsets as ranges)', 1, 'S07 83%, S08 94%, S10 100%, M05 100%; exact offset per buyer (S08v 15 / 16 / 20 / 22-25)'),
 ('N9 / N20', 'Drawer face band (tempelan) / full 15 face board', 'Hollan, AW', 'DEMOTE', 2, 'bands only Hollan, AW (solid), Moonsonblue (profile + lis); face board varies (M06v)'),
 ('N10 / N22', 'klos 350 x 4 in the sides', 'Hollan, Uttermost, Lucian', 'SPLIT', 3, 'small klos 15 x 15 = T1 (S16 5 of 6); LENGTH 200-450 varies -> collection value; "350 x 4" never apply blindly'),
 ('N11', 'Back stiles 18 x 40 + back rails', 'Hollan #1', 'KEEP', 1, 'S17 94% (Nantes NS the only one without stiles)'),
 ('N12', 'Skid board follows the sheet board family', 'Hollan #1', 'DEMOTE', 2, 'skid m / m1 / p by buyer; width 100 in 5 of 6 (AW 80)'),
 ('N16 / A12 / R2', 'One carcass height for all verticals (H - top - feet + 10)', 'AW #2', 'DEMOTE', 2, 'S21 64%: holds for AW, Hollan, BJS; not Uttermost, Moonsonblue (stiles = side - 30), half of C&B'),
 ('N17', 'One inner width for rails / back / dust', 'AW #2', 'KEEP as "derive from W"', 1, 'S22 100% (5 buyers) derive cross members from overall W; the deduction (W - 40 / -64 / -70 / -172) is a collection value'),
 ('N18 / B8 / NI2-6', 'Hidden cores are MDF even when the list says PB', 'AW #2, NI2', 'REVERSE', 2, 'M01 55%: C&B and Hollan cost PB cores, AW sides PB; only BJS and Moonsonblue all MDF. Follow the material list; buyer table if none'),
 ('N19 / R5 / NI2-3', 'Drawer box from the face rule, drawn box label is only a flag', 'AW #2, NI2', 'KEEP - enforce', 1, 'D3: 5 of 5 drawings with a box label, R&D never used it'),
 ('N21 / C9', 'Hardware in ADDED COST, price = DM / 0.66 + added', 'Hollan, AW', 'DEMOTE', 2, 'only form rev 30-10-26 buyers (Hollan, AW); C&B / BJS / Moonsonblue: (DM + hw + pack) / 0.605-0.625; Uttermost DM / 0.58'),
 ('NI2-2 / C13', 'Price structure per buyer / form', 'NI2', 'KEEP', 2, 'PR1v / PR3v: one value per buyer'),
 ('N23 / A13 / R4', 'Shaped solids at blank size', 'AW (+ NI2 75 for 66)', 'FLAG', 3, '2 buyers, allowance differs (+1, +9); ask a blank table per collection'),
 ('N24 / A14 / R8', 'Molding wraps round posts as small pieces', 'AW only', 'FLAG', 3, 'AW only'),
 ('N25 / A15', 'No base frame when side runs to the feet; no extra panels', 'AW only', 'FLAG', 3, 'AW only'),
 ('N28', 'V-board 50 x 50 at length', 'AW only', 'FLAG', 3, 'AW packing only'),
 ('N29 / H08', 'Counterweight bought as tekel pieces', 'Hollan, AW', 'KEEP', 1, 'H08 4 of 4 buyers that cost a counterweight'),
 ('N30', 'R&D hardware price list', 'AW', 'LOOKUP', 2, 'prices differ by buyer (knob 20,000-33,480; slide 16,400-105,000)'),
 ('A16 (NI2 run 2)', 'A labelled + measured drawing size is locked; rules may only flag', 'NI2 run 2', 'NARROW', 1, 'only for overall size (D1) and drawer face (D2). R&D overrides hidden-part labels (box, dust, back panel): D3'),
 ('NI2-1 / C12', 'Labour lines ongkos bubut / ongkos HF', 'NI2', 'FLAG', 3, 'H05: BJS only (1 of 6 buyers) - ask, do not add'),
 ('NI2-4 / A18', 'Applied profile vs post - check the plan', 'NI2', 'KEEP (process)', 1, 'two-view rule A4; misread twice (AW, NI2)'),
 ('NI2-5', 'Missed back stiles / inner front rail', 'NI2', 'KEEP', 1, 'S17 back stiles 94%; inner front rail in Nantes, Uttermost, Moonsonblue, BJS, Hollan'),
 ('NI2-7 / F01', 'Every visible assembly bc', 'NI2 (and rule book v1 on C&B)', 'DEMOTE', 2, 'F01 64%: bc for C&B, Uttermost, BJS, Moonsonblue; AW cd; Hollan b'),
 ('NI2-8 / B02', 'R&D standard member widths per collection', 'NI2, rule book v1', 'KEEP', 2, 'S23v: strip widths 50-130 by collection'),
 ('NI2-10', 'K/D legs -> carton height', 'NI2', 'FLAG', 3, 'one buyer; ask when legs are bolted'),
 ('A11 / R11 / NI2-11', 'Confirm the drawing revision R&D costed', 'AW, NI2', 'KEEP (process)', 1, 'R&D sizes differ from the drawing beyond chance on AW (-10 pts vs chance) and Hollan size; D2 AW'),
 ('D04 / S11-S12', 'Drawer klos 8 + klos 150 x 4 per drawer', 'rule book v1', 'KEEP + extend', 1, 'S11 / S12 100%, 6 buyers: 12 + 6 when the drawer is wider than ~650'),
 ('B4 / M02 / M04', 'Hidden solids mixwood, visible solids face species', 'Nantes / Lucian', 'KEEP', 1, 'M02 96%, M04 96%'),
 ('B4 back frame', 'Back frame solid = mixwood', 'C&B', 'DEMOTE', 2, 'M03 72%: mixwood for 4 buyers; C&B Nantes and BJS mahogany'),
]


STRUCT = ('S03', 'S07', 'S09', 'S13', 'S14')
for x in EV:
    if x['code'] in STRUCT and x['kind'] == 'check':
        bad = [b for b, v in x['buyers'].items() if v < 0.5]
        if len(bad) == 1 and all(v >= 0.8 for b, v in x['buyers'].items() if b not in bad) and x['n_buyers'] >= 4:
            x['tier'] = 1; x['why'] = f"{x['n_buyers'] - 1} of {x['n_buyers']} buyers at >= 80%; {bad[0]} is a named structural exception - engine flags it when that construction is present"


def evidence(x):
    return {b: x['buyers'].get(b) for b in BUY}


book = dict(version='1.0', date=str(datetime.date(2026, 11, 27)), basis='15 R&D product sheets, 6 buyer families (C&B incl. CB2, Uttermost, Hollan House, AW, BJS / Twigs Road, Moonsonblue), 7 collections; 6 nightstand drawings',
            tiers={'1': 'apply: holds on >= 3 buyers, >= 80% hit, no buyer below 50% (named structural exceptions allowed)',
                   '2': 'look up per buyer / collection: value is stable inside a buyer but differs between buyers; use only when that buyer table exists, otherwise FLAG',
                   '3': 'flag only: seen on 1 buyer or < 50% - never changes a number, raises a question'},
            rules=[], lessons=[])
for x in EV + DRAW:
    r = dict(code=x['code'], cat=x['cat'], text=x['text'], tier=x['tier'], why=x['why'], src=x['src'], kind=x.get('kind', 'check'))
    if r['kind'] == 'check': r.update(overall=x['overall'], worst_buyer=x['worst_buyer'], n_buyers=x['n_buyers'], buyers=x['buyers'])
    else: r.update(values=x['buyers'])
    if x['code'] in EXC: r['exception'] = EXC[x['code']]
    book['rules'].append(r)
for a in AUD:
    book['lessons'].append(dict(code=a[0], lesson=a[1], learned_on=a[2], verdict=a[3], tier=a[4], evidence=a[5]))
# engine gate: map engine finding codes to a tier
book['engine_gate'] = {'A12': 2, 'N15': 2, 'N16': 2, 'N17': 1, 'N18': 2, 'B8': 2, 'N19': 1, 'N20': 2, 'N21': 2, 'C9': 2, 'N22': 1, 'N22_klos350': 3, 'N22_corner_blocks': 3,
                       'N23': 3, 'N24': 3, 'N25': 3, 'N28': 3, 'N29': 1, 'STD': 2, 'B1': 1, 'B3': 1, 'B4': 1, 'B7': 1, 'A0': 1, 'A11': 1, 'A16': 1}
json.dump(book, open('/home/claude/engine/standards/rulebook_v1.json', 'w'), indent=1)

# ---------------- report
wb = openpyxl.Workbook()
A = Font(name='Arial', size=9); B = Font(name='Arial', size=9, bold=True); H = Font(name='Arial', size=12, bold=True); I = Font(name='Arial', size=9, italic=True, color='595959')
HD = PatternFill('solid', fgColor='D9E1F2'); T1 = PatternFill('solid', fgColor='E2EFDA'); T2 = PatternFill('solid', fgColor='FFF2CC'); T3 = PatternFill('solid', fgColor='FCE4D6')
TF = {1: T1, 2: T2, 3: T3}
thin = Side(style='thin', color='BFBFBF'); BD = Border(top=thin, bottom=thin, left=thin, right=thin); WR = Alignment(wrap_text=True, vertical='top')


def table(ws, r0, head, rows, widths=None, fills=None, fmt=None):
    for j, h in enumerate(head, 1):
        c = ws.cell(r0, j, h); c.font = B; c.fill = HD; c.border = BD; c.alignment = WR
    for i, row in enumerate(rows, r0 + 1):
        for j, v in enumerate(row, 1):
            c = ws.cell(i, j, v); c.font = A; c.border = BD; c.alignment = WR
            if fmt and j in fmt and isinstance(v, (int, float)): c.number_format = fmt[j]
        if fills and fills[i - r0 - 1]:
            for j in range(1, len(head) + 1): ws.cell(i, j).fill = fills[i - r0 - 1]
    if widths:
        for j, w in enumerate(widths, 1): ws.column_dimensions[get_column_letter(j)].width = w
    return r0 + len(rows) + 1


checks = [x for x in EV if x['kind'] == 'check'] + DRAW
ws = wb.active; ws.title = 'Rules by tier'
ws['A1'] = 'Every candidate rule tested on all R&D samples - hit rate per buyer family (product-averaged)'; ws['A1'].font = H
ws['A2'] = 'Tier 1 apply (>= 3 buyers, >= 80%, no buyer < 50%) - Tier 2 per-buyer / collection lookup - Tier 3 flag only. Blank = rule not applicable for that buyer.'; ws['A2'].font = I
rows = []; fills = []
for x in sorted(checks, key=lambda x: (x['tier'], x['cat'], x['code'])):
    rows.append([x['tier'], x['code'], x['cat'], x['text']] + [x['buyers'].get(b) for b in BUY] + [x['overall'], x['n_buyers'], x['why'], EXC.get(x['code'], ''), x['src']])
    fills.append(TF[x['tier']])
table(ws, 4, ['Tier', 'Code', 'Area', 'Rule'] + BUY + ['Buyer-avg', '# buyers', 'Why this tier', 'Named exception', 'Where it was learned'], rows,
      [5, 6, 9, 46, 8, 9, 9, 7, 9, 10, 8, 7, 40, 34, 22], fills, {j: '0%' for j in range(5, 12)})
ws.freeze_panes = 'E5'

lk = wb.create_sheet('Per-buyer values')
lk['A1'] = 'Values that differ by buyer (Tier 2 lookups) - the engine must read these from a buyer / collection table, never from another buyer'; lk['A1'].font = H
rows = [[x['code'], x['text']] + [', '.join(x['buyers'].get(b, [])) for b in BUY] for x in EV if x['kind'] == 'lookup']
table(lk, 3, ['Code', 'Value'] + BUY, rows, [7, 40, 18, 16, 16, 14, 16, 16])

dw = wb.create_sheet('Drawing vs R&D')
dw['A1'] = 'Re-reading the drawings: what R&D takes from the drawing and what it does not'; dw['A1'].font = H
r = table(dw, 3, ['Product (buyer)', 'Drawing read', '# dims', '# R&D sizes (W, L >= 60)', 'on drawing', 'drawing +10', 'drawing +20', 'not on drawing', 'explained (any)', 'chance level', 'above chance'],
          [[f"{d['buyer']} - {d['sheet']}", d['src'], d['n_dims'], d['n_sizes'], d['on'], d['p10'], d['p20'], d['none'], 1 - d['none'], d['chance'], (1 - d['none']) - d['chance']] for d in DV],
          [34, 30, 7, 9, 9, 9, 9, 9, 9, 9, 9], None, {j: '0%' for j in range(5, 12)})
dw.cell(r + 1, 1, 'Chance level = how often a size "matches" when every drawing value is shifted by +/-4 or +/-6 mm. A dense drawing (Nantes holds every revision) matches almost anything; only the gap above chance means R&D read it.').font = I
r += 3
r = table(dw, r, ['Product', 'Drawn drawer face', 'R&D drawer assembly', 'Face follows drawing?', 'Drawn drawer BOX label', 'R&D box (front x height x side)', 'Box follows label?'], [
    ['C&B Nantes NS', '603 (panel muka laci)', '165 x 602', 'yes (1 mm)', '592 / 588 x 129-135 x 353-403 (several revisions)', '597 x 150 x 390', 'no'],
    ['C&B Lucian NS', '566 (face drawer)', '117 x 566', 'yes', '555 x 362 (box laci)', '561 x 105 x 372', 'no'],
    ['Uttermost 3699-031', 'not labelled', '171 x 568', '-', '544 x 145 x 359 (DRW BOX)', '563 x 165 x 356', 'no'],
    ['Hollan House NS', '448 x 213', '213 x 448', 'yes', 'none', '433 x 203 x 307', '-'],
    ['AW NS', '468', '205 x 427', 'NO (other layout)', '445 x 188.5 x 325 (KONFIRMASI UKURAN DRAWER BOX)', '412 x 195 x 360', 'no'],
    ['BJS NI2-01041', '434 x 151 (chord)', '152 x 435', 'yes', '413 x 115 x 351, base 399 x 349', '410 x 147 x 360', 'no'],
], [24, 22, 18, 16, 40, 26, 14])

au = wb.create_sheet('Lesson audit')
au['A1'] = 'Every lesson in the project docs, re-tested on all buyers'; au['A1'].font = H
au['A2'] = 'KEEP = holds across buyers; DEMOTE = holds only for some buyers (Tier 2 lookup); FLAG = one buyer (Tier 3); REVERSE = the data says the opposite on most buyers; NARROW / SPLIT = keep only part of it.'; au['A2'].font = I
fills = [T1 if a[4] == 1 else T2 if a[4] == 2 else T3 for a in AUD]
table(au, 4, ['Code', 'Lesson', 'Learned on', 'Verdict', 'Tier', 'Evidence on all samples'], [list(a) for a in AUD], [16, 50, 22, 18, 6, 80], fills)

bm = wb.create_sheet('Production BOMs')
bm['A1'] = 'Cross-check on the production BOM file (BOM_2024_2025_Classified.xlsx): 116 nightstands, 99 with semi-finished items, 17 buyers'; bm['A1'].font = H
bm['A2'] = 'Item names carry no sizes, so only presence can be tested, by keyword. Weak evidence: naming varies by buyer and production is not costing. Used only as a caution, never to promote a rule.'; bm['A2'].font = I
table(bm, 4, ['Part (keyword)', 'FGs with it', 'FGs with drawers', 'Buyer-average share', 'Buyers >= 50%', 'Buyers'], [list(x) for x in BP if x[0] != 'drawer centre support'], [24, 10, 12, 14, 12, 8], None, {4: '0%'})
bm.cell(12, 1, 'Reading: back stiles, dust panels and LVL drawer boxes appear in roughly half of production nightstands only -> these are construction choices per buyer, so the costing must read them from the drawing / spec, not assume them.').font = A

sm = wb.create_sheet('Summary', 0)
sm['A1'] = 'Rule patterns across all R&D samples - is it overfitted to one collection or brand? (27 Nov 2026)'; sm['A1'].font = H
n = {t: sum(1 for x in checks if x['tier'] == t) for t in (1, 2, 3)}; nl = sum(1 for x in EV if x['kind'] == 'lookup')
au_c = {}
for a in AUD: au_c[a[3].split()[0]] = au_c.get(a[3].split()[0], 0) + 1
lines = [
 ('Data', '15 R&D product sheets (7 nightstands, 3 chests, 4 dressers, 1 side table) from 6 buyer families and 7 collections; 6 nightstand drawings re-read; production BOM file used as a weak cross-check. Variant sheets of the same product were left out of the counts.'),
 ('Independence', 'CB2 and Crate & Barrel are counted as ONE buyer family (C&B): Nantes and Lucian are two collections of one buyer. Rates are averaged per product, then per buyer, so a dresser with 6 drawers or a buyer with 4 sheets does not dominate.'),
 ('Result', f"{len(checks)} rules tested: {n[1]} Tier 1 (apply), {n[2]} Tier 2 (buyer / collection lookup), {n[3]} Tier 3 (flag only); plus {nl} per-buyer values (all Tier 2)."),
 ('Lesson audit', f"{len(AUD)} lessons from the docs re-tested: " + ', '.join(f'{k} {v}' for k, v in sorted(au_c.items())) + '.'),
 ('Overfitted lessons found', 'Hidden cores MDF (reversed: 3 of 5 buyers cost PB), nightstand counterweight (2 of 6), one carcass height (3 of 6), hardware in ADDED COST / DM / 0.66 (2 of 6, one form), visible = bc (4 of 6), back frame mahogany (2 of 6), labour lines (1 of 6), klos 350 x 4 (length varies 200-450), the A16 "labels are locked" lock (R&D overrides hidden-part labels).'),
 ('Strong cross-buyer patterns', 'Drawer box from the face rule (box labels never used, 5 of 5 drawings); drawer bottom = box - 12; 8 corner klos + 4 klos 150 per drawer (12 + 6 when wider than ~650); drawer box LVL + MDF 3; skin +10, veneer +20; cross strips net; skid 15 x carton L / W; hidden solids mixwood, visible solids face species; name plate, anti tipping, 4 glides, tekel for counterweights; chests / dressers always carry a counterweight.'),
 ('What the drawing gives R&D', 'Overall size (5 of 6) and drawer face (4 of 5) come from the drawing; drawer box, back, dust and most hidden members come from R&D rules. Above-chance match of R&D sizes to drawing values: BJS +47 pts, Hollan +26, C&B +19 / +24, Uttermost +23, AW -10 (below chance: R&D costed its own layout).'),
 ('Confidence', '[High] the hit rates - read from R&D formulas, each sheet parsed with values and formulas. [Medium] tiers - 6 buyer families is still a small sample; a rule seen on 3 buyers can still fail on the 7th. [Low] the production BOM presence numbers - keyword matching on names.'),
 ('Not tested', 'Finishing area method (k factor), board yield method, hardware prices beyond presence, the Lucian base and Hollan L-legs (one product each). Moonsonblue has no drawing in the project, so its drawing rules are untested.'),
]
table(sm, 3, ['Topic', 'Finding'], [list(x) for x in lines], [24, 140])
wb.move_sheet('Summary', -wb.index(wb['Summary']))
wb.save('/home/claude/src/out/Rule_patterns_all_samples.xlsx')
print('tiers', n, 'lookups', nl, 'lessons', au_c)
