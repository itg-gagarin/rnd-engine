"""Compare an engine result with a manual costing (owner's request 9 Dec 2026, D-24): where did the engine go wrong?

Inputs: the engine run's final parts (bom_final.json) and MBF (MBF_costing.xlsx), and the manual costing workbook
(R&D's MBF, same 'Tgl - Ket' layout). Output compare.json:
  totals   direct material and selling price, engine vs manual, and every cost-summary line (wood, MDF, ..., packing)
  score    part / size / material agreement (ladder.score, the same pairing as the blind tests)
  parts    every manual line with the engine part paired to it, the fields that differ, and the cost of each side
  missing  manual lines the engine has no part for; extra: engine parts the manual costing does not have
  biggest  the differences that cost the most money, largest first: where to look first
  by_confidence  per confidence level of the engine's parts (high / medium / low): how many matched R&D exactly, so the
           confidence rating can be checked against R&D over time
compare.xlsx is the same content as a workbook to download (owner, 10 Dec 2026): differing cells in red.
Nothing here changes a rule: lessons go through the rulebook's tiers (ladder.learn) and the holdout gate."""
import json

from . import score as SC
from . import studio as STU
from .run_product import read_totals
from . import mbf_read as MR


def _cost_by_name(costing):
    """material + finishing USD per part line name (a name can repeat: the sums add up)."""
    out = {}
    for ln in (costing or {}).get('lines', []):
        if ln.get('kind') != 'part': continue
        c = (ln.get('material_usd') or 0) + (ln.get('finishing_usd') or 0)
        out[ln['name']] = round(out.get(ln['name'], 0) + c, 4)
    return out


def volumes(parts, theirs_rows=None):
    """m3 per material, both sides, from each line's T x W x L x qty (owner, 23 Dec 2026: 'their cubic totals, to see where the
    price went wrong'). parts: the comparison rows (manual_v / engine_v = material, T, W, L, qty); a line held out of the
    engine's costing counts on R&D's side only. Returns rows sorted by the largest difference first."""
    tot = {}
    def add(side, v):
        if not v or any(x is None for x in v[1:5]): return
        try: m3 = float(v[1]) * float(v[2]) * float(v[3]) * float(v[4]) / 1e9
        except (TypeError, ValueError): return
        t = tot.setdefault(str(v[0] or '?'), dict(material=str(v[0] or '?'), engine_m3=0.0, manual_m3=0.0, engine_lines=0, manual_lines=0))
        t[side + '_m3'] += m3; t[side + '_lines'] += 1
    for r in parts:
        add('manual', r.get('manual_v')); add('engine', r.get('engine_v'))
    for r in theirs_rows or []:                   # engine parts R&D does not have
        add('engine', r.get('engine_v'))
    out = []
    for t in tot.values():
        t['engine_m3'], t['manual_m3'] = round(t['engine_m3'], 5), round(t['manual_m3'], 5)
        t['diff_m3'] = round(t['engine_m3'] - t['manual_m3'], 5)
        t['diff_pct'] = round(100 * t['diff_m3'] / t['manual_m3'], 1) if t['manual_m3'] else None
        out.append(t)
    return sorted(out, key=lambda t: -abs(t['diff_m3']))


def _row_m3(rows):
    for r in rows:
        for side in ('manual', 'engine'):
            v = r.get(side + '_v')
            try: r[side + '_m3'] = round(float(v[1]) * float(v[2]) * float(v[3]) * float(v[4]) / 1e9, 5) if v else None
            except (TypeError, ValueError): r[side + '_m3'] = None
    return rows


def _held(bom_final, rows):
    """R&D lines the engine has as a part it did not cost (the draft check held it at qty 0: an unknown material, a size
    larger than the product ...). They were listed as "missing in the engine" (owner, 18 Dec 2026: 'the engine clearly has
    it'); now each such line names the engine part and why it was not costed. The score is unchanged: the part is not in the
    costing, so its price is not either."""
    import re
    held = [p for p in bom_final.get('parts', []) if p.get('role') != 'assembly' and not p.get('qty') and p.get('qty_drafted')]
    used = set()
    for r in rows:
        if r.get('engine') or not r.get('manual'): continue
        best, bs = None, 0.0
        for p in held:
            if p['id'] in used: continue
            mv = r.get('manual_v') or [None] * 5
            v = (None, p.get('T'), p.get('W'), p.get('L'), p.get('qty_drafted'))
            s = 0.6 * SC.name_sim(p['name'], r['manual']) + 0.4 * SC.size_sim(v, tuple(mv))
            if s > bs: best, bs = p, s
        if best is not None and bs >= 0.5:
            used.add(best['id'])
            why = re.search(r'\[draft check\] not costed: ([^|]+)', best.get('note') or '')
            r['held'] = dict(name=best['name'], v=[best.get('mat'), best.get('T'), best.get('W'), best.get('L'), best.get('qty_drafted')],
                             why=(why.group(1).strip() if why else 'held by the draft check')[:240])
    return rows


def compare(bom_final, engine_xlsx, manual_xlsx, sheet='Tgl - Ket', breakdown=None):
    theirs = SC.rnd_lines(manual_xlsx, sheet)
    if not theirs:
        raise ValueError(f'no part lines found on sheet "{sheet}" of the manual costing (rows 18-142, names in column B)')
    sc = SC.score(bom_final, theirs)
    ce, cm = STU.costing(engine_xlsx), STU.costing(manual_xlsx, sheet)
    te, tm = read_totals(engine_xlsx), read_totals(manual_xlsx, sheet)
    cost_e, cost_m = _cost_by_name(ce), _cost_by_name(cm)
    fields = ('material', 'T', 'W', 'L', 'qty')
    conf = {}                                              # engine part name -> (confidence, reasons) from the costing's breakdown.json
    for bp in (breakdown or {}).get('parts', []):
        if bp.get('confidence'): conf.setdefault(bp['name'], (bp['confidence'], bp.get('reasons') or []))
    parts, missing = [], []
    for r in sc['rows']:
        diff = [f for f, k in zip(fields, ('mat', 'T', 'W', 'L', 'q')) if r['s'][k] < 1] if r['mine'] else list(fields)
        row = dict(manual=r['rd'], manual_v=r['rd_v'], engine=r['mine'], engine_v=r['my_v'], differs=diff,
                   cost_manual=cost_m.get(r['rd']), cost_engine=cost_e.get(r['mine']) if r['mine'] else None,
                   confidence=conf.get(r['mine'], (None, []))[0] if r['mine'] else None,
                   reasons=conf.get(r['mine'], (None, []))[1][:4] if r['mine'] else [])
        a, b = row['cost_engine'] or 0, row['cost_manual'] or 0
        row['cost_diff'] = round(a - b, 4)
        parts.append(row)
        if not r['mine']: missing.append(row)
    _held(bom_final, parts)
    mine = {m['name']: m['v'] for m in SC.my_lines(bom_final)}
    extra = [dict(engine=n, cost_engine=cost_e.get(n), engine_v=list(mine[n]) if n in mine else None) for n in sc['extra']]
    vols = volumes(_row_m3(parts), _row_m3(extra))
    summ = {}
    for s in (ce or {}).get('summary', []):
        summ.setdefault(s['key'], dict(label=s['label']))['engine'] = s.get('usd')
    for s in (cm or {}).get('summary', []):
        summ.setdefault(s['key'], dict(label=s['label']))['manual'] = s.get('usd')
    for v in summ.values():
        if isinstance(v.get('engine'), (int, float)) and isinstance(v.get('manual'), (int, float)):
            v['diff'] = round(v['engine'] - v['manual'], 4)
    totals = {}
    readable = MR.plausible(tm)                          # R&D's totals as read cannot be a costing: no difference is shown
    for k, label in (('dm', 'Direct material'), ('selling', 'Selling price')):
        e, m = te.get(k), tm.get(k) if readable else None
        totals[k] = dict(label=label, engine=e, manual=m,
                         diff=round(e - m, 4) if isinstance(e, (int, float)) and isinstance(m, (int, float)) else None,
                         diff_pct=round(100 * (e - m) / m, 1) if isinstance(e, (int, float)) and isinstance(m, (int, float)) and m else None)
    biggest = sorted([p for p in parts if p['differs']] + [dict(engine=x['engine'], differs=['not in the manual costing'], cost_diff=x['cost_engine'] or 0) for x in extra],
                     key=lambda p: -abs(p.get('cost_diff') or 0))[:15]
    by_conf = {}
    for p in parts:
        if not p['engine'] or not p['confidence']: continue
        b = by_conf.setdefault(p['confidence'], dict(paired=0, exact=0))
        b['paired'] += 1; b['exact'] += 0 if p['differs'] else 1
    warning = None if readable else (f"The manual costing's totals could not be read (selling price {tm.get('selling')}, direct material "
                                     f"{tm.get('dm')} on sheet '{sheet}'): no price difference is shown. Check the sheet name, or that it is an MBF costing sheet.")
    return dict(totals=totals, warning=warning, summary=summ, score=sc['agg'], parts=parts, missing=missing, extra=extra, biggest=biggest, sheet=sheet, volumes=vols,
                by_confidence=by_conf)


def compare_pdf(bom_final, engine_xlsx, pdf_path, breakdown=None):
    """F5 (D-67): a costing compared part by part with R&D's working-drawing PDF as the answer key. The PDF has no prices, so
    the parts, sizes, materials and quantities are compared and the price is not. Same shape as compare()."""
    from . import pdf_sheets as PDF
    r = PDF.read(pdf_path)
    theirs = PDF.answer_key(r)
    if not theirs:
        raise ValueError("no component sheet of R&D's PDF has a size and a quantity to compare")
    sc = SC.score(bom_final, theirs)
    ce, te = STU.costing(engine_xlsx), read_totals(engine_xlsx)
    cost_e = _cost_by_name(ce)
    conf = {bp['name']: (bp['confidence'], bp.get('reasons') or []) for bp in (breakdown or {}).get('parts', []) if bp.get('confidence')}
    fields = ('material', 'T', 'W', 'L', 'qty')
    parts, missing = [], []
    for row in sc['rows']:
        diff = [f for f, k in zip(fields, ('mat', 'T', 'W', 'L', 'q')) if row['s'][k] < 1] if row['mine'] else list(fields)
        x = dict(manual=row['rd'], manual_v=row['rd_v'], engine=row['mine'], engine_v=row['my_v'], differs=diff, cost_manual=None,
                 cost_engine=cost_e.get(row['mine']) if row['mine'] else None, cost_diff=0,
                 confidence=conf.get(row['mine'], (None, []))[0] if row['mine'] else None,
                 reasons=conf.get(row['mine'], (None, []))[1][:4] if row['mine'] else [])
        parts.append(x)
        if not row['mine']: missing.append(x)
    _held(bom_final, parts)
    mine = {m['name']: m['v'] for m in SC.my_lines(bom_final)}
    extra = [dict(engine=n, cost_engine=cost_e.get(n), engine_v=list(mine[n]) if n in mine else None) for n in sc['extra']]
    vols = volumes(_row_m3(parts), _row_m3(extra))
    totals = {k: dict(label=label, engine=te.get(k), manual=None, diff=None, diff_pct=None) for k, label in (('dm', 'Direct material'), ('selling', 'Selling price'))}
    by_conf = {}
    for x in parts:
        if not x['engine'] or not x['confidence']: continue
        b = by_conf.setdefault(x['confidence'], dict(paired=0, exact=0))
        b['paired'] += 1; b['exact'] += 0 if x['differs'] else 1
    biggest = [x for x in parts if x['differs']][:15]
    return dict(totals=totals, summary={}, score=sc['agg'], parts=parts, missing=missing, extra=extra, biggest=biggest, sheet='PDF', volumes=vols,
                by_confidence=by_conf, answer_key='pdf', pdf=r['summary'],
                warning="R&D's working-drawing PDF has no prices: the parts, sizes, materials and quantities are compared, the price is not. "
                        "Upload R&D's MBF (Excel) to compare the price.")


def write_pdf(out_dir, bom_final, engine_xlsx, pdf_path, breakdown=None, title=''):
    import os
    c = compare_pdf(bom_final, engine_xlsx, pdf_path, breakdown)
    with open(os.path.join(out_dir, 'compare.json'), 'w', encoding='utf-8') as f: json.dump(c, f, indent=1, default=str)
    to_xlsx(c, os.path.join(out_dir, 'compare.xlsx'), title)
    return c


RED = 'F8E1DD'


def to_xlsx(c, path, title=''):
    """The comparison as a workbook: Summary, Where it went wrong (costliest first), All lines, Only in the engine.
    Manual and engine values side by side; a field that differs is red on both sides."""
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
    red, bold = PatternFill('solid', fgColor=RED), Font(bold=True)
    head = PatternFill('solid', fgColor='E6EDE8')
    wb = openpyxl.Workbook()

    def header(ws, cols, widths):
        ws.append(cols)
        for i, w in enumerate(widths, 1):
            ws.cell(1, i).font = bold; ws.cell(1, i).fill = head
            ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
        ws.freeze_panes = 'A2'

    ws = wb.active; ws.title = 'Summary'
    ws.append([title or 'Engine vs manual costing']); ws['A1'].font = Font(bold=True, size=13)
    ws.append([f"Manual costing sheet: {c.get('sheet')}"])
    if c.get('warning'): ws.append([c['warning']])
    ws.append([])
    sc = c.get('score') or {}
    ws.append(['Accuracy vs R&D', 'Share']); ws.cell(ws.max_row, 1).font = bold
    for k, label in (('identified', 'Breakdown: R&D lines the engine found'), ('size', 'Sizing: T, W, L agree'),
                     ('size_as_drawn', 'Sizing as drawn (before R&D sizing): T, W, L agree'),
                     ('size_off_by_spare_only', "Sizes that differ by R&D's spare only (R&D = drawn + 0 to 25 mm)"), ('mat', 'Material agrees'),
                     ('q', 'Quantity agrees'), ('part', 'Part agreement (all five fields)'), ('precision', 'Engine parts R&D also has')):
        if sc.get(k) is not None:
            ws.append([label, sc[k]]); ws.cell(ws.max_row, 2).number_format = '0%'
    ws.append(['R&D lines / engine parts', f"{sc.get('n_rd')} / {sc.get('n_mine')}"]); ws.append([])
    ws.append(['Price', 'Engine', 'Manual', 'Difference', 'Difference %']); ws.cell(ws.max_row, 1).font = bold
    for t in (c.get('totals') or {}).values():
        ws.append([t['label'], t['engine'], t['manual'], t['diff'], t['diff_pct'] / 100 if t.get('diff_pct') is not None else None])
        ws.cell(ws.max_row, 5).number_format = '0.0%'
    ws.append([]); ws.append(['Cost line (USD)', 'Engine', 'Manual', 'Difference']); ws.cell(ws.max_row, 1).font = bold
    for v in (c.get('summary') or {}).values():
        if v.get('engine') or v.get('manual'): ws.append([v['label'], v.get('engine'), v.get('manual'), v.get('diff')])
    if c.get('volumes'):
        ws.append([]); ws.append(['Volume by material (m3, T x W x L x qty)', 'Engine', 'Manual', 'Difference', 'Difference %']); ws.cell(ws.max_row, 1).font = bold
        for v in c['volumes']:
            ws.append([v['material'], v['engine_m3'], v['manual_m3'], v['diff_m3'], v['diff_pct'] / 100 if v.get('diff_pct') is not None else None])
            for k in (2, 3, 4): ws.cell(ws.max_row, k).number_format = '0.00000'
            ws.cell(ws.max_row, 5).number_format = '0.0%'
    if c.get('by_confidence'):
        ws.append([]); ws.append(['Engine confidence', 'Parts paired with R&D', 'Exactly the same', 'Share']); ws.cell(ws.max_row, 1).font = bold
        for lv in ('high', 'medium', 'low', 'not checked'):
            b = c['by_confidence'].get(lv)
            if b: ws.append([lv, b['paired'], b['exact'], b['exact'] / b['paired'] if b['paired'] else None]); ws.cell(ws.max_row, 4).number_format = '0%'
    ws.column_dimensions['A'].width = 40
    for col in 'BCDE': ws.column_dimensions[col].width = 14

    fields = ('material', 'T', 'W', 'L', 'qty')

    def line(ws, p, with_conf):
        mv, ev = p.get('manual_v') or [None] * 5, p.get('engine_v') or (p['held']['v'] if p.get('held') else [None] * 5)
        eng = p.get('engine') or (f"NOT COSTED in the engine: {p['held']['name']} ({p['held']['why']})" if p.get('held') else 'MISSING in the engine')
        row = [p.get('manual') or '', *mv, eng, *ev, ', '.join(p.get('differs') or []) or 'same',
               p.get('cost_manual'), p.get('cost_engine'), p.get('cost_diff'), p.get('manual_m3'), p.get('engine_m3'),
               round((p.get('engine_m3') or 0) - (p.get('manual_m3') or 0), 5) if p.get('engine_m3') is not None or p.get('manual_m3') is not None else None]
        if with_conf: row += [p.get('confidence') or '', ' | '.join(p.get('reasons') or [])]
        ws.append([ILLEGAL_CHARACTERS_RE.sub('', v) if isinstance(v, str) else v for v in row])
        r = ws.max_row
        for i, f in enumerate(fields):
            if f in (p.get('differs') or []) and p.get('manual'):
                ws.cell(r, 2 + i).fill = red
                if p.get('engine'): ws.cell(r, 8 + i).fill = red
        if not p.get('engine'): ws.cell(r, 7).fill = red; ws.cell(r, 7).font = bold

    cols = ['Manual line', 'Mat', 'T', 'W', 'L', 'Qty', 'Engine part', 'Mat', 'T', 'W', 'L', 'Qty', 'What differs', 'Cost manual', 'Cost engine', 'Cost effect',
            'm3 manual', 'm3 engine', 'm3 difference']
    widths = [34, 6, 7, 7, 7, 6, 34, 6, 7, 7, 7, 6, 26, 12, 12, 12, 11, 11, 12]
    ws = wb.create_sheet('Where it went wrong'); header(ws, cols, widths)
    for p in c.get('biggest') or []: line(ws, p, False)
    ws = wb.create_sheet('All lines'); header(ws, cols + ['Engine confidence', 'Why this confidence'], widths + [12, 70])
    for p in c.get('parts') or []: line(ws, p, True)
    ws = wb.create_sheet('Only in the engine'); header(ws, ['Engine part', 'Cost engine (USD)', 'm3 engine'], [40, 16, 12])
    for x in c.get('extra') or []: ws.append([ILLEGAL_CHARACTERS_RE.sub('', x['engine'] or ''), x.get('cost_engine'), x.get('engine_m3')])
    for w in wb.worksheets:
        for row in w.iter_rows():
            for cell in row: cell.alignment = Alignment(vertical='top')
    wb.save(path)


def write(out_dir, bom_final, engine_xlsx, manual_xlsx, sheet='Tgl - Ket', breakdown=None, title=''):
    import os
    c = compare(bom_final, engine_xlsx, manual_xlsx, sheet, breakdown)
    with open(os.path.join(out_dir, 'compare.json'), 'w', encoding='utf-8') as f: json.dump(c, f, indent=1, default=str)
    to_xlsx(c, os.path.join(out_dir, 'compare.xlsx'), title)
    return c
