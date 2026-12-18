"""A drawing that comes as a PDF (a mock-up or buyer drawing: views, sections and dimensions on a page) made into the engine's
own drawing file, at true size in mm (code, no AI; D-68, plan F6).

The engine reads a DWG through LibreDWG's JSON (lines, texts, dimensions with the two points they measure). A PDF plotted
from CAD keeps the same things as vector lines and text, at the plot's scale. This module writes the same JSON from the PDF, so
everything after it is the DWG path unchanged: the readers, planner and drafter (AI), the redraw over the drawing, the
proof of every size, the costing.

Per page:
  - scale: each number with its own dimension line gives line length / number; the sheet's scale and the arrowheads' gap
    are fitted on the dimensions they explain (pdf_sheets._fit). A page with no dimension (a material list) takes the
    scale of the other pages. Pages are laid side by side, 300 mm apart.
  - lines: every straight piece of every line, curve and rectangle, in mm (y upwards, as in CAD).
  - hatching: short parallel lines at 45 or 135 degrees grouped together become one hatched section (a HATCH with the
    group's outline), as a DWG has them; the engine measures board pieces from hatched sections.
  - dimensions: a number on its dimension line (agreeing with the page's scale) becomes a linear dimension between the
    line's two ends (the arrowheads' gap added back), with its written text, e.g. "441 Top panel" (the label stays with the
    dimension it is written on). A number that is not on a dimension line stays a text.
  - texts: words joined into phrases (one material-list line = one text), horizontal or vertical.
Nothing is invented: a page whose scale cannot be found is placed at the other pages' scale and said so."""
import json, math, os, pickle

from . import pdf_sheets as P

GAP_MM = 300.0


def is_sheet_set(pdf_path):
    """True when a page has an R&D title block with COMP. NAME filled in (an R&D working-drawing set, read by pdf_sheets)"""
    import pdfplumber
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            ws = P.words(page)
            name, _ = P._field(P._rows(ws), P.LABELS['name'])
            if name: return True
    return False


def _phrases(chars):
    """words joined into phrases, in their own reading direction: dict(text, x0, x1, top, bottom, size, vertical, chars)"""
    out = []
    for vertical in (False, True):
        # a rotated character's 'size' is its advance (it varies per letter: 'l' 7, 'm' 22); its box across is the font height
        cs = [dict(c, size=(c['x1'] - c['x0'])) if vertical else c
              for c in chars if bool(not c.get('upright', True)) == vertical and c['text'].strip()]
        lines = []
        for c in sorted(cs, key=lambda c: ((c['x0'] if vertical else c['top']), (c['top'] if vertical else c['x0']))):
            sz = max(c['size'], 1)
            for ln in lines:
                ref = ln[-1]
                if abs(ref['size'] - c['size']) <= 0.2 * sz and abs((ref['x0'] if vertical else ref['top']) - (c['x0'] if vertical else c['top'])) <= 0.3 * sz:
                    ln.append(c); break
            else:
                lines.append([c])
        for ln in lines:
            ln.sort(key=lambda c: (c['top'] if vertical else c['x0']))
            if vertical and (ln[0].get('matrix') or (0, 1))[1] > 0: ln = ln[::-1]       # read upwards
            run = [ln[0]]
            for c in ln[1:] + [None]:
                if c is not None:
                    prev = run[-1]
                    g0 = (abs(c['top'] - prev['bottom']) if c['top'] >= prev['top'] else abs(prev['top'] - c['bottom'])) if vertical \
                        else c['x0'] - prev['x1']
                    if g0 <= 1.0 * max(c['size'], 1): run.append(c); continue
                gap = lambda a, b: ((abs(b['top'] - a['bottom']) if b['top'] >= a['top'] else abs(a['top'] - b['bottom'])) if vertical
                                    else b['x0'] - a['x1'])
                gs = sorted(gap(a, b) for a, b in zip(run, run[1:]))
                pitch = gs[len(gs) // 2] if gs else 0           # the line's own letter spacing (condensed fonts space widely)
                txt, last = '', None
                for ch in run:
                    if last is not None and gap(last, ch) > pitch + 0.25 * max(ch['size'], 1): txt += ' '
                    txt += ch['text']; last = ch
                out.append(dict(text=txt, x0=min(c['x0'] for c in run), x1=max(c['x1'] for c in run), top=min(c['top'] for c in run),
                                bottom=max(c['bottom'] for c in run), size=run[0]['size'], vertical=vertical, chars=run))
                if c is not None: run = [c]
    return out


def _pieces(page):
    """every straight piece drawn on the page, in pt, top-down: lines, curves (as their points), rectangles"""
    out = []
    for o in list(page.lines) + list(page.curves):
        pts = o.get('pts') or []
        for a, b in zip(pts, pts[1:]):
            if a != b: out.append((a[0], a[1], b[0], b[1]))
    for r in page.rects:
        x0, x1, t, b = r['x0'], r['x1'], r['top'], r['bottom']
        out += [(x0, t, x1, t), (x1, t, x1, b), (x1, b, x0, b), (x0, b, x0, t)]
    return out


def _hatch_groups(pieces, k):
    """hatching: short parallel pieces at 45 or 135 degrees. Two pieces are one hatch when they have the same angle, lie side
    by side (at most 6 mm apart across their direction) and overlap along it; one section's hatch lines all do, a
    neighbouring section's lines do not run on from them. Returns (piece indices, bbox) per group of 3 or more."""
    cls = {45: [], 135: []}
    for i, (x0, y0, x1, y1) in enumerate(pieces):
        L = math.hypot(x1 - x0, y1 - y0)
        if L <= 0 or L > 120 * k: continue                       # longer than 120 mm: a drawn line, not hatching
        a = math.degrees(math.atan2(y1 - y0, x1 - x0)) % 180
        for c in cls:
            if abs(a - c) <= 3: cls[c].append(i)
    parent = {}

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]; i = parent[i]
        return i
    groups = []
    for c, idx in cls.items():
        d = (math.cos(math.radians(c)), math.sin(math.radians(c)))         # along the hatch lines
        nrm = (-d[1], d[0])                                                # across them
        info = []
        for i in idx:
            x0, y0, x1, y1 = pieces[i]
            t0, t1 = sorted((x0 * d[0] + y0 * d[1], x1 * d[0] + y1 * d[1]))
            info.append(((x0 + x1) / 2 * nrm[0] + (y0 + y1) / 2 * nrm[1], t0, t1, i))
        info.sort()
        for i in idx: parent[i] = i
        for a in range(len(info)):
            ua, a0, a1, ia = info[a]
            for b in range(a + 1, len(info)):
                ub, b0, b1, ib = info[b]
                if ub - ua > 6 * k: break
                if ub - ua < 0.3 * k: continue                               # the same line drawn twice
                if min(a1, b1) - max(a0, b0) > 0.3 * min(a1 - a0, b1 - b0):   # side by side along most of the shorter one
                    parent[root(ia)] = root(ib)
        byroot = {}
        for i in idx: byroot.setdefault(root(i), []).append(i)
        for grp in byroot.values():
            if len(grp) < 3: continue
            xs = [v for g in grp for v in (pieces[g][0], pieces[g][2])]; ys = [v for g in grp for v in (pieces[g][1], pieces[g][3])]
            box = (min(xs), min(ys), max(xs), max(ys))
            # one solid part's section: its hatch lines end on a rectangle. Hatching of several touching parts (an L or a U)
            # does not, and its outline would be one wrong box: it is kept as fill only (rect False)
            e = 1.0 * k
            on = sum(1 for x, y in zip(xs, ys) if min(abs(x - box[0]), abs(x - box[2]), abs(y - box[1]), abs(y - box[3])) <= e)
            big = box[2] - box[0] >= 3 * k and box[3] - box[1] >= 3 * k      # dimension ticks side by side are not a section
            groups.append((grp, box, on >= 0.9 * len(xs) and big))
    return groups


def to_drawing(pdf_paths, base, tol=1.0):
    """write base.json (+ .json.pkl, .space) in the engine's drawing format from the PDF pages. Returns a report."""
    import pdfplumber
    pages, report = [], []
    for path in pdf_paths:
        with pdfplumber.open(path) as pdf:
            for i, page in enumerate(pdf.pages):
                ws = P.words(page)
                H, V = P._segments(page)
                found = [(w, P._f(w['text']), s[2] - s[1]) for w in ws if P.NUM.match(w['text']) and P._f(w['text'])
                         for s in [P._dim_line(w, H, V)] if s]
                models = P._fit(found, tol)
                pages.append(dict(file=os.path.basename(path), n=i + 1, w=page.width, h=page.height, words=ws, H=H, V=V, found=found,
                                  models=models, pieces=_pieces(page), chars=list(page.chars)))
    ks = [p['models'][0][0] for p in pages if p['models']]
    if not ks:
        raise ValueError('No page of the PDF has dimensions on dimension lines, so its scale cannot be found: plot it from CAD '
                         '(vector, dimensions kept) or upload the DWG.')
    k_all = sorted(ks)[len(ks) // 2]
    objs, hid = [], [0x100]

    def new(ent, **kw):
        hid[0] += 1
        o = dict(entity=ent, handle=[0, hid[0]], ownerhandle=[0, 0x1F], entmode=2, layer='0', **kw)
        objs.append(o)
        return o

    x_off = 0.0
    for p in pages:
        k, c = (p['models'][0][0], p['models'][0][1]) if p['models'] else (k_all, 0.0)
        tomm = lambda x, y, k=k, xo=x_off, h=p['h']: [round(xo + x / k, 3), round((h - y) / k, 3)]
        hatch = _hatch_groups(p['pieces'], k)
        in_hatch = {i for g, _, _ in hatch for i in g}
        for i, (x0, y0, x1, y1) in enumerate(p['pieces']):
            if i in in_hatch: continue
            new('LINE', start=tomm(x0, y0) + [0.0], end=tomm(x1, y1) + [0.0])
        for g, (bx0, by0, bx1, by1), rect in hatch:
            if not rect: continue
            ring = [tomm(bx0, by1), tomm(bx1, by1), tomm(bx1, by0), tomm(bx0, by0)]
            new('HATCH', name='ANSI31', paths=[dict(polyline_paths=[dict(point=q) for q in ring])])
        # dimensions: numbers on their dimension line that agree with a scale of the page
        phr = _phrases(p['chars'])
        used_words = set()
        n_dims = 0
        for w, v, L in p['found']:
            s = P._dim_line(w, p['H'], p['V'])
            label = next((q for q in phr if q['vertical'] == w['vertical'] and q['x0'] - 0.5 <= (w['x0'] + w['x1']) / 2 <= q['x1'] + 0.5
                          and q['top'] - 0.5 <= (w['top'] + w['bottom']) / 2 <= q['bottom'] + 0.5), None)
            labelled = bool(label) and label['text'].strip() != w['text'] and label['text'].strip().startswith(w['text'])
            t = label if labelled else w             # the written text ("441 Top panel") is centred over the dimension
            # a dimension spans its number x the scale, centred on its text, inside its drawn line (chained dimensions share one
            # continuous line, so the line's own length is the chain's, not this dimension's)
            centre = lambda q: (q['x0'] + q['x1']) / 2 if not w['vertical'] else (q['top'] + q['bottom']) / 2
            fit = None
            for mid_along in dict.fromkeys((centre(t), centre(w))):      # CAD centres the whole text; some plots the number
                for mk_, mc_, _ in (p['models'] or [(k_all, 0.0, [])]):
                    half = v * mk_ / 2
                    if s[1] - mc_ / 2 - 2 * tol * mk_ <= mid_along - half and mid_along + half <= s[2] + mc_ / 2 + 2 * tol * mk_:
                        fit = half; break
                if fit is not None: break
            if fit is None: continue
            if not w['vertical']:
                a, b = tomm(mid_along - fit, s[0]), tomm(mid_along + fit, s[0])
            else:
                a, b = tomm(s[0], mid_along + fit), tomm(s[0], mid_along - fit)
            text = label['text'] if labelled else w['text']
            if label: used_words.add(id(label))
            mid = tomm((t['x0'] + t['x1']) / 2, (t['top'] + t['bottom']) / 2)
            new('DIMENSION_LINEAR', text_midpt=mid, act_measurement=v,
                user_text=text, xline1_pt=a, xline2_pt=b)
            n_dims += 1
        for q in phr:
            if id(q) in used_words: continue
            ins = tomm(q['x0'], q['bottom']) if not q['vertical'] else tomm(q['x1'], q['bottom'])
            new('TEXT', ins_pt=ins, text_value=q['text'], height=round(q['size'] / k, 2), rotation=(math.pi / 2 if q['vertical'] else 0.0))
        report.append(dict(file=p['file'], page=p['n'], scale_pt_per_mm=round(k, 4), arrow_gap_mm=round(c / k, 1) if p['models'] else None,
                           scale_from=('its own dimensions' if p['models'] else 'the other pages (no dimension on it)'),
                           dims_on_scale=sum(len(m[2]) for m in p['models']), numbers_with_line=len(p['found']), dims=n_dims,
                           lines=len(p['pieces']) - len(in_hatch), hatched_sections=sum(1 for h in hatch if h[2]), hatch_fill_only=sum(1 for h in hatch if not h[2]), texts=sum(1 for q in phr if id(q) not in used_words)))
        x_off += p['w'] / k + GAP_MM
    doc = dict(FILEHEADER={}, OBJECTS=[dict(object='BLOCK_HEADER', handle=[0, 0x1F], name='*Model_Space')] + objs)
    with open(base + '.json', 'w', encoding='utf-8') as f: json.dump(doc, f)
    byh = {o['handle'][-1]: o for o in doc['OBJECTS']}
    owned = {}
    for o in objs: owned.setdefault(0x1F, []).append(o)
    pickle.dump((doc['OBJECTS'], byh, owned), open(base + '.json.pkl', 'wb'))
    open(base + '.space', 'w').write('model')
    return dict(pages=report, scale_pt_per_mm=round(k_all, 4))
