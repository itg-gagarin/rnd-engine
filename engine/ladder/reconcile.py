"""Stage 4 - RECONCILE the redraw with the original DWG, view by view.
1. Part support: how much of each part's projected outline lies on a line of the DWG (same direction, within tol mm).
   A part that the drawing does not draw anywhere is suspicious (wrong size, wrong place, or not in the design).
   Round or turned parts (shape set, or a word of reconcile.round_part_words in the name) have no straight outline:
   their support is the share of the four sides of their box that the drawn lines inside the box reach.
   Written dimensions (owner, 10 Dec 2026): a dimension whose value equals the part's drawn length or width in a view,
   written across that span, is listed per part (dimensioned) - the drawing states that size.
2. Unexplained drawing: DWG lines inside the product outline that no part edge explains -> a part may be missing.
   Clustered into regions and reported in product coordinates (X, Y, Z mm).
3. Labelled dimensions: each '<> name' label on the DWG is compared with the part it names (net size).
Returns findings (FLAG) for the ladder plus a table for the report."""
from . import settings as ST
import os, sys, math
from collections import defaultdict
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'dwg'))
from .redraw import rects, AX, project, in_view


def load_segs(json_path_noext):
    from dtxt import get
    segs, texts, dims = get(json_path_noext)
    return segs


def hv(segs, box, minlen=None):
    minlen = ST.get('reconcile', 'min_line_mm', minlen)
    x0, y0, x1, y1 = box
    H, V = [], []
    for a, b in segs:
        if not (x0 - 1 <= a[0] <= x1 + 1 and y0 - 1 <= a[1] <= y1 + 1 and x0 - 1 <= b[0] <= x1 + 1 and y0 - 1 <= b[1] <= y1 + 1): continue
        if abs(a[1] - b[1]) < 0.3 and abs(a[0] - b[0]) >= minlen: H.append((a[1], min(a[0], b[0]), max(a[0], b[0])))
        elif abs(a[0] - b[0]) < 0.3 and abs(a[1] - b[1]) >= minlen: V.append((a[0], min(a[1], b[1]), max(a[1], b[1])))
    return np.array(H).reshape(-1, 3), np.array(V).reshape(-1, 3)


def _support(L, c, t0, t1, tol, step=None):
    """fraction of the edge (coordinate c, from t0 to t1) covered by lines in L (cols: c, s0, s1)"""
    step = ST.get('reconcile', 'sample_step_mm', step)
    if t1 - t0 < 1: return 1.0, 0
    ts = np.arange(t0 + 0.5, t1, step)
    if not len(L): return 0.0, len(ts)
    near = L[np.abs(L[:, 0] - c) <= tol]
    if not len(near): return 0.0, len(ts)
    ok = ((ts[:, None] >= near[:, 1] - tol) & (ts[:, None] <= near[:, 2] + tol)).any(1)
    return ok.mean(), len(ts)


def supporter(views, segs, size, tol=None, axis=None):
    """A function box -> how well the drawing shows that box: the best share, over the views that show it, of its four
    edges covered by drawn lines (the same measure as a part's support in run()). The lines of each view are read once.
    axis: only the views that show this axis (a back copy must be checked where depth shows: in a front view it would
    land on the front copy's lines)."""
    if axis: views = {vn: v for vn, v in views.items() if axis in v['axes']}
    tol = ST.get('reconcile', 'line_tol_mm', tol)
    lines = {vn: hv(segs, view_product_box(v, size)) for vn, v in views.items()}

    def support(b):
        best = 0.0
        for vn, v in views.items():
            if not in_view(b, v): continue
            H, V = lines[vn]; x0, y0, x1, y1 = project(b, v)
            tot = okw = 0
            for L, c, t0, t1 in ((H, y0, x0, x1), (H, y1, x0, x1), (V, x0, y0, y1), (V, x1, y0, y1)):
                f, n = _support(L, c, t0, t1, tol); tot += n; okw += f * n
            best = max(best, okw / tot if tot else 0)
        return best
    return support


def is_round(p):
    """round or turned: a shape other than a box, or a round-part word in the name"""
    if p.get('shape') and p.get('shape') != 'box': return True
    words = [w.strip().lower() for w in str(ST.get('reconcile', 'round_part_words') or '').split(',') if w.strip()]
    name = (p.get('name') or '').lower()
    return any(w in name for w in words)


def box_reach(S, r, tol, reach):
    """Round parts: share of the 4 sides of box r that drawn segments lying inside the box reach (within reach mm).
    S: array of segments (x0, y0, x1, y1) of the view."""
    x0, y0, x1, y1 = r
    if not len(S): return 0.0
    inside = S[(np.minimum(S[:, 0], S[:, 2]) >= x0 - tol) & (np.maximum(S[:, 0], S[:, 2]) <= x1 + tol) &
               (np.minimum(S[:, 1], S[:, 3]) >= y0 - tol) & (np.maximum(S[:, 1], S[:, 3]) <= y1 + tol)]
    if not len(inside): return 0.0
    xs, ys = inside[:, [0, 2]], inside[:, [1, 3]]
    hit = [abs(xs.min() - x0) <= reach, abs(xs.max() - x1) <= reach, abs(ys.min() - y0) <= reach, abs(ys.max() - y1) <= reach]
    return sum(hit) / 4


def dimensioned(r, dims, vbox, tol=None, min_mm=None):
    """Written dimensions that state this box's width or height: value within tol of the span, text placed across the
    span (inside its range) and inside the view. dims: [((x, y), value, style)]. Returns ['W 450', ...]."""
    tol = ST.get('reconcile', 'dim_match_tol_mm', tol); min_mm = ST.get('reconcile', 'dim_match_min_mm', min_mm)
    x0, y0, x1, y1 = r; vx0, vy0, vx1, vy1 = vbox
    out = []
    for dd in dims or []:
        (px, py), val = dd[0][:2], dd[1]
        if not isinstance(val, (int, float)) or not (vx0 <= px <= vx1 and vy0 <= py <= vy1): continue
        if x1 - x0 >= min_mm and abs(val - (x1 - x0)) <= tol and x0 <= px <= x1: out.append(f'{round(val)} across')
        elif y1 - y0 >= min_mm and abs(val - (y1 - y0)) <= tol and y0 <= py <= y1: out.append(f'{round(val)} up')
    return sorted(set(out))


def view_product_box(v, size):
    W, D, Hh = size['W'], size['D'], size['H']
    ext = {'X': W, 'Y': D, 'Z': Hh}
    a, c = v['axes']; ox, oy = v['origin']; sa, sc = v.get('sign', (1, 1))
    xs = sorted([ox, ox + sa * ext[a]]); ys = sorted([oy, oy + sc * ext[c]])
    return xs[0] - 1, ys[0] - 1, xs[1] + 1, ys[1] + 1


def run(bom, views, segs, tol=None, cell=None, dims=None):
    tol = ST.get('reconcile', 'line_tol_mm', tol); cell = ST.get('reconcile', 'cluster_cell_mm', cell)
    reach = ST.get('reconcile', 'round_extent_tol_mm')
    rounds = {p['id'] for p in bom['parts'] if p['role'] != 'assembly' and is_round(p)}
    part_sup = defaultdict(dict)
    part_dims = defaultdict(dict)
    unexplained = {}
    view_stats = {}
    for vn, v in views.items():
        pb = view_product_box(v, bom['size'])
        H, V = hv(segs, pb)
        R = rects(bom, v)
        SA = None
        if rounds:                                         # every segment of the view (any direction) for round parts
            SA = np.array([(a[0], a[1], b[0], b[1]) for a, b in segs
                           if pb[0] <= a[0] <= pb[2] and pb[1] <= a[1] <= pb[3] and pb[0] <= b[0] <= pb[2] and pb[1] <= b[1] <= pb[3]]).reshape(-1, 4)
        for r in R:
            x0, y0, x1, y1 = r['r']
            if r['id'] in rounds:
                s = box_reach(SA, r['r'], tol, reach)
            else:
                tot = 0; okw = 0
                for L, c, t0, t1 in ((H, y0, x0, x1), (H, y1, x0, x1), (V, x0, y0, y1), (V, x1, y0, y1)):
                    f, n = _support(L, c, t0, t1, tol); tot += n; okw += f * n
                s = okw / tot if tot else 0
            if dims:
                dm = dimensioned(r['r'], dims, pb)
                if dm: part_dims[r['id']][vn] = dm
            prev = part_sup[r['id']].get(vn)
            part_sup[r['id']][vn] = max(s, prev or 0)
        # drawing lines explained by any part edge
        EH = np.array([(r['r'][1], r['r'][0], r['r'][2]) for r in R] + [(r['r'][3], r['r'][0], r['r'][2]) for r in R]).reshape(-1, 3)
        EV = np.array([(r['r'][0], r['r'][1], r['r'][3]) for r in R] + [(r['r'][2], r['r'][1], r['r'][3]) for r in R]).reshape(-1, 3)
        cells = defaultdict(float); tot_len = 0; ok_len = 0
        for L, E, horiz in ((H, EH, True), (V, EV, False)):
            for c, s0, s1 in L:
                f, n = _support(E, c, s0, s1, tol)
                ln = s1 - s0; tot_len += ln; ok_len += f * ln
                if f < 0.5:
                    mid = (s0 + s1) / 2
                    px, py = (mid, c) if horiz else (c, mid)
                    cells[(round(px / cell), round(py / cell))] += ln * (1 - f)
        view_stats[vn] = dict(drawing_len=round(tot_len), explained=round(ok_len / tot_len, 3) if tot_len else None, parts=len(R))
        # back to product coordinates
        a, c2 = v['axes']; ox, oy = v['origin']; sa, sc = v.get('sign', (1, 1))
        regs = []
        for (gx, gy), ln in sorted(cells.items(), key=lambda kv: -kv[1]):
            if ln < ST.get('reconcile', 'cluster_report_min_mm'): continue
            regs.append(dict(**{a: round((gx * cell - ox) * sa), c2: round((gy * cell - oy) * sc)}, length=round(ln)))
        unexplained[vn] = regs[:ST.get('reconcile', 'clusters_per_view')]
    rows = []
    for p in bom['parts']:
        if p['role'] == 'assembly' or not p.get('qty') or not p.get('geo'): continue
        s = part_sup.get(p['id'], {})
        best = max(s.values()) if s else 0
        shape = p.get('shape') or ('round' if p['id'] in rounds else 'box')
        rows.append(dict(id=p['id'], name=p['name'], shape=shape, support=s, best=round(best, 2), dimensioned=dict(part_dims.get(p['id'], {}))))
    return dict(parts=rows, unexplained=unexplained, views=view_stats)


def register_views(bom, views, segs, max_shift=None, min_gain=None):
    """Shift each view so the drafted parts' edges fall on the drawn lines (11 Dec 2026: on real drawings the planner
    placed some views 24-32 mm off, so correct parts looked wrong and the revision was told to fix them). A view moves
    only when a shift of at most max_shift mm explains at least min_gain more of its lines. Returns (views, log)."""
    import copy
    max_shift = ST.get('register', 'max_shift_mm', max_shift); min_gain = ST.get('register', 'min_gain', min_gain)
    out, log = {}, []
    for vn, v in views.items():
        base = run(bom, {vn: v}, segs)['views'][vn].get('explained') or 0
        best = (base, 0.0, 0.0)
        for step, rng, around in ((4, max_shift, (0.0, 0.0)), (1, 4, None)):
            cx, cy = around or best[1:]
            for dx in np.arange(-rng, rng + 0.01, step):
                for dy in np.arange(-rng, rng + 0.01, step):
                    w = copy.deepcopy(v); w['origin'] = [v['origin'][0] + cx + dx, v['origin'][1] + cy + dy]
                    e = run(bom, {vn: w}, segs)['views'][vn].get('explained') or 0
                    if e > best[0] + 1e-9: best = (e, cx + dx, cy + dy)
        if best[0] - base >= min_gain and (best[1] or best[2]):
            w = copy.deepcopy(v); w['origin'] = [round(v['origin'][0] + best[1], 1), round(v['origin'][1] + best[2], 1)]; out[vn] = w
            log.append(dict(view=vn, shift=[round(best[1], 1), round(best[2], 1)], explained=[round(base, 3), round(best[0], 3)]))
        else:
            out[vn] = v
    return out, log


def labelled(bom, pairs):
    """pairs: {'489 drawer box': ('papan muka - blk laci', 'L'), ...} -> drawn label vs the part's net (redrawn) size and its costing size.
    field: 'T' / 'W' / 'L' = smallest / middle / largest dimension."""
    out = []
    for lab, (pname, field) in pairs.items():
        p = next((q for q in bom['parts'] if q['name'] == pname), None)
        if not p: continue
        val = float(lab.split()[0]); k = {'T': 0, 'W': 1, 'L': 2}[field]
        net = None
        if p.get('geo'):
            g = p['geo'][0]; net = sorted([g[1] - g[0], g[3] - g[2], g[5] - g[4]])[k]
        cost = sorted([p['T'], p['W'], p['L']])[k]
        out.append(dict(label=lab, part=pname, drawn=val, net=round(net, 1) if net is not None else None, cost=cost,
                        net_minus_label=round(net - val, 1) if net is not None else None, cost_minus_label=round(cost - val, 1)))
    return out


def findings(res, Finding, low=None):
    low = ST.get('reconcile', 'part_support_flag_below', low)
    out = []
    for r in res['parts']:
        if r['shape'] != 'box': continue
        if r['best'] < low:
            out.append(Finding('R1', 'FLAG', f"{r['name']}: only {round(100 * r['best'])}% of its outline is on a DWG line (best view) - size, place or existence to check", r['id'], {}, 'reconcile part support'))
    for vn, regs in res['unexplained'].items():
        for g in regs[:ST.get('reconcile', 'r2_flags_per_view')]:
            if g['length'] >= ST.get('reconcile', 'r2_flag_min_mm'):
                out.append(Finding('R2', 'FLAG', f"{vn}: {g['length']} mm of DWG lines near {', '.join(f'{k}={v}' for k, v in g.items() if k != 'length')} are not explained by any part - missing part or detail?", '', {}, 'reconcile drawing coverage'))
    return out


def cost_vs_net(bom, Finding, tol=None):
    """R3: the costing size must equal the net (drawn) size plus a known spare (+0 / +10 / +20 / rule). A gap above tol mm is flagged."""
    tol = ST.get('reconcile', 'cost_vs_net_tol_mm', tol)
    out, rows = [], []
    for p in bom['parts']:
        if p['role'] == 'assembly' or not p.get('geo') or p.get('shape', 'box') != 'box': continue
        g = p['geo'][0]
        net = sorted([g[1] - g[0], g[3] - g[2], g[5] - g[4]]); cost = sorted([p['T'], p['W'], p['L']])
        d = [round(c - n_, 1) for c, n_ in zip(cost, net)]
        rows.append(dict(id=p['id'], name=p['name'], net=[round(x, 1) for x in net], cost=cost, diff=d))
        if max(abs(x) for x in d) > tol:
            out.append(Finding('R3', 'FLAG', f"{p['name']}: costing {cost} vs drawn {[round(x, 1) for x in net]} (diff {d}) - spare larger than any rule", p['id'], {}, 'cost vs net'))
    return out, rows


def closure(res, views, bom, hw_found, resolutions, min_len=None, near=None):
    """Stage-4 gate: every unexplained cluster >= min_len mm must be resolved as
       part (a part edge now explains it), hardware (a detected fastener is within `near` mm), turned (inside a turned part),
       or a written resolution {view, at: {axis: value}, kind, note} from the reader. Anything else BLOCKS stage 5."""
    from .redraw import rects
    min_len = ST.get('reconcile', 'closure_block_min_mm', min_len); near = ST.get('reconcile', 'closure_hardware_near_mm', near)
    rows = []
    for vn, regs in res['unexplained'].items():
        v = views[vn]; a, c = v['axes']
        turned = [r for r in rects(bom, v) if r['shape'] != 'box']
        ox, oy = v['origin']; sa, sc = v.get('sign', (1, 1))
        for g in regs:
            if g['length'] < min_len: continue
            pa, pc = g[a], g[c]
            how, note = None, ''
            for it in hw_found.get(vn, []):
                if abs(it[a] - pa) <= near + it['length'] / 2 and abs(it[c] - pc) <= near + it['length'] / 2:
                    how, note = 'hardware', f"{it['kind']} drawn at {a}={it[a]}, {c}={it[c]} (length {it['length']})"; break
            if not how:
                for t in turned:
                    x0, y0, x1, y1 = t['r']
                    px, py = ox + sa * pa, oy + sc * pc
                    if x0 - 10 <= px <= x1 + 10 and y0 - 10 <= py <= y1 + 10: how, note = 'turned', f"profile of {t['name']}"; break
            if not how:
                for rz in resolutions:
                    if rz['view'] == vn and all(abs(rz['at'][k] - g[k]) <= ST.get('reconcile', 'resolution_match_mm') for k in rz['at']):
                        how, note = rz['kind'], rz['note']; break
            rows.append(dict(view=vn, at={a: pa, c: pc}, length=g['length'], resolved=how or 'UNRESOLVED', note=note))
    return rows


def crops(res_rows, views, segs, path, size=None):
    """one small picture per stage-4 cluster so the reader (and the reviewer) sees what the lines are"""
    size = ST.get('reconcile', 'crop_half_size_mm', size)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    n = len(res_rows)
    if not n: return
    cols = 5; rows_ = (n + cols - 1) // cols
    fig, axs = plt.subplots(rows_, cols, figsize=(3.2 * cols, 3.2 * rows_))
    axs = axs.flatten() if n > 1 else [axs]
    for ax, r in zip(axs, res_rows):
        v = views[r['view']]; a, c = v['axes']; ox, oy = v['origin']; sa, sc = v.get('sign', (1, 1))
        cx, cy = ox + sa * r['at'][a], oy + sc * r['at'][c]
        for (p, q) in segs:
            if max(p[0], q[0]) >= cx - size and min(p[0], q[0]) <= cx + size and max(p[1], q[1]) >= cy - size and min(p[1], q[1]) <= cy + size:
                ax.plot([p[0], q[0]], [p[1], q[1]], color='0.2', lw=0.4)
        ax.set_xlim(cx - size, cx + size); ax.set_ylim(cy - size, cy + size); ax.set_aspect('equal'); ax.set_xticks([]); ax.set_yticks([])
        col = 'red' if r['resolved'] == 'UNRESOLVED' else 'green'
        ax.set_title(f"{r['view']} {a}={r['at'][a]} {c}={r['at'][c]}\n{r['resolved']}", fontsize=7, color=col)
    for ax in axs[n:]: ax.axis('off')
    fig.tight_layout(); fig.savefig(path, dpi=110); plt.close(fig)
