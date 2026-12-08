"""Score an engine BOM against an R&D MBF sheet. R&D lines are matched to engine parts automatically
(role keywords + name tokens + material + size, optimal one-to-one assignment); an override map can pin pairs.
Scoring = back-tests #1 and #2: material exact; T within 0.5; W, L within 5 mm = 1, within 10% = 0.5; qty exact = 1, within 50% = 0.5."""
from . import settings as ST
import re, openpyxl, warnings
import numpy as np
from scipy.optimize import linear_sum_assignment
warnings.filterwarnings('ignore')
MATB = {'m': 'MDF', 'm1': 'MDF', 'p': 'PB', 'p1': 'PB', 'l': 'LVL', 'y': 'PLY'}
MATW = {'m': 'Mahoni', 'M': 'Mahoni', 'mx': 'Mixwood', 'MX': 'Mixwood', 'x': 'Mixwood', 'X': 'Mixwood'}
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
        mat = MATW.get(h) if h else MATB.get(i, i)
        if row[3] is None: continue
        out.append(dict(row=r, name=b, v=(mat, row[3], row[4], row[5], row[6])))
    return out


def my_lines(bom):
    return [dict(id=p['id'], name=p['name'], role=p['role'], v=(MATW[p['mat']] if p['mat'] in ('M', 'MX') else MATB.get(p['mat']), p['T'], p['W'], p['L'], p['qty']))
            for p in bom['parts'] if p['role'] != 'assembly' and p['qty']]


def _dim(a, b):
    d = abs(a - b); return 1 if d <= ST.get('score', 'size_full_mm') else (0.5 if b and d <= ST.get('score', 'size_half_pct') * b else 0)


def score_pair(m, t):
    if m is None: return dict(mat=0, T=0, W=0, L=0, q=0)
    s = dict(mat=1 if m[0] == t[0] else 0, T=1 if abs(m[1] - t[1]) <= ST.get('score', 'T_tol_mm') else 0, W=_dim(m[2], t[2]), L=_dim(m[3], t[3]))
    s['q'] = 1 if m[4] == t[4] else (0.5 if abs(m[4] - t[4]) <= ST.get('score', 'qty_half_pct') * t[4] else 0)
    return s


def sim(m, t):
    n = t['name'].lower()
    kw = any(k in n for k in ROLE_KW.get(m['role'], [])) or n.strip() == m['name'].lower().strip()   # same line name = same part
    tok = lambda s: set(re.findall(r'[a-z]+', s.lower())) - {'laci', 'frame', 'klos', 'panel'}
    a, b = tok(m['name']), tok(t['name'])
    j = len(a & b) / max(1, len(a | b))
    s = score_pair(m['v'], t['v'])
    return (1.0 if kw else 0.4 * j) * 0.7 + 0.15 * s['mat'] + 0.15 * (s['T'] + s['W'] + s['L']) / 3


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
    used = {M[j]['name'] for j in pair.values()}
    return dict(agg=agg, rows=rows, extra=[m['name'] for m in M if m['name'] not in used])
