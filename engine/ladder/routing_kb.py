"""Workcenter routes for the parts of a costing, from a knowledge base learned from the factory's SAP routings (D-80, owner
30 Dec 2026: 'add those work center steps to the platform ... make a knowledge base for the platform to classify them rather than
put those big data into the db').

build: the SAP routing exports (ST_UDROUTE, ';' separated: item, name, workcenter code and description, step, note = the machine)
are read once, offline. Every component item (SG.*) is named '<component> <product>': the product words (shared by the family's items)
are cut off, and the items SAP keeps for one part - its core, veneers, pressed panel, edging veneer and the part itself - are joined
into the part's whole route, in department order. Routes are counted per component TYPE (the component's words without sides and
positions: PANEL SAMPING KIRI -> PANEL SAMPING) and per material kind (solid wood: Prep A/B; board: none of those). Only words used by
at least 3 customers are kept, so no customer or product name reaches the knowledge base. Staging workcenters are left out.
The accuracy is measured honestly: each product family is left out in turn and predicted from all the others.

classify: like the capacity plan of 30 Dec 2026 (a reference product per part), the products whose component lists look most like
the costing's (Jaccard of their component types) are its references; each part takes the workcenters most of the nearest references
having that component use, each step with the share of them that do. Confidence is how alike those references are; the accuracy
shown with it is measured on whole product families left out of the knowledge base (evaluate).
The knowledge base is an engine standards file (routing_kb.json) uploaded on the platform's Standards page: it is the factory's
process data, so it is not kept in the public repository."""
import collections, json, math, os, re, sys

KB_FILE = 'routing_kb.json'
DEPT = [('PRA', 'Prep A'), ('VNR', 'Veneer'), ('PRB', 'Prep B'), ('PRS', 'Proses'), ('SDG', 'Sanding'), ('ASM', 'Assembly'),
        ('FSD', 'Final sanding'), ('FSH', 'Finishing'), ('PCK', 'Packing')]
DEPT_RANK = {k: i for i, (k, _) in enumerate(DEPT)}
SIDES = {'KIRI', 'KANAN', 'TENGAH', 'ATAS', 'BAWAH', 'LUAR', 'DALAM', 'A', 'B', 'C', 'D', 'E', 'I', 'II', 'III', '1', '2', '3', '4', '5',
         'DUA', 'SATU', 'PJG', 'PDK', 'L', 'R', 'LH', 'RH', 'UP', 'TOP', 'BTM', '-', '+', '&', 'DAN', 'X'}
# the kind of furniture, from a product's name: products of the same kind share routes more often (a vanity is routed like a vanity)
CATEGORIES = ('VANITY', 'NIGHTSTAND', 'DRESSER', 'CHEST', 'BED', 'HEADBOARD', 'CONSOLE', 'CABINET', 'SIDEBOARD', 'BUFFET', 'CREDENZA',
              'TABLE', 'DESK', 'BENCH', 'STOOL', 'CHAIR', 'BOOKCASE', 'SHELF', 'MIRROR', 'PANTRY', 'WARDROBE', 'LEMARI', 'TV', 'MEDIA')
SUB_PREFIX = re.compile(r'^(CORE(\s*-?\s*\d+)?(\s*\+)?|VENEER(\s+SISI)?(\s+(LUAR|DALAM|ATAS|BAWAH|DEPAN|BELAKANG|\d+|DUA|SATU))*|'
                        r'EDGING(\s+VENEER)?(\s+SISI)?(\s+(PANJANG|PENDEK|DEPAN|BELAKANG|ATAS|BAWAH|LUAR|DALAM))*|PANEL\s+LAPIS|LAPIS)\b\s*', re.I)


def dept(code):
    m = re.match(r'F-([A-Z]{3})', code or '')
    return dict(DEPT).get(m.group(1), m.group(1)) if m else '?'


def words(name):
    return [w for w in re.split(r'[^A-Z0-9+&-]+', str(name or '').upper()) if w]


def type_key(name, generic=None):
    """the component's type: its words without sides, positions, numbers and (with generic) words few customers use"""
    ws = [w for w in words(name) if w not in SIDES and not re.fullmatch(r'\d+(MM)?|[A-Z]?\d+[A-Z]?', w)]
    if generic is not None: ws = [w for w in ws if w in generic]
    return ' '.join(ws)


def category(name):
    ws = set(words(name))
    return next((c for c in CATEGORIES if c in ws), None)


def kind_of(mat):
    """solid wood or board, from the costing's material code (a board code is lowercase: m, m1, p, l, y)"""
    if not mat or mat in ('?', 'asm'): return None
    return 'board' if str(mat)[0].islower() else 'solid'


def route_kind(steps):
    return 'solid' if any(dept(s[0]) in ('Prep A', 'Prep B') for s in steps) else 'board'


# ---------------------------------------------------------------- build (offline)
def _read(paths):
    """{item code: [name, [(seq, wc code, wc description, machine)]]} from routing exports; a later file replaces an item"""
    items = {}
    for f in paths:
        seen = set()
        with open(f, encoding='utf-8', errors='replace') as fh:
            head = [x.strip() for x in next(fh).split(';')]
            if 'U_Note' not in head: continue                 # the older scheme (2023): the workcenter was the machine
            iseq, inote, iwc, idesc = head.index('U_Seq'), head.index('U_Note'), head.index('U_WCCode'), head.index('U_WCDesc')
            for line in fh:
                r = line.rstrip('\n').split(';')
                if len(r) <= inote: continue
                c = r[1].strip()
                if not c.startswith('SG.'): continue
                if c not in seen: items[c] = [r[2].strip(), []]; seen.add(c)
                desc = r[idesc].strip()
                if 'STAGING' in desc.upper() or re.search(r'9[89]$', r[iwc].strip()): continue
                seq = int(r[iseq]) if r[iseq].strip().isdigit() else 0
                items[c][1].append((seq, r[iwc].strip(), desc, r[inote].strip()))
    # only items routed in the newer scheme, where the note names the machine; in the older one the workcenter was the machine
    # ('Veneer Guilotine', note '?') and its codes mean something else
    for c in [c for c, v in items.items() if v[1] and sum(1 for s in v[1] if s[3] in ('', '?')) * 2 >= len(v[1])]:
        del items[c]
    return items


def _split(names):
    """[(component, product)] of a family's item names: the product words are the first word pair most of the names share"""
    tok = [words(n) for n in names]
    pairs = collections.Counter(p for t in tok for p in set(zip(t, t[1:])))
    common = {p for p, n in pairs.items() if n >= max(2, 0.7 * len(names))}
    out = []
    for t in tok:
        # the product starts where (nearly) every word pair from there to the end is shared by the family: a component word pair that
        # many items share ('PANEL SAMPING') is followed by one they do not ('SAMPING KIRI'); SAP cuts long names, so the last pair may differ
        def tail_ok(k):
            ps = list(zip(t[k:], t[k + 1:]))
            return ps and ps[0] in common and sum(p in common for p in ps) >= 0.5 * len(ps) and (len(ps) < 2 or ps[1] in common)
        i = next((k for k in range(1, len(t) - 1) if tail_ok(k)), None)
        if i is None: i = next((k for k in range(1, len(t) - 1) if (t[k], t[k + 1]) in common), len(t))
        out.append((' '.join(t[:i]), ' '.join(t[i:])))
    return out


def _parts_of_family(fam_items):
    """([(component name, steps)], product label) for one family: sub-items (core, veneer, pressed panel, edging) joined to their part"""
    names = [v[0] for v in fam_items.values()]
    split = _split(names) if len(names) > 1 else [(n.upper(), '') for n in names]
    comps = {c: sp[0] for c, sp in zip(fam_items, split)}
    label = collections.Counter(sp[1] for sp in split if sp[1]).most_common(1)
    main, subs = {}, []
    for c, comp in comps.items():
        if SUB_PREFIX.match(comp): subs.append(c)
        else: main.setdefault(comp, []).append(c)
    members = {k: [(2, c) for c in cs] for k, cs in main.items()}
    for c in subs:
        rest = SUB_PREFIX.sub('', comps[c]).strip()
        best = max((k for k in main if k and (k in rest or rest in k)), key=len, default=None)
        if best: members[best].append((1, c))
    res = []
    for k, ms in members.items():
        steps = []
        for order, c in ms:
            for s in fam_items[c][1]:
                m = re.match(r'F-([A-Z]{3})', s[1])
                steps.append((DEPT_RANK.get(m.group(1), 99) if m else 99, order, s[0], s[1], s[2], s[3]))
        steps.sort()
        seq, last = [], None
        for st in steps:
            if (st[3], st[5]) != last and st[5] not in ('', '?'): seq.append((st[3], st[4], st[5]))
            last = (st[3], st[5])
        if seq: res.append((k, seq))
    return res, (label[0][0][:80] if label else '')


def build(paths, min_customers=3, log=print):
    items = _read(paths)
    fams = collections.defaultdict(dict)
    for c, v in items.items():
        if v[1]: fams['.'.join(c.split('.')[:4])][c] = v
    raw = []                                        # (family, customer, label, [(component, steps)])
    for f, fi in sorted(fams.items()):
        ps, label = _parts_of_family(fi)
        raw.append((f, f.split('.')[1], label, ps))
    by_word = collections.defaultdict(set)
    for f, cust, _, ps in raw:
        for comp, _ in ps:
            for w in words(comp): by_word[w].add(cust)
    generic = {w for w, cs in by_word.items() if len(cs) >= min_customers}
    wc, steps_ix, type_ix, families = {}, {}, {}, []
    for f, cust, label, ps in raw:
        fam = dict(label=label, kind=category(label), parts=[])
        for comp, st in ps:
            k = type_key(comp, generic)
            if not k: continue
            for s in st: wc.setdefault(s[0], dict(desc=s[1], dept=dept(s[0])))
            sids = [steps_ix.setdefault((s[0], s[2]), len(steps_ix)) for s in st]
            fam['parts'].append([type_ix.setdefault(k, len(type_ix)), 0 if route_kind(st) == 'solid' else 1, sids])
        if fam['parts']: families.append(fam)
    kb = dict(version=3, step_share=0.5, neighbours=5, built_from=dict(files=len(paths), items=len(items), families=len(families),
              parts=sum(len(f['parts']) for f in families), customers=len({r[1] for r in raw})),
              departments=[d for _, d in DEPT], workcenters=wc, steps=[list(k) for k in steps_ix], types=list(type_ix),
              families=families, generic_words=sorted(generic))
    kb['accuracy'] = evaluate(kb, log=log)
    return kb


# ---------------------------------------------------------------- classify
class Index:
    """the knowledge base ready for questions: each family's component types, and the families having each type and kind"""
    def __init__(self, kb):
        self.kb = kb
        self.types = kb['types']
        self.tid = {t: i for i, t in enumerate(self.types)}
        self.fam_types = [frozenset(p[0] for p in f['parts']) for f in kb['families']]
        self.fam_kind = [f.get('kind') for f in kb['families']]
        self.has = collections.defaultdict(list)            # (type id, kind) -> [(family index, step ids)]
        for fi, f in enumerate(kb['families']):
            for t, kind, sids in f['parts']: self.has[(t, kind)].append((fi, sids))
        self.generic = set(kb.get('generic_words') or [])

    def type_id(self, name):
        """(type id, similarity) of a part name: the same words, else the type sharing most of them (at least half)"""
        key = type_key(name, self.generic)
        if not key: return None, 0
        if key in self.tid: return self.tid[key], 1.0
        a = set(key.split())
        best, score = None, 0.0
        for i, t in enumerate(self.types):
            b = set(t.split())
            j = len(a & b) / len(a | b)
            if j > score: best, score = i, j
        return (best, score) if score >= 0.5 else (None, score)

    def similarity(self, product_types, product_kind, fi):
        """how alike a reference family is: the share of the costing's component types it has, and 0.2 more for the same kind of furniture"""
        cover = len(product_types & self.fam_types[fi]) / max(len(product_types), 1)
        return min(1.0, cover * 0.8 + (0.2 if product_kind and self.fam_kind[fi] == product_kind else 0))

    def consensus(self, tid, kind, product_types, skip=None, product_kind=None):
        """the nearest reference families having this type and kind -> (steps with shares, references, mean similarity)"""
        k, cut = int(self.kb.get('neighbours') or 5), float(self.kb.get('step_share') or 0.5)
        cands = [(fi, sids) for fi, sids in self.has.get((tid, kind), []) if fi != skip]
        if not cands: return None
        sim = lambda fi: self.similarity(product_types, product_kind, fi)
        best = {}
        for fi, sids in cands:                                     # one route per family (its first part of the type)
            best.setdefault(fi, sids)
        nb = sorted(best.items(), key=lambda x: -sim(x[0]))[:k]
        use, pos = collections.Counter(), collections.defaultdict(list)
        for fi, sids in nb:
            for i, s in enumerate(dict.fromkeys(sids)):
                use[s] += 1; pos[s].append(i / max(len(sids) - 1, 1))
        steps = [dict(step=s, share=round(n / len(nb), 2), at=sum(pos[s]) / len(pos[s])) for s, n in use.items()]
        steps.sort(key=lambda x: (DEPT_RANK.get(self.kb['steps'][x['step']][0][2:5], 99), x['at']))
        return dict(steps=steps, refs=[fi for fi, _ in nb], similarity=sum(sim(fi) for fi, _ in nb) / len(nb), cut=cut)


def level(c):
    return 'high' if c['similarity'] >= 0.55 and len(c['refs']) >= 3 else ('medium' if c['similarity'] >= 0.35 else 'low')


def for_parts(bom, kb):
    """the workcenter route of every part and assembly of a costing, with its confidence and the accuracy measured for it"""
    ix = Index(kb)
    parts = bom.get('parts', [])
    tids = {p['id']: ix.type_id(p['name']) for p in parts}
    product = frozenset(t for t, sim in tids.values() if t is not None)
    pkind = category(bom.get('product') or '')
    wc, out = kb.get('workcenters') or {}, []
    for p in parts:
        t, sim = tids[p['id']]
        row = dict(id=p['id'], name=p['name'], asm=p.get('asm'), role=p.get('role'), qty=p.get('qty'), mat=p.get('mat'))
        kind = kind_of(p.get('mat'))
        c = None
        if t is not None:
            order = [1 if kind == 'board' else 0] if kind else []
            order += [k for k in (0, 1) if k not in order]
            for k in order:
                c = ix.consensus(t, k, product, product_kind=pkind)
                if c: break
        if not c:
            out.append(dict(row, steps=[], confidence='none', basis='no component of this kind in the routing knowledge base')); continue
        lv = level(c)
        if sim < 1.0 and lv == 'high': lv = 'medium'
        steps = []
        for x in c['steps']:
            code, machine = kb['steps'][x['step']]
            d = dict(code=code, desc=(wc.get(code) or {}).get('desc'), dept=(wc.get(code) or {}).get('dept') or dept(code), machine=machine, share=x['share'])
            if x['share'] >= c['cut']: steps.append(d)
        rare = [dict(code=kb['steps'][x['step']][0], desc=(wc.get(kb['steps'][x['step']][0]) or {}).get('desc'), share=x['share'])
                for x in c['steps'] if x['share'] < c['cut']][:6]
        refs = [kb['families'][fi].get('label') for fi in c['refs']]
        basis = (f"type {ix.types[t]}" + ('' if sim == 1.0 else f" (closest to the part's name)") + f": the {len(refs)} most alike products "
                 f"having it (similarity {c['similarity']:.2f}); each step shows the share of them that use it")
        out.append(dict(row, type=ix.types[t], steps=steps, rare=rare, confidence=lv, basis=basis, references=refs,
                        accuracy=(kb.get('accuracy') or {}).get(lv)))
    return out


def load(std_dir):
    p = os.path.join(std_dir, KB_FILE)
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else None


# ---------------------------------------------------------------- accuracy: each family predicted from all the others
def evaluate(kb, sample=400, log=print):
    """precision (predicted workcenters the part really uses) and recall (its real workcenters predicted), per confidence level,
    each family predicted with itself left out of the knowledge base - the same code the costing uses"""
    ix = Index(kb)
    fl = list(range(len(kb['families'])))[::max(1, len(kb['families']) // sample)]
    res = collections.defaultdict(lambda: [0, 0.0, 0.0, 0])
    for fi in fl:
        fam = kb['families'][fi]
        product = ix.fam_types[fi]
        for t, kind, sids in fam['parts']:
            real = {kb['steps'][s][0] for s in sids}
            c = ix.consensus(t, kind, product, skip=fi, product_kind=ix.fam_kind[fi])
            if not c: res['none'][0] += 1; continue
            pred = {kb['steps'][x['step']][0] for x in c['steps'] if x['share'] >= c['cut']}
            r = res[level(c)]; r[0] += 1
            r[1] += len(pred & real) / len(pred) if pred else 0
            r[2] += len(pred & real) / len(real) if real else 1
            r[3] += pred == real
    out = {lv: dict(parts=n, precision=round(p / n, 3) if n else None, recall=round(rc / n, 3) if n else None,
                    all_steps_right=round(e / n, 3) if n else None) for lv, (n, p, rc, e) in res.items()}
    out['families_tested'] = len(fl)
    log(f'accuracy (family left out): {out}')
    return out


if __name__ == '__main__':
    if len(sys.argv) < 4 or sys.argv[1] != 'build':
        sys.exit('python -m ladder.routing_kb build <out.json> <routing export> [<routing export> ...]')
    kb = build(sys.argv[3:])
    s = json.dumps(kb, separators=(',', ':'))
    open(sys.argv[2], 'w', encoding='utf-8').write(s)
    print(f"{sys.argv[2]}: {len(s) / 1e6:.2f} MB, {len(kb['types'])} component types, {kb['built_from']}")


# ---------------------------------------------------------------- the export: A4 landscape, by assembly (owner, 30 Dec 2026)
DEPT_COLOR = {'Prep A': '#8a6d3b', 'Veneer': '#b07d2b', 'Prep B': '#a38a55', 'Proses': '#4a6fa5', 'Sanding': '#6b8f71', 'Assembly': '#7a5c99',
              'Final sanding': '#5d8169', 'Finishing': '#c0504d', 'Packing': '#6b6b6b'}
LEVEL_COLOR = {'high': '#2f6b45', 'medium': '#8a6417', 'low': '#9b3b30', 'none': '#777777'}


def groups(rows):
    """[(assembly name, its own row or None, [part rows])] in the costing's order; parts with no assembly last ('Loose parts')"""
    order, by = [], {}
    for r in rows:
        g = r.get('asm') or ('' if r.get('role') != 'assembly' else r['name'])
        if g not in by: by[g] = [None, []]; order.append(g)
        if r.get('role') == 'assembly' and r['name'] == g: by[g][0] = r
        else: by[g][1].append(r)
    order = [g for g in order if g] + ([''] if '' in by else [])
    return [(g or 'Loose parts', by[g][0], by[g][1]) for g in order]


def _wrap(t, n, most=3):
    ws, lines, cur = str(t or '').replace('/', '/ ').split(), [], ''
    for w in ws:
        if len(cur) + len(w) + (1 if cur else 0) > n and cur: lines.append(cur); cur = w
        else: cur = f'{cur} {w}'.strip()
    if cur: lines.append(cur)
    lines = [ln.replace('/ ', '/') for ln in lines]
    return lines if len(lines) <= most else lines[:most - 1] + [lines[most - 1][:n - 1] + '…']


def _fit(ax, txt, width_in, size):
    """shrink a label until it fits its slot (a step name never runs into the next one: owner, 30 Dec 2026)"""
    r = ax.figure.canvas.get_renderer()
    while size > 3.6:
        w = txt.get_window_extent(renderer=r).width / ax.figure.dpi
        if w <= width_in: break
        size -= 0.3; txt.set_fontsize(size)


def write_pdf(rows, knowledge, product, path, per_line=7):
    """the routes as a landscape PDF a person can print: per assembly, one row per part with its workcenters as milestones"""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_pdf import PdfPages
    W, H, M = 11.69, 8.27, 0.45                     # A4 landscape, inches
    left, step_w = 3.0, (W - 3.0 - M) / per_line
    acc = (knowledge or {}).get('accuracy') or {}
    pct = lambda v: '-' if v is None else f'{round(v * 100)}%'
    pages, fig, y = [], None, 0

    def new_page():
        nonlocal fig, y
        fig = plt.figure(figsize=(W, H)); pages.append(fig)
        ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis('off'); fig._ax = ax
        ax.text(M, H - M, f'Work centers per part · {product or ""}', fontsize=13, fontweight='bold', va='top')
        k = knowledge or {}
        import textwrap
        intro = (f"From the routing knowledge base ({k.get('families', '?')} products, SAP 2024-2025): each part takes the workcenters most of "
                 f"the most alike products use; the % under a step is the share of them that use it. Accuracy measured on products left out: "
                 + ', '.join(f"{lv} {pct((acc.get(lv) or {}).get('precision'))} of steps right" for lv in ('high', 'medium', 'low')) + '. No run or setup times.')
        ax.text(M, H - M - 0.28, '\n'.join(textwrap.wrap(intro, 190)), fontsize=6.5, va='top', color='#555555')
        x = M
        for d, c in DEPT_COLOR.items():
            ax.add_patch(plt.Circle((x + 0.05, H - M - 0.6), 0.045, color=c)); ax.text(x + 0.13, H - M - 0.6, d, fontsize=6.5, va='center', color='#444444')
            x += 0.32 + 0.065 * len(d)
        y = H - M - 0.85

    def need(h):
        if fig is None or y - h < M + 0.25: new_page()

    def part_row(r):
        nonlocal y
        steps = r.get('steps') or []
        lines = max(1, math.ceil(len(steps) / per_line))
        h = 0.78 * lines + 0.08
        need(h)
        ax = fig._ax
        top = y
        ax.text(M + 0.1, top - 0.08, str(r['name'])[:38], fontsize=8, fontweight='bold', va='top')
        sub = 'assembly' if r.get('role') == 'assembly' else f"×{r.get('qty') if r.get('qty') is not None else '?'} · {r.get('mat') or ''}"
        ax.text(M + 0.1, top - 0.26, f"{sub} · {len(steps)} workcenter{'s' if len(steps) != 1 else ''}", fontsize=6.5, va='top', color='#555555')
        lv = r.get('confidence') or 'none'
        a = (r.get('accuracy') or {}).get('precision')
        ax.text(M + 0.1, top - 0.42, f"{lv}" + (f" · {pct(a)} of steps right" if a is not None else ''), fontsize=6.5, va='top',
                color=LEVEL_COLOR.get(lv, '#777777'), fontweight='bold')
        if not steps:
            ax.text(left, top - 0.2, r.get('basis') or 'no route', fontsize=6.5, va='top', color='#777777')
        for i, s in enumerate(steps):
            row, col = divmod(i, per_line)
            cx, cy = left + (col + 0.5) * step_w, top - 0.13 - 0.78 * row
            if col > 0: ax.plot([cx - step_w, cx], [cy, cy], color='#d0d0d0', lw=1.2, zorder=1)
            ax.add_patch(plt.Circle((cx, cy), 0.075, color=DEPT_COLOR.get(s.get('dept'), '#999999'), alpha=0.45 + 0.55 * float(s.get('share') or 0), zorder=2))
            ax.text(cx, cy, str(i + 1), fontsize=5, ha='center', va='center', color='white', fontweight='bold', zorder=3)
            slot = step_w * 0.9
            name = _wrap(s.get('desc') or s.get('code'), 18)
            for j, ln in enumerate(name):
                _fit(ax, ax.text(cx, cy - 0.12 - 0.105 * j, ln, fontsize=6.2, ha='center', va='top', fontweight='bold'), slot, 6.2)
            yy = cy - 0.12 - 0.105 * len(name) - 0.02
            m = s.get('machine') if s.get('machine') not in (None, '', '?') else s.get('dept')
            _fit(ax, ax.text(cx, yy, str(m), fontsize=5.4, ha='center', va='top', color='#555555'), slot, 5.4)
            ax.text(cx, yy - 0.1, f"{pct(s.get('share'))} of alike products", fontsize=4.8, ha='center', va='top', color='#888888')
        ax.plot([M, W - M], [top - h + 0.04, top - h + 0.04], color='#eeeeee', lw=0.6)
        y = top - h

    for name, own, parts in groups(rows):
        need(0.3 + 0.7)
        ax = fig._ax
        ax.add_patch(plt.Rectangle((M, y - 0.26), W - 2 * M, 0.26, color='#eef1ec'))
        ax.text(M + 0.1, y - 0.13, f"{name}  ·  {len(parts)} part{'s' if len(parts) != 1 else ''}", fontsize=8.5, fontweight='bold', va='center', color='#2f4a3a')
        y -= 0.32
        for r in ([own] if own else []) + parts: part_row(r)
    if not pages: new_page()
    with PdfPages(path) as pdf:
        for n, f in enumerate(pages, 1):
            f._ax.text(W - M, M * 0.5, f'page {n} of {len(pages)}', fontsize=6, ha='right', color='#888888')
            pdf.savefig(f); plt.close(f)
    return path
