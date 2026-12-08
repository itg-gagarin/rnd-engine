"""v0.9: the AS-DRAWN breakdown - every part's net size straight from its measured DWG geometry (no spare, no buyer habit).
T = smallest, W = middle, L = largest extent of the part's first net box; qty = number of drawn boxes.
Parts without geometry are listed as NOT MEASURED (they may only appear in the costing breakdown with a flag)."""


def net(p):
    g = p.get('geo') or []
    if not g: return None
    x0, x1, y0, y1, z0, z1 = g[0]
    d = sorted([round(x1 - x0, 1), round(y1 - y0, 1), round(z1 - z0, 1)])
    return dict(T=d[0], W=d[1], L=d[2], qty=len(g))


def table(bom):
    rows = []
    for p in bom['parts']:
        if p['role'] == 'assembly' or not p.get('qty'): continue
        n = net(p)
        rows.append(dict(id=p['id'], name=p['name'], dw=p.get('dw'), mat=p['mat'], net=n, cost=dict(T=p['T'], W=p['W'], L=p['L'], qty=p['qty']),
                         measured=bool(n), conflict=p.get('label_conflict')))
    return rows


def write_sheet(xlsx, bom, title='DWG net (as drawn)'):
    """adds a sheet next to the costing sheet: each part's as-drawn net size (from the DWG geometry) beside its costing size,
    so a manual recheck against the DWG compares like with like."""
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
    wb = openpyxl.load_workbook(xlsx)
    if title in wb.sheetnames: del wb[title]
    ws = wb.create_sheet(title, 1)
    A = Font(name='Arial', size=9); B = Font(name='Arial', size=9, bold=True); Y = PatternFill('solid', fgColor='FFF2CC'); HD = PatternFill('solid', fgColor='D9E1F2')
    ws['A1'] = 'AS DRAWN: net sizes measured on the DWG (no +10 spare, no buyer habit). Costing columns = what the MBF costs. Thickness as drawn includes veneer.'; ws['A1'].font = B
    head = ['ID', 'Part', 'Drawer type', 'Mat', 'DWG T', 'DWG W', 'DWG L', 'DWG qty', 'Cost T', 'Cost W', 'Cost L', 'Cost qty', 'Why the costing size differs / source']
    for j, h in enumerate(head, 1):
        c = ws.cell(3, j, h); c.font = B; c.fill = HD
    r = 4
    for row in table(bom):
        n, c = row['net'], row['cost']
        p = next(x for x in bom['parts'] if x['id'] == row['id'])
        why = []
        if not n: why.append('NOT DRAWN - costed from a rule or buyer habit')
        else:
            if abs(c['L'] - n['L']) > 0.6 or abs(c['W'] - n['W']) > 0.6: why.append('costing size = drawn + spare / buyer habit')
            if abs(c['T'] - n['T']) > 0.6: why.append('costed at board / stock thickness')
        if row['conflict']: why.append(f"label on the drawing says {row['conflict']} - measured section used")
        vals = [row['id'], row['name'], (row['dw'] + 1) if row['dw'] is not None else '', row['mat']] + ([n['T'], n['W'], n['L'], n['qty']] if n else ['-'] * 4) + [c['T'], c['W'], c['L'], c['qty'], '; '.join(why) + ' | ' + (p.get('note') or '')[-160:]]
        for j, v in enumerate(vals, 1):
            cc = ws.cell(r, j, v); cc.font = A; cc.alignment = Alignment(vertical='top')
        if not n or row['conflict']:
            for j in range(1, len(head) + 1): ws.cell(r, j).fill = Y
        r += 1
    for j, w in enumerate([6, 34, 8, 5, 7, 7, 7, 7, 7, 7, 7, 7, 110], 1): ws.column_dimensions[openpyxl.utils.get_column_letter(j)].width = w
    ws.freeze_panes = 'C4'
    wb.save(xlsx)
