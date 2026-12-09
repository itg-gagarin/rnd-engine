"""Step 4b MEASURE (code, no AI; owner's request 9 Dec 2026, D-25): put every drafted part on the lines the drawing draws.

The drafter (an AI agent) writes, for each part, its box in product coordinates (geo) AND its costing size (T, W, L). Both are
guesses. The live trial showed the guesses are the weak point: of 27 parts paired with R&D's, only 11 were within 5 mm.
The drawing already holds the exact sizes, so code measures them instead of trusting the agent's numbers:

1. Each face of each box (x0/x1, y0/y1, z0/z1) is looked at in every view that draws that axis (front: X and Z, side: Y and Z,
   plan: X and Y). Nearby DWG lines parallel to that face are candidates; a candidate's score is how much of the face's edge
   it carries (the same edge-support measure stage 4 uses).
2. The face moves to the best candidate only when that line clearly carries the edge (support >= measure.accept) AND it is
   clearly better than where the agent put it (gain >= measure.min_gain), and only within measure.search_mm and less than
   measure.max_share of the part's extent on that axis (so a board's face never jumps across the board).
3. When a box changed, the costing size is rebuilt from the measured box: the agent's spare is kept when it is a known one
   (0, +skin_plus, +2 x skin_plus), otherwise no spare; the agent's thickness is kept when it is within
   measure.board_tol_mm of the drawn thickness (a nominal board drawn with veneer), otherwise the drawn thickness.
4. Parts whose box no line carries are left as they are and listed (low support), for the resolver and for R&D.

Nothing new enters the breakdown: no product, buyer or R&D number, only the drawing's own lines. A person's parts file is
never measured (its sizes are a person's decision); only an AI draft is."""
import copy
from . import settings as ST
from . import reconcile as RC
from .redraw import AX, in_view

LO_HI = {'X': (0, 1), 'Y': (2, 3), 'Z': (4, 5)}


def _view_lines(views, segs, size):
    out = {}
    for vn, v in views.items():
        H, V = RC.hv(segs, RC.view_product_box(v, size))
        out[vn] = (H, V)
    return out


def _edge(b, v, axis, side):
    """the face (axis, side) of box b as an edge in view v: (lines key 'H'/'V', drawing coordinate, span t0..t1) or None."""
    a, c = v['axes']
    if axis not in (a, c): return None
    ox, oy = v['origin']; sa, sc = v.get('sign', (1, 1))
    lo = [b[0], b[2], b[4]]; hi = [b[1], b[3], b[5]]
    coord = b[LO_HI[axis][side]]
    if axis == a:      # a face across the view's horizontal axis is a vertical line
        other = AX[c]; s0, s1 = sorted([oy + sc * lo[other], oy + sc * hi[other]])
        return 'V', ox + sa * coord, s0, s1, (ox, sa)
    other = AX[a]; s0, s1 = sorted([ox + sa * lo[other], ox + sa * hi[other]])
    return 'H', oy + sc * coord, s0, s1, (oy, sc)


def _candidates(L, u, t0, t1, reach, tol):
    """support of the face where it is now, and every nearby drawn line parallel to it with the share of the edge it carries"""
    f0, _ = RC._support(L, u, t0, t1, tol)
    if not len(L): return f0, []
    near = L[(abs(L[:, 0] - u) <= reach) & (L[:, 2] >= t0) & (L[:, 1] <= t1)]
    return f0, [(c, RC._support(L, c, t0, t1, tol)[0]) for c in sorted(set(round(float(x), 2) for x in near[:, 0]))]


def _buried(p, b, axis, side, parts):
    """True when this face lies inside another part (a panel let into a groove of its frame): the drawing does not draw it,
    so no line can measure it and it keeps its place."""
    if min(p['T'], p['W'], p['L']) > ST.get('measure', 'groove_max_T_mm'): return False   # frames butt; only thin boards sit in grooves
    ext = {k: b[LO_HI[k][1]] - b[LO_HI[k][0]] for k in 'XYZ'}
    if axis == min(ext, key=ext.get): return False      # a board sits in a groove by its edges, never by its faces
    i0, i1 = LO_HI[axis]; c = b[LO_HI[axis][side]]
    others = [k for k in ('X', 'Y', 'Z') if k != axis]
    for q in parts:
        if q is p or q['role'] == 'assembly': continue
        for g in q.get('geo') or []:
            if not (g[i0] + 0.5 < c < g[i1] - 0.5): continue
            if all(min(b[LO_HI[k][1]], g[LO_HI[k][1]]) - max(b[LO_HI[k][0]], g[LO_HI[k][0]]) > 0.5 for k in others): return True
    return False


def _spares():
    s = ST.get('measure', 'skin_plus_mm')
    return (0.0, s, 2 * s)


def costing_size(p, old_box, new_box, board_tol=None):
    """the costing size for a part whose first box moved from old_box to new_box (see the module note, point 3)"""
    board_tol = ST.get('measure', 'board_tol_mm', board_tol)
    on = sorted([old_box[1] - old_box[0], old_box[3] - old_box[2], old_box[5] - old_box[4]])
    nn = sorted([new_box[1] - new_box[0], new_box[3] - new_box[2], new_box[5] - new_box[4]])
    cost = sorted([p['T'], p['W'], p['L']])
    out = []
    for i in range(3):
        if i == 0 and abs(cost[0] - nn[0]) <= board_tol:
            out.append(cost[0]); continue                       # nominal board kept (drawn thickness includes veneer)
        d = cost[i] - on[i]
        spare = next((s for s in _spares() if abs(d - s) <= 1.5), 0.0)
        out.append(round(nn[i] + spare, 1))
    out = [int(x) if float(x).is_integer() else x for x in out]
    return out


def measure(bom, views, segs, search=None, accept=None, min_gain=None, max_share=None, tol=None):
    """returns (a measured copy of bom, report). See the module note."""
    search = ST.get('measure', 'search_mm', search); accept = ST.get('measure', 'accept', accept)
    min_gain = ST.get('measure', 'min_gain', min_gain); max_share = ST.get('measure', 'max_share', max_share)
    tol = ST.get('reconcile', 'line_tol_mm', tol)
    b = copy.deepcopy(bom)
    lines = _view_lines(views, segs, b['size'])
    box_parts = [p for p in b['parts'] if p['role'] != 'assembly' and p.get('geo') and p.get('shape', 'box') == 'box' and p.get('qty')]
    first = {p['id']: list(p['geo'][0]) for p in box_parts}
    moves_of = {p['id']: [] for p in box_parts}
    for _pass in range(int(ST.get('measure', 'passes'))):        # a moved face shortens or lengthens its neighbours' edges: look again
        any_move = False
        for p in box_parts:
            for bi, box in enumerate(p['geo']):
                nb = list(box)
                for axis in ('X', 'Y', 'Z'):
                    ext = box[LO_HI[axis][1]] - box[LO_HI[axis][0]]
                    reach = min(search, max_share * ext)
                    for side in (0, 1):
                        if _buried(p, box, axis, side, box_parts): continue
                        # every view that draws this face votes: a true part face is drawn in several views (front AND plan),
                        # a veneer or rebate line next to it usually in one, so the summed support tells them apart
                        seen = []                               # (view, lines, edge)
                        for vn, v in views.items():
                            if not in_view(box, v): continue
                            e = _edge(box, v, axis, side)
                            if not e: continue
                            k, u, t0, t1, os_ = e
                            m = ST.get('measure', 'edge_trim') * (t1 - t0)      # judge the middle of the edge: its ends may be wrong too
                            seen.append((vn, lines[vn][0] if k == 'H' else lines[vn][1], (k, u, t0 + m, t1 - m, os_)))
                        if not seen: continue
                        here = box[LO_HI[axis][side]]
                        cands = set()
                        for vn, L, (k, u, t0, t1, (o, sg)) in seen:
                            cands |= {round((c - o) / sg, 1) for c, _ in _candidates(L, u, t0, t1, reach, tol)[1]}
                        def score(coord):
                            fs = [RC._support(L, o + sg * coord, t0, t1, tol)[0] for vn, L, (k, u, t0, t1, (o, sg)) in seen]
                            return sum(fs), max(fs), seen[fs.index(max(fs))][0]
                        s0 = score(here)
                        best = None                             # (-summed support, distance, coordinate, view, before, best single view)
                        for c in cands:
                            tot, top, vn = score(c)
                            if top >= accept and tot >= s0[0] + min_gain:
                                key = (-round(tot, 2), round(abs(c - here), 1), c, vn, round(s0[1], 2), top)
                                if best is None or key < best: best = key
                        if best and abs(best[2] - here) >= 0.25:
                            nb[LO_HI[axis][side]] = round(best[2], 1)
                            moves_of[p['id']].append(dict(box=bi, face=f"{axis}{'01'[side]}", was=box[LO_HI[axis][side]], now=round(best[2], 1),
                                                          view=best[3], support=round(best[5], 2), before=round(best[4], 2)))
                if all(nb[2 * i + 1] - nb[2 * i] >= 1 for i in range(3)) and nb != box:
                    p['geo'][bi] = nb; any_move = True
        if not any_move: break
    rows, moved_parts = [], 0
    for p in box_parts:
        mv = moves_of[p['id']]
        if not mv or p['geo'][0] == first[p['id']] and len(p['geo']) == 1: continue
        moved_parts += 1
        T, W, L = costing_size(p, first[p['id']], p['geo'][0])
        rows.append(dict(id=p['id'], name=p['name'], was=dict(T=p['T'], W=p['W'], L=p['L']), now=dict(T=T, W=W, L=L), moves=mv))
        p['T'], p['W'], p['L'] = T, W, L
        p['note'] = (p.get('note') or '') + f" [measured on the DWG: {len(mv)} face move(s) onto drawn lines]"
    # what no drawn line carries, after measuring
    rec = RC.run(b, views, segs)
    low = [r for r in rec['parts'] if r['shape'] == 'box' and r['best'] < accept]
    rep = dict(parts_moved=moved_parts, faces_moved=sum(len(r['moves']) for r in rows), changes=rows,
               unsupported=[dict(id=r['id'], name=r['name'], support=r['best']) for r in low],
               explained={k: v['explained'] for k, v in rec['views'].items()})
    return b, rep
