"""Step 1 of the multi-agent run (D-20): extract, code only, no Claude.

From the DWG's LibreDWG JSON (already converted by run_product.convert) build one file, entities.json:
  texts   every TEXT / short MTEXT with its position (id T001...)
  dims    every DIMENSION with its measured value and the text written on it (id D001...)
  groups  connected drawing groups (id G1...): a front view, a side view, a detail, the title block, a frame...
          each with its outline box in drawing units, the number of lines, the texts and dimensions inside it
  sheets  frames that hold groups (id S1...); a drawing without frames is one sheet
Groups are found by drawing every line onto a coarse grid and joining touching cells, so two views that do not touch
are two groups. Dimension entities are not lines here, so a group's box is the drawn outline, not the dimension lines.
Real drawings (owner, 10 Dec 2026): a center line running through two views, or a sheet border the views touch, joins
them into one group. split_merged sets aside the lines that span almost the whole group; when what is left falls apart
into at least two real views (30+ lines each) and the biggest is clearly smaller than the group, the group is split and
the long lines become a group of their own. A normal view is never cut along its own outline (its outline lines are
not much longer than the rest of the view). Each dimension and text belongs to the smallest group around it, so a
sheet border no longer takes the dimensions of the views inside it.

Each sheet is also drawn as a PNG with the group ids written on it, so the reader and planner agents can name them."""
import json, math, os

from . import inventory as INV


def _cell_size(segs):
    xs = [p[0] for s in segs for p in s]; ys = [p[1] for s in segs for p in s]
    span = max(max(xs) - min(xs), max(ys) - min(ys), 1)
    return max(4.0, span / 400.0), (min(xs), min(ys))


def groups_of(segs, cell=None):
    """Connected groups of segments: list of dicts {seg_idx, box}. cell: grid size in drawing units (default span / 400)."""
    if not segs: return []
    c, (x0, y0) = _cell_size(segs)
    c = cell or c
    cells = {}
    for i, (a, b) in enumerate(segs):
        n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / c) + 1)
        for k in range(n + 1):
            x = a[0] + (b[0] - a[0]) * k / n; y = a[1] + (b[1] - a[1]) * k / n
            cells.setdefault((int((x - x0) // c), int((y - y0) // c)), []).append(i)
    parent = {}

    def find(u):
        while parent[u] != u:
            parent[u] = parent[parent[u]]; u = parent[u]
        return u
    for k in cells: parent[k] = k
    for (i, j) in cells:
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                n = (i + di, j + dj)
                if n in cells:
                    ra, rb = find((i, j)), find(n)
                    if ra != rb: parent[ra] = rb
    comp = {}
    for k, idx in cells.items():
        comp.setdefault(find(k), set()).update(idx)
    out = []
    for idx in comp.values():
        pts = [p for i in idx for p in segs[i]]
        out.append(dict(seg_idx=sorted(idx), box=[min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)]))
    out.sort(key=lambda g: (-g['box'][3], g['box'][0]))
    return out


SPLIT_LONG = 0.9        # a line at least this share of the group's size may be a center line or a border
SPLIT_MIN_LINES = 30    # a piece needs this many lines to count as a view
SPLIT_MAX_PIECE = 0.75  # ... and the biggest piece must be at most this share of the group's size


def _box(segs, idx):
    pts = [p for i in idx for p in segs[i]]
    return [min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)]


def split_merged(segs, groups, cell=None):
    """Split groups that are several views joined by a center line or a border (see the module notes)."""
    c = cell or _cell_size(segs)[0]
    out = []
    for g in groups:
        b = g['box']; size = max(b[2] - b[0], b[3] - b[1])
        ln = lambda i: math.hypot(segs[i][1][0] - segs[i][0][0], segs[i][1][1] - segs[i][0][1])
        long_ = [i for i in g['seg_idx'] if ln(i) >= SPLIT_LONG * size]
        rest = [i for i in g['seg_idx'] if ln(i) < SPLIT_LONG * size]
        if not long_ or len(rest) < 2 * SPLIT_MIN_LINES:
            out.append(g); continue
        sub = groups_of([segs[i] for i in rest], cell=c)
        pieces = [dict(seg_idx=[rest[j] for j in s['seg_idx']]) for s in sub]
        for q in pieces: q['box'] = _box(segs, q['seg_idx'])
        views = [q for q in pieces if len(q['seg_idx']) >= SPLIT_MIN_LINES]
        biggest = max((max(q['box'][2] - q['box'][0], q['box'][3] - q['box'][1]) for q in views), default=size)
        if len(views) < 2 or biggest > SPLIT_MAX_PIECE * size:
            out.append(g); continue
        out += pieces + [dict(seg_idx=sorted(long_), box=_box(segs, long_), split_from=True)]
    out.sort(key=lambda g: (-g['box'][3], g['box'][0]))
    return out


def _inside(p, box, pad=0):
    return box[0] - pad <= p[0] <= box[2] + pad and box[1] - pad <= p[1] <= box[3] + pad


def _contains(outer, inner):
    return outer[0] <= inner[0] and outer[1] <= inner[1] and outer[2] >= inner[2] and outer[3] >= inner[3] and outer != inner


def owners_of(groups):
    """owner(point) -> the group a dimension or text at that point belongs to: the smallest group whose box (padded by
    15 % of its size: dimensions sit outside the outline) holds it, else the nearest view within half its size. Lines
    set aside by split_merged (a center line, a border), sheet borders and slivers own nothing."""
    def is_border(g):
        """a sheet border: it encloses other groups that hold more lines than it draws itself (a view with a knob drawn
        inside it is not a border)"""
        inner = sum(o['lines'] for o in groups if _contains(g['box'], o['box']))
        return inner > 0 and g['lines'] < 400 and inner > g['lines']
    border = {g['id'] for g in groups if is_border(g)}
    owners = [g for g in groups if not g.get('kind') and g['id'] not in border and min(g['w'], g['h']) > 0.02 * max(g['w'], g['h'], 1)]

    def dist(p, b):
        return math.hypot(max(b[0] - p[0], 0, p[0] - b[2]), max(b[1] - p[1], 0, p[1] - b[3]))

    def owner(at):
        best = None
        for g in owners:
            if _inside(at, g['box'], 0.15 * max(g['w'], g['h'])) and (best is None or g['w'] * g['h'] < best['w'] * best['h']): best = g
        if best: return best
        near = [(dist(at, g['box']), g) for g in owners if g['lines'] >= SPLIT_MIN_LINES]
        near = [x for x in near if x[0] <= 0.5 * max(x[1]['w'], x[1]['h'])]
        return min(near, key=lambda x: x[0])[1] if near else None
    owner.border = border
    return owner


def build(dwg_json, segs, inv=None):
    """entities dict for one drawing. dwg_json: work/drawing.json (LibreDWG); segs: run_product.convert's segments."""
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools', 'dwg'))
    from dtxt import get
    _, texts_raw, dims_raw = get(dwg_json[:-5] if dwg_json.endswith('.json') else dwg_json)
    texts = []
    for i, (p, s, h) in enumerate(texts_raw):
        t = INV.clean(s)
        if t: texts.append(dict(id=f'T{i + 1:03d}', text=t[:300], at=[round(p[0], 1), round(p[1], 1)], h=round(float(h or 0), 1)))
    for n in (inv or {}).get('notes') or []:          # long notes (material lists...) from the inventory, also text
        if n.get('long'): texts.append(dict(id=n['id'], text=n['text'][:3000], at=n.get('at'), h=0, note=True))
    dims = []
    for i, dd in enumerate(dims_raw):
        p, m, ut = dd[:3]
        if m is None: continue
        d = dict(id=f'D{i + 1:03d}', value=round(float(m), 2), text=INV.clean(ut or '') or None, at=[round(p[0], 1), round(p[1], 1)])
        span = dd[3] if len(dd) > 3 else None             # the two measured points, when the drawing has them
        if span: d['span'] = [[round(span[0][0], 1), round(span[0][1], 1)], [round(span[1][0], 1), round(span[1][1], 1)]]
        dims.append(d)
    raw = split_merged(segs, groups_of(segs))
    groups = []
    for k, g in enumerate(raw):
        b = g['box']; w, h = b[2] - b[0], b[3] - b[1]
        groups.append(dict(id=f'G{k + 1}', box=[round(v, 1) for v in b], w=round(w, 1), h=round(h, 1), lines=len(g['seg_idx']),
                           texts=[], dims=[], seg_idx=g['seg_idx'], **({'kind': 'long lines'} if g.get('split_from') else {})))
    owner = owners_of(groups)
    for t in texts:
        o = t.get('at') and owner(t['at'])
        if o and len(o['texts']) < 40: o['texts'].append(t['id'])
    for d in dims:
        o = owner(d['at'])
        if o and len(o['dims']) < 80: o['dims'].append(d['id'])
    # frames: a group that encloses other groups and is mostly empty inside (a border) holds a sheet
    frames = [g for g in groups if g['id'] in owner.border]
    sheets = []
    for f in sorted(frames, key=lambda g: (g['w'] * g['h'])):
        inner = [o['id'] for o in groups if _contains(f['box'], o['box']) and not any(s for s in sheets if o['id'] in s['groups'])]
        if inner: sheets.append(dict(id=f'S{len(sheets) + 1}', frame=f['id'], box=f['box'], groups=inner))
    taken = {gid for s in sheets for gid in s['groups']} | {s['frame'] for s in sheets}
    loose = [g['id'] for g in groups if g['id'] not in taken]
    if loose or not sheets:
        bs = [g['box'] for g in groups if g['id'] in loose] or [g['box'] for g in groups]
        sheets.append(dict(id=f'S{len(sheets) + 1}', frame=None, box=[min(b[0] for b in bs), min(b[1] for b in bs), max(b[2] for b in bs), max(b[3] for b in bs)], groups=loose))
    for g in groups:
        g['sheet'] = next((s['id'] for s in sheets if g['id'] in s['groups'] or s['frame'] == g['id']), None)
    return dict(texts=texts, dims=dims, groups=groups, sheets=sheets,
                summary=dict(texts=len(texts), dims=len(dims), groups=len(groups), sheets=len(sheets), lines=len(segs)))


def public(ent):
    """entities without the segment index lists (what is saved and sent)."""
    return dict(ent, groups=[{k: v for k, v in g.items() if k != 'seg_idx'} for g in ent['groups']])


def draw_sheet(ent, segs, sheet, path, long_px=2000):
    """PNG of one sheet: lines in black, group boxes in blue with their ids, so an agent can name what it sees."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.collections import LineCollection
    b = sheet['box']; w, h = max(b[2] - b[0], 1), max(b[3] - b[1], 1)
    pad = 0.02 * max(w, h)
    fw = 14.0; fh = max(3.0, fw * h / w); dpi = long_px / max(fw, fh)
    fig = plt.figure(figsize=(fw, fh), dpi=dpi); ax = fig.add_axes([0, 0, 1, 1]); ax.set_axis_off()
    ids = set(sheet['groups']) | ({sheet['frame']} if sheet.get('frame') else set())
    gs = [g for g in ent['groups'] if g['id'] in ids]
    ax.add_collection(LineCollection([segs[i] for g in gs for i in g['seg_idx']], colors='black', linewidths=0.4))
    for g in gs:
        if g['id'] == sheet.get('frame'): continue
        x0, y0, x1, y1 = g['box']
        ax.plot([x0, x1, x1, x0, x0], [y0, y0, y1, y1, y0], color='#1f6feb', lw=0.6, ls='--')
        ax.text(x0, y1, g['id'], color='#1f6feb', fontsize=9, va='bottom', weight='bold')
    for t in ent['texts']:
        if t.get('at') and not t.get('note') and _inside(t['at'], b):
            ax.text(t['at'][0], t['at'][1], t['text'][:40], fontsize=4, color='#444')
    ax.set_xlim(b[0] - pad, b[2] + pad); ax.set_ylim(b[1] - pad, b[3] + pad); ax.set_aspect('equal')
    fig.savefig(path); plt.close(fig)
    return path


def write(work, dwg_json, segs, inv=None, draw=True):
    """Build, save work/entities.json and one PNG per sheet; returns (entities with seg_idx, [png paths])."""
    ent = build(dwg_json, segs, inv)
    json.dump(public(ent), open(os.path.join(work, 'entities.json'), 'w'), indent=1)
    pngs = [draw_sheet(ent, segs, s, os.path.join(work, f'sheet_{s["id"]}.png')) for s in ent['sheets']] if draw else []
    return ent, pngs
