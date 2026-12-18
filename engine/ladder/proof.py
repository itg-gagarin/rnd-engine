"""Prove every size against the drawing (code, no AI; D-62, 18 Dec 2026). Tested offline on four drawings first (D-61,
docs/ARCHITECTURE.md section 12).

For each part of a breakdown and each of its three sizes (T, W, L: its drawn box's extents, smallest to largest), the drawing
itself is asked whether it states that size. In order of strength:
  dimension       a written dimension's two measured points land on the part's two edges (its number = the size)
  dimension line  both edges are on drawn lines and on the two reference lines of a dimension of that size elsewhere in the view
  two views       both edges are on drawn lines in two views
  edge to edge    a line is drawn exactly from one edge to the other across the part
  own outline     the part's whole outline (four edges) is drawn in one view
Not proven (a work item for the inspector, then a question for R&D, never a guess):
  jointed?        a longer dimension covers the part's LENGTH by a joint's width at the ends (dovetail, tenon, groove):
                  the cut length may be the dimension's (on the walked drawings R&D's length matched it 4 times out of 5)
  one view        both edges on drawn lines in one view only (a wrong part can sit on another part's lines: DR1's drawer side)
  not proven      none of the above
  contradicted    a dimension lands on both edges but states another number

snap(): before proving, each copy of an assembly (its boxes that touch) may move up to proof.snap_reach_mm along one axis at a
time so its edges fall on the drawn lines: sizes never change, a box never leaves the product, the smallest move among the
best fits wins (layers of equal thickness repeat), and a move that would lose a proven size is undone. This differs from D-25's
measuring step (switched off): that one moved and resized single boxes onto any nearby line."""
import numpy as np

from . import reconcile as RC, redraw as RDW, settings as ST

AX = {'X': 0, 'Y': 1, 'Z': 2}
SIZE = {'X': 'W', 'Y': 'D', 'Z': 'H'}
PROVEN = ('dimension', 'dimension text', 'dimension line', 'two views', 'edge to edge', 'own outline')
ORDER = PROVEN + ('jointed?', 'one view', 'not proven', 'contradicted')


def dims_from_raw(dims_raw):
    """dtxt.get's dimensions -> [dict(id, value, text, span)] with the same ids the agents see (entities.py: D001 = first)"""
    out = []
    for i, dd in enumerate(dims_raw or []):
        if dd[1] is None: continue
        sp = dd[3] if len(dd) > 3 else None
        out.append(dict(id=f'D{i + 1:03d}', value=float(dd[1]), text=dd[2] or '',
                        span=[list(sp[0][:2]), list(sp[1][:2])] if sp else None))
    return out


def _numbers(texts):
    """(x, y, mm) of every text that is a size: '467', '467 mm', or inches with the mm in brackets '18 3/8 [467]'"""
    import re
    out = []
    for t in texts or []:
        if isinstance(t, dict): x, y, txt = (t.get('at') or [None, None])[0], (t.get('at') or [None, None])[1], t.get('text')
        else: (x, y), txt = t[0][:2], t[1]
        if x is None or txt is None: continue
        c = re.sub(r'\\[A-Za-z][^;\\{}]*;', '', str(txt)); c = re.sub(r'[{}]', '', c).strip()
        m = re.search(r'\[(\d+(?:[.,]\d+)?)\]', c) or re.fullmatch(r'[^\d]{0,2}(\d+(?:[.,]\d+)?)\s*(?:mm)?', c)
        if m: out.append((float(x), float(y), float(m.group(1).replace(',', '.'))))
    return out


def _stated(d):
    """the number a dimension states: its text when the text is a plain number (an override), else its measured value"""
    import re
    t = str(d.get('text') or '').replace('<>', '').strip()
    m = re.fullmatch(r'[^\d]{0,3}(\d+(?:[.,]\d+)?)\s*(mm)?', t)
    return float(m.group(1).replace(',', '.')) if m else float(d['value'])


class Drawing:
    """the drawn lines of each view and the dimensions with measured points, prepared once"""

    def __init__(self, bom, views, segs, dims, texts=None):
        self.views, self.size = views, bom['size']
        self.memo = {}                                  # part boxes -> its proof (the inspector re-checks after every fix)
        self.tol = ST.get('reconcile', 'line_tol_mm')
        self.lines = {vn: RC.hv(segs, RC.view_product_box(v, bom['size'])) for vn, v in views.items()}
        self.dims = {}
        for vn, v in views.items():
            x0, y0, x1, y1 = RC.view_product_box(v, bom['size'])
            rows = []
            for d in dims or []:
                sp = d.get('span')
                if not sp: continue
                (a0, b0), (a1, b1) = sp
                if not all(x0 - 60 <= x <= x1 + 60 for x in (a0, a1)) or not all(y0 - 60 <= y <= y1 + 60 for y in (b0, b1)): continue
                rows.append((a0, b0, a1, b1, d['value'], _stated(d), d['id']))
            self.dims[vn] = rows
        # numbers written as plain text (an exported or exploded dimension: 18 Dec 2026, the vanity's buyer sheet had 49 dimension
        # objects and its other sizes as text): (x, y, value) inside each view
        self.nums = {}
        for vn, v in views.items():
            x0, y0, x1, y1 = RC.view_product_box(v, bom['size'])
            self.nums[vn] = [(x, y, val) for x, y, val in _numbers(texts) if x0 - 200 <= x <= x1 + 200 and y0 - 200 <= y <= y1 + 200]

    def support(self, vn, horiz, c, t0, t1):
        H, V = self.lines[vn]
        return RC._support(V if horiz else H, c, t0, t1, self.tol)[0]


def _part_proof(p, dw, only_axes=None):
    """{axis: dict(dim, contra, line, aligned, closed, cover, span)} for one part over all its boxes and views"""
    tol, sup_min, jmax = ST.get('proof', 'dim_tol_mm'), ST.get('proof', 'edge_support'), ST.get('proof', 'joint_max_mm')
    st = {k: {n: set() for n in ('dim', 'contra', 'line', 'aligned', 'closed', 'cover', 'span', 'dtext')} for k in 'XYZ'}
    for b in p.get('geo') or []:
        if len(b) != 6: continue
        for vn, v in dw.views.items():
            if not RDW.in_view(b, v): continue
            x0, y0, x1, y1 = RDW.project(b, v)
            a, c = v['axes']
            H, V = dw.lines[vn]
            e4 = [dw.support(vn, True, x0, y0, y1), dw.support(vn, True, x1, y0, y1), dw.support(vn, False, y0, x0, x1), dw.support(vn, False, y1, x0, x1)]
            if min(e4) >= sup_min and x1 - x0 >= 0.5 and y1 - y0 >= 0.5:
                st[a]['closed'].add(vn); st[c]['closed'].add(vn)
            for ax, lo, hi, plo, phi, horiz, f0, f1 in ((a, x0, x1, y0, y1, True, e4[0], e4[1]), (c, y0, y1, x0, x1, False, e4[2], e4[3])):
                if hi - lo < 0.5 or (only_axes and ax not in only_axes): continue
                if f0 >= sup_min and f1 >= sup_min:
                    st[ax]['line'].add(vn)
                    # a written number equal to the size, placed between the two drawn edges (a dimension's text)
                    for tx, ty, val in dw.nums.get(vn, ()):
                        along, across = (tx, ty) if horiz else (ty, tx)
                        if abs(val - (hi - lo)) <= tol and lo - tol <= along <= hi + tol and plo - 250 <= across <= phi + 250:
                            st[ax]['dtext'].add(f'{val:g} in {vn}')
                A = H if horiz else V                     # a line along this axis drawn from one edge exactly to the other
                if len(A) and ((np.abs(A[:, 1] - lo) <= tol) & (np.abs(A[:, 2] - hi) <= tol) & (A[:, 0] >= plo - tol) & (A[:, 0] <= phi + tol)).any():
                    st[ax]['span'].add(vn)
                for a0, b0, a1, b1, meas, val, did in dw.dims[vn]:
                    al = (min(a0, a1), max(a0, a1)) if horiz else (min(b0, b1), max(b0, b1))
                    ac = (b0, b1) if horiz else (a0, a1)
                    if abs(meas - (al[1] - al[0])) > tol: continue          # it measures the other direction
                    near = all(plo - 2 <= q <= phi + 2 for q in ac)
                    over = (lo - al[0], al[1] - hi)
                    if max(over) > tol and all(-tol <= o <= jmax for o in over) and any(plo - 2 <= q <= phi + 2 for q in ac):
                        st[ax]['cover'].add(f'{did} {val:g}')
                    if abs(al[0] - lo) > tol or abs(al[1] - hi) > tol: continue
                    if not near:
                        st[ax]['aligned'].add(did); continue
                    (st[ax]['dim'] if abs(val - (hi - lo)) <= tol else st[ax]['contra']).add(f'{did} {val:g}')
    return st


def prove(bom, views, segs, dims, only=None, dw=None, texts=None):
    """{part id: {'T'|'W'|'L': dict(status, axis, size, by)}} for every part with a drawn box"""
    dw = dw or Drawing(bom, views, segs, dims, texts)
    out = {}
    for p in bom['parts']:
        if p.get('role') == 'assembly' or not p.get('qty') or not p.get('geo'): continue
        if only is not None and p['id'] not in only: continue
        boxes = [b for b in p['geo'] if len(b) == 6]
        if not boxes: continue
        key = tuple(tuple(round(float(x), 2) for x in b) for b in boxes)
        if key in dw.memo: out[p['id']] = dw.memo[key]; continue
        st = _part_proof(p, dw)
        ext = {k: max(b[2 * AX[k] + 1] - b[2 * AX[k]] for b in boxes) for k in 'XYZ'}
        res = {}
        for f, k in zip('TWL', sorted('XYZ', key=lambda k: ext[k])):
            s = st[k]
            if f == 'L' and s['cover'] and not s['dim']: status, by = 'jointed?', sorted(s['cover'])
            elif s['dim']: status, by = 'dimension', sorted(s['dim'])
            elif s['dtext']: status, by = 'dimension text', sorted(s['dtext'])
            elif s['contra']: status, by = 'contradicted', sorted(s['contra'])
            elif s['aligned'] and s['line']: status, by = 'dimension line', sorted(s['aligned'])
            elif len(s['line']) >= 2: status, by = 'two views', sorted(s['line'])
            elif s['span']: status, by = 'edge to edge', sorted(s['span'])
            elif s['line'] & s['closed']: status, by = 'own outline', sorted(s['line'] & s['closed'])
            elif s['line']: status, by = 'one view', sorted(s['line'])
            else: status, by = 'not proven', []
            res[f] = dict(status=status, axis=k, size=round(ext[k], 1), by=by[:4])
        out[p['id']] = dw.memo[key] = res
    return out


def _clusters(bom, touch=3.0):
    """each copy of an assembly: the boxes of one assembly that touch, transitively -> [[(part id, box index)]]"""
    items = [(p['id'], gi, b, p.get('asm')) for p in bom['parts'] if p.get('role') != 'assembly' and p.get('geo')
             for gi, b in enumerate(p['geo']) if len(b) == 6]
    t = lambda a, b: all(a[2 * k] <= b[2 * k + 1] + touch and b[2 * k] <= a[2 * k + 1] + touch for k in range(3))
    seen, out = set(), []
    for i in range(len(items)):
        if i in seen: continue
        grp, stack = [], [i]; seen.add(i)
        while stack:
            j = stack.pop(); grp.append(j)
            for k in range(len(items)):
                if k not in seen and items[k][3] == items[j][3] and t(items[k][2], items[j][2]): seen.add(k); stack.append(k)
        out.append([(items[j][0], items[j][1]) for j in grp])
    return out


def _strong(bom, dw, ids):
    return sum(1 for r in prove(bom, dw.views, None, None, only=set(ids), dw=dw).values() for v in r.values() if v['status'] in PROVEN)


def snap(bom, views, segs, dims, dw=None):
    """move whole assembly copies (then single boxes by a little) onto the drawn lines; returns the moves made"""
    reach, step, fine = ST.get('proof', 'snap_reach_mm'), ST.get('proof', 'snap_step_mm'), ST.get('proof', 'snap_fine_mm')
    dw = dw or Drawing(bom, views, segs, dims)
    P = {p['id']: p for p in bom['parts']}

    def score(b, k):
        s = 0.0
        for vn, v in dw.views.items():
            if k not in v['axes'] or not RDW.in_view(b, v): continue
            x0, y0, x1, y1 = RDW.project(b, v)
            horiz = v['axes'][0] == k
            lo, hi, plo, phi = (x0, x1, y0, y1) if horiz else (y0, y1, x0, x1)
            s += dw.support(vn, horiz, lo, plo, phi) + dw.support(vn, horiz, hi, plo, phi)
        return s

    def shifted(b, i, d):
        nb = list(b); nb[2 * i] += d; nb[2 * i + 1] += d
        return nb
    moves = []
    for grp in _clusters(bom):
        ids = {i for i, _ in grp}
        for k in 'XYZ':
            i = AX[k]; ext = float(bom['size'][SIZE[k]])
            boxes = [P[pid]['geo'][gi] for pid, gi in grp]
            ok = lambda d: all(b[2 * i] + d >= -1 and b[2 * i + 1] + d <= ext + 1 for b in boxes)
            base = sum(score(b, k) for b in boxes)
            cand = [(sum(score(shifted(b, i, d), k) for b in boxes), d) for d in np.arange(-reach, reach + 1e-9, step) if ok(d)]
            if not cand: continue
            top = max(c[0] for c in cand)
            near = sorted(c for c in cand if c[0] >= top - 0.5)
            best = min(near, key=lambda c: abs(c[1]))             # the smallest fitting move (equal layers repeat further out) ...
            run_ = sorted((c for c in near), key=lambda c: c[1])   # ... taken at the middle of its run of fitting moves (line tolerance)
            band = [best]
            for c in run_:
                if c[1] > band[-1][1] and c[1] - band[-1][1] <= step + 1e-6: band.append(c)
            for c in reversed(run_):
                if c[1] < band[0][1] and band[0][1] - c[1] <= step + 1e-6: band.insert(0, c)
            best = (max(c[0] for c in band), band[len(band) // 2][1])
            if abs(best[1]) < 1e-9 or best[0] - base < max(1.0, 0.25 * len(boxes)): continue
            before = _strong(bom, dw, ids)
            for b in boxes: b[2 * i] += best[1]; b[2 * i + 1] += best[1]
            if _strong(bom, dw, ids) < before:                         # never lose a proven size
                for b in boxes: b[2 * i] -= best[1]; b[2 * i + 1] -= best[1]
                continue
            moves.append(dict(parts=sorted(ids), axis=k, mm=round(float(best[1]), 1)))
    for p in bom['parts']:                                              # then each box alone, by drawing rounding only
        if p.get('role') == 'assembly': continue
        for b in p.get('geo') or []:
            if len(b) != 6: continue
            for k in 'XYZ':
                i = AX[k]; ext = float(bom['size'][SIZE[k]]); base = score(b, k); best = (base, 0.0)
                for d in np.arange(-fine, fine + 1e-9, step):
                    nb = shifted(b, i, d)
                    if nb[2 * i] < -1 or nb[2 * i + 1] > ext + 1: continue
                    sc = score(nb, k)
                    if sc > best[0] + 1e-6: best = (sc, d)
                if best[1] and best[0] - base >= 0.5:
                    before = _strong(bom, dw, {p['id']})
                    b[2 * i] += best[1]; b[2 * i + 1] += best[1]
                    if _strong(bom, dw, {p['id']}) < before: b[2 * i] -= best[1]; b[2 * i + 1] -= best[1]
    return moves


def summary(pr, bom, limit=60):
    """the share of sizes the drawing proves, counts per status, parts with fewer drawn boxes than pieces, and the work list"""
    from collections import Counter
    c = Counter(v['status'] for r in pr.values() for v in r.values())
    n = sum(c.values()); k = sum(c[s] for s in PROVEN)
    names = {p['id']: p.get('name') for p in bom['parts']}
    work = [f"{pid} {names.get(pid, '')}: {f} {v['size']:g} {v['status']}" + (f" ({', '.join(v['by'][:2])})" if v['by'] else '')
            for pid, r in pr.items() for f, v in r.items() if v['status'] not in PROVEN]
    short = [f"{p['id']} {p.get('name')}: {len(p.get('geo') or [])} of {int(p['qty'])} pieces placed" for p in bom['parts']
             if p.get('role') != 'assembly' and p.get('geo') and p.get('qty') and len(p['geo']) < int(p['qty'])]
    return dict(sizes=n, proven=k, pct=round(100 * k / n) if n else None, by_status={s: c[s] for s in ORDER if c[s]},
                copies_short=len(short), work=work[:limit], short=short[:limit])


def run(bom, views, segs, dims, do_snap=True, texts=None):
    """snap (when on) then prove; the bom's boxes may move (sizes never change). Returns (proof, summary, moves)."""
    dw = Drawing(bom, views, segs, dims, texts)
    moves = snap(bom, views, segs, dims, dw=dw) if do_snap and ST.get('proof', 'snap_on') else []
    pr = prove(bom, views, segs, dims, dw=dw)
    return pr, summary(pr, bom), moves
