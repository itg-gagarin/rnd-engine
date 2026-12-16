"""Find the price summary in an MBF sheet by its labels, not by fixed row numbers.

The engine writes the Integra MBF rev 30-10-26, whose summary sits in rows 264-288 (labels in column P, values in column W).
R&D's own workbooks are not always that revision: on NI2-01041 (comparison 32, 16 Dec 2026) R&D's file was another revision
('Sheet1', summary 3 rows lower, a DM line without hardware and packing, 'MARGINT', 'Agen com'); the fixed cells read a selling
price below the material cost and the tracker showed a price difference of the wrong sign. Each summary line is now found by its
label; the template's rows are used only on a sheet laid out as the template. `plausible` tells a caller when the numbers read
cannot belong to a real costing. (R&D's figures stay out of this public repository.)"""

# label (upper case, spaces collapsed, ':' dropped) -> key; matched on the whole label, or on its start where marked
LABELS = {
    'MDF': 'mdf', 'PARTICLE': 'particle_board', 'PLYWOOD': 'plywood', 'LVL': 'lvl', 'VENEER': 'veneer', 'FINISHING': 'finishing',
    'HARDWARE': 'hardware', 'PACKING': 'packing', '1 US $ =': 'fx', 'NET HPP ATAU DM': 'dm', 'TOTAL DM': 'total_dm', 'DLC': 'dlc',
    'FOH': 'foh', 'MARGIN': 'margin', 'DEFECTIVE ALLOWANCE': 'defect', 'PRICE': 'price', 'ADDED COST': 'added',
    'TOTAL PRICE': 'total_price', 'PROGRAM': 'program', 'AGENT COMMISSION': 'agent', 'SELLING PRICE': 'selling',
    # R&D's other revision of the form (NI2-01041, 16 Dec 2026): its own spellings and subtotal lines
    'MARGINT': 'margin', 'AGEN COM': 'agent', 'TOTAL KAYU': 'wood_total', 'TOTAL CAT': 'finishing_total', 'TOTAL HW': 'hardware_total',
    'TOTAL PACKAGING': 'packing_total'}
STARTS = {'LVL': 'lvl', 'PARTICLE': 'particle_board', 'PLYWOOD': 'plywood',     # 'LVL POPLAR', 'PARTICLE BOARD', 'PLYWOOD '
          'NET HPP ATAU DM': 'dm'}                  # 'NET HPP atau DM' (template) or '... tanpa hw dan packing' (R&D's revision)
# the template's rows (rev 30-10-26), used when a label is not found
TEMPLATE_ROWS = dict(mdf=268, particle_board=269, plywood=270, lvl=271, veneer=272, finishing=273, hardware=274, packing=275, fx=276,
                     dm=277, total_dm=278, dlc=279, foh=280, margin=281, defect=282, price=283, added=284, total_price=285,
                     program=286, agent=287, selling=288)
LABEL_COLS = range(12, 21)                           # L..T: the template's labels are in P (16)
VALUE_SHIFT, FACTOR_SHIFT = 7, 4                     # value in W (P + 7), factor in T (P + 4)
SCAN_ROWS = (200, 420)


def _norm(v):
    return ' '.join(str(v).replace(':', ' ').upper().split())


def summary_cells(ws):
    """{key: (value cell, factor cell, found_by_label)} for every summary line of an MBF sheet (openpyxl worksheet), plus
    '_wood_rows' (the rows labelled Wood, in order: the species of the header codes A15, C15, H15, O15) and '_dm_net' (True
    when the sheet's DM line leaves out hardware and packing). A line that is not found falls back to the template's row
    only on a sheet laid out as the template (its selling price on row 288); on another layout it is left out (None):
    a fixed row there reads another line (NI2: R&D's packing was read as its direct material)."""
    from openpyxl.utils import get_column_letter as col
    found, wood, dm_label = {}, [], ''
    for row in ws.iter_rows(min_row=SCAN_ROWS[0], max_row=SCAN_ROWS[1], min_col=LABEL_COLS[0], max_col=LABEL_COLS[-1]):
        for c in row:
            if not isinstance(c.value, str) or not c.value.strip(): continue
            t = _norm(c.value)
            if t == 'WOOD' and c.column == 16: wood.append(c.row); continue
            key = LABELS.get(t) or next((k for s, k in STARTS.items() if t.startswith(s)), None)
            if key and key not in found:                 # the first one wins: 'SELLING PRICE' before 'SELLING PRICE KHUSUS HNM'
                found[key] = (f'{col(c.column + VALUE_SHIFT)}{c.row}', f'{col(c.column + FACTOR_SHIFT)}{c.row}', True)
                if key == 'dm': dm_label = t
    template = found.get('selling', ('', '', False))[0] == f"W{TEMPLATE_ROWS['selling']}" or 'selling' not in found
    for k, r in TEMPLATE_ROWS.items():
        found.setdefault(k, (f'W{r}', f'T{r}', False) if template else (None, None, False))
    found['_wood_rows'] = wood[:4] if wood else [264, 265, 266, 267]
    found['_dm_net'] = 'TANPA HW' in dm_label
    return found


def value(ws, cells, key):
    """the number on a summary line, or None (not found, empty, text or a cell error)"""
    ref = (cells.get(key) or (None,))[0]
    v = ws[ref].value if ref else None
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def direct_material(ws, cells):
    """the costing's whole direct material, read the same way on both revisions: the template's TOTAL DM; on R&D's
    revision whose DM line leaves out hardware and packing, that line plus its hardware and packing lines."""
    tot = value(ws, cells, 'total_dm')
    if tot is not None and cells['total_dm'][2]: return tot
    dm = value(ws, cells, 'dm')
    if dm is not None and cells.get('_dm_net'):
        return dm + (value(ws, cells, 'hardware') or 0) + (value(ws, cells, 'packing') or 0)
    return tot if tot is not None else dm


def plausible(t):
    """t: {dm, selling, ...} read from a sheet. False when the numbers cannot be one costing: no selling price, or a selling
    price below the direct material cost (a costing adds labour, overhead and margin on top of the material)."""
    dm, sp = t.get('dm'), t.get('selling')
    if not isinstance(sp, (int, float)) or sp <= 0: return False
    if isinstance(dm, (int, float)) and dm > 0 and sp < dm: return False
    return True
