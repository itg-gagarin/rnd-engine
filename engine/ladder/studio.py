"""Files for the platform's Costing studio screen, written at the end of a run (next to the real outputs).

  breakdown.json  every part with its confidence (high / medium / low / not checked) and the reasons
  redraw.json     per view: the drawing's lines and the engine's parts, in drawing coordinates, for an interactive check
  costing.json    line costs and the price summary, read from the recalculated MBF (the same numbers as the download)

Confidence (strict since 17 Dec 2026, owner: 'high should mean 100 %, not around 80 %; make it strict so it shows what we lack'):
  high      every check passes: the part's outline lies on drawn lines (>= confidence.high_support, 95 %) in at least
            confidence.high_views views (2: the third size is confirmed, not guessed), every copy is drawn (boxes = quantity),
            every size cites a source on the drawing (no 'none'), and nothing about the part is open for R&D
  medium    the drawing shows it (>= 60 % of its outline in a view, or a written dimension states its size) but one of the
            high checks fails: the reasons list which
  low       less than reconcile.part_support_flag_below (30 %) of its outline on the drawing, or no position on it
  not checked  the run stopped before the drawing check (stages 3-4)
Before 17 Dec 2026 'high' needed only 60 % in one view or one written dimension: parts R&D said do not exist read high.
The open questions are still listed apart (open)."""
import json, math, os

from . import settings as ST

HIGH_SUPPORT = 0.6
MAX_SEGMENTS_PER_VIEW = 20000


def _part_flags(flags, p):
    """open flags on this part. A flag's part may be missing, empty or not a name (a list, a dict): never a crash."""
    keys = {p.get('id'), p.get('name')}
    return [f for f in flags or [] if isinstance(f, dict) and f.get('sev') in ('FLAG', 'BLOCK') and isinstance(f.get('part'), str) and f.get('part') in keys]


def _msg(f):
    return str(f.get('msg') or '') if isinstance(f, dict) else str(f)


def confidence(p, support, flags, checked):
    """(level, reasons, open) for one part. open: the part's open flags (messages), shown apart from the level."""
    if p['role'] == 'assembly':
        return None, [], []
    own = [_msg(f)[:160] for f in _part_flags(flags, p)[:4]]
    pdf = p.get('pdf') if isinstance(p.get('pdf'), dict) else None
    if pdf:                                    # D-67: a part read from an R&D working-drawing sheet (PDF): its title block and bold sizes
        drawn = pdf.get('drawn') or {}
        on_line = [k for k, v in drawn.items() if v == 'drawn']
        reasons = [f"R&D working drawing, sheet {pdf.get('sheet') or '?'} (PDF page {pdf.get('page')}): name, quantity and material from its title block, "
                   f"sizes from its bold numbers"]
        if drawn: reasons.append(f"{len(on_line)} of {len(drawn)} sizes agree with their own dimension line" +
                                 (' (' + '; '.join(f'{k} {v}' for k, v in drawn.items() if v != 'drawn') + ')' if len(on_line) < len(drawn) else ''))
        bad = list(pdf.get('flags') or []) + ([] if p.get('qty') else ['not costed'])
        if bad: return 'low', reasons + bad[:3], own
        return 'high', reasons, own
    if not checked:
        return 'not checked', ['the run stopped before the drawing check (stages 3-4)'], own
    reasons = []
    best = (support or {}).get('best')
    low = ST.get('reconcile', 'part_support_flag_below')
    dims = (support or {}).get('dimensioned') or {}
    round_part = (support or {}).get('shape', 'box') != 'box'
    if best is None:
        level = 'low'; reasons.append('no position on the drawing: the size was not checked against it')
    else:
        what = 'of the sides of its box are reached by drawn lines (round part)' if round_part else 'of its outline lies on drawing lines'
        reasons.append(f'{round(100 * best)}% {what}' +
                       (' (' + ', '.join(f'{v} {round(100 * s)}%' for v, s in (support.get('support') or {}).items()) + ')' if support.get('support') else ''))
        level = 'medium' if best >= low else 'low'          # 'high' only after every strict check below
    if dims:
        reasons.append('a written dimension states its size: ' + '; '.join(f"{v} {', '.join(d)}" for v, d in list(dims.items())[:3]))
        if level == 'low': level = 'medium'
    if level == 'medium':                                  # high only when every check passes; the ones that fail are listed
        hs, hv = ST.get('confidence', 'high_support'), int(ST.get('confidence', 'high_views'))
        views_ok = [v for v, s in ((support or {}).get('support') or {}).items() if s >= hs]
        miss = []
        if len(views_ok) < hv: miss.append(f'on drawn lines in {len(views_ok)} view(s), {hv} needed at {round(100 * hs)}%')
        n = p.get('qty') or 0
        try: n = int(round(float(n)))
        except (TypeError, ValueError): n = 0
        if p.get('geo') is not None and len(p.get('geo') or []) < n: miss.append(f"{len(p.get('geo') or [])} of {n} pieces drawn")
        src = p.get('src') if isinstance(p.get('src'), dict) else {}
        unsourced = [k for k in ('T', 'W', 'L') if str(src.get(k, '')).lower() == 'none']
        if unsourced: miss.append('no source on the drawing for ' + ', '.join(unsourced))
        if own: miss.append(f'{len(own)} open question(s) for R&D')
        if not miss: level = 'high'
        else: reasons.append('not high: ' + '; '.join(miss))
    ev = p.get('evidence')
    if ev: reasons.append({'ML': 'size or material from the material list', 'G': 'measured on the drawing', 'GEN': 'generated from the key numbers',
                           'R': 'from a rule'}.get(ev, f'evidence: {ev}'))
    return level, reasons, own


def breakdown(bom, support_rows, flags, log, checked):
    sup = {r['id']: r for r in support_rows or []}
    changes = {}
    for c in log or []:
        if not isinstance(c, dict): continue
        key = c.get('part') if isinstance(c.get('part'), str) else str(c.get('part'))
        changes.setdefault(key, []).append(dict(rule=c.get('rule'), code=c.get('code'), field=c.get('field'), old=c.get('old'), new=c.get('new')))
    parts, count = [], {}
    for p in bom['parts']:
        try:
            level, reasons, own = confidence(p, sup.get(p.get('id')), flags, checked)
        except Exception as e:                 # one odd part must not lose the whole list (owner, 10 Dec 2026: blank costing page)
            level, reasons, own = ('not checked' if p.get('role') != 'assembly' else None), [f'confidence could not be worked out: {type(e).__name__}: {e}'[:200]], []
        if level: count[level] = count.get(level, 0) + 1
        parts.append(dict(id=p['id'], asm=p.get('asm'), name=p['name'], role=p['role'], T=p.get('T_drawn', p.get('T')), T_cost=p.get('T'), W=p.get('W'), L=p.get('L'), qty=p.get('qty'),
                          mat=p.get('mat'), visible=p.get('visible'), evidence=p.get('evidence'), drawn=p.get('geo') or [],
                          support=(sup.get(p['id']) or {}).get('best'), confidence=level, reasons=reasons, open=own,
                          dimensioned=(sup.get(p['id']) or {}).get('dimensioned') or {},
                          changes=changes.get(p['name'], []) + changes.get(p['id'], []), note=(p.get('note') or '')[:600],
                          **({'proof': p['proof']} if p.get('proof') else {}),
                          **({'edited': True} if any('edited on screen' in str(v) for v in (p.get('locked') or {}).values()) else {}),
                          **({'ai': p['ai']} if p.get('ai') else {}),
                          **({'pdf': {k: p['pdf'].get(k) for k in ('page', 'sheet', 'drawn', 'premilling', 'size_from', 'flags', 'yield', 'material', 'qty',
                                                                   'mark', 'colour_options', 'ai_note')}}
                             if isinstance(p.get('pdf'), dict) else {})))
    general = [_msg(f)[:240] for f in flags or [] if isinstance(f, dict) and f.get('sev') in ('FLAG', 'BLOCK') and not f.get('part')]
    return dict(parts=parts, counts=count, open_general=general[:30], checked=checked,
                rule=dict(high=f'a written dimension states its size, or support >= {HIGH_SUPPORT}', medium=f'support {ST.get("reconcile", "part_support_flag_below")} - {HIGH_SUPPORT}',
                          low=f'support below {ST.get("reconcile", "part_support_flag_below")} or no position on the drawing'))


def redraw(bom, views, segs):
    """Per view: drawing lines inside the view's box and the parts' rectangles, all in drawing coordinates."""
    from .redraw import rects
    out = []
    for name, v in views.items():
        x0, y0, x1, y1 = v.get('box') or (None,) * 4
        if x0 is None: continue
        lines = []
        for (a, b) in segs:
            if max(a[0], b[0]) >= x0 and min(a[0], b[0]) <= x1 and max(a[1], b[1]) >= y0 and min(a[1], b[1]) <= y1:
                lines.append([round(a[0], 1), round(a[1], 1), round(b[0], 1), round(b[1], 1)])
        if len(lines) > MAX_SEGMENTS_PER_VIEW:          # keep the longest lines when a view is very dense
            lines.sort(key=lambda s: -math.hypot(s[2] - s[0], s[3] - s[1])); lines = lines[:MAX_SEGMENTS_PER_VIEW]
        parts = [dict(id=r['id'], name=r['name'], asm=r['asm'], r=[round(x, 1) for x in r['r']]) for r in rects(bom, v)]
        out.append(dict(name=name, box=[x0, y0, x1, y1], axes=v.get('axes'), lines=lines, parts=parts))
    return dict(views=out)


SUMMARY_ROWS = [  # (template row, key, label): the MBF rev 30-10-26 rows, column W; each line is found by its label (mbf_read)
    (268, 'mdf', 'MDF'), (269, 'particle_board', 'Particle board'), (270, 'plywood', 'Plywood'), (271, 'lvl', 'LVL'),
    (272, 'veneer', 'Veneer'), (273, 'finishing', 'Finishing'), (274, 'hardware', 'Hardware'), (275, 'packing', 'Packing'),
    (277, 'dm', 'Direct material'), (279, 'dlc', 'Direct labour'), (280, 'foh', 'Factory overhead'), (281, 'margin', 'Margin'),
    (282, 'defect', 'Defective allowance'), (283, 'price', 'Price'), (284, 'added', 'Added cost'), (286, 'program', 'Program'),
    (287, 'agent', 'Agent commission'), (288, 'selling', 'Selling price')]


def costing(xlsx, sheet=None):
    """Line costs and the summary from the recalculated MBF. Board lines: TOTAL (R) is USD. Solid lines: R is m3,
    priced with the species' USD per m3 from the summary block. Finishing per line: Z (USD). sheet: the costing's sheet in
    a workbook with several (R&D's own files); the summary lines are found by their labels (mbf_read)."""
    import openpyxl
    from . import mbf_read as MR
    from .mbf_read import summary_cells
    wb = openpyxl.load_workbook(xlsx, data_only=True, read_only=False)
    ws = wb[sheet] if sheet and sheet in wb.sheetnames else (wb['Tgl - Ket'] if 'Tgl - Ket' in wb.sheetnames else wb.worksheets[0])
    num = lambda v: float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    cells = summary_cells(ws)
    species = {}
    for r, code_cell in zip(cells['_wood_rows'], ('A15', 'C15', 'H15', 'O15')):
        species[ws[code_cell].value] = dict(name=ws[f'S{r}'].value, usd_per_m3=num(ws[f'AC{r}'].value), m3=num(ws[f'W{r}'].value), usd=num(ws[f'Z{r}'].value))
    lines, asm = [], None
    for r in range(18, 143):                       # parts rows of the form (veneer from 145, hardware from 197: below)
        name = ws[f'B{r}'].value
        if not name: continue
        T, W, L, qty = (num(ws[f'{c}{r}'].value) for c in 'DEFG')
        wood, board = ws[f'H{r}'].value, ws[f'I{r}'].value
        total, fin = num(ws[f'R{r}'].value), num(ws[f'Z{r}'].value)
        if wood is None and board is None and ws[f'K{r}'].value is None and total is None:
            asm = name                                     # an assembly heading row
            lines.append(dict(row=r, kind='assembly', name=name, T=T, W=W, L=L, qty=qty, finishing_usd=fin, fin_code=ws[f'V{r}'].value))
            continue
        sp = species.get(wood) if wood else None
        material = (total * sp['usd_per_m3'] if sp and total is not None and sp.get('usd_per_m3') else None) if wood else total
        lines.append(dict(row=r, kind='part', asm=asm, name=name, T=T, W=W, L=L, qty=qty, wood=wood, board=board,
                          volume_m3=total if wood else None, material_usd=round(material, 4) if material is not None else None,
                          finishing_usd=fin, fin_code=ws[f'V{r}'].value,
                          # what the screen needs to cost an edited size at once (owner, 23 Dec 2026): a board's USD per sheet (L)
                          # and pieces per sheet (O), the finishing rate per m2 (X)
                          sheet_usd=num(ws[f'L{r}'].value), per_sheet=num(ws[f'O{r}'].value), fin_rate=num(ws[f'X{r}'].value)))
    summary = [dict(key=k, label=lab, usd=num(ws[cells[k][0]].value) if cells[k][0] else None,
                    factor=num(ws[cells[k][1]].value) if cells[k][1] else None) for r, k, lab in SUMMARY_ROWS]
    for x in summary:                                  # 'Direct material' means the whole of it on both revisions of the form
        if x['key'] == 'dm': x['usd'] = MR.direct_material(ws, cells)
    wood_rows = [dict(key=f'wood_{c}', label=f"Solid wood {s['name']}", usd=s['usd'], m3=s['m3']) for c, s in species.items() if s.get('usd')]
    # hardware lines (rows 197-263 of the engine's form: name, qty, cost per piece and total in IDR), in USD as the summary counts
    # them (total / FX x (1 + the hardware uplift AC274)): the parts breakdown lists them (owner, 16 Dec 2026)
    fx = num(ws['W276'].value) or 0
    up = num(ws['AC274'].value) or 0
    hardware = []
    for r in range(197, 264):
        name = ws[f'B{r}'].value
        if not name or str(name).strip().upper() in ('HARDWARE', 'NO'): continue
        qty, price, total = num(ws[f'G{r}'].value), num(ws[f'H{r}'].value), num(ws[f'L{r}'].value)
        hardware.append(dict(row=r, name=str(name), qty=qty, price_idr=price, total_idr=total,
                             usd=round(total / fx * (1 + up), 4) if total is not None and fx else None, note=ws[f'AC{r}'].value))
    return dict(lines=lines, hardware=hardware, summary=wood_rows + summary, fx_idr_per_usd=num(ws['W276'].value), dm_share=num(ws['T278'].value), species=species,
                board_prices=_board_prices(wb, ws))


def _board_prices(wb, ws):
    """USD per sheet of each board the form prices, by board code and thickness, for the costing's month (Matrix Price D7:AC145,
    the columns the form's L column looks up): an edited thickness is priced on screen before the costing is made again"""
    if 'Matrix Price' not in wb.sheetnames: return {}
    mp = wb['Matrix Price']
    month = ws['AC2'].value
    col = next((c for c in range(4, 30) if month is not None and mp.cell(4, c).value == month), None)
    if col is None: return {}
    names = {str(mp.cell(1, c).value).strip().lower(): str(mp.cell(2, c).value).strip() for c in range(4, 11) if mp.cell(1, c).value and mp.cell(2, c).value}
    out = {}
    for r in range(7, 146):
        b, t, v = mp.cell(r, 2).value, mp.cell(r, 3).value, mp.cell(r, col).value
        if b is None or not isinstance(t, (int, float)) or not isinstance(v, (int, float)): continue
        for code, name in names.items():
            if str(b).strip() == name: out.setdefault(code, {})[f'{float(t):g}'] = v
    return out


def write(out, bom, views=None, segs=None, support_rows=None, flags=None, log=None, checked=False, xlsx=None):
    """Write the studio files; never fails the run (a problem here is logged into the file instead)."""
    def dump(name, fn):
        try:
            data = fn()
        except Exception as e:                 # the screen shows the problem; the engine run itself is unaffected
            data = dict(error=f'{type(e).__name__}: {e}'[:300])
        with open(os.path.join(out, name), 'w', encoding='utf-8') as f: json.dump(data, f, default=str, separators=(',', ':'))
    dump('breakdown.json', lambda: breakdown(bom, support_rows, flags, log, checked))
    if views and segs: dump('redraw.json', lambda: redraw(bom, views, segs))
    if xlsx and os.path.exists(xlsx): dump('costing.json', lambda: dict(costing(xlsx), finishing_system=bom.get('finishing_system') or None))
