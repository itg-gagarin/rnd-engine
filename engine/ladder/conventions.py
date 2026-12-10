"""Stage 0b - read HOW the drawing is drawn (drafting conventions), not only what is written on it.
 - HATCH: every hatched region is a CUT SECTION of one part. Pattern / colour / angle are recorded; on Integra-BJS drawings
   all sections are ANSI31 on layer 'Hidden', the COLOUR separates neighbouring parts and the ANGLE (0 / 90) shows grain direction.
   A hatched section that no part covers is a missing part; its rectangle gives the part's exact section (T x W) in that view.
 - X-BOX: a rectangle with both diagonals drawn = a solid block cut across (klos, cleat, leg block).
 - LINETYPES / LAYERS: hidden (dashed) lines = parts behind the cut; listed per layer.
 - SOLID fills, OLE pictures and leaders are counted so nothing is silently skipped.
Outputs a legend (families of hatches) and a list of sections in product coordinates per view."""
from . import settings as ST
import json, math
from collections import defaultdict, Counter


def _arc_pts(s, n=8):
    c, r = s['center'], s['radius']; a0, a1 = s['start_angle'], s['end_angle']
    if not s.get('is_ccw', 1): a0, a1 = -a1, -a0
    if a1 < a0: a1 += 2 * math.pi
    return [(c[0] + r * math.cos(a0 + (a1 - a0) * i / n), c[1] + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


def _poly(h):
    pts = []
    for p in h.get('paths', []) or []:
        for s in p.get('segs', []) or []:
            if 'first_endpoint' in s: pts += [tuple(s['first_endpoint'][:2]), tuple(s['second_endpoint'][:2])]
            elif 'center' in s and 'radius' in s: pts += _arc_pts(s)
        for v in p.get('polyline_paths', []) or []:
            pt = v.get('point') if isinstance(v, dict) else v
            if pt: pts.append(tuple(pt[:2]))
    return pts


def hatches(json_path):
    """Hatches of the drawing. Reads the prepared copy (json_path + '.pkl', written by tools/dwg/jfix.py, which repairs
    damaged values in LibreDWG's output); a value the repair left empty is skipped or defaulted, never a crash."""
    from .inventory import load as _objects
    objs = _objects(json_path)
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    lay = {o['handle'][-1]: o.get('name') for o in objs if o.get('object') == 'LAYER' and o.get('handle')}
    out = []
    for h in objs:
        if h.get('entity') != 'HATCH' or not h.get('handle'): continue
        try:
            pts = [p for p in _poly(h) if len(p) == 2 and num(p[0]) and num(p[1])]
        except (TypeError, KeyError, IndexError):           # a damaged boundary: skip this hatch
            continue
        if not pts: continue
        xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
        angle, scale = h.get('angle'), h.get('scale_spacing')
        out.append(dict(handle=h['handle'][-1], pattern=h.get('name'), solid=bool(h.get('is_solid_fill')), color=(h.get('color') or {}).get('index'),
                        angle=round(math.degrees(angle if num(angle) else 0)) % 180, scale=round(scale if num(scale) else 1, 2),
                        layer=lay.get((h.get('layer') or [0])[-1]), box=(min(xs), min(ys), max(xs), max(ys))))
    return out


def xboxes(segs, box, tol=None, minsize=None):
    """rectangles crossed by both diagonals: find pairs of diagonal segments sharing the same bounding box"""
    tol = ST.get('conventions', 'xbox_tol_mm', tol); minsize = ST.get('conventions', 'xbox_min_mm', minsize)
    x0, y0, x1, y1 = box; diag = defaultdict(list)
    for a, b in segs:
        if not (x0 <= a[0] <= x1 and y0 <= a[1] <= y1): continue
        dx, dy = b[0] - a[0], b[1] - a[1]
        if abs(dx) < minsize or abs(dy) < minsize: continue
        key = (round(min(a[0], b[0])), round(min(a[1], b[1])), round(max(a[0], b[0])), round(max(a[1], b[1])))
        diag[key].append(1 if dx * dy > 0 else -1)
    return [k for k, v in diag.items() if 1 in v and -1 in v]


def to_view(box, v):
    a, c = v['axes']; ox, oy = v['origin']; sa, sc = v.get('sign', (1, 1))
    A = sorted([(box[0] - ox) * sa, (box[2] - ox) * sa]); C = sorted([(box[1] - oy) * sc, (box[3] - oy) * sc])
    return {a: (round(A[0], 1), round(A[1], 1)), c: (round(C[0], 1), round(C[1], 1)), 'size': (round(A[1] - A[0], 1), round(C[1] - C[0], 1))}


def read(json_path, segs, views):
    H = hatches(json_path)
    legend = Counter((h['pattern'], h['color'], h['angle'], h['layer']) for h in H)
    per_view = {}
    for vn, v in views.items():
        x0, y0, x1, y1 = v['box']
        hs = [dict(h, view=to_view(h['box'], v)) for h in H if x0 <= h['box'][0] and h['box'][2] <= x1 and y0 <= h['box'][1] and h['box'][3] <= y1]
        xb = [dict(box=k, view=to_view(k, v)) for k in xboxes(segs, v['box'])]
        per_view[vn] = dict(hatches=hs, xboxes=xb)
    return dict(legend=[dict(pattern=k[0], color=k[1], angle=k[2], layer=k[3], count=n) for k, n in legend.most_common()],
                per_view=per_view, n_hatch=len(H))


def _resolved(res, vn, it, views, tol=None):
    tol = ST.get('conventions', 'resolution_match_mm', tol)
    a, c = views[vn]['axes']
    for r in res or []:
        if r['view'] != vn: continue
        if all(abs(it['view'][k][i] - r['at'][k][i]) <= tol for k in (a, c) for i in (0, 1)): return r['reason']
    return None


def check(conv, bom, views, Finding, min_cover=None, res=None):
    """every hatched section and every X-box must be covered by a part's projected rectangle (stage 4);
    an uncovered one needs a written resolution (res: view, at {axis: [lo, hi]}, reason) or it stays a FLAG"""
    from .redraw import rects
    min_cover = ST.get('conventions', 'section_min_cover', min_cover)
    out, rows = [], []
    for vn, pv in conv['per_view'].items():
        R = rects(bom, views[vn])
        for kind, items in (('hatch', pv['hatches']), ('xbox', pv['xboxes'])):
            for it in items:
                b = it['box']; area = max((b[2] - b[0]) * (b[3] - b[1]), 1e-6)
                best, who = 0, None
                for r in R:
                    x0, y0, x1, y1 = r['r']
                    ix = max(0, min(x1, b[2]) - max(x0, b[0])); iy = max(0, min(y1, b[3]) - max(y0, b[1]))
                    f = ix * iy / area
                    if f > best: best, who = f, r['name']
                a, c = views[vn]['axes']
                why = _resolved(res, vn, it, views) if best < min_cover else None
                rows.append(dict(view=vn, kind=kind, at={a: it['view'][a], c: it['view'][c]}, size=it['view']['size'], color=it.get('color'), angle=it.get('angle'),
                                 covered=round(best, 2), part=who if best >= min_cover else (f'RESOLVED: {why}' if why else None)))
                if best < min_cover and not why:
                    out.append(Finding('R6', 'FLAG', f"{vn}: {'hatched section' if kind == 'hatch' else 'X-box (solid block)'} {it['view']['size'][0]} x {it['view']['size'][1]} at {a}={it['view'][a]}, {c}={it['view'][c]}"
                                       f"{' colour ' + str(it.get('color')) if kind == 'hatch' else ''} is not covered by any part (best {round(100 * best)}%) - missing part or wrong section", '', {}, 'drawing convention'))
    return out, rows


ACI = {1: '#e41a1c', 2: '#e6c800', 3: '#2ca02c', 4: '#17becf', 5: '#1f3fbf', 6: '#d62ad6', 8: '#7f7f7f', 23: '#c8643c', 30: '#ff8c00', 32: '#b8860b'}


def draw(segs, conv, views, out, vnames=None, rows=None, dpi=110):
    """check image: drawing lines in grey, every hatched section filled with its own colour, X-boxes outlined black,
    uncovered sections (rows with part None) outlined thick red"""
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    vnames = vnames or list(views)
    fig, axs = plt.subplots(1, len(vnames), figsize=(7 * len(vnames), 9))
    axs = [axs] if len(vnames) == 1 else axs
    for ax, vn in zip(axs, vnames):
        x0, y0, x1, y1 = views[vn]['box']
        for a, b in segs:
            if x0 <= a[0] <= x1 and y0 <= a[1] <= y1: ax.plot([a[0], b[0]], [a[1], b[1]], color='#bbbbbb', lw=0.4)
        for h in conv['per_view'][vn]['hatches']:
            b = h['box']; ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], color=ACI.get(h['color'], '#444444'), alpha=0.55, hatch='////' if h['angle'] == 0 else '\\\\\\\\', lw=0))
        for x in conv['per_view'][vn]['xboxes']:
            b = x['box']; ax.add_patch(Rectangle((b[0], b[1]), b[2] - b[0], b[3] - b[1], fill=False, ec='k', lw=1.2))
        if rows:
            ox, oy = views[vn]['origin']; a, c = views[vn]['axes']
            for r in rows:
                if r['view'] == vn and not r['part']:
                    A, C = r['at'][a], r['at'][c]
                    ax.add_patch(Rectangle((ox + A[0], oy + C[0]), A[1] - A[0], C[1] - C[0], fill=False, ec='red', lw=2.2))
        ax.set_xlim(x0, x1); ax.set_ylim(y0, y1); ax.set_aspect('equal'); ax.set_title(vn); ax.axis('off')
    fig.tight_layout(); fig.savefig(out, dpi=dpi); plt.close(fig)
