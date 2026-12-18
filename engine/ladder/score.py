"""Score an engine BOM against an R&D MBF sheet. R&D lines are matched to engine parts automatically
(role keywords or name overlap 55 %, material 15 %, size 30 %; optimal one-to-one assignment); an override map can pin pairs.
Scoring = back-tests #1 and #2: material exact; T within 0.5; W, L within 5 mm = 1, within 10% = 0.5; qty exact = 1, within 50% = 0.5."""
from . import settings as ST
import math, re, openpyxl, warnings
import numpy as np
from scipy.optimize import linear_sum_assignment
warnings.filterwarnings('ignore')
MATB = {'m': 'MDF', 'm1': 'MDF', 'p': 'PB', 'p1': 'PB', 'l': 'LVL', 'y': 'PLY', 'y1': 'PLY'}
MATW = {'m': 'Mahoni', 'M': 'Mahoni', 'mx': 'Mixwood', 'MX': 'Mixwood', 'x': 'Mixwood', 'X': 'Mixwood'}
# every wood the MBF form prices, by its code (D-69: R&D's pine drawer box is code P); MDF / PB / LVL / ply in either case
from . import woods as _WD
for _c, (_i, _n) in _WD.CODES.items(): MATW.setdefault(_c, _n.split(' NON FSC')[0].split(' FSC')[0].title())


def board(code):
    """a board code in column I as R&D writes it ('M1', 'm', 'P') -> MDF / PB / LVL / PLY (case does not matter)"""
    return MATB.get(str(code).strip().lower(), code) if code is not None else None


def wood_or_board(code):
    """an engine material code -> the same words R&D's lines are read as"""
    return MATW[code] if _WD.is_solid(code) or code in ('M', 'MX') else MATB.get(code)
ROLE_KW = {
 'top_skin': ['panel top'], 'top_core_long': ['penebal (depan', 'muka - blk', 'penebal top 1 (muka'], 'top_core_cross': ['samp - tgh', 'penebal top 1 (samp', 'penebal top 1 (tgh'],
 'side_skin': ['panel samp'], 'side_frame_v': ['penebal tegak', 'frame samp tegak', 'frame kaki'], 'side_frame_h': ['penebal datar', 'frame samp datar'],
 'front_stile': ['frame depan tegak'], 'post': ['profil depan tegak', 'kaki depan', 'tiang'], 'molding_wrap': ['tempelan profil tiang'],
 'molding_side': ['tempelan profil datar', 'profil list'], 'runner_frame': ['frame peluncur'], 'runner_holder': ['ganjal peluncur', 'klos penahan'],
 'klos350': ['klos 350'], 'klos_small': ['klos 200', 'klos 150 '], 'corner_block': ['klos corner bunfeet', 'klos corner bawah'],
 'front_rail_top': ['frame depan datar atas'], 'front_rail_mid': ['frame depan datar tgh', 'datar atas - tgh'], 'base_front': ['frame depan datar bwh', 'frame depan datar bawah'],
 'foot': ['bunfeet', 'kaki bawah'], 'back_frame_v': ['frame belakang tegak'], 'back_frame_h': ['frame belakang datar'], 'back_panel': ['dinding belakang'],
 'dust_panel': ['dust panel'], 'counterweight_cover': ['panel tutup'], 'counterweight_frame': ['frame rangka'], 'drawer_face': ['panel muka laci'],
 'drawer_band_v': ['tempelan muka laci tegak', 'tempelan muka laci'], 'drawer_band_h': ['tempelan muka laci datar', 'tempelan muka laci'],
 'drawer_front': ['papan muka - blk'], 'drawer_side': ['papan samp laci'], 'drawer_bottom': ['papan dasar laci'], 'drawer_klos': ['klos corner laci', 'klos segitiga'],
 'drawer_klos150': ['klos 150 laci'], 'drawer_support': ['frame support'], 'skid_long': ['skid panjang'], 'skid_short': ['skid pendek']}


def rnd_lines(path, sheet):
    ws = openpyxl.load_workbook(path, data_only=True, read_only=True)[sheet]
    out = []
    for r, row in enumerate(ws.iter_rows(min_row=18, max_row=142, max_col=30, values_only=True), 18):
        b = row[1]
        if not isinstance(b, str) or not b.strip(): continue
        b = b.strip()
        if b.startswith('RAKITAN') or b.upper() == b and row[7] is None and row[8] is None: continue
        h, i = row[7], row[8]
        mat = MATW.get(str(h).strip().upper(), MATW.get(h)) if h else board(i)
        if row[3] is None: continue
        out.append(dict(row=r, name=b, v=(mat, row[3], row[4], row[5], row[6])))
    return out


def my_lines(bom):
    return [dict(id=p['id'], name=p['name'], role=p['role'], v=(wood_or_board(p['mat']), p['T'], p['W'], p['L'], p['qty']))
            for p in bom['parts'] if p['role'] != 'assembly' and p['qty']]


def _dim(a, b):
    d = abs(a - b); return 1 if d <= ST.get('score', 'size_full_mm') else (0.5 if b and d <= ST.get('score', 'size_half_pct') * b else 0)


def score_pair(m, t):
    if m is None: return dict(mat=0, T=0, W=0, L=0, q=0)
    s = dict(mat=1 if m[0] == t[0] else 0, T=1 if abs(m[1] - t[1]) <= ST.get('score', 'T_tol_mm') else 0, W=_dim(m[2], t[2]), L=_dim(m[3], t[3]))
    s['q'] = 1 if m[4] == t[4] else (0.5 if abs(m[4] - t[4]) <= ST.get('score', 'qty_half_pct') * t[4] else 0)
    return s


# Pairing (owner, 10 Dec 2026: real comparisons listed engine parts as "missing" while the same part was there under another
# name). Names: R&D abbreviations read as the full word, and the overlap is counted on the shorter name, so "penebal tegak"
# pairs with "penebal samp tegak (panjang)"; the role keywords still count as a full name match. Sizes weigh more than before.
NAME_SYN = {'tgh': 'tengah', 'samp': 'samping', 'blk': 'belakang', 'bwh': 'bawah', 'dpn': 'depan', 'muka': 'depan', 'segitiga': 'corner', 'tiang': 'tegak'}
NAME_STOP = {'mdf', 'x', 'dan', 'and', 'the'}


def _toks(s):
    return {NAME_SYN.get(w, w) for w in re.findall(r'[a-z]+|\d+', s.lower()) if w not in NAME_STOP}


def name_sim(a, b):
    A, B = _toks(a), _toks(b)
    return len(A & B) / min(len(A), len(B)) if A and B else 0


def size_sim(m, t):
    """0-1: thickness within 1 mm (half within 6), width and length closer = higher"""
    s = 0
    if m[1] is not None and t[1] is not None: s += 1 if abs(m[1] - t[1]) <= 1 else (0.5 if abs(m[1] - t[1]) <= 6 else 0)
    for i in (2, 3):
        if m[i] is not None and t[i] is not None and t[i]: s += math.exp(-abs(m[i] - t[i]) / max(30, 0.15 * t[i]))
    return s / 3


def sim(m, t):
    n = t['name'].lower()
    kw = any(k in n for k in ROLE_KW.get(m.get('role'), [])) or n.strip() == m['name'].lower().strip()   # same line name = same part
    name = 1.0 if kw else name_sim(m['name'], t['name'])
    return 0.55 * name + 0.15 * (1 if m['v'][0] == t['v'][0] else 0) + 0.30 * size_sim(m['v'], t['v'])


def match(bom, theirs, override=None):
    M = my_lines(bom)
    S = np.array([[sim(m, t) for m in M] for t in theirs]) if M and theirs else np.zeros((len(theirs), 0))
    ri, ci = linear_sum_assignment(-S)
    pair = {}
    for i, j in zip(ri, ci):
        if S[i, j] >= ST.get('score', 'match_min'): pair[i] = j
    if override:
        for tname, mname in override.items():
            ti = next(i for i, t in enumerate(theirs) if t['name'] == tname)
            pair.pop(ti, None)
            if mname:
                mj = next(j for j, m in enumerate(M) if m['name'] == mname)
                for k, v in list(pair.items()):
                    if v == mj: pair.pop(k)
                pair[ti] = mj
    return M, pair


def score(bom, theirs, override=None):
    M, pair = match(bom, theirs, override)
    rows = []
    for i, t in enumerate(theirs):
        m = M[pair[i]] if i in pair else None
        rows.append(dict(rd=t['name'], rd_v=t['v'], mine=m['name'] if m else None, my_v=m['v'] if m else None, s=score_pair(m['v'] if m else None, t['v'])))
    n = len(theirs)
    agg = {f: round(sum(r['s'][f] for r in rows) / n, 3) for f in ('mat', 'T', 'W', 'L', 'q')}
    agg['identified'] = round(len(pair) / n, 3)
    agg['size'] = round((agg['T'] + agg['W'] + agg['L']) / 3, 3)
    agg['part'] = round(sum(sum(r['s'].values()) / 5 for r in rows) / n, 3)
    agg['precision'] = round(len(pair) / max(1, len(M)), 3)
    agg['n_rd'], agg['n_mine'] = n, len(M)
    # the same pairs scored on the sizes AS DRAWN (each part's drawn box), from the same run (owner, 17 Dec 2026: 'R&D sizing
    # on may be the overfitted one'): reading accuracy and R&D's sizing conventions are then seen apart, with no second run
    from .run_product import drawn_size
    byid = {p['id']: p for p in bom['parts']}
    spare = ST.get('score', 'spare_max_mm')
    dW = dL = expl = drawn_n = 0
    for i, t in enumerate(theirs):
        if i not in pair: continue
        m = M[pair[i]]; d = drawn_size(byid.get(m['id'], {}))
        if not d: continue
        drawn_n += 1
        dW += _dim(d['W'], t['v'][2]); dL += _dim(d['L'], t['v'][3])
        r = rows[i]['s']
        if r['W'] + r['L'] < 2 and all(0 <= t['v'][k] - d[f] <= spare for k, f in ((2, 'W'), (3, 'L'))): expl += 1
    if drawn_n:
        agg['W_as_drawn'], agg['L_as_drawn'] = round(dW / n, 3), round(dL / n, 3)
        agg['size_as_drawn'] = round((agg['T'] + agg['W_as_drawn'] + agg['L_as_drawn']) / 3, 3)
        agg['size_off_by_spare_only'] = round(expl / n, 3)       # costed size differs, but R&D = drawn + 0..spare mm on both sides
    used = {M[j]['name'] for j in pair.values()}
    return dict(agg=agg, rows=rows, extra=[m['name'] for m in M if m['name'] not in used])
