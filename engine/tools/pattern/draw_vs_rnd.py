"""How much of R&D's sizes can be read straight off the drawing? For each nightstand with a drawing, every R&D component
W and L >= 60 mm is classed as: on the drawing (+/-1), drawing +10, drawing +20, or not on the drawing.
Chance baseline: the same test against the drawing values shifted by +/-4 and +/-6 mm (a value 'matches' by luck that often)."""
import json, re
from collections import defaultdict
rd = {(d['buyer'], d['sheet']): d for d in json.load(open('/home/claude/work/pattern/rd2.json'))}


def dims_json(p):
    d = json.load(open(p)); out = []
    for o in d['OBJECTS']:
        e = o.get('entity') or ''
        if e.startswith('DIMENSION') and isinstance(o.get('act_measurement'), (int, float)):
            t = o.get('user_text') or ''; mt = re.match(r'^\s*([\d.]+)\s*$', t)
            out.append(float(mt.group(1)) if mt else o['act_measurement'])
    return out


S = '/home/claude/src/'; W = '/home/claude/work/pattern/'
PAIRS = [('C&B', 'NANTES OPEN NIGHT STAND-', dims_json(S + 'nantes/nantes.json'), 'Nantes DWG (all revisions in one file)'),
         ('C&B', 'Sheet1', json.load(open(W + 'dims_lucian.json')), 'lucian.dwg'),
         ('Uttermost', '1 DRW NIGHT STAND (All MAHONI) ', json.load(open(W + 'dims_ut.json')), 'mock-up PDF R2 10-10-2026 (text numbers)'),
         ('Hollan House', 'NIGHT STAND', dims_json(S + 'hh/hh.json'), 'REV 1 mock-up DWG'),
         ('AW', 'NIGHT STAND', dims_json(S + 'aw/aw.json'), 'NS_3_DRAWER.dwg'),
         ('BJS / Twigs Road', 'NI2-01041 NIGHT STAND (SIDE)', dims_json(S + 'ni2/ni2.json'), 'NI2-01041 gambar mockup DWG')]


def cls(v, D):
    for off, lab in ((0, 'on drawing'), (10, 'drawing +10'), (20, 'drawing +20')):
        if any(abs(v - off - x) <= 1 for x in D): return lab
    return 'not on drawing'


GROUP = [('drawer', r'laci'), ('skin / panel', r'^panel|dinding|dust'), ('core strip', r'^penebal'), ('solid frame / leg', r'frame|profil|kaki|tonggak|bunfeet|edging|apron|tiang'),
         ('klos / small', r'klos|ganjal|support'), ('skid', r'skid')]
res = []
for buyer, sheet, D, src in PAIRS:
    d = rd[(buyer, sheet)]
    D = [x for x in D if x >= 50]
    cnt = defaultdict(lambda: defaultdict(int)); base = defaultdict(int); n = 0
    for c in d['comp']:
        if c['asm']: continue
        g = next((g for g, p in GROUP if re.search(p, c['name'].lower())), 'other')
        for v in (c['W'], c['L']):
            if not isinstance(v, (int, float)) or v < 60: continue
            k = cls(v, D); cnt[g][k] += 1; cnt['ALL'][k] += 1; n += 1
            for sh in (4, -4, 6, -6):
                if cls(v, [x + sh for x in D]) != 'not on drawing': base['hits'] += 1
    a = cnt['ALL']; tot = sum(a.values())
    res.append(dict(buyer=buyer, sheet=sheet, src=src, n_dims=len(D), n_sizes=tot,
                    on=a['on drawing'] / tot, p10=a['drawing +10'] / tot, p20=a['drawing +20'] / tot, none=a['not on drawing'] / tot,
                    chance=base['hits'] / (4 * tot), groups={g: dict(v) for g, v in cnt.items() if g != 'ALL'}))
    r = res[-1]
    print(f"{buyer:16s} dims {len(D):4d} sizes {tot:3d} | on {r['on']:.0%} +10 {r['p10']:.0%} +20 {r['p20']:.0%} none {r['none']:.0%} | any {1 - r['none']:.0%} vs chance {r['chance']:.0%}")
json.dump(res, open(W + 'draw_vs_rnd.json', 'w'), indent=1)
