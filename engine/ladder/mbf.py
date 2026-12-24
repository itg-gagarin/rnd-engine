"""Write an engine BOM into the Integra Material Breakdown Form (rev 30-10-26) and recalculate."""
import json, os, subprocess, sys, tempfile
from . import woods as WD

HERE = os.path.dirname(os.path.abspath(__file__))
RECALC = os.environ.get('MBF_RECALC', os.path.join(HERE, '..', 'tools', 'recalc.py'))


def header(b):
    sz, ct = b['size'], b.get('carton') or {}
    h = {'G6': sz['W'], 'J6': sz['D'], 'N6': sz['H'], 'G8': ct.get('L', sz['W'] + 95), 'J8': ct.get('W', sz['D'] + 95), 'N8': ct.get('H', sz['H'] + 120),
         'G5': b['product'], 'G2': b.get('buyer', ''), 'G4': b.get('series', ''), 'V3': b.get('material_note', '')}
    if b.get('finishing_system') and b['finishing_system'] != 'none': h['Y16'] = b['finishing_system']
    return h


# Room in the MBF form (rev 30-10-26, sheet 'Tgl - Ket'): parts rows 18-142, veneer rows 145-194, hardware rows 197-263,
# or rows 281-292 when the buyer costs hardware as ADDED COST (hw_block 'added', rule N21 / buyer table).
PART_ROWS, VENEER_ROWS, HW_ROWS, ADDED_ROWS = 125, 50, 67, 12


def fold(HW, room):
    """Hardware lines beyond the room: the costliest (qty x price) stay as they are, the rest become one line
    'Other hardware' with qty 1 and the price of all of them together, so the total is exactly the same; its note lists
    every item. Lines without a price cost nothing either way."""
    cost = lambda h: (h[1] or 0) * (h[2] or 0)
    keep = set(sorted(range(len(HW)), key=lambda i: -cost(HW[i]))[:room - 1])
    rest = [HW[i] for i in range(len(HW)) if i not in keep]
    total = sum(cost(h) for h in rest)
    note = 'Other hardware, ' + str(len(rest)) + ' items (each qty x price): ' + '; '.join(
        f"{h[0]} x{h[1]}" + (f" @ {h[2]}" if h[2] is not None else ' (no price)') for h in rest)
    return [HW[i] for i in range(len(HW)) if i in keep] + [('Other hardware (' + str(len(rest)) + ' items, see note)', 1, total or None, note[:2000])]


def fit(C, V, HW, hw_room=HW_ROWS):
    """Fit the lines into the form's rows. An AI draft can be longer than any hand-written parts file (owner's failed
    run, 10 Dec 2026). In order, only as far as needed: drop the blank rows between assemblies; merge lines that are the
    same part in the same assembly (same name, sizes and material: quantities added); merge veneer and hardware lines of
    the same item. Totals are unchanged. Still too long: a clear error saying which list and by how much."""
    def merge(items, key, qty_at):
        """qty_at: the positions that add up when two lines merge (a quantity; for veneer the face, back and edge
        side counts, each priced linearly in the form: area x price x sides)"""
        out, seen = [], {}
        for it in items:
            if it is None: out.append(None); continue
            k = key(it)
            if k in seen:
                j = seen[k]; t = list(out[j])
                for q in qty_at:
                    t += [0] * (q + 1 - len(t))
                    t[q] = (t[q] or 0) + ((it[q] if q < len(it) else 0) or 0)
                out[j] = tuple(t)
            else:
                seen[k] = len(out); out.append(it)
        return out
    notes = []
    if len(C) > PART_ROWS:
        C = [c for c in C if c is not None]; notes.append('blank rows between assemblies dropped')
    if len(C) > PART_ROWS:
        groups, cur = [], []
        for c in C:                                        # merge only inside an assembly (an assembly row starts a group)
            if c[0] == 'asm' and cur: groups.append(cur); cur = []
            cur.append(c)
        groups.append(cur)
        C = [x for g in groups for x in merge(g, lambda c: tuple(c[:5]) if c[0] == 'asm' else (c[0], c[1], c[2], c[3], c[5], c[6], c[8:]), [4])]
        notes.append('repeated parts merged')
    if len(V) > VENEER_ROWS:
        V = merge(V, lambda v: tuple(v[:3]), [3, 4, 5]); notes.append('repeated veneer lines merged')
    if len(HW) > hw_room:
        HW = merge(HW, lambda h: (str(h[0]).strip().lower(), h[2]), [1]); notes.append('repeated hardware merged')
    if len(HW) > hw_room:
        HW = fold(HW, hw_room); notes.append(f'least costly hardware lines combined into one (same total), the form holds {hw_room}')
    over = [f'{what}: {n} lines, the form holds {room}' for what, n, room in
            (('parts', len(C), PART_ROWS), ('veneer', len(V), VENEER_ROWS)) if n > room]
    if over:
        raise ValueError('The breakdown does not fit the MBF form (' + '; '.join(over) + '). Check the draft for repeated or split parts.')
    return C, V, HW, notes


LOOSE_HEADING = 'PARTS WITHOUT AN ASSEMBLY'


def spec_source(b):
    C, asm = [], None
    groups = {}
    for p in b['parts']:
        groups.setdefault(p.get('asm'), []).append(p)
    # an assembly's parts carry its 'asm'; the heading row's name can differ from it (NI2 run 31, 16 Dec 2026: heading
    # 'carcass / front frame' over parts with asm 'carcass'): grouping by the heading's name left 17 of 30 parts out of the
    # costing. The heading's own asm is the key; any group still not written follows at the end, so no part is ever dropped.
    order = [p.get('asm') or p['name'] for p in b['parts'] if p['role'] == 'assembly']
    order += [a for a in groups if a not in order and a is not None] + [None]
    for a in dict.fromkeys(order):
        ps = groups.get(a, [])
        for p in ps:
            if p['role'] == 'assembly':
                if b.get('finishing_system') == 'none': p = dict(p, fin=None)     # no finishing on this costing (edited on screen)
                blank = lambda v: None if not v else v     # an assembly heading without a size: blank cells, never 0 (the form prices a 0 row: #N/A, live DR1 15 Dec 2026)
                C.append(('asm', p['name'], blank(p.get('T')), blank(p.get('W')), blank(p.get('L')), p['qty'], p.get('fin'), p.get('note', '')))
        if a is None and any(x['role'] == 'assembly' for x in b['parts']) and any(p['role'] != 'assembly' and p['qty'] for p in ps):
            # parts with no assembly come last: without a heading of their own the form shows them under the last assembly (Haven:
            # under RAKITAN PALET, 24 Dec 2026). A heading row with no size costs nothing.
            C.append(('asm', LOOSE_HEADING, None, None, None, 1, None, 'parts the drawing does not put in an assembly'))
        for p in ps:
            if p['role'] == 'assembly' or not p['qty']: continue
            wood = p['mat'].upper() if WD.is_solid(p['mat']) else None      # any wood the form prices (D-69)
            board = None if wood else p['mat']
            t = (p['name'], p['T'], p['W'], p['L'], p['qty'], wood, board, (p.get('note') or '')[:250])
            t = t + ('OFFCUT' if p.get('offcut') else '',)
            C.append(t + (p['fin_member'],) if p.get('fin_member') and b.get('finishing_system') != 'none' else t)
        C.append(None)
    written = sum(1 for t in C if t and t[0] != 'asm')
    expected = sum(1 for p in b['parts'] if p['role'] != 'assembly' and p['qty'])
    if written != expected:                                 # a check, so a part can never again disappear from a costing unseen
        raise ValueError(f'{expected - written} part lines were not written to the MBF (assembly names do not match); nothing was costed.')
    C, V, HW, fitted = fit(C, [tuple(v) for v in b['veneer']], [tuple(h) for h in b['hardware']],
                           ADDED_ROWS if b.get('hw_block', 'hardware') == 'added' else HW_ROWS)
    pk = b.get('packing', {})
    vb = pk.get('vboard')
    lines = ["M, MX, A, OFF = 'M', 'MX', 'asm', 'OFFCUT'", f"TITLE = {b.get('source_pass', 'engine')!r}",
             f"VFACE, VBACK, VEDGE = {b['veneer_codes']['face']}, {b['veneer_codes']['back']}, {b['veneer_codes']['edge']}",
             f"C = {C!r}", f"V = {V!r}", f"HW = {HW!r}",
             f"NOTES = {[(b['product'] + ' - engine pass ladder output', None), ('Sumber', b.get('source_pass', ''))] + ([('Fitted to the form', ', '.join(fitted))] if fitted else [])!r}",
             f"HW_BLOCK = {b.get('hw_block', 'hardware')!r}", f"PRICE_FACTORS = {b.get('price_factors') or {}!r}",
             f"HEADER = {header(b)!r}",
             f"WOOD_SLOTS = {tuple(WD.CODES[c][0] for c in WD.slots([p.get('mat') for p in b['parts'] if p.get('qty')])[0])!r}",
             f"STYRO_FACTOR = {pk.get('styro_factor', 0.4)!r}", f"MIDDLE_N = {pk.get('middle', 8)!r}", f"VBOARD = {vb!r}", f"PACK_SET = {pk.get('set_rows')!r}"]
    return '\n'.join(lines) + '\n'


def tidy(xlsx):
    """Template hygiene (no effect on totals): assembly header rows carry no material, so the per-row lookups
    L/O/R/S return #N/A - cleared, as on R&D's own sheets. AN285/AN286 multiply the label text ('Program',
    'Agent Commission') by the FX - corrected to the looked-up value in AL (template bug, flagged to R&D)."""
    import openpyxl
    wb = openpyxl.load_workbook(xlsx); ws = wb['Tgl - Ket']
    for r in range(18, 143):
        b = ws.cell(r, 2).value                       # an assembly heading: a name with no wood (H) and no board (I) code. Not only
        if isinstance(b, str) and b.strip() and not ws.cell(r, 8).value and not ws.cell(r, 9).value:   # 'RAKITAN ...': AI headings are 'top panel' (S1)
            for c in ('L', 'O', 'R', 'S'):
                ws[f'{c}{r}'].value = None
    for r in (285, 286):
        if ws[f'AN{r}'].value == f'=AM{r}*W276':
            ws[f'AN{r}'].value = f'=AL{r}*W276'
    strip_extra_costs(ws)
    wb.save(xlsx)


def strip_extra_costs(ws):
    """v0.7 (R&D request 27-11-2026): the price ends at SELLING PRICE (W288). The template's add-on lines are removed for every product:
    row 289 Total Test Cost Forecast (T289 = 1500 pcs forecast, W289 = H306), row 290 Total Transport & Custom & Shipping cost (W290 = H323),
    row 291 SELLING PRICE khusus HNM (= W288 + W289 + W290), and their calculation blocks B296:H306 (tests) and B307:H323 (transport).
    Nothing in W264:W288 referenced them, so the selling price is unchanged; the removal stops anyone reading W291 as the price."""
    from openpyxl.comments import Comment
    from openpyxl.cell.cell import MergedCell
    def clear(ref):
        if not isinstance(ws[ref], MergedCell): ws[ref].value = None
    for r in (289, 290, 291):
        for c in ('P', 'Q', 'R', 'S', 'T', 'U', 'V', 'W'):
            clear(f'{c}{r}')
    for r in range(296, 324):
        for c in 'BCDEFGH':
            clear(f'{c}{r}')
    ws['P289'].value = 'Test cost / transport / HNM lines removed (R&D 27-11-2026) - price = SELLING PRICE above'
    ws['P289'].comment = Comment('Removed by the engine v0.7: Total Test Cost Forecast, Total Transport&Custom&Shipping cost and '
                                 'SELLING PRICE khusus HNM (rows 289-291) and their blocks B296:H323. Not part of the BJS price.', 'engine')


def build(b, out_xlsx, price_book=None):
    """Build the MBF; with price_book (path to standards/price_books/*.json) the book is added as a new price month."""
    fd, sp = tempfile.mkstemp(suffix='.py'); os.close(fd)
    open(sp, 'w').write(spec_source(b))
    r = subprocess.run([sys.executable, os.path.join(HERE, 'mbf_builder.py'), out_xlsx, sp], capture_output=True, text=True)
    if r.returncode:                                       # say why, not only "exit status 1" (owner, 10 Dec 2026)
        last = [l for l in (r.stderr or '').strip().splitlines() if l.strip()][-1:] or ['no message']
        raise RuntimeError(f'The MBF form could not be written: {last[0][:300]}')
    tidy(out_xlsx)
    if b.get('finishing_uplift') is not None:     # v0.8: template adds +15 % on finishing (AC273); BJS R&D sheets add none (NI1, DR1)
        import openpyxl
        wb = openpyxl.load_workbook(out_xlsx); wb['Tgl - Ket']['AC273'].value = b['finishing_uplift']; wb.save(out_xlsx)
    pb = None
    if price_book:
        from . import pricebook
        pb = pricebook.apply(out_xlsx, price_book)
    r = subprocess.run([sys.executable, RECALC, out_xlsx, '200'], capture_output=True, text=True)
    os.remove(sp)
    try: out = json.loads(r.stdout)
    except Exception: out = dict(error=r.stdout[-300:] + r.stderr[-300:])
    if pb: out['price_book'] = pb
    return out
