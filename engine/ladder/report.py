"""Ladder report workbook: Summary, Passes, Change log, Open questions, DWG notes (A0), Score lines."""
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

AR = 'Arial'
H = Font(name=AR, bold=True, size=10, color='FFFFFF'); HF = PatternFill('solid', fgColor='1F3864')
B = Font(name=AR, size=10); BB = Font(name=AR, size=10, bold=True); T1 = Font(name=AR, size=13, bold=True)
GRN = PatternFill('solid', fgColor='E2EFDA'); AMB = PatternFill('solid', fgColor='FFF2CC'); RED = PatternFill('solid', fgColor='FCE4D6')
WR = Alignment(wrap_text=True, vertical='top'); thin = Side(style='thin', color='BFBFBF'); BOX = Border(left=thin, right=thin, top=thin, bottom=thin)
CONF = {'High': GRN, 'Medium': AMB, 'Low': RED}


def _hdr(ws, r, cols):
    for j, h in enumerate(cols, 1):
        c = ws.cell(r, j, h); c.font = H; c.fill = HF; c.alignment = WR; c.border = BOX


def _row(ws, r, vals, fills=None, fmt=None, font=B):
    for j, v in enumerate(vals, 1):
        c = ws.cell(r, j, v if not isinstance(v, (list, dict, tuple)) else str(v)); c.font = font; c.alignment = WR; c.border = BOX
        if fills and fills.get(j): c.fill = fills[j]
        if fmt and j in fmt: c.number_format = fmt[j]


def _w(ws, w):
    for i, x in enumerate(w, 1): ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = x


def sf(v):
    return GRN if v >= 0.8 else (AMB if v >= 0.6 else RED)


def write(path, runs, title='PASS LADDER REPORT', notes=None):
    wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'Summary'
    ws['A1'] = title; ws['A1'].font = T1
    r = 3
    _hdr(ws, r, ['Run', 'Passes', 'Fixes applied', 'Open questions', 'Identified', 'Material', 'Size', 'Qty', 'Part score', 'Precision'])
    for name, v in runs.items():
        r += 1; res, sc = v['res'], v.get('score')
        a = sc['agg'] if sc else {}
        vals = [name, len(res['passes']), len(res['log']), len(res['open'])] + [a.get(k) for k in ('identified', 'mat', 'size', 'q', 'part', 'precision')]
        _row(ws, r, vals, {j: sf(x) for j, x in enumerate(vals, 1) if j >= 5 and isinstance(x, float)}, {j: '0%' for j in range(5, 11)})
    if notes:
        r += 2
        for t in notes:
            c = ws.cell(r, 1, t); c.font = B; c.alignment = WR; ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=10); ws.row_dimensions[r].height = 32; r += 1
    _w(ws, (44, 8, 10, 10, 10, 10, 10, 10, 10, 10))
    for name, v in runs.items():
        res, sc, inv = v['res'], v.get('score'), v.get('inv')
        tag = name[:1] if name[:1].isalpha() else 'R'
        w = wb.create_sheet(f'{tag} Passes'[:31])
        w['A1'] = f'{name}: passes'; w['A1'].font = T1
        _hdr(w, 3, ['Pass', 'Rung', 'Fixes'])
        for i, p in enumerate(res['passes'], 4): _row(w, i, [p['pass_no'], p['rung'], p['fixes']])
        rr = len(res['passes']) + 6
        w.cell(rr, 1, 'Change log').font = BB; rr += 1
        _hdr(w, rr, ['Pass', 'Check', 'Rule', 'Confidence', 'Part', 'Field', 'Old', 'New'])
        for l in res['log']:
            rr += 1; _row(w, rr, [l['pass_no'], l['code'], l['rule'], l['conf'], l['part'], l['field'], l['old'], l['new']], {4: CONF.get(l['conf'])})
        rr += 2
        w.cell(rr, 1, 'Open questions (FLAG / BLOCK) - for R&D or the LLM reviser').font = BB; rr += 1
        _hdr(w, rr, ['Check', 'Severity', 'Question / finding', '', '', '', '', ''])
        for f in res['open']:
            rr += 1; _row(w, rr, [f['code'], f['sev'], f['msg']], {2: RED if f['sev'] == 'BLOCK' else AMB}); w.merge_cells(start_row=rr, start_column=3, end_row=rr, end_column=8)
        _w(w, (6, 8, 34, 10, 30, 8, 20, 30))
        if sc:
            s = wb.create_sheet(f'{tag} Score'[:31])
            s['A1'] = f'{name}: R&D line vs engine line (auto-matched)'; s['A1'].font = T1
            _hdr(s, 3, ['R&D line', 'R&D mat', 'R&D T x W x L', 'R&D qty', 'Engine line', 'Mat', 'T x W x L', 'Qty', 'Part'])
            fm = lambda v: f'{v[1]:g} x {v[2]:g} x {v[3]:g}' if v else ''
            for i, x in enumerate(sc['rows'], 4):
                p = sum(x['s'].values()) / 5
                _row(s, i, [x['rd'], x['rd_v'][0], fm(x['rd_v']), x['rd_v'][4], x['mine'] or '- missed', x['my_v'][0] if x['my_v'] else '', fm(x['my_v']), x['my_v'][4] if x['my_v'] else '', round(p, 2)], {9: sf(p)})
            i = len(sc['rows']) + 6
            s.cell(i, 1, 'Engine lines R&D does not have').font = BB
            for e in sc['extra']: i += 1; s.cell(i, 1, e).font = B
            _w(s, (32, 9, 16, 7, 32, 9, 16, 7, 7))
        if inv and not wb.sheetnames.count('A0 DWG notes'):
            n = wb.create_sheet('A0 DWG notes')
            n['A1'] = f"A0 - everything read in the DWG: {inv['summary']}"; n['A1'].font = BB
            _hdr(n, 3, ['ID', 'Kind', 'Where', 'Text'])
            for i, x in enumerate(inv['must_read'], 4):
                _row(n, i, [x['id'], x['kind'], x.get('block') or str(x.get('at')), x['text'][:1500]])
            i = len(inv['must_read']) + 6
            n.cell(i, 1, 'Pictures').font = BB
            for p in inv['pictures']: i += 1; _row(n, i, [p['id'], 'OLE picture', str(p['at']), p.get('png', '')])
            i += 2; n.cell(i, 1, 'Underlays (listed, usually template leftovers)').font = BB
            for u in inv['underlays']: i += 1; _row(n, i, ['', u['kind'], '', u.get('file') or ''])
            _w(n, (7, 10, 22, 120))
    wb.save(path)
