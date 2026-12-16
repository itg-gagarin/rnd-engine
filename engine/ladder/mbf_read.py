"""Find the price summary in an MBF sheet by its labels, not by fixed row numbers.

The engine writes the Integra MBF rev 30-10-26, whose summary sits in rows 264-288 (labels in column P, values in column W).
R&D's own workbooks are not always that revision: on NI2-01041 (comparison 32, 16 Dec 2026) the fixed cells gave a selling
price of 13.16 USD below a material cost of 17.04 USD, labour 16 000 and packing 2.64 USD (R&D's sheets show 17-18 USD),
so the "price vs R&D" read +166 %. Each summary line is now found by its label; a label that is not found falls back to the
template's row. `plausible` tells a caller when the numbers read cannot belong to a real costing."""

# label (upper case, spaces collapsed, ':' dropped) -> key; matched on the whole label, or on its start where marked
LABELS = {
    'MDF': 'mdf', 'PARTICLE': 'particle_board', 'PLYWOOD': 'plywood', 'LVL': 'lvl', 'VENEER': 'veneer', 'FINISHING': 'finishing',
    'HARDWARE': 'hardware', 'PACKING': 'packing', '1 US $ =': 'fx', 'NET HPP ATAU DM': 'dm', 'TOTAL DM': 'total_dm', 'DLC': 'dlc',
    'FOH': 'foh', 'MARGIN': 'margin', 'DEFECTIVE ALLOWANCE': 'defect', 'PRICE': 'price', 'ADDED COST': 'added',
    'TOTAL PRICE': 'total_price', 'PROGRAM': 'program', 'AGENT COMMISSION': 'agent', 'SELLING PRICE': 'selling'}
STARTS = ('LVL', 'PARTICLE', 'PLYWOOD')            # 'LVL POPLAR', 'PARTICLE BOARD', 'PLYWOOD ' (the template's own spellings vary)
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
    """{key: (value cell, factor cell, found_by_label)} for every summary line of an MBF sheet (openpyxl worksheet)."""
    from openpyxl.utils import get_column_letter as col
    found = {}
    for row in ws.iter_rows(min_row=SCAN_ROWS[0], max_row=SCAN_ROWS[1], min_col=LABEL_COLS[0], max_col=LABEL_COLS[-1]):
        for c in row:
            if not isinstance(c.value, str) or not c.value.strip(): continue
            t = _norm(c.value)
            key = LABELS.get(t) or next((LABELS[s] for s in STARTS if t.startswith(s)), None)
            if key and key not in found:                 # the first one wins: 'SELLING PRICE' before 'SELLING PRICE KHUSUS HNM'
                found[key] = (f'{col(c.column + VALUE_SHIFT)}{c.row}', f'{col(c.column + FACTOR_SHIFT)}{c.row}', True)
    for k, r in TEMPLATE_ROWS.items():
        found.setdefault(k, (f'W{r}', f'T{r}', False))
    return found


def plausible(t):
    """t: {dm, selling, ...} read from a sheet. False when the numbers cannot be one costing: no selling price, or a selling
    price below the direct material cost (a costing adds labour, overhead and margin on top of the material)."""
    dm, sp = t.get('dm'), t.get('selling')
    if not isinstance(sp, (int, float)) or sp <= 0: return False
    if isinstance(dm, (int, float)) and dm > 0 and sp < dm: return False
    return True
