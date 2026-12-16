"""The crew's drawing board (D-44): what code measures on the drawing, and the tools the AI agents use to look at it.

Everything here is CODE. The agents never get raw geometry to guess from: they get measured pieces with their source, and
tools to ask the drawing a precise question (which lines cross here, which dimension is near there). Every size an agent
writes must cite where it came from (a measured piece, a dimension, a measurement it asked for, or a text), and audit()
checks that the cited source really says that number.

Coordinates are PRODUCT coordinates in mm (X across the width, Y the depth, Z the height, from the product's zero corner),
through each view's origin, axes and sign (agents.make_views). A view shows two axes: "across" (u) and "up" (w).

  pieces      every hatched region inside a view is a CUT SOLID: its outline is the piece's exact cross-section on the
              view's two axes. Its length along the third axis is read in a view that shows that axis: the two long edges of
              the piece are lines at the piece's cross-section edges there, and the length is where both edges run together.
  dims        the drawing's own dimensions, per view, with their measured points in product coordinates
  measure     the lines that cross a straight path through a view, and the gaps between them (each gap gets an id M..)
"""
import json, os, sys

AXES = ('X', 'Y', 'Z')
EDGE_TOL = 1.0         # mm: a line is at a piece's edge when it is this close
DIM_NEAR = 10.0        # mm: a dimension's measured points within this of a piece's edges are at that piece
DIM_END_TOL = 1.5      # mm: a dimension measures a span when its two points are this close to the span's ends
END_TOL = 3.0          # mm: two edge lines run together when their ends agree this well
SAME_PIECE = 2.0       # mm: two cut pieces with boxes this close are the same piece seen in two sections


MIN_REG_LINE = 5.0     # mm: lines shorter than this do not vote when views are lined up
BAND_MIN = 2.0         # mm: a piece belongs to a plan section's height band when it overlaps it or stops this close to it
MIN_REG_POSITIONS = 8 # a view with fewer lines than this across an axis votes with its hatch outlines instead (DR1 bottom plan)
REG_TOL = 0.4          # mm: a line matches a line of the other view this close
REG_MAX = 80           # mm: the largest shift a view may get when lined up (a pallet or a label in the group: up to ~70)
ANCHOR_SHIFT = 3.0     # mm: a view whose group is the product's size is still fine-tuned this far (DR1: a plan section 2 mm off
                       # in depth read the counterweight rails 612 instead of the drawn 692, 15 Dec 2026)
ANCHOR_TOL = 3.0       # mm: a view whose group is the product's size within this is placed right (an anchor)
REG_GAIN = 1.25        # a view moves only when the shift matches this many times more line length than no shift
MITRE_TOL = 2.0        # mm: a mitred end is short by the member's width, within this
USE_CAPS = False       # the closing-line fallback for broken edges: OFF, on NS 3 DRAWER it gave wrong lengths (686 for 473)
MIN_PIECE = 2.0        # mm: a hatch thinner than this is a symbol (a washer, a mark), not a piece
SYMBOL_FILLS = {'SOLID'}                 # a solid fill marks a symbol (screw head, label), never a wood piece (NI1, 15 Dec 2026)
HATCH_MEANS = {'AR-CONC': 'concrete or stone fill (not wood)', 'ANSI32': 'a different material from the ANSI31 pieces (on NS 3 DRAWER: the top core timber)'}
THIN_METAL = 3.0       # mm: a cut piece thinner than this is metal (drawer slides on NI1 and DR1: 2.5 x 20 x 347), not wood
PAGE_ROWS = 80          # pieces per list_pieces answer
MIN_LENGTH = 10.0      # mm: a length found shorter than this is not the piece's (left open for the builder)
THIN_RATIO = 4.0       # a hatch this many times longer than thick is a board whose hatch may stop short of its outline
MAX_GROW = 0.25        # a short hatch is extended to its face lines by at most this share
TWIN_IOU = 0.5         # two cut pieces whose boxes overlap this much are one solid seen in two views
JOIN_GAP = 0.6         # mm: two pieces of one straight line this close are one line


def _r(x):
    return round(float(x), 1)


def regions(hatch_list):
    """One region per hatch boundary loop (seen on NI1, 15 Dec 2026: one hatch filled the top skin, the core and the mitred
    frame corners together, read as one 35 x 568 block). A loop inside another loop of the same hatch is a hole, not a piece.
    A loop whose corners are not all on its bounding box is 'shaped' (a mitre, a chamfer, a profile): its box is kept and marked."""
    out = []
    for h in hatch_list:
        loops = [lp for lp in (h.get('loops') or []) if len(lp) >= 3]
        if not loops:
            out.append(dict(h)); continue
        boxes = [(min(q[0] for q in lp), min(q[1] for q in lp), max(q[0] for q in lp), max(q[1] for q in lp)) for lp in loops]
        for i, (lp, b) in enumerate(zip(loops, boxes)):
            if any(j != i and o[0] - 0.01 <= b[0] and b[2] <= o[2] + 0.01 and o[1] - 0.01 <= b[1] and b[3] <= o[3] + 0.01 and
                   (o[2] - o[0]) * (o[3] - o[1]) > (b[2] - b[0]) * (b[3] - b[1]) + 1e-6 for j, o in enumerate(boxes)): continue   # a hole
            on_edge = all(min(abs(q[0] - b[0]), abs(q[0] - b[2])) <= 0.3 or min(abs(q[1] - b[1]), abs(q[1] - b[3])) <= 0.3 for q in lp)
            corners = sum(1 for q in lp if min(abs(q[0] - b[0]), abs(q[0] - b[2])) <= 0.3 and min(abs(q[1] - b[1]), abs(q[1] - b[3])) <= 0.3)
            out.append(dict(pattern=h.get('pattern'), box=b, **({} if on_edge and corners >= 4 else {'shaped': True})))
    return out


def _in_band(band, lo, hi):
    """does the run lo..hi reach the height band (overlap, or a gap of at most BAND_MIN mm: the bottom plan's band 0-152
    shows the pieces that start at 152)? DR1 (16 Dec 2026): the side view's cut of a
    top-row drawer face (Z 704-864) took its length from the lower plan section (Z 152-696), i.e. the wide drawers' 733.5, not
    its own 473.5; a section's drawer face took the lower drawers' height (192.5, not 159) from the side view the same way."""
    return min(hi, band[1]) - max(lo, band[0]) >= -BAND_MIN


def _iou(A, B):
    inter = va = vb = 1.0
    for k in AXES:
        a0, a1 = A[k]; b0, b1 = B[k]
        inter *= max(0.0, min(a1, b1) - max(a0, b0)); va *= max(a1 - a0, 1e-6); vb *= max(b1 - b0, 1e-6)
    return inter / (va + vb - inter)


def _merge(L):
    """collinear segments (same constant coordinate within 0.3 mm) that touch or overlap become one line"""
    by = {}
    for k, s, e in L: by.setdefault(round(k * 2) / 2, []).append((s, e, k))
    out = []
    for key, iv in by.items():
        iv.sort(); cs, ce, ck = iv[0]
        for s, e, k in iv[1:]:
            if s <= ce + JOIN_GAP: ce = max(ce, e)
            else: out.append((ck, cs, ce)); cs, ce, ck = s, e, k
        out.append((ck, cs, ce))
    return out


class Board:
    def __init__(self, ent, segs, views, size, hatch_list=(), facts=(), dwg_base=None, register=True):
        self.ent, self.segs, self.views, self.size = ent, segs, dict(views), dict(size or {})
        self.groups = {g['id']: g for g in ent['groups']}
        self.facts = list(facts)
        if not hatch_list and dwg_base:
            sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'tools', 'dwg'))
            from dtxt import hatches
            try: hatch_list = hatches(dwg_base)
            except Exception: hatch_list = []          # a drawing the hatch reader cannot walk: no cut pieces, tools still work
        self.hatches = regions(hatch_list)
        self.views = {vn: dict(v) for vn, v in self.views.items()}
        self.lines = {vn: self._view_lines(v) for vn, v in self.views.items()}
        self.registered = self._register() if register else {}
        if self.registered:
            self.lines = {vn: self._view_lines(v) for vn, v in self.views.items()}
        self.mlines = {vn: dict(H=_merge(L['H']), V=_merge(L['V'])) for vn, L in self.lines.items()}
        self.dims = self._dims()
        self.texts = {t['id']: t for t in ent.get('texts', [])}
        self.measures = {}
        self.pieces = self._pieces()

    # ------------------------------------------------------------------ coordinates
    def to_view(self, vn, px, py):
        v = self.views[vn]; (ox, oy), (sa, sc) = v['origin'], v['sign']
        return sa * (px - ox), sc * (py - oy)

    def _view_lines(self, v):
        g = self.groups.get(v['group'])
        H, V = [], []
        if not g: return dict(H=H, V=V)
        (ox, oy), (sa, sc) = v['origin'], v['sign']
        for i in g['seg_idx']:
            p, q = self.segs[i]
            u0, u1 = sa * (p[0] - ox), sa * (q[0] - ox); w0, w1 = sc * (p[1] - oy), sc * (q[1] - oy)
            if abs(w0 - w1) < 0.3 and abs(u0 - u1) >= 1: H.append((round((w0 + w1) / 2, 2), min(u0, u1), max(u0, u1)))
            elif abs(u0 - u1) < 0.3 and abs(w0 - w1) >= 1: V.append((round((u0 + u1) / 2, 2), min(w0, w1), max(w0, w1)))
        return dict(H=H, V=V)

    # ------------------------------------------------------------------ views lined up with each other (code)
    def _positions(self, vn, axis):
        """where view vn draws lines ACROSS `axis` (their position on that axis) -> [(position, drawn length)]. A view drawn
        almost only as hatches (DR1's bottom plan: no line across X) gives its hatch outlines' edges instead."""
        a, c = self.views[vn]['axes']
        if axis not in (a, c): return []
        out = [(k, e - s) for k, s, e in self.lines[vn]['V' if axis == a else 'H'] if e - s >= MIN_REG_LINE]
        if len(out) >= MIN_REG_POSITIONS: return out
        g = self.groups.get(self.views[vn]['group'])
        if not g: return out
        x0, y0, x1, y1 = g['box']
        for h in self.hatches:
            hb = h['box']
            if not (x0 - 2 <= hb[0] and hb[2] <= x1 + 2 and y0 - 2 <= hb[1] and hb[3] <= y1 + 2): continue
            if str(h.get('pattern') or '').upper() in SYMBOL_FILLS: continue
            u0, w0 = self.to_view(vn, hb[0], hb[1]); u1, w1 = self.to_view(vn, hb[2], hb[3])
            pos, ln = ((u0, u1), abs(w1 - w0)) if axis == a else ((w0, w1), abs(u1 - u0))
            if ln >= MIN_REG_LINE: out += [(round(pos[0], 2), ln), (round(pos[1], 2), ln)]
        return out

    def _register(self):
        """The planner places a view by its group's box; a dimension, a label or a protruding detail inside the group puts the
        product's zero corner off by 10-30 mm (seen on NS 3 DRAWER and NI1). Two views that show the same axis draw the same
        pieces at the same positions along it, so each view is shifted, axis by axis, to where its lines best match the view
        with the most lines on that axis. Returns {view: {axis: shift mm}} for the views moved."""
        moved = {}
        size = {'X': self.size.get('W'), 'Y': self.size.get('D'), 'Z': self.size.get('H')}

        def fits(vn, k):           # the view's drawn group is exactly the product along this axis: its zero is right
            g = self.groups.get(self.views[vn]['group']) or {}
            ext = g.get('w') if k == 0 else g.get('h')
            want = size.get(self.views[vn]['axes'][k])
            return bool(ext and want and abs(ext - want) <= ANCHOR_TOL)
        order = sorted(self.views, key=lambda vn: len(self.lines[vn]['H']) + len(self.lines[vn]['V']))
        for vn in order:
            v = self.views[vn]
            for k, axis in enumerate(v['axes']):
                anchored = fits(vn, k)                         # an anchor on this axis: only fine-tuned, within ANCHOR_SHIFT mm
                refs = [r for r in self.views if r != vn and axis in self.views[r]['axes'] and fits(r, self.views[r]['axes'].index(axis))]
                if anchored: refs = [r for r in refs if len(self._positions(r, axis)) > len(self._positions(vn, axis))]
                if not refs: continue
                ref = max(refs, key=lambda r: len(self._positions(r, axis)))
                R = sorted(p for p, _ in self._positions(ref, axis)); P = self._positions(vn, axis)
                if len(R) < MIN_REG_POSITIONS or len(P) < MIN_REG_POSITIONS: continue
                import bisect

                def score(sh):
                    t = 0.0
                    for p, ln in P:
                        i = bisect.bisect_left(R, p + sh - REG_TOL)
                        if i < len(R) and R[i] <= p + sh + REG_TOL: t += min(ln, 200)
                    return t
                base = score(0.0)
                reach = ANCHOR_SHIFT if anchored else REG_MAX
                best = max((score(x / 2), x / 2) for x in range(-int(2 * reach), int(2 * reach) + 1))
                if best[1] and best[0] > base * REG_GAIN + 1:
                    sg = v['sign'][k]
                    v['origin'] = list(v['origin']); v['origin'][k] = round(v['origin'][k] - best[1] * sg, 2)
                    moved.setdefault(vn, {})[axis] = best[1]
                    self.lines[vn] = self._view_lines(v)
        return moved

    # ------------------------------------------------------------------ measured pieces (code perception)
    def _edge_span(self, vn, along, edge_axis, e0, e1, tol=EDGE_TOL, within=None):
        """In view vn: where a piece whose two long edges lie at e0 and e1 (on `edge_axis`) runs along `along`
        -> (start, end, joints) or None. First rule: one drawn line at each edge, both starting and ending together (a
        piece's outline). Fallback, for edges CAD broke into several touching pieces: the joined edges, bounded by the
        short closing lines drawn across the band e0..e1; closing lines inside the run are joints (the piece may be split).
        within=(lo, hi): only a run that lies in this band along `along` (a plan section's height band, DR1 16 Dec 2026)."""
        a, c = self.views[vn]['axes']
        if along == a and edge_axis == c: key, cross = 'H', 'V'       # lines along u at constant w; closing lines are vertical
        elif along == c and edge_axis == a: key, cross = 'V', 'H'
        else: return None
        best = None
        L = self.lines[vn][key]
        A = [(s, e) for k, s, e in L if abs(k - e0) <= tol and (not within or _in_band(within, s, e))]
        B = [(s, e) for k, s, e in L if abs(k - e1) <= tol and (not within or _in_band(within, s, e))]
        for s, e in A:
            for s2, e2 in B:
                if abs(s - s2) <= END_TOL and abs(e - e2) <= END_TOL:
                    lo, hi = max(s, s2), min(e, e2)
                    if hi - lo > 1 and (best is None or hi - lo > best[1] - best[0]): best = (lo, hi, [])
        if best: return best
        band = abs(e1 - e0)
        for s, e in A + B:                                  # a mitred frame member: one edge runs the full length, the other
            for s2, e2 in (B if (s, e) in A else A):        # stops short by the member's width at each end (a 45 degree cut)
                if s < s2 and e > e2 and abs((s2 - s) - band) <= MITRE_TOL and abs((e - e2) - band) <= MITRE_TOL:
                    if best is None or e - s > best[1] - best[0]: best = (s, e, [])
        if best: return best
        if not USE_CAPS: return None
        M = self.mlines[vn][key]
        A = [(s, e) for k, s, e in M if abs(k - e0) <= tol]
        B = [(s, e) for k, s, e in M if abs(k - e1) <= tol]
        lo_b, hi_b = min(e0, e1), max(e0, e1)
        caps = sorted({round(k, 1) for k, s, e in self.mlines[vn][cross] if s <= lo_b + EDGE_TOL and e >= hi_b - EDGE_TOL})
        for s, e in A:
            for s2, e2 in B:
                lo, hi = max(s, s2), min(e, e2)
                if hi - lo <= 1: continue
                cs = [x for x in caps if lo - EDGE_TOL <= x <= hi + EDGE_TOL]
                if len(cs) < 2: continue
                run = (cs[0], cs[-1], cs[1:-1])
                if run[1] - run[0] > 1 and (best is None or run[1] - run[0] > best[1] - best[0]): best = run
        return best

    def _pieces(self):
        """Every hatched region in a view = one cut solid. Four rules, each found on a real drawing (NS 3 DRAWER, 15 Dec 2026):
        (1) a hatch thinner than MIN_PIECE mm is a symbol, not wood; (2) a thin piece's hatch can stop short of its outline
        (the top skin hatched to 417 of its drawn 457): its long side follows its own two face lines in its own view;
        (3) its length is read along its OWN FACES (the lines at its thickness edges) where a view shows them, before lines at its
        width edges, which neighbours share (the side panel read 444.5 along the rails' lines, 398.5 along its own faces);
        (4) one solid cut in two views is one piece, and on each axis a hatch's own extent beats a length looked up elsewhere."""
        out = []
        for vn, v in self.views.items():
            g = self.groups.get(v['group'])
            if not g: continue
            x0, y0, x1, y1 = g['box']
            a, c = v['axes']
            along = next(ax for ax in AXES if ax not in (a, c))
            for h in self.hatches:
                hb = h['box']
                if not (x0 - 2 <= hb[0] and hb[2] <= x1 + 2 and y0 - 2 <= hb[1] and hb[3] <= y1 + 2): continue
                u0, w0 = self.to_view(vn, hb[0], hb[1]); u1, w1 = self.to_view(vn, hb[2], hb[3])
                box = {a: sorted((_r(u0), _r(u1))), c: sorted((_r(w0), _r(w1)))}
                if min(box[a][1] - box[a][0], box[c][1] - box[c][0]) < MIN_PIECE: continue           # (1)
                if str(h.get('pattern') or '').upper() in SYMBOL_FILLS: continue                       # a solid fill marks a symbol
                thin, wide = sorted((a, c), key=lambda k: box[k][1] - box[k][0])
                if box[wide][1] - box[wide][0] >= THIN_RATIO * (box[thin][1] - box[thin][0]):        # (2)
                    s = self._edge_span(vn, wide, thin, box[thin][0], box[thin][1])
                    if s and s[0] <= box[wide][0] + 1 and s[1] >= box[wide][1] - 1 and (s[1] - s[0]) <= (1 + MAX_GROW) * (box[wide][1] - box[wide][0]):
                        box[wide] = [_r(s[0]), _r(s[1])]
                span, seen_in, own = None, None, False
                cands = []
                for on, ov in self.views.items():                                                     # (3)
                    if on == vn or along not in ov['axes']: continue
                    edge = next((ax for ax in (thin, wide) if ax in ov['axes']), None)
                    if not edge: continue
                    zr = ov.get('zrange')                                     # a plan section shows only its height band: a
                    if zr and 'Z' in box and not _in_band(zr, *box['Z']): continue   # piece above or below it is not in it
                    s = self._edge_span(on, along, edge, box[edge][0], box[edge][1],
                                        within=v.get('zrange') if along == 'Z' else None)
                    if not s or s[1] - s[0] < MIN_LENGTH: continue           # a 4 mm "length" is another piece's edge, not this one's
                    cands.append((s, on, edge == thin))
                for s, on, is_own in cands:                                  # the piece's own faces first, then the longest
                    key = (is_own, s[1] - s[0])
                    if span is None or key > best_key: span, seen_in, own, best_key = s, on, is_own, key
                if span: box[along] = [_r(span[0]), _r(span[1])]
                out.append(dict(view=vn, cut=[a, c], along=along, box=box, length_from=seen_in, pattern=h.get('pattern'), shaped=bool(h.get('shaped')),
                                **({'joints': [_r(x) for x in span[2]]} if span and span[2] else {})))
        merged = []                                                                                    # (4)
        for p in out:
            twin = next((m for m in merged if len(m['box']) == 3 == len(p['box']) and _iou(m['box'], p['box']) >= TWIN_IOU), None)
            if not twin:
                merged.append(p); continue
            for k in AXES:
                if k in p['cut'] and k not in twin['cut']: twin['box'][k] = p['box'][k]     # the hatch's own extent wins
                elif k in p['cut'] and k in twin['cut']:
                    twin['box'][k] = [min(twin['box'][k][0], p['box'][k][0]), max(twin['box'][k][1], p['box'][k][1])]
            twin['cut'] = sorted(set(twin['cut']) | set(p['cut']))
            twin['also_in'] = sorted(set(twin.get('also_in', [])) | {p['view']})
        for i, p in enumerate(merged):
            p['id'] = f'S{i + 1:02d}'
            p['sizes'] = sorted(_r(p['box'][k][1] - p['box'][k][0]) for k in p['box'])
            p['complete'] = len(p['box']) == 3
        return merged

    # ------------------------------------------------------------------ dimensions
    def dim_measures(self, axis, lo, hi, tol=DIM_END_TOL, view=None, near=None):
        """is there a dimension that measures exactly this span (its two points at lo and hi on this axis)? With view and
        near=(edge_axis, e0, e1): only a dimension in that view whose measured points lie at the piece (within DIM_NEAR mm of its
        edges), not one of a neighbouring part that spans the same width (NS 3 DRAWER: the dust panel's 652 at the base rail)"""
        for d in self.dims.values():
            if view and d['view'] != view: continue
            bt = d.get('between') or {}
            b = bt.get(axis)
            if not (b and abs(b[0] - lo) <= tol and abs(b[1] - hi) <= tol and abs(d['value'] - (hi - lo)) <= tol): continue
            if near:
                ea, e0, e1 = near
                q = bt.get(ea)
                if not q or q[0] < min(e0, e1) - DIM_NEAR or q[1] > max(e0, e1) + DIM_NEAR: continue
            return True
        return False

    def _dims(self):
        out = {}
        by_id = {d['id']: d for d in self.ent.get('dims', [])}
        for vn, v in self.views.items():
            g = self.groups.get(v['group'])
            if not g: continue
            for did in g.get('dims', []):
                d = by_id.get(did)
                if not d: continue
                row = dict(id=did, view=vn, value=d['value'], text=d.get('text'), at=[_r(x) for x in self.to_view(vn, *d['at'])])
                if d.get('span'):
                    p, q = d['span']; u0, w0 = self.to_view(vn, *p); u1, w1 = self.to_view(vn, *q)
                    a, c = v['axes']
                    row['between'] = {a: sorted((_r(u0), _r(u1))), c: sorted((_r(w0), _r(w1)))}
                out[did] = row
        return out

    # ------------------------------------------------------------------ tools (what the agents may call)
    def tool_list_views(self, _=None):
        rows = []
        for vn, v in self.views.items():
            g = self.groups.get(v['group'], {})
            rows.append(dict(view=vn, across=v['axes'][0], up=v['axes'][1], group=v['group'], drawn_size=[g.get('w'), g.get('h')],
                             lines=len(self.lines[vn]['H']) + len(self.lines[vn]['V']), dims=sum(1 for d in self.dims.values() if d['view'] == vn),
                             cut_pieces=sum(1 for p in self.pieces if p['view'] == vn or vn in p.get('also_in', [])),
                             **({'height_band': v['zrange']} if v.get('zrange') else {})))
        return json.dumps(dict(product_size=self.size, views=rows))

    def piece_row(self, p):
        return dict(id=p['id'], sizes=p['sizes'], box=p['box'], cut_in=[p['view']] + p.get('also_in', []), runs_along=p['along'],
                    length_from=p['length_from'], complete=p['complete'], hatch=p.get('pattern'),
                    **({'hatch_means': HATCH_MEANS[str(p.get('pattern')).upper()]} if str(p.get('pattern')).upper() in HATCH_MEANS else {}),
                    **({'joint_lines_at': p['joints']} if p.get('joints') else {}),
                    **({'likely': 'metal: thinner than 3 mm (a drawer slide or a fitting), hardware, not a wood part'} if p['sizes'] and p['sizes'][0] < THIN_METAL else {}),
                    **({'shaped': 'not a plain rectangle (mitre, chamfer or profile): the box is its outer size'} if p.get('shaped') else {}))

    def tool_list_pieces(self, inp=None):
        """measured pieces, PAGE_ROWS at a time (a whole answer always fits a tool result; DR1 has 220 pieces)"""
        vn = (inp or {}).get('view'); off = int((inp or {}).get('offset') or 0)
        rows = [self.piece_row(p) for p in self.pieces if not vn or p['view'] == vn or vn in p.get('also_in', [])]
        page = rows[off:off + PAGE_ROWS]
        return json.dumps(dict(pieces=page, total=len(rows), offset=off,
                               **({'more': f'{len(rows) - off - len(page)} more: call list_pieces with offset {off + len(page)}'} if off + len(page) < len(rows) else {}),
                               note='box: product mm per axis; a piece without a length on its runs_along axis was cut but its length was not found: measure it'),
                          separators=(',', ':'))

    def tool_find_dims(self, inp):
        vn, near, r, val = inp.get('view'), inp.get('near'), float(inp.get('radius') or 80), inp.get('value')
        rows = []
        for d in self.dims.values():
            if vn and d['view'] != vn: continue
            if val is not None and abs(d['value'] - float(val)) > 0.6: continue
            if near and (abs(d['at'][0] - near[0]) > r or abs(d['at'][1] - near[1]) > r): continue
            rows.append(d)
        return json.dumps(dict(dims=rows[:80], more=max(0, len(rows) - 80)))

    def tool_measure(self, inp):
        """lines crossing a straight path in a view: along `axis`, at coordinate `at` on the view's other axis, from lo to hi"""
        vn, axis, at = inp['view'], inp['axis'], float(inp['at'])
        v = self.views[vn]; a, c = v['axes']
        if axis not in (a, c): raise ValueError(f'view {vn} shows {a} and {c}, not {axis}')
        L = self.lines[vn]['V'] if axis == a else self.lines[vn]['H']          # lines crossing a path along u are vertical
        lo, hi = float(inp.get('lo', -1e9)), float(inp.get('hi', 1e9))
        pos = sorted({round(k, 1) for k, s, e in L if s - 0.5 <= at <= e + 0.5 and lo <= k <= hi})
        clean = []
        for x in pos:
            if not clean or x - clean[-1] > 0.3: clean.append(x)
        gaps = []
        for p, q in zip(clean, clean[1:]):
            mid = f'M{len(self.measures) + 1:03d}'
            self.measures[mid] = dict(id=mid, view=vn, axis=axis, at=at, start=p, end=q, size=_r(q - p))
            gaps.append(self.measures[mid])
        return json.dumps(dict(view=vn, axis=axis, at=at, crossing_lines=clean[:80], gaps=gaps[:79]))

    def tool_lines_in(self, inp):
        vn, b = inp['view'], inp['box']
        v = self.views[vn]; a, c = v['axes']
        u0, u1, w0, w1 = b
        rows = [f'H {c.lower()}={k:g} {a.lower()}={s:.1f}..{e:.1f}' for k, s, e in self.lines[vn]['H'] if w0 <= k <= w1 and e >= u0 and s <= u1]
        rows += [f'V {a.lower()}={k:g} {c.lower()}={s:.1f}..{e:.1f}' for k, s, e in self.lines[vn]['V'] if u0 <= k <= u1 and e >= w0 and s <= w1]
        return json.dumps(dict(view=vn, lines=sorted(set(rows))[:150], more=max(0, len(set(rows)) - 150)))

    def tool_find_texts(self, inp):
        q = str(inp.get('contains') or '').upper()
        rows = [dict(id=t['id'], text=t['text'][:300]) for t in self.texts.values() if not q or q in str(t['text']).upper()]
        return json.dumps(dict(texts=rows[:60], more=max(0, len(rows) - 60)))

    TOOLS = ('list_views', 'list_pieces', 'find_dims', 'measure', 'lines_in', 'find_texts')

    def run_tool(self, name, inp):
        if name not in self.TOOLS: raise ValueError(f'no tool {name}')
        return getattr(self, f'tool_{name}')(inp or {})

    # ------------------------------------------------------------------ the source check (every size must say where it came from)
    def source_value(self, ref):
        """the number(s) a cited source states, or None when the source does not exist"""
        ref = str(ref or '').strip()
        if ref.startswith('S') and ref in {p['id'] for p in self.pieces}: return next(p['sizes'] for p in self.pieces if p['id'] == ref)
        if ref in self.dims: return [self.dims[ref]['value']]
        if ref in self.measures: return [self.measures[ref]['size']]
        if ref in self.texts:
            import re
            return [float(x) for x in re.findall(r'\d+(?:[.,]\d+)?', str(self.texts[ref]['text']).replace(',', '.'))]
        for f in self.facts:
            if f.get('id') == ref and isinstance(f.get('value'), (int, float)): return [float(f['value'])]
        return None

    def audit(self, part):
        """problems with one part's sources: [] when every size it cites is backed; unsourced sizes are listed separately"""
        problems, unsourced = [], []
        src = part.get('src') or {}
        for k in ('T', 'W', 'L'):
            ref = src.get(k)
            val = part.get(k)
            if not ref or str(ref).lower() in ('none', '-', ''):
                unsourced.append(k); continue
            got = self.source_value(ref)
            if got is None: problems.append(f"{part.get('id')} {k}: source {ref} does not exist"); continue
            if not any(abs(float(val) - g) <= 1.0 for g in got):
                problems.append(f"{part.get('id')} {k}={val}: source {ref} says {got[:6]}, not {val}")
        for b in (part.get('geo') or [])[:1]:
            if len(b) == 6:
                ext = sorted(abs(b[i + 1] - b[i]) for i in (0, 2, 4))
                want = sorted(float(part.get(k) or 0) for k in ('T', 'W', 'L'))
                if any(abs(x - y) > 1.5 for x, y in zip(ext, want)):
                    problems.append(f"{part.get('id')}: its first geo box measures {[_r(x) for x in ext]} but T, W, L say {want}")
        return problems, unsourced

    def unused_pieces(self, parts):
        used = {s for p in parts for s in (p.get('pieces') or [])} | {str(v) for p in parts for v in (p.get('src') or {}).values()}
        return [p['id'] for p in self.pieces if p['id'] not in used]
