"""Snap an AI draft to the drawing's own dimensions (owner, 11 Dec 2026: "fix the reading step and snap to dimensions").

The reader keeps the two points each dimension measures between (D-38). In a view (axes, origin, sign from the plan),
a dimension whose value equals the distance between its points becomes a span along one product axis, e.g. "X 0 to 610".
A drafted part's box is snapped to a dimension when
  - both of its edges on that axis are within snap.tol_mm of the two ends of the same dimension,
  - the dimension is drawn at the part: its measured points lie beside the part across the other axis of the view
    (within snap.beside_mm), so a dimension of another part at the same width is not used,
  - and the dimension is not scaled or slanted (its value equals the distance between its points within 0.6 mm).
Thickness is never snapped (it is the stocked board; a drawn thickness includes veneer and glue lines).
The box takes the dimension's ends exactly; the costing size moves by the same amount as the drawn size, so the
drafter's spare (+10 / +20) is kept. Only AI drafts are snapped; a person's parts file is never changed. Nothing here
uses R&D's numbers: only the drawing's dimensions and the draft's own boxes."""
from . import settings as ST

AX = {'X': 0, 'Y': 1, 'Z': 2}


def spans(dims, views):
    """[(view, axis, lo, hi, value, dim id, perp axis, perp positions)] in product coordinates"""
    out = []
    for vn, v in (views or {}).items():
        a, c = v['axes']; ox, oy = v['origin']; sa, sc = v.get('sign', (1, 1))
        x0, y0, x1, y1 = v['box']
        for d in dims or []:
            sp, val = d.get('span'), d.get('value')
            if not sp or not isinstance(val, (int, float)) or val <= 0: continue
            (px, py), (qx, qy) = sp
            if not all(x0 - 2 <= x <= x1 + 2 for x in (px, qx)) or not all(y0 - 2 <= y <= y1 + 2 for y in (py, qy)): continue
            if abs(abs(qx - px) - val) <= 0.6 and abs(qx - px) > 0:
                u = sorted([sa * (px - ox), sa * (qx - ox)]); out.append((vn, a, u[0], u[1], val, d['id'], c, [sc * (py - oy), sc * (qy - oy)]))
            elif abs(abs(qy - py) - val) <= 0.6 and abs(qy - py) > 0:
                u = sorted([sc * (py - oy), sc * (qy - oy)]); out.append((vn, c, u[0], u[1], val, d['id'], a, [sa * (px - ox), sa * (qx - ox)]))
    return out


def _sides(p):
    """which costing field (T / W / L) each geo axis carries, by size rank (as run_product.drawn_size)"""
    g = p['geo'][0]
    ext = {k: abs(g[2 * i + 1] - g[2 * i]) for k, i in AX.items()}
    if not all(isinstance(p.get(k), (int, float)) for k in ('T', 'W', 'L')): return None
    return dict(zip(sorted(ext, key=lambda k: ext[k]), sorted(('T', 'W', 'L'), key=lambda k: p[k])))


def snap(bom, views, dims, tol=None, beside=None):
    """Returns (bom, log). bom is changed in place: geo boxes and the costing sizes they carry."""
    tol = ST.get('snap', 'tol_mm', tol); beside = ST.get('snap', 'beside_mm', beside)
    S = spans(dims, views)
    log = []
    for p in bom['parts']:
        if p.get('role') == 'assembly' or not p.get('geo') or p.get('shape') not in (None, 'box'): continue
        sides = _sides(p)
        moved = {}                                            # axis -> change of the extent, per box
        thick = next((a for a, f in (sides or {}).items() if f == 'T'), None)
        for bi, b in enumerate(p['geo']):
            for axis, i in AX.items():
                if axis == thick: continue                    # thickness is the stocked board, never a drawn dimension
                lo, hi = b[2 * i], b[2 * i + 1]
                best = None
                for vn, ax, u0, u1, val, did, pax, pp in S:
                    if ax != axis: continue
                    e0, e1 = abs(lo - u0), abs(hi - u1)
                    if e0 > tol or e1 > tol or e0 + e1 < 0.3: continue
                    j = AX[pax]; plo, phi = b[2 * j], b[2 * j + 1]
                    if not all(plo - beside <= q <= phi + beside for q in pp): continue     # drawn at this part
                    if best is None or e0 + e1 < best[0]: best = (e0 + e1, u0, u1, val, did, vn)
                if best:
                    _, u0, u1, val, did, vn = best
                    moved.setdefault(axis, []).append(round((u1 - u0) - (hi - lo), 1))
                    log.append(dict(part=p['name'], id=p['id'], box=bi, axis=axis, old=[lo, hi], new=[round(u0, 1), round(u1, 1)], dim=did, view=vn, value=val))
                    b[2 * i], b[2 * i + 1] = round(u0, 1), round(u1, 1)
        if sides:
            for axis, ch in moved.items():
                if len(set(ch)) == 1 and len(ch) == len(p['geo']) and ch[0]:   # every piece moved the same: the size changes
                    f = sides[axis]
                    old = p[f]; p[f] = round(old + ch[0], 1)
                    log.append(dict(part=p['name'], id=p['id'], field=f, old=old, new=p[f], msg=f'snapped to a drawn dimension ({ch[0]:+g} mm)'))
    return bom, log
