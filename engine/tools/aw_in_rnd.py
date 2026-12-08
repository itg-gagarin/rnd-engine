"""Put an AI parts list into a COPY of R&D's own AW workbook (sheet NIGHT STAND): same Matrix Price month (Nov 2026),
same formulas, same FX, same DLC/FOH/margin. Only the breakdown changes, so the price gap is the breakdown gap.
usage: python3 aw_in_rnd.py <scenario> <out.xlsx>   scenario: p5_parts | p5_full | engA_full"""
import sys, json, copy, importlib.util, warnings
warnings.filterwarnings('ignore')
import openpyxl
from openpyxl.formula.translate import Translator
from openpyxl.worksheet.formula import ArrayFormula

SCN, OUT = sys.argv[1], sys.argv[2]
wb = openpyxl.load_workbook('/home/claude/src/awr/dec.xlsx')
ws = wb['NIGHT STAND']
TPL = 100                                  # an untouched R&D row with every formula in place
FCOLS = ['K', 'L', 'O', 'Q', 'R', 'S', 'X', 'Z', 'AJ', 'AK', 'AL', 'AM', 'AN', 'AO', 'AP', 'AS']
ICOLS = ['B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'V', 'W', 'AC']
WOOD = {'M': 'm', 'MX': 'mx'}
BOARD = {'m': 'm1', 'p': 'p', 'l': 'l'}


from openpyxl.cell.cell import MergedCell


def clr(addr):
    c = ws[addr]
    if not isinstance(c, MergedCell): c.value = None


def fset(r):
    for c in FCOLS:
        src = ws[f'{c}{TPL}'].value
        if isinstance(src, ArrayFormula):
            ws[f'{c}{r}'] = ArrayFormula(f'{c}{r}', Translator(src.text, origin=f'{c}{TPL}').translate_formula(f'{c}{r}'))
        elif isinstance(src, str) and src.startswith('='):
            ws[f'{c}{r}'] = Translator(src, origin=f'{c}{TPL}').translate_formula(f'{c}{r}')


def zk(r, k):
    ws[f'Z{r}'] = f'=IF(COUNTBLANK(V{r})=0,({k}*((D{r}/1000)+(E{r}/1000)))*(F{r}/1000)*X{r}*G{r},"")'


# ---------- load the parts list
if SCN.startswith('p5'):
    sp = importlib.util.spec_from_file_location('p5', '/home/claude/scripts/aw_p5.py'); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)
    C = m.C; V = m.V; HW = m.HW
    PK = dict(styro=0.4, middle=8, vboard=None)
else:
    runs = json.load(open('/home/claude/engine/products/aw4050/ladder_runs.json'))
    b = runs['A ladder, drawing layout, house rules']['bom']
    C = []
    asm_rows = [p for p in b['parts'] if p['role'] == 'assembly']
    for a in asm_rows + [None]:
        if a: C.append(('asm', a['name'], a['T'], a['W'], a['L'], a['qty'], a.get('fin'), ''))
        for p in b['parts']:
            if p['role'] != 'assembly' and p.get('asm') == (a['name'] if a else None) and p['qty']:
                w = p['mat'] if p['mat'] in ('M', 'MX') else None
                t = (p['name'], p['T'], p['W'], p['L'], p['qty'], w, None if w else p['mat'], p.get('note', ''))
                C.append(t + ('OFFCUT',) if p.get('offcut') else t)
        C.append(None)
    V = [tuple(v) for v in b['veneer']]; HW = [tuple(h) for h in b['hardware']]
    pk = b['packing']; PK = dict(styro=pk.get('styro_factor', 0.4), middle=pk.get('middle', 8), vboard=pk.get('vboard'))

# ---------- components rows 18-142: clear R&D inputs, restore formulas, write ours
for r in range(18, 143):
    for c in ICOLS: clr(f'{c}{r}')
    fset(r)
r = 18
for it in C:
    if it is None:
        r += 1; continue
    if it[0] == 'asm':
        _, n, T, W, L, q, fin, note = it
        ws[f'B{r}'], ws[f'D{r}'], ws[f'E{r}'], ws[f'F{r}'], ws[f'G{r}'] = n, T, W, L, q
        if fin: ws[f'V{r}'] = fin
        zk(r, 1.5 if ('TOP' in n or 'SAMP' in n) else 2)
    else:
        n, T, W, L, q, wood, board, note = it[:8]
        ws[f'B{r}'], ws[f'D{r}'], ws[f'E{r}'], ws[f'F{r}'], ws[f'G{r}'] = n, T, W, L, q
        if wood: ws[f'H{r}'] = WOOD[wood]
        else: ws[f'I{r}'] = BOARD[board]
        zk(r, 2)
        if len(it) > 8:      # offcut: R&D deletes cost and yield
            ws[f'AC{r}'] = 'AMBIL SISA POTONGAN'; ws[f'L{r}'] = None; ws[f'O{r}'] = None; ws[f'R{r}'] = None
    r += 1
assert r <= 143, r

# ---------- veneer rows 145-194 (R&D species codes kept: face 8 knotty oak, backer 63, edging 62)
for rr in range(145, 195):
    for c in ('B', 'D', 'E', 'F', 'G', 'M', 'S'): clr(f'{c}{rr}')
for i, vv in enumerate(V):
    rr = 145 + i
    name, E, F, g, mm = vv[:5]; sg = vv[5] if len(vv) > 5 else 0
    ws[f'B{rr}'], ws[f'D{rr}'], ws[f'E{rr}'], ws[f'F{rr}'] = name, 0.6, E, F
    if g: ws[f'G{rr}'] = g
    if mm: ws[f'M{rr}'] = mm
    if sg: ws[f'S{rr}'] = sg

if SCN != 'p5_parts':
    # ---------- hardware into ADDED COST rows 281-292
    for rr in range(281, 293):
        for c in ('B', 'F', 'G', 'H'): clr(f'{c}{rr}')
        ws[f'L{rr}'] = f'=G{rr}*H{rr}'
    for i, h in enumerate(HW):
        rr = 281 + i
        ws[f'B{rr}'], ws[f'G{rr}'] = h[0], h[1]
        if h[2] is not None: ws[f'H{rr}'] = h[2]
    # ---------- packing
    ws['D267'] = PK['styro']; ws['G270'] = PK['middle']
    if not PK['vboard']:
        for rr in (271, 272, 273): ws[f'H{rr}'] = None
wb.save(OUT)
print('written', SCN, 'component rows used to', r - 1)
