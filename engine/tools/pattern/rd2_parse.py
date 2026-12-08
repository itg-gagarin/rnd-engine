"""Parse R&D MBF sheets (all form versions) with VALUES and FORMULAS.
Output /home/claude/work/pattern/rd2.json: one record per product sheet."""
import json, re, warnings, openpyxl
from openpyxl.worksheet.formula import ArrayFormula
warnings.filterwarnings('ignore')

# product -> (file, sheet, buyer family, collection, type, main?)
SRC = [
 ('/home/claude/src/nantes/theirs/dec.xlsx', 'NANTES OPEN NIGHT STAND-', 'C&B', 'Nantes', 'NS', True),
 ('/home/claude/src/nantes/theirs/dec.xlsx', 'NANTES OPEN NIGHT STAND', 'C&B', 'Nantes', 'NS', False),
 ('/home/claude/src/nantes/theirs/dec.xlsx', 'NANTES OPEN NS (DRW 400)', 'C&B', 'Nantes', 'NS', False),
 ('/home/claude/src/nantes/theirs/dec.xlsx', 'NANTES DRESSER-', 'C&B', 'Nantes', 'DRESSER', True),
 ('/home/claude/src/nantes/theirs/dec.xlsx', 'NANTES SIDE TABLE-', 'C&B', 'Nantes', 'SIDE TABLE', True),
 ('/home/claude/src/lucian/theirs/test_cb_ns.xlsx', 'Sheet1', 'C&B', 'Lucian BurlWood', 'NS', True),
 ('/home/claude/src/pk/ut_dec.xlsx', '1 DRW NIGHT STAND (All MAHONI) ', 'Uttermost', '3699-031', 'NS', True),
 ('/home/claude/src/pk/ut_dec.xlsx', '1 DRW NIGHT STAND (OAK)', 'Uttermost', '3699-031', 'NS', False),
 ('/home/claude/src/hhr/dec.xlsx', 'NIGHT STAND', 'Hollan House', 'Curated Craftsman', 'NS', True),
 ('/home/claude/src/hhr/dec.xlsx', 'NIGHT STAND (2)', 'Hollan House', 'Curated Craftsman', 'NS', False),
 ('/home/claude/src/hhr/dec.xlsx', 'DRAWER CHEST', 'Hollan House', 'Curated Craftsman', 'CHEST', True),
 ('/home/claude/src/hhr/dec.xlsx', 'DRAWER DRESSER', 'Hollan House', 'Curated Craftsman', 'DRESSER', True),
 ('/home/claude/src/awr/dec.xlsx', 'NIGHT STAND', 'AW', 'Laurel Hills', 'NS', True),
 ('/home/claude/src/awr/dec.xlsx', 'DRAWER CHEST', 'AW', 'Laurel Hills', 'CHEST', True),
 ('/home/claude/src/awr/dec.xlsx', 'DRAWER DRESSER', 'AW', 'Laurel Hills', 'DRESSER', True),
 ('/home/claude/src/rnd_ni2/rnd_dec.xlsx', 'NI2-01041 NIGHT STAND (SIDE)', 'BJS / Twigs Road', 'NI2-01041', 'NS', True),
 ('/home/claude/src/rnd_ni2/rnd_dec.xlsx', 'NI2-01041 NS (SIDE MOUNT SOFT', 'BJS / Twigs Road', 'NI2-01041', 'NS', False),
 ('/home/claude/src/rnd_ni2/rnd_dec.xlsx', 'NIGHT STAND (UNDERMOUNT) MAHONI', 'Moonsonblue', 'Modern Bedroom', 'NS', True),
 ('/home/claude/src/rnd_ni2/rnd_dec.xlsx', 'DRW CHEST (UNDERMOUNT) MAHONI', 'Moonsonblue', 'Modern Bedroom', 'CHEST', True),
 ('/home/claude/src/rnd_ni2/rnd_dec.xlsx', 'DRW DRESSER (UNDERMOUNT) MAHONI', 'Moonsonblue', 'Modern Bedroom', 'DRESSER', True),
]


def num(x):
    return x if isinstance(x, (int, float)) and not isinstance(x, bool) else None


def ftxt(x):
    if isinstance(x, ArrayFormula): return x.text
    return x if isinstance(x, str) and x.startswith('=') else None


def parse(wv, wf, meta):
    f, sh, buyer, coll, typ, main = meta
    V = lambda a: wv[a].value
    Fm = lambda a: ftxt(wf[a].value)
    d = dict(file=f, sheet=sh, buyer=buyer, collection=coll, type=typ, main=main, head={}, comp=[], veneer=[], hw=[], pack=[], price={})
    mr = min(wv.max_row or 340, 340)
    sec = None; cur = None
    for r in range(1, mr + 1):
        A, B, D = V(f'A{r}'), V(f'B{r}'), V(f'D{r}')
        if isinstance(D, str):
            k = D.strip()
            if k == 'PRODUCT SIZE': d['head']['prod'] = [num(V(f'G{r}')), num(V(f'J{r}')), num(V(f'N{r}'))]
            if k.startswith('PACKING SIZE box 1'): d['head']['pack'] = [num(V(f'G{r}')), num(V(f'J{r}')), num(V(f'N{r}'))]
        q = V(f'Q{r}')
        if isinstance(q, str):
            if q.strip() == 'DATE': d['head']['date'] = str(V(f'V{r}'))[:10]
            if q.strip() == 'SPEC': d['head']['spec'] = V(f'V{r}')
            if q.strip().startswith('K/D'): d['head']['kd'] = V(f'V{r}')
        if isinstance(V(f'Y{r}'), str) and r < 18 and ('NC' in V(f'Y{r}') or 'ME' == V(f'Y{r}')): d['head']['fin_system'] = V(f'Y{r}')
        # price block: labels in P
        p = V(f'P{r}')
        if r > 250 and isinstance(p, str):
            d['price'][p.strip()] = dict(T=num(V(f'T{r}')), W=num(V(f'W{r}')), Z=num(V(f'Z{r}')), Wf=Fm(f'W{r}'))
        if isinstance(B, str):
            bu = B.strip().upper()
            if bu.startswith('ASSEMBLY / COMPONENT'): sec = 'comp'; continue
            if bu == 'VENEER' and A == 'NO': sec = 'veneer'; continue
            if bu == 'HARDWARE' and A == 'NO': sec = 'hw'; continue
            if bu == 'PACKING' and A == 'NO': sec = 'pack'; continue
            if bu.startswith('ANYAMAN') or bu.startswith('PALLETIZE') or bu.startswith('ADDED COST'): sec = None if not bu.startswith('ADDED COST') else 'added'; continue
        if not (isinstance(B, str) and B.strip()): continue
        b = B.strip()
        if sec == 'comp':
            H, I, L = V(f'H{r}'), V(f'I{r}'), V(f'L{r}')
            asm = b.upper().startswith('RAKITAN') or (isinstance(L, str) and 'N/A' in L and not (H or I))
            line = dict(row=r, name=b, T=num(D), W=num(V(f'E{r}')), L=num(V(f'F{r}')), qty=num(V(f'G{r}')),
                        fT=Fm(f'D{r}'), fW=Fm(f'E{r}'), fL=Fm(f'F{r}'), fq=Fm(f'G{r}'),
                        wood=H if isinstance(H, str) else None, board=I if isinstance(I, str) else None,
                        cost=num(V(f'S{r}')) if num(V(f'S{r}')) is not None else num(V(f'R{r}')), fin=V(f'V{r}') if isinstance(V(f'V{r}'), str) else None,
                        fin_rate=num(V(f'X{r}')), fin_total=num(V(f'Z{r}')), note=V(f'AC{r}') if isinstance(V(f'AC{r}'), str) else None, asm=asm)
            if asm: cur = b
            line['parent'] = None if asm else cur
            if line['T'] is not None or asm: d['comp'].append(line)
        elif sec == 'veneer' and num(V(f'E{r}')):
            d['veneer'].append(dict(row=r, name=b, T=num(D), W=num(V(f'E{r}')), L=num(V(f'F{r}')), fW=Fm(f'E{r}'), fL=Fm(f'F{r}')))
        elif sec in ('hw', 'added') and (num(V(f'G{r}')) or num(V(f'L{r}'))):
            d['hw'].append(dict(row=r, name=b, qty=num(V(f'G{r}')), unit=num(V(f'H{r}')), total=num(V(f'L{r}')), block=sec))
        elif sec == 'pack' and (num(V(f'G{r}')) or num(V(f'L{r}'))):
            d['pack'].append(dict(row=r, name=b, D=num(D), E=num(V(f'E{r}')), F=num(V(f'F{r}')), qty=num(V(f'G{r}')), unit=num(V(f'H{r}')), total=num(V(f'L{r}'))))
    return d


out = []
cache = {}
for meta in SRC:
    f = meta[0]
    if f not in cache:
        cache[f] = (openpyxl.load_workbook(f, data_only=True), openpyxl.load_workbook(f))
    wv, wf = cache[f]
    d = parse(wv[meta[1]], wf[meta[1]], meta)
    out.append(d)
    print(f"{meta[2]:16s} {meta[3]:18s} {meta[4]:10s} {meta[1][:32]:32s} comp {len(d['comp']):3d} ven {len(d['veneer']):2d} hw {len(d['hw']):2d} pack {len(d['pack']):2d} prod {d['head'].get('prod')} pack {d['head'].get('pack')}")
import os
os.makedirs('/home/claude/work/pattern', exist_ok=True)
json.dump(out, open('/home/claude/work/pattern/rd2.json', 'w'), indent=1, default=str)
