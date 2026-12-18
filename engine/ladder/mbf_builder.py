"""AW 4050-4010 Laurel Hills nightstand (NS_3_DRAWER.dwg) costed in Format Costing RnD Fix rev 30-10-26.
Back-test build #1 with rule book v1. Tags in column AC: [H] dimension or line read from the DWG,
[M] measured from geometry / R&D rule, [L] assumption. Rule codes refer to rule_test.py."""
import sys, datetime, warnings
warnings.filterwarnings('ignore')
import openpyxl
from openpyxl.cell.cell import MergedCell
from openpyxl.styles import PatternFill, Font, Alignment
from openpyxl.comments import Comment

import os
SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'templates', 'MBF_rev30-10-26.xlsx')
OUT = sys.argv[1]
wb = openpyxl.load_workbook(SRC)
ws = wb['Tgl - Ket']
YEL = PatternFill('solid', fgColor='FFFF00')
RED = Font(name='Arial', size=8, bold=True, color='C00000')
NOTE = Font(name='Arial', size=8, color='404040')


from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE


def clean(v):
    """Texts from a drawing can carry control characters Excel refuses (owner's failed run, 10 Dec 2026): drop them."""
    return ILLEGAL_CHARACTERS_RE.sub('', v) if isinstance(v, str) else v


def setv(cell, v):
    c = ws[cell]
    if isinstance(c, MergedCell):
        raise ValueError('merged ' + cell)
    c.value = clean(v)
    return c


# ---------------- header / price basis
setv('G2', 'AW (ASHLEY / PHIL RASSI DESIGNS)')
setv('V2', datetime.datetime(2026, 10, 30))
setv('L3', None); setv('P3', '√')
setv('V3', 'NON FSC - MDF + Solid Mahogany, V. Oak 0.6')
setv('G4', 'LAUREL HILLS')
setv('V4', 'BROWN CARTON BOX')
setv('G5', 'AW #4050-4010 NIGHTSTAND 2 DRAWER (28" x 18" x 29")')
setv('G6', 712); setv('J6', 457); setv('N6', 737)
setv('G8', 807); setv('J8', 552); setv('N8', 857)    # P01
setv('Y16', 'NC Stn 4-Stp High')                     # spec
setv('B15', 1); setv('D15', 23); setv('I15', 3)      # M mahoni non FSC, MX mixwood non FSC, slot 3 unused (replaced below)
setv('V6', '=ROUNDDOWN(64.86/Z9,0)'); setv('V7', '=ROUNDDOWN(73.14/Z9,0)')
mp = wb['Matrix Price']
mp['E2'].value = 'MDF Karet / Local CARB P2 NON FSC'
mp['G2'].value = 'PB LOCAL CARB P2 NON FSC'
mp['H2'].value = 'PLYWOOD MERANTI CARB P2 NON FSC BB/CC;'
mp['J2'].value = 'LVL SENGON CARB P2 NON FSC'

import importlib.util
_sp = importlib.util.spec_from_file_location('spec', sys.argv[2]); S = importlib.util.module_from_spec(_sp); _sp.loader.exec_module(S)
M, MX, A, OFF = S.M, S.MX, S.A, S.OFF
# D-69: the four wood slots hold the woods the parts use (ladder.woods.slots), as indexes into the form's wood list
for _cell, _ix in zip(('B15', 'D15', 'I15', 'P15'), getattr(S, 'WOOD_SLOTS', (1, 23, 3, 13))):
    setv(_cell, _ix)
C, V, HW, NOTES = S.C, S.V, S.HW, S.NOTES
for _r, _n, _q in getattr(S, 'PACK_EXTRA', []): pass
setv('G2', 'AW')
for _k, _v in getattr(S, 'HEADER', {}).items():
    setv(_k, _v)
r = 18
for item in C:
    if item is None:
        r += 1; continue
    if item[0] == A:
        _, name, T, L, P, q, fin, note = item
        setv(f'B{r}', name); setv(f'D{r}', T); setv(f'E{r}', L); setv(f'F{r}', P); setv(f'G{r}', q)
        if fin: setv(f'V{r}', fin)
        ws[f'B{r}'].font = Font(name='Arial', size=9, bold=True)
    else:
        name, T, L, P, q, wood, board, note = item[:8]
        setv(f'B{r}', name); setv(f'D{r}', T); setv(f'E{r}', L); setv(f'F{r}', P); setv(f'G{r}', q)
        if wood: setv(f'H{r}', wood)
        if board: setv(f'I{r}', board)
        if len(item) > 8 and item[8] == OFF:
            ws[f'L{r}'].value = None          # $0: cut from offcut (rule B04)
        if len(item) > 9 and item[9]:
            setv(f'V{r}', item[9])            # v0.8: finishing on a loose frame member (R&D BJS NI1 / DR1)
    c = setv(f'AC{r}', note)
    c.font = RED if '[L]' in (note or '') else NOTE
    r += 1
assert r <= 143, r
last_comp = r - 1

# ---------------- veneer: face 25 RED OAK 0.6 PA Crown (V. Oak), backer 15 MAHONY 0.6 Grade C; size = board +20 (V01)
setv('G143', getattr(S, 'VFACE', 25)); setv('M143', getattr(S, 'VBACK', 15)); setv('S143', getattr(S, 'VEDGE', 15))
setv('G143', getattr(S, 'VFACE', 25)); setv('M143', getattr(S, 'VBACK', 15)); setv('S143', getattr(S, 'VEDGE', 15))
for i, vv in enumerate(V):
    name, E, F, g, m = vv[:5]; sg = vv[5] if len(vv) > 5 else 0
    rr = 145 + i
    setv(f'B{rr}', name); setv(f'D{rr}', 0.6); setv(f'E{rr}', E); setv(f'F{rr}', F)
    if g: setv(f'G{rr}', g)
    if m: setv(f'M{rr}', m)
    if sg: setv(f'S{rr}', sg); ws[f'D{rr}'].value = None
# ---------------- hardware (IDR): prices from Hollan House R&D NIGHT STAND (18 Nov 2026) unless noted
_hw0 = 281 if getattr(S, 'HW_BLOCK', 'hardware') == 'added' else 197
for _k, _v in getattr(S, 'PRICE_FACTORS', {}).items():
    ws[{'DLC': 'T279', 'FOH': 'T280', 'MARGIN': 'T281', 'DEFECT': 'T282'}[_k]].value = _v
for i, (name, q, price, note) in enumerate(HW):
    hr = _hw0 + i
    setv(f'B{hr}', name); setv(f'G{hr}', q)
    if price is not None: setv(f'H{hr}', price)
    if price is None or 'proxy' in note: ws[f'H{hr}'].fill = YEL
    ws[f'B{hr}'].comment = Comment(clean(str(note or '')) or '-', 'Claude')
# ---------------- packing: spec list; values from Hollan R&D (styrofoam 0.4, carton 20,000, corner / middle 8 @5,500, printing 15,000)
setv('B266', 'CARTON FA'); setv('H266', 20000)
setv('B267', 'STYROFOAM'); setv('D267', getattr(S, 'STYRO_FACTOR', 0.4)); setv('H267', 20000)
setv('B268', 'POLYFOAM / STIKER / PLAKBAN'); setv('H268', 1000)
setv('B269', 'CORNER STYROFOAM'); setv('G269', 8); setv('H269', 5500)
setv('B270', 'MIDDLE STYROFOAM'); setv('G270', getattr(S, 'MIDDLE_N', 8)); setv('H270', 5500)
_vb = getattr(S, 'VBOARD', None)
for rr, name, q, ln in ((271, 'V-BOARD FRONT TOP', 2, 'W'), (272, 'V-BOARD SIDE TOP', 2, 'D'), (273, 'V-BOARD VERTICAL', 4, 'H')):
    for col in 'DEF': ws[f'{col}{rr}'].value = None
    setv(f'B{rr}', name); setv(f'G{rr}', q); ws[f'H{rr}'].value = None
    if _vb:
        setv(f'D{rr}', _vb[ln]); setv(f'E{rr}', 50); setv(f'F{rr}', 50); setv(f'H{rr}', round(_vb[ln] * _vb['rate'], 1))
    else:
        ws[f'H{rr}'].fill = YEL
    ws[f'L{rr}'].value = f'=G{rr}*H{rr}'
setv('G274', 1); setv('G275', 1)
setv('B276', 'PRINTING, HAND TAG, BROSUR, SUPERDRY & AI'); setv('G276', 1); setv('H276', 15000)
_ps = getattr(S, 'PACK_SET', None)     # buyer packing set (e.g. BJS / C&B: aksesoris, polyfoam 20, corner honeycomb 8, middle 12, pengikat)
if _ps:
    setv('H266', _ps['carton_rate'])
    for rr in range(267, 277):
        for col in 'BDEFGH': ws[f'{col}{rr}'].value = None
        ws[f'H{rr}'].fill = PatternFill(fill_type=None)
    for i, (name, q, price) in enumerate(_ps['rows']):
        rr = 267 + i; setv(f'B{rr}', name); setv(f'G{rr}', q); setv(f'H{rr}', price)
        ws[f'L{rr}'].value = f'=G{rr}*H{rr}'
ns = wb.create_sheet('Catatan Claude', 0)
for i, (a, b) in enumerate(NOTES, 1):
    ns.cell(i, 1, clean(a)).font = Font(name='Arial', bold=True, size=12 if i == 1 else 10)
    if b:
        c = ns.cell(i, 2, clean(b)); c.font = Font(name='Arial', size=10); c.alignment = Alignment(wrap_text=True, vertical='top')
ns.column_dimensions['A'].width = 24; ns.column_dimensions['B'].width = 130
wb.active = wb.sheetnames.index('Tgl - Ket')
wb.save(OUT)
print('components to row', last_comp)
