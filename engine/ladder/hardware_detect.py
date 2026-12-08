"""Hardware layer for stage 4: find fasteners DRAWN on the DWG and count them.
Threads are drawn as dense runs of short slanted segments. A cluster of >= MIN_SEG such segments inside a view is one
drawn fastener (bolt, screw, insert nut). Its long axis and length are measured; position is mapped to product coordinates.
Total count = for each height band, (distinct positions across in the front view) x (distinct positions in depth in the side view)
- the product is assumed mirror-symmetric, which the reader must confirm. The count is compared with the hardware list."""
from . import settings as ST
import math
from collections import defaultdict


def _slanted(segs, box, maxlen=None):
    maxlen = ST.get('hardware', 'slanted_max_mm', maxlen)
    x0, y0, x1, y1 = box; out = []
    for a, b in segs:
        if not (x0 <= a[0] <= x1 and y0 <= a[1] <= y1 and x0 <= b[0] <= x1 and y0 <= b[1] <= y1): continue
        dx, dy = b[0] - a[0], b[1] - a[1]; L = math.hypot(dx, dy)
        if 0.6 < L <= maxlen:
            ang = abs(math.degrees(math.atan2(dy, dx))) % 180
            if 8 < ang < 82 or 98 < ang < 172: out.append(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
    return out


def _cluster(pts, eps=None):
    eps = ST.get('hardware', 'cluster_eps_mm', eps)
    cell = defaultdict(list)
    for i, p in enumerate(pts): cell[(int(p[0] // eps), int(p[1] // eps))].append(i)
    parent = list(range(len(pts)))

    def find(i):
        while parent[i] != i: parent[i] = parent[parent[i]]; i = parent[i]
        return i
    for (cx, cy), idx in cell.items():
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for j in cell.get((cx + dx, cy + dy), []):
                    for i in idx:
                        if i < j and math.dist(pts[i], pts[j]) <= eps: parent[find(i)] = find(j)
    groups = defaultdict(list)
    for i in range(len(pts)): groups[find(i)].append(pts[i])
    return list(groups.values())


def detect(segs, views, min_seg=None):
    min_seg = ST.get('hardware', 'min_marks', min_seg)
    found = {}
    for vn, v in views.items():
        pts = _slanted(segs, v['box'])
        cl = [c for c in _cluster(pts) if len(c) >= min_seg]
        a, c2 = v['axes']; ox, oy = v['origin']; sa, sc = v.get('sign', (1, 1))
        items = []
        for c in cl:
            xs = [p[0] for p in c]; ys = [p[1] for p in c]
            bx = (min(xs), min(ys), max(xs), max(ys))
            w, h = bx[2] - bx[0], bx[3] - bx[1]
            items.append(dict(box=bx, n=len(c), axis='vertical' if h >= w else 'horizontal', length=round(max(w, h)), width=round(min(w, h), 1),
                              **{a: round(((bx[0] + bx[2]) / 2 - ox) * sa), c2: round(((bx[1] + bx[3]) / 2 - oy) * sc)}))
        found[vn] = items
    return found


def count3d(found, band=None, gap=None):
    """combine the front (X, Z) and side (Y, Z) detections into a 3-D count per height band"""
    band = ST.get('hardware', 'band_mm', band); gap = ST.get('hardware', 'gap_mm', gap)
    F, S = found.get('front', []), found.get('side', [])
    bands = []
    for f in F + S:
        z = f['Z']
        b = next((b for b in bands if abs(b['Z'] - z) <= band), None)
        if not b: b = dict(Z=z, X=[], Y=[], len=[]); bands.append(b)
        if 'X' in f: b['X'].append(f['X'])
        if 'Y' in f: b['Y'].append(f['Y'])
        b['len'].append(f['length'])

    def distinct(v):
        v = sorted(v); out = []
        for x in v:
            if not out or x - out[-1] > gap: out.append(x)
        return out
    rows = []
    for b in sorted(bands, key=lambda b: b['Z']):
        xs, ys = distinct(b['X']), distinct(b['Y'])
        nx = max(len(xs), 1); ny = max(len(ys), 1)
        # front views usually show one side only (section): mirror if all X are on one half
        if xs and (all(x < 305 for x in xs) or all(x > 305 for x in xs)): nx *= 2
        rows.append(dict(Z=b['Z'], X=xs, Y=ys, count=nx * ny, length=max(b['len']), seen_front=bool(b['X']), seen_side=bool(b['Y'])))
    return rows


def classify(found, bom, views, min_bolt=None):
    """drop thread-like clusters that are really turned profiles (inside a turned part), split bolts from small items"""
    min_bolt = ST.get('hardware', 'bolt_min_mm', min_bolt)
    from .redraw import rects
    out = {}
    for vn, items in found.items():
        turned = [r['r'] for r in rects(bom, views[vn]) if r['shape'] != 'box']
        keep = []
        for it in items:
            x0, y0, x1, y1 = it['box']; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
            # profile silhouettes of a turned part sit near its outline; a bolt runs near its axis
            in_turned = any(t[0] - 2 <= cx <= t[2] + 2 and t[1] - 2 <= cy <= t[3] + 2 and min(cx - t[0], t[2] - cx) < 0.3 * (t[2] - t[0]) for t in turned)
            if in_turned or it['length'] < 4: continue
            it = dict(it, kind='bolt / threaded rod' if it['length'] >= min_bolt else 'small (screw head, dowel, pin)')
            keep.append(it)
        out[vn] = keep
    return out


def suggest(found, band=None):
    band = ST.get('hardware', 'suggest_band_mm', band)
    bolts = {vn: [i for i in it if i['kind'].startswith('bolt')] for vn, it in found.items()}
    rows = count3d(bolts, band=band)
    small = {vn: len([i for i in it if i['kind'].startswith('small')]) for vn, it in found.items()}
    return dict(bolt_bands=rows, bolts_total=sum(r['count'] for r in rows), small_per_view=small)


def findings(sug, bom, Finding):
    hw = bom.get('hardware', [])
    costed = sum(h[1] or 0 for h in hw if any(k in h[0].lower() for k in ('baut', 'bolt', 'jcbc', 'hanger', 'screw m', 'threaded')))
    out = [Finding('R5', 'FLAG' if costed < sug['bolts_total'] else 'PASS',
                   f"drawn threaded fasteners ~{sug['bolts_total']} (" + ', '.join('Z%s: %s' % (r['Z'], r['count']) for r in sug['bolt_bands']) + f") vs bolts costed {costed}"
                   + (' - raise the bolt count or explain each band' if costed < sug['bolts_total'] else ''), '', {}, 'hardware layer')]
    if any(sug['small_per_view'].values()):
        out.append(Finding('R5', 'FLAG', f"small drawn fasteners / dowels per view {sug['small_per_view']} - check dowels, cross dowels, insert nuts against the hardware list", '', {}, 'hardware layer'))
    return out
