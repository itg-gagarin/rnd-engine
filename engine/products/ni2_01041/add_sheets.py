import json, openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
F = 'NI2-01041_engine_ladder_report.xlsx'
wb = openpyxl.load_workbook(F)
A = Font(name='Arial', size=9); B = Font(name='Arial', size=9, bold=True); H = Font(name='Arial', size=11, bold=True)
CH = PatternFill('solid', fgColor='FCE4D6'); OK = PatternFill('solid', fgColor='E2EFDA'); OP = PatternFill('solid', fgColor='FFF2CC')
def sheet(name, title, head, rows, widths, fillcol=None):
    if name in wb.sheetnames: del wb[name]
    ws = wb.create_sheet(name, 0)
    ws['A1'] = title; ws['A1'].font = H
    for j, h in enumerate(head, 1):
        c = ws.cell(3, j, h); c.font = B; c.fill = PatternFill('solid', fgColor='D9E1F2')
    for i, r in enumerate(rows, 4):
        for j, v in enumerate(r, 1):
            c = ws.cell(i, j, v); c.font = A; c.alignment = Alignment(wrap_text=True, vertical='top')
        if fillcol:
            st = str(r[fillcol - 1])
            f = CH if st.startswith(('CHANGED', 'REVERTED')) else OP if st.startswith('OPEN') else OK
            for j in range(1, len(head) + 1): ws.cell(i, j).fill = f
    for j, w in enumerate(widths, 1): ws.column_dimensions[get_column_letter(j)].width = w
    ws.freeze_panes = 'A4'
    return ws
S = [
 ('panel top', '6 x 467 x 620', '6 x 467 x 620', 'Top 26 thick (side section y 624.5-650.5 = 7 skin + 19 core); depth 457; width 610', 'CONFIRMED'),
 ('penebal top depan / blk', '18 x 95 x 620 q2', 'same', 'Side section core strips 62.8-157.8 = 95 front, 424.8-519.8 = 95 back', 'CONFIRMED'),
 ('penebal top samp / tgh', '18 x 80 x 277 q3', 'same', 'Middle span 157.8-424.8 = 267 (+10 = 277); side strips 75 in the front section, centre 80 kept for all 3', 'CONFIRMED'),
 ('panel samp', '6 x 406 x 195 q2', 'same', 'Side depth 396 (plan 58.8-454.8) + 10; carcass 185 (439.5-624.5) + 10', 'CONFIRMED'),
 ('penebal tegak (side stiles)', '12 x 80 x 195 q4', '12 x 45 x 195 q4', 'Plan section: front stile 58.8-103.8 = 45, back stile 409.8-454.8 = 45. 80 was the AW / R&D pattern, not this drawing', 'CHANGED'),
 ('penebal datar (side rails)', '12 x 80 x 246 q4', '12 x 45 x 316 q4', 'Front section: rails 439.5-484.5 and 579.5-624.5 = 45; length 396 - 2 x 45 + 10', 'CHANGED'),
 ('ganjal peluncur', '16 x 45 x 367 q2', '15 x 45 x 367 q2', 'Plan 69.3-84.3 = 15; front section 70.3-85.3 = 15; side section 139.8-506.8 = 367, 482.5-527.5 = 45. The "16" label measures the drawer face (side chain 71-87)', 'CHANGED'),
 ('klos (top fixing + dust support)', '15 x 15 x 350 q4 + 15 x 15 x 200 q4 (+ house klos 350 q4 by N22)', '15 x 15 x 250 q4', 'Front section X-boxes 24.3-39.3 at the top (609.5-624.5) and under the dust (447.5-462.5); side section length 189.3-439.3 = 250. N22 house rule now FLAGs instead of adding a second set', 'CHANGED'),
 ('tiang atas', '65 x 65 x 195 q4', 'same', 'Ø60 (4.3-64.3) x 185 (439.5-624.5); blank +5 / +10', 'CONFIRMED'),
 ('tiang bawah + rings', '70 x 70 x 231 q4', 'same', 'Label 221 = ring 13 (218.5-231.5) + Ø60 x 195 + ring 13 (426.5-439.5); rings Ø66', 'CONFIRMED'),
 ('bunfeet', '70 x 70 x 181 q4', 'same', 'Label 175 = glide top 40.5 to 215.5 incl. tenon into the shelf; Ø66 ring 179.5-192.5', 'CONFIRMED'),
 ('frame depan tegak', '18 x 21 x 195 q2', 'same (locked)', 'Plan 58.8-76.8 = 18; front section 64.3-85.3 = 21', 'CONFIRMED'),
 ('frame depan bawah (bow)', '25 x 75 x 482', 'same', 'Centre section 21 deep x 25 high (70.8-91.8 x 442.5-467.5). Bow sagitta not measured (arc entities), so blank 75 is still an assumption', 'OPEN - measure the bow'),
 ('frame belakang atas', '18 x 32 x 560', 'same', 'Side section 491.8-509.8 x 592.5-624.5 = 18 x 32', 'CONFIRMED'),
 ('frame belakang bawah', '18 x 25 x 560', '25 x 40 x 560', 'Side section 469.8-509.8 x 439.5-464.5 = 40 deep x 25 high', 'CHANGED (Medium)'),
 ('dinding belakang', '6 x 195 x 560 (A12 had changed 183 -> 195)', '6 x 183 x 560', 'Label 183; A16 lock keeps it - the A12 carcass rule now only flags', 'REVERTED'),
 ('dust panel', '3 x 406 x 560 (A12 had changed 317 -> 406)', '3 x 317 x 560', 'Label 317 + side section 151.8-468.8 = 317 (drawer zone only, not full depth)', 'REVERTED'),
 ('panel rak + cores', '6 x 467 x 620; 18 x 95 / 80', 'same', 'Shelf 26 thick (front section 192.5-218.5); same build as the top', 'CONFIRMED'),
 ('muka laci (HF MDF 3 x 5)', '3 x 161 x 448 q5', 'same', 'Face 151 high (side section 470.5-621.5), 16 thick incl. veneer (70.8-86.8)', 'CONFIRMED'),
 ('papan muka / blk laci', '12 x 115 x 413 q2', 'same', 'Plan: drawer side starts 97.8, centre 304.3 -> 413; slide gap 84.3-97.8 = 13.5 for 12.7 slides', 'CONFIRMED'),
 ('papan samp laci', '12 x 115 x 351 q2', 'same', 'Dim 351 runs from the face back (86.8) to the box back (437.8); height label 115', 'CONFIRMED'),
 ('papan dasar laci', '3 x 349 x 399', 'same', 'Labels 399 x 349 (not re-measured)', 'CONFIRMED (label)'),
 ('drawer slide', '35 x 300', 'same', 'Side section 137.8-437.8 = 300 x 35 (487.5-522.5)', 'CONFIRMED'),
 ('klos laci, support tengah, skid', 'as v1', 'same', 'Small parts / packing: not re-measured', 'NOT CHECKED'),
]
sheet('Size recheck', 'NI2-01041 - size recheck against DWG geometry (27 Nov 2026). Coordinates in mm from the floor / front of each view.',
      ['Part', 'Run 1 (v1)', 'Run 2 (now)', 'Measured on the drawing', 'Status'], S, [28, 34, 22, 80, 18], fillcol=5)
pb = json.load(open('price_book_applied.json')); T = json.load(open('totals_compare.json'))
rows = [(a['item'], a['unit'], a['old'], a['new'], a['src']) for a in pb['applied']]
rows += [(f['system'] + ' (finishing / m2, USD)', 'A-E', str(f['old']), str(f['new']), 'price_april Sheet1 rows 23-30') for f in pb['finishing']]
rows += [(m, '', '', 'NOT APPLIED', 'no matching Master Harga row') for m in pb['missing']]
rows += [(n, '', '', 'CARRIED from Oct-2026', 'not in the April sheet') for n in pb['not_in_book']]
ws = sheet('Price book April', f"April price book -> Master Harga column {pb['column']} (month {pb['month']}, FX {pb['fx']}); costing date V2 = 19-Apr-2025",
      ['Item', 'Unit', 'Oct-2026', 'April', 'Source'], rows, [52, 12, 22, 22, 70])
r = ws.max_row + 2
ws.cell(r, 1, 'TOTALS (USD)').font = B
for j, h in enumerate(['Line', 'Run 1 sizes, Oct-26 prices', 'Run 2 sizes, Oct-26 prices', 'Run 2 sizes, April prices'], 1):
    ws.cell(r + 1, j, h).font = B
for i, k in enumerate(T['v1'], r + 2):
    ws.cell(i, 1, k).font = A
    for j, s in enumerate(('v1', 'v2oct', 'v2apr'), 2):
        c = ws.cell(i, j, T[s][k]); c.font = A; c.number_format = '0.00'
r = ws.max_row + 2
for w in pb['warnings'] + ['Packing and hardware are not in the April sheet: their Oct-2026 IDR prices are divided by the April FX 15,000, which adds about 2.30 to DM (packing) and 0.35 to added cost. Give April packing / hardware prices or keep FX 17,500 for them.',
          f"Template fix applied in this file: Matrix Price boards converted IDR with $D$5 (first month's FX) for every month - corrected to each column's own FX ({pb['fx_fix_cells']} formulas). Under one FX nothing changes; under April FX it would have understated boards by 14%."]:
    ws.cell(r, 1, 'NOTE: ' + w).font = A; ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=5)
    ws.cell(r, 1).alignment = Alignment(wrap_text=True); ws.row_dimensions[r].height = 30; r += 1
wb.save(F); print('ok', wb.sheetnames)
