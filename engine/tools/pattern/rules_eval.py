"""Test every candidate rule on every R&D product sheet (15 products, 6 buyer families, 7 collections).
A rule returns, per product, a list of item checks (True / False) or a looked-up value.
Rates are averaged per product, then per buyer family (so a dresser with 6 drawers or a buyer with 4 sheets does not dominate).
Output: /home/claude/work/pattern/rules_eval.json"""
import json, re
from collections import defaultdict
rd = [d for d in json.load(open('/home/claude/work/pattern/rd2.json')) if d['main']]

MIX = ('a', 'x', 'mx', 'X', 'MX')
low = lambda s: (s or '').lower()


def comps(d, pat, asm=False, ex=None):
    out = []
    for c in d['comp']:
        if c['asm'] != asm: continue
        n = low(c['name'])
        if re.search(pat, n) and not (ex and re.search(ex, n)): out.append(c)
    return out


def drawers(d):
    """drawer assemblies with their children"""
    res = []
    for a in d['comp']:
        if a['asm'] and 'laci' in low(a['name']):
            kids = [c for c in d['comp'] if c['parent'] == a['name'] and not c['asm']]
            res.append((a, kids))
    return res


def kid(kids, pat, ex=None):
    for c in kids:
        n = low(c['name'])
        if re.search(pat, n) and not (ex and re.search(ex, n)): return c
    return None


def has10(f): return bool(f) and '+10' in f.replace(' ', '')


R = []


def rule(code, cat, text, src, kind='check'):
    def deco(fn):
        R.append(dict(code=code, cat=cat, text=text, src=src, kind=kind, fn=fn)); return fn
    return deco


# ---------------- SIZE
@rule('S01', 'size', 'Board skin = assembly size +10 on both sides (panel top / samp / bawah / belakang skin)', 'B01 (rule book v1)')
def _(d):
    out = []
    for c in comps(d, r'^panel (top|samp|bawah|rak|base|tutup)', ex=r'luar|burl'):
        if c['board'] and (c['fW'] or c['fL']): out.append(has10(c['fW']) and has10(c['fL']))
    return out


@rule('S02', 'size', 'Veneer = board size +20 on both sides', 'V01')
def _(d):
    return [('+20' in (v['fW'] or '')) and ('+20' in (v['fL'] or '')) for v in d['veneer'] if v['fW'] or v['fL']]


@rule('S03', 'size', 'Carton = product +95 / +95 / +120', 'P01')
def _(d):
    p, k = d['head'].get('prod'), d['head'].get('pack')
    if not (p and k and all(p) and all(k)): return []
    return [(k[0] - p[0], k[1] - p[1], k[2] - p[2]) == (95, 95, 120)]


@rule('S04', 'size', 'Cross strips are net: L = skin W - 2 x long strip (no +10)', 'B03')
def _(d):
    out = []
    for c in comps(d, r'^penebal.*(samp|tgh|datar)|^penebal datar', ex=r'tegak|depan|muka'):
        sib = [x for x in d['comp'] if x['parent'] == c['parent'] and not x['asm']]
        skin = next((x for x in sib if low(x['name']).startswith('panel')), None)
        long_ = next((x for x in sib if re.search(r'^penebal.*(depan|muka|tegak)', low(x['name']))), None)
        if not (skin and long_): continue
        exp = [skin['W'] - 2 * long_['W'], skin['L'] - 2 * long_['W']]
        out.append(any(abs(c['L'] - e) <= 1 for e in exp) and not has10(c['fL']))
    return out


@rule('S05', 'size', 'Long strips run the full skin length (L = skin L)', 'B03')
def _(d):
    out = []
    for c in comps(d, r'penebal.*(depan|muka|tegak)'):
        if c['fL']: out.append(bool(re.fullmatch(r'=F\d+', c['fL'].replace(' ', ''))))
    return out


@rule('S06', 'size', 'Drawer face = drawer assembly H and W +10', 'D (rule book)')
def _(d):
    out = []
    for a, k in drawers(d):
        f = kid(k, r'panel muka')
        if f and (f['fW'] or f['fL']): out.append(has10(f['fW']) and has10(f['fL']))
    return out


@rule('S07', 'size', 'Drawer box front / back L = face L (or drawer L) - 25 + 10', 'D01')
def _(d):
    out = []
    for a, k in drawers(d):
        f = kid(k, r'papan (muka|belakang)')
        face = kid(k, r'panel muka')
        if f and face: out.append(abs(f['L'] - (face['L'] - 25 + 10)) <= 1 or abs(f['L'] - (a['L'] - 25 + 10)) <= 1)
    return out


@rule('S08', 'size', 'Drawer box height = face height - 20 (+/- 5)', 'N8 / N19 / R5')
def _(d):
    out = []
    for a, k in drawers(d):
        f = kid(k, r'papan (muka|belakang|samp)'); face = kid(k, r'panel muka')
        if f and face: out.append(15 <= face['W'] - f['W'] <= 25)
    return out


@rule('S08v', 'size', 'Drawer box height offset: face H - box H (exact value)', 'collection value', 'lookup')
def _(d):
    v = set()
    for a, k in drawers(d):
        f = kid(k, r'papan (muka|belakang|samp)'); face = kid(k, r'panel muka')
        if f and face: v.add(round(face['W'] - f['W']))
    return sorted(v)


@rule('S09', 'size', 'Drawer sides L = drawer depth - (12..26) + 10', 'D02')
def _(d):
    out = []
    for a, k in drawers(d):
        s = kid(k, r'papan samp')
        if s and a['W']: out.append(12 <= a['W'] - (s['L'] - 10) <= 26)
    return out


@rule('S10', 'size', 'Drawer bottom = (side L - 12) x (front L - 12)', 'N8')
def _(d):
    out = []
    for a, k in drawers(d):
        b, s, f = kid(k, r'dasar'), kid(k, r'papan samp'), kid(k, r'papan (muka|belakang)')
        if b and s and f:
            dims = sorted([b['W'], b['L']]); exp = sorted([s['L'] - 12, f['L'] - 12])
            out.append(all(abs(x - y) <= 1 for x, y in zip(dims, exp)) or (abs(b['L'] - (f['L'] - 12)) <= 1))
    return out


@rule('S11', 'size', 'Drawer corner klos 12x40x60: 8 per drawer, 12 when drawer is wider than ~650', 'D04 (dresser 12)')
def _(d):
    out = []
    for a, k in drawers(d):
        c = kid(k, r'klos (corner|segitiga)')
        if c and a['qty']:
            per = c['qty'] / a['qty']; exp = 12 if a['L'] > 650 else 8
            out.append(per == exp and (c['T'], c['W'], c['L']) == (12, 40, 60))
    return out


@rule('S12', 'size', 'Drawer klos 150 = half the corner klos', 'D04')
def _(d):
    out = []
    for a, k in drawers(d):
        c, h = kid(k, r'klos (corner|segitiga)'), kid(k, r'klos 150')
        if c and h: out.append(h['qty'] * 2 == c['qty'])
    return out


@rule('S13', 'size', 'Drawer centre support 12x50 x side length; 1 per drawer, 2 when wider than ~650', 'Nantes / Lucian')
def _(d):
    out = []
    for a, k in drawers(d):
        s, sd = kid(k, r'support'), kid(k, r'papan samp')
        if s and sd and a['qty']:
            exp = 2 if a['L'] > 650 else 1
            out.append(s['T'] == 12 and s['W'] == 50 and abs(s['L'] - sd['L']) <= 1 and s['qty'] / a['qty'] == exp)
    return out


@rule('S14', 'size', 'Two box boards (front + back) per drawer', 'D03')
def _(d):
    out = []
    for a, k in drawers(d):
        f = kid(k, r'papan (muka|belakang)')
        if f and a['qty']: out.append(f['qty'] / a['qty'] == 2)
    return out


@rule('S15', 'size', 'Skid 15 thick, long = carton L, short = carton W', 'B06')
def _(d):
    out = []
    k = d['head'].get('pack') or [None, None]
    for c in comps(d, r'skid'):
        exp = k[0] if 'panjang' in low(c['name']) else k[1]
        out.append(c['T'] == 15 and c['L'] == exp)
    return out


@rule('S15v', 'size', 'Skid width', 'collection value', 'lookup')
def _(d):
    return sorted({c['W'] for c in comps(d, r'skid')})


@rule('S16', 'size', 'Small fixing klos are 15 x 15', 'N22 / N10')
def _(d):
    return [(c['T'], c['W']) == (15, 15) for c in comps(d, r'^klos \d{3}$')]


@rule('S17', 'size', 'Framed back has back stiles (frame belakang tegak)', 'NI2 vs R&D (missed)')
def _(d):
    if not comps(d, r'frame belakang'): return []
    return [bool(comps(d, r'frame belakang tegak'))]


@rule('S18', 'size', 'Back panel = back frame +10 both sides', 'AW sheet formula (+10) / NI2', )
def _(d):
    out = []
    for c in comps(d, r'^(dinding|panel) belakang'):
        if c['fW'] or c['fL']: out.append(has10(c['fW']) and has10(c['fL']))
    return out


@rule('S19', 'size', 'Case piece with drawers has a dust panel', 'Nantes')
def _(d):
    if not drawers(d): return []
    return [bool(comps(d, r'dust panel'))]


@rule('S20', 'size', 'Chest / dresser has a counterweight (pemberat)', 'N7 / N15')
def _(d):
    if d['type'] not in ('CHEST', 'DRESSER'): return []
    return [bool([c for c in d['comp'] if 'pemberat' in low(c['name'])])]


@rule('S20n', 'size', 'Nightstand has a counterweight (pemberat)', 'N7 / N15 (Hollan + AW)')
def _(d):
    if d['type'] != 'NS': return []
    return [bool([c for c in d['comp'] if 'pemberat' in low(c['name'])])]


@rule('S21', 'size', 'One carcass height: back stiles = side skin height (+/-12)', 'N16 / R2 (AW)')
def _(d):
    st = comps(d, r'frame belakang tegak( samp)?$')
    sk = comps(d, r'^panel samp')
    if not (st and sk): return []
    s = sk[0]
    return [min(abs(st[0]['L'] - s['W']), abs(st[0]['L'] - s['L'])) <= 12]


@rule('S22', 'size', 'Cross members derived from overall W (formula on G6 / top L)', 'N17 / A12')
def _(d):
    out = []
    for c in comps(d, r'frame (depan|belakang) datar|frame datar dalam'):
        if c['fL']: out.append(bool(re.search(r'G6|F18|F\d+', c['fL'])))
    return out


@rule('S23v', 'size', 'Long strip width of top / side core (collection standard)', 'B02', 'lookup')
def _(d):
    return sorted({c['W'] for c in comps(d, r'penebal.*(depan|muka|tegak)')})


# ---------------- MATERIAL
@rule('M01', 'material', 'Hidden core strips are MDF (not PB)', 'N18 / B8 (AW) / NI2 lesson 6')
def _(d):
    return [low(c['board']) in ('m', 'm1') for c in comps(d, r'^penebal') if c['board']]


@rule('M02', 'material', 'Hidden solids (klos, runner frames, drawer klos / support) are mixwood', 'B4')
def _(d):
    return [c['wood'] in MIX for c in comps(d, r'klos|frame peluncur|ganjal|support') if c['wood']]


@rule('M03', 'material', 'Back frame solid is mixwood', 'B4 / NI2 lesson 6 says mahogany')
def _(d):
    return [c['wood'] in MIX for c in comps(d, r'frame belakang') if c['wood']]


@rule('M04', 'material', 'Visible solids (front frame, profiles, edging, legs, feet) are the face species (mahogany here)', 'B4')
def _(d):
    return [c['wood'] == 'm' for c in comps(d, r'frame (depan|kaki|top)|profil|edging|kaki|bunfeet|tonggak|apron') if c['wood']]


@rule('M05', 'material', 'Drawer box: sides LVL 12, front/back LVL 9 or 12, bottom MDF 3', 'D03 / N8')
def _(d):
    out = []
    for a, k in drawers(d):
        s, f, b = kid(k, r'papan samp'), kid(k, r'papan (muka|belakang)'), kid(k, r'dasar')
        if s and f and b: out.append(low(s['board']) == 'l' and s['T'] == 12 and low(f['board']) == 'l' and f['T'] in (9, 12) and low(b['board']) in ('m', 'm1') and b['T'] == 3)
    return out


@rule('M06v', 'material', 'Drawer face board', 'collection value', 'lookup')
def _(d):
    return sorted({f"{k2['board']} {k2['T']}" for a, k in drawers(d) for k2 in [kid(k, r'panel muka')] if k2})


@rule('M07v', 'material', 'Core strip board family', 'collection value', 'lookup')
def _(d):
    return sorted({f"{c['board']} {c['T']}" for c in comps(d, r'^penebal') if c['board']})


# ---------------- FINISHING
@rule('F01', 'finishing', 'Visible assemblies (top, side, drawer) coded bc', 'F01 / NI2 lesson 7')
def _(d):
    return [c['fin'] == 'bc' for c in comps(d, r'rakitan (panel top|panel samp|laci)', asm=True)]


@rule('F01v', 'finishing', 'Code on visible assemblies', 'collection value', 'lookup')
def _(d):
    return sorted({c['fin'] or '-' for c in comps(d, r'rakitan (panel top|panel samp|laci)', asm=True)})


@rule('F02', 'finishing', 'Inner frames (back frame, inner front rail) coded d / cd', 'F02')
def _(d):
    return [c['fin'] in ('d', 'cd') for c in comps(d, r'frame belakang|datar dalam') if c['fin']]


@rule('F03', 'finishing', 'Back panel coded c (or de)', 'F02')
def _(d):
    return [c['fin'] in ('c', 'de') for c in comps(d, r'^(dinding|panel) belakang') if c['fin']]


@rule('F04v', 'finishing', 'Finishing system', 'collection value', 'lookup')
def _(d):
    return [d['head'].get('fin_system')]


# ---------------- HARDWARE
H = lambda d, p: [h for h in d['hw'] if re.search(p, low(h['name']))]


@rule('H01', 'hardware', 'Name plate costed', 'H01')
def _(d): return [bool(H(d, r'name plate'))]


@rule('H02', 'hardware', 'Anti tipping costed', 'H01')
def _(d): return [bool(H(d, r'anti tip'))]


@rule('H03', 'hardware', 'Glides / levellers costed, 4 per piece (more on wide pieces)', 'H01')
def _(d):
    g = H(d, r'glide|leveler|leveller')
    return [bool(g) and sum(x['qty'] or 0 for x in g) >= 4]


@rule('H04', 'hardware', 'One slide set per drawer', 'H01')
def _(d):
    n = sum(a['qty'] or 0 for a, k in drawers(d))
    if not n: return []
    s = sum(x['qty'] or 0 for x in H(d, r'peluncur|slide|rail'))
    return [s == n]


@rule('H05', 'hardware', 'Labour lines costed (ongkos bubut / ongkos HF)', 'NI2 vs R&D lesson 1')
def _(d): return [bool(H(d, r'ongkos'))]


@rule('H06v', 'hardware', 'Hardware block (in DM or ADDED COST)', 'N21 / C9', 'lookup')
def _(d): return sorted({h['block'] for h in d['hw']})


@rule('H07v', 'hardware', 'Screws (sekrup) per piece', 'collection value', 'lookup')
def _(d): return [sum(h['qty'] or 0 for h in H(d, r'sekrup'))]


@rule('H08', 'hardware', 'Counterweight bought as tekel pieces when a pemberat exists', 'N29')
def _(d):
    if not [c for c in d['comp'] if 'pemberat' in low(c['name'])]: return []
    return [bool(H(d, r'tekel|counter'))]


# ---------------- PACKING / PRICE
P = lambda d, p: [x for x in d['pack'] if re.search(p, low(x['name']))]


@rule('P01', 'packing', '8 corner protectors', 'P02')
def _(d):
    c = P(d, r'corner')
    return [bool(c) and c[0]['qty'] == 8]


@rule('P02v', 'packing', 'Packing set (honeycomb + aksesoris vs styrofoam)', 'P02', 'lookup')
def _(d):
    n = ' '.join(low(x['name']) for x in d['pack'])
    return ['C&B set (aksesoris, polyfoam 20, corners 8)' if 'aksesoris' in n else 'styrofoam set (area x 0.2 / printing)' if 'styrofoam' in n and 'printing' in n else 'other']


@rule('P03v', 'packing', 'Middle protector count', 'P02', 'lookup')
def _(d): return [x['qty'] for x in P(d, r'middle')]


@rule('PR1v', 'price', 'Price divisor', 'N21 / C13', 'lookup')
def _(d):
    for k in ('TOTAL  KAYU', 'TOTAL  DM', 'TOTAL DM'):
        if k in d['price'] and d['price'][k]['T']: return [d['price'][k]['T']]
    return []


@rule('PR2v', 'price', 'Exchange rate', 'C4', 'lookup')
def _(d): return [d['price'].get('1 US $ =', {}).get('W')]


@rule('PR3v', 'price', 'What the divisor applies to', 'C13', 'lookup')
def _(d):
    return ['(DM + hardware + packing) / k' if 'TOTAL  KAYU' in d['price'] else 'DM / k + ADDED COST' if 'ADDED COST' in d['price'] and (d['price']['ADDED COST']['W'] or any(h['block'] == 'added' for h in d['hw'])) else 'DM (incl hw + packing) / k']


# ---------------- run
res = []
for r in R:
    per = []
    for d in rd:
        v = r['fn'](d)
        per.append(dict(buyer=d['buyer'], coll=d['collection'], type=d['type'], sheet=d['sheet'], v=v))
    if r['kind'] == 'check':
        pb = defaultdict(list)
        for p in per:
            if p['v']: pb[p['buyer']].append(sum(p['v']) / len(p['v']))
        brate = {b: round(sum(x) / len(x), 2) for b, x in pb.items()}
        overall = round(sum(brate.values()) / len(brate), 2) if brate else None
        n_items = sum(len(p['v']) for p in per)
        # leave-one-buyer-out: worst rate of the rule when each buyer in turn is the held-out one
        lobo = min(brate.values()) if brate else None
        res.append(dict(code=r['code'], cat=r['cat'], text=r['text'], src=r['src'], kind='check', buyers=brate, n_buyers=len(brate),
                        n_products=sum(1 for p in per if p['v']), n_items=n_items, overall=overall, worst_buyer=lobo, per=per))
    else:
        bv = defaultdict(set)
        for p in per:
            for x in p['v']:
                if x is not None: bv[p['buyer']].add(x if not isinstance(x, list) else tuple(x))
        res.append(dict(code=r['code'], cat=r['cat'], text=r['text'], src=r['src'], kind='lookup', buyers={b: sorted(map(str, v)) for b, v in bv.items()}, n_buyers=len(bv), per=per))


def tier(x):
    if x['kind'] == 'lookup':
        vals = set(v for vs in x['buyers'].values() for v in vs)
        within = all(len(v) == 1 for v in x['buyers'].values())
        if len(vals) == 1 and x['n_buyers'] >= 3: return 1, 'same value for every buyer'
        return 2, ('one value per buyer - look it up per buyer / collection' if within else 'varies inside a buyer too - look it up per collection or product')
    if x['n_buyers'] >= 3 and x['overall'] >= 0.8 and x['worst_buyer'] >= 0.5: return 1, f"{x['n_buyers']} buyers, {round(100 * x['overall'])}% hit, worst buyer {round(100 * x['worst_buyer'])}%"
    if x['n_buyers'] >= 2 and x['overall'] >= 0.8: return 2, f"holds on {x['n_buyers']} buyers only - apply inside those buyers, flag elsewhere"
    hit = [b for b, v in x['buyers'].items() if v >= 0.8]
    if hit and len(hit) < x['n_buyers']: return 2 if len(hit) >= 2 else 3, f"holds for {', '.join(hit)} only ({round(100 * x['overall'])}% overall) - buyer / collection specific"
    return 3, f"{round(100 * (x['overall'] or 0))}% overall - flag only"


for x in res:
    x['tier'], x['why'] = tier(x)
json.dump(res, open('/home/claude/work/pattern/rules_eval.json', 'w'), indent=1, default=str)
for x in res:
    if x['kind'] == 'check':
        print(f"T{x['tier']} {x['code']:5s} {x['overall']!s:5s} n_b {x['n_buyers']} prod {x['n_products']:2d} items {x['n_items']:3d} | {x['text'][:70]} | {x['buyers']}")
    else:
        print(f"T{x['tier']} {x['code']:5s} LOOKUP | {x['text'][:50]} | {x['buyers']}")
