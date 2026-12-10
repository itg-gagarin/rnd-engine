"""What the engine read from the DWG (owner, 10 Dec 2026: "get me the output that comes after the DWG is extracted, so I can
see where we got it wrong"). Written after step 1 of every run, from the same data the agents and the checks use:

  drawing_read.xlsx  Summary (counts), Views (every group of lines the engine found: where, how big, the dimensions and
                     texts inside it), Dimensions (every dimension value, the view it belongs to and the two points it
                     measures between), Texts, Notes and
                     pictures (what the notes reader must read), Blocks (inserted symbols by name)
  drawing_read.png   every view group as the engine sees it: its lines, with each dimension value written where the
                     drawing puts it

Nothing here changes the costing; a problem here never stops the run (run_product catches it)."""
import collections, os, re

LINE_CAP = 6000            # lines drawn per view in the picture (the longest), to keep the picture readable and small


def clean(t):
    """MTEXT formatting codes out: '\\fArial|b0|i0;\\H7.62;Grain' -> 'Grain'."""
    t = re.sub(r'\\[A-Za-z][^;\\]*;', '', str(t or ''))
    t = re.sub(r'\\P', ' ', t)
    return re.sub(r'[{}]', '', t).strip()


def _xy(at):
    """(x, y) rounded, or blanks when the drawing gives no usable position"""
    try: return round(at[0], 1), round(at[1], 1)
    except (TypeError, IndexError): return None, None


def tables(ent, inv, objs=None, repairs=None):
    """Rows for the workbook (plain lists), from entities.build and inventory.inventory."""
    gid = {}
    for g in ent['groups']:
        for d in g.get('dims') or []: gid[d] = g['id']
        for t in g.get('texts') or []: gid[t] = g['id']
    dims = {d['id']: d for d in ent['dims']}
    texts = {t['id']: t for t in ent['texts']}
    views = []
    for g in ent['groups']:
        x0, y0, x1, y1 = g['box']
        vals = sorted({round(dims[d]['value'], 1) for d in g.get('dims') or [] if d in dims and isinstance(dims[d].get('value'), (int, float))})
        views.append([g['id'], g.get('sheet'), round(g.get('w') or x1 - x0, 1), round(g.get('h') or y1 - y0, 1), g.get('lines'),
                      len(g.get('dims') or []), ', '.join(f'{v:g}' for v in vals)[:2000],
                      ' | '.join(clean(texts[t]['text']) for t in g.get('texts') or [] if t in texts)[:2000],
                      round(x0, 1), round(y0, 1), round(x1, 1), round(y1, 1)])
    def direction(sp):
        if not sp: return ''
        dx, dy = abs(sp[1][0] - sp[0][0]), abs(sp[1][1] - sp[0][1])
        return 'across' if dx > 5 * dy else ('up' if dy > 5 * dx else 'slanted')
    dim_rows = [[d['id'], d.get('value'), gid.get(d['id'], 'outside every view'), direction(d.get('span')),
                 *((d.get('span') or [[None, None]])[0]), *((d.get('span') or [None, [None, None]])[1]), *_xy(d.get('at')), clean(d.get('text'))]
                for d in ent['dims']]
    text_rows = [[t['id'], clean(t['text']), gid.get(t['id'], 'outside every view'), *_xy(t.get('at')), t.get('h')] for t in ent['texts']]
    notes = [[n.get('id', ''), 'note', clean(n.get('text') or n.get('msg') or n)] for n in (inv or {}).get('notes') or [] if n]
    notes += [[p.get('id', ''), 'picture', f"{p.get('kind', '')} {p.get('size', '')}".strip()] for p in (inv or {}).get('pictures') or [] if isinstance(p, dict)]
    blocks = []
    if objs:
        byh = {}
        for o in objs:
            if o.get('object') == 'BLOCK_HEADER' and o.get('handle'): byh[o['handle'][-1]] = o.get('name')
        names = collections.Counter()
        for o in objs:
            if o.get('entity') == 'INSERT':
                bh = o.get('block_header')
                names[byh.get(bh[-1]) if isinstance(bh, list) and bh else o.get('name') or '?'] += 1
        blocks = [[n or '?', c] for n, c in names.most_common()]
    s = ent.get('summary') or {}
    summary = [['Sheets', s.get('sheets')], ['View groups (groups of lines read as one view)', s.get('groups')], ['Lines', s.get('lines')],
               ['Dimensions', s.get('dims')], ['Texts', s.get('texts')], ['Notes and pictures to read', len(notes)],
               ['Inserted blocks (symbols)', sum(c for _, c in blocks)],
               ['Dimensions outside every view', sum(1 for r in dim_rows if r[2] == 'outside every view')],
               ['Damaged values repaired by the reader', len(repairs or [])]]
    return dict(summary=summary, views=views, dims=dim_rows, texts=text_rows, notes=notes, blocks=blocks)


def write_xlsx(t, path, title=''):
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
    cl = lambda v: ILLEGAL_CHARACTERS_RE.sub('', v) if isinstance(v, str) else v
    wb = openpyxl.Workbook()
    head, bold = PatternFill('solid', fgColor='E6EDE8'), Font(bold=True)

    def sheet(name, cols, widths, rows, first=False):
        ws = wb.active if first else wb.create_sheet(name)
        ws.title = name
        if title and first:
            ws.append([title]); ws['A1'].font = Font(bold=True, size=13); ws.append([])
        ws.append(cols)
        hr = ws.max_row
        for i, w in enumerate(widths, 1):
            ws.cell(hr, i).font = bold; ws.cell(hr, i).fill = head
            ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
        ws.freeze_panes = f'A{hr + 1}'                     # (ws.cell() would create row hr + 1 and leave it blank)
        for r in rows: ws.append([cl(v) for v in r])

    sheet('Summary', ['What the engine read', 'Count'], [48, 12], t['summary'], first=True)
    sheet('Views', ['View group', 'Sheet', 'Width (mm)', 'Height (mm)', 'Lines', 'Dimensions', 'Dimension values in it', 'Texts in it',
                    'x0', 'y0', 'x1', 'y1'], [11, 7, 11, 11, 8, 11, 60, 60, 11, 11, 11, 11], t['views'])
    sheet('Dimensions', ['Id', 'Value (mm)', 'View group', 'Measures', 'From x', 'From y', 'To x', 'To y', 'Text x', 'Text y', 'Style / text'],
          [8, 11, 18, 10, 11, 11, 11, 11, 11, 11, 30], t['dims'])
    sheet('Texts', ['Id', 'Text', 'View group', 'x', 'y', 'Height'], [8, 70, 18, 11, 11, 8], t['texts'])
    sheet('Notes and pictures', ['Id', 'Kind', 'Text'], [8, 10, 100], t['notes'])
    sheet('Blocks', ['Block (symbol) name', 'Times inserted'], [40, 14], t['blocks'])
    wb.save(path)


def write_png(ent, segs, path, title=''):
    """One panel per view group: its lines and its dimension values at their places."""
    import math
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    groups = ent['groups']
    if not groups: return
    dims = {d['id']: d for d in ent['dims']}
    n = len(groups); cols = min(4, n); rows = math.ceil(n / cols)
    fig, axs = plt.subplots(rows, cols, figsize=(5.2 * cols, 4.6 * rows), squeeze=False)
    for ax in axs.flat: ax.axis('off')
    for ax, g in zip(axs.flat, groups):
        idx = g.get('seg_idx') or []
        ss = [segs[i] for i in idx if i < len(segs)]
        if len(ss) > LINE_CAP: ss = sorted(ss, key=lambda s: -math.hypot(s[1][0] - s[0][0], s[1][1] - s[0][1]))[:LINE_CAP]
        for a, b in ss: ax.plot([a[0], b[0]], [a[1], b[1]], color='0.25', lw=0.35)
        for d in g.get('dims') or []:
            if d in dims and isinstance(dims[d].get('value'), (int, float)) and None not in _xy(dims[d].get('at')):
                x, y = dims[d]['at'][:2]; ax.text(x, y, f"{dims[d]['value']:g}", color='#b5471b', fontsize=6, ha='center', va='center')
        x0, y0, x1, y1 = g['box']
        ax.set_xlim(x0 - 20, x1 + 20); ax.set_ylim(y0 - 20, y1 + 20); ax.set_aspect('equal')
        ax.set_title(f"{g['id']} · {round(g.get('w') or x1 - x0)} x {round(g.get('h') or y1 - y0)} mm · {len(g.get('dims') or [])} dims", fontsize=9)
    if title: fig.suptitle(title, fontsize=11)
    fig.tight_layout(); fig.savefig(path, dpi=110); plt.close(fig)


def write(out, dwg_json, segs, inv, objs=None):
    """Both files into out/ (the run's outputs). dwg_json: work/drawing.json; segs: run_product.convert's segments."""
    from . import entities as E
    ent = E.build(dwg_json, segs, inv)
    rep = dwg_json + '.repairs'
    repairs = open(rep).read().splitlines() if os.path.exists(rep) else []
    if objs is None:
        from .inventory import load
        objs = load(dwg_json)
    write_xlsx(tables(ent, inv, objs, repairs), os.path.join(out, 'drawing_read.xlsx'), 'What the engine read from the drawing')
    write_png(ent, segs, os.path.join(out, 'drawing_read.png'), 'View groups as the engine reads them (red: dimension values)')
    return ent
