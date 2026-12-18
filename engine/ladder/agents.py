"""Multi-agent run (decision D-20, owner's diagram of 9 Dec 2026): a DWG alone -> a drafted parts breakdown -> checked over the
drawing -> costed. Claude is asked only through ladder/gateway.py, and every answer is checked by code before it is used:

  step 1 extract    code (ladder/entities.py): texts, dimensions, drawn groups per sheet, one picture per sheet
  step 2 readers    one Claude reader per sheet, in parallel: facts from the notes; each fact must QUOTE a drawing text
                    (checked here: a quote that is not in that text is dropped and listed)
  step 3 planner    which group is which view + overall size + 10-15 key numbers; each number must equal a dimension
                    (0.5 mm) or a group's measured extent (1 mm), checked here; the views (origin, box) are computed here
  step 4 drafter    the full parts breakdown, using the engine's known parts files of OTHER products as the pattern
                    (never the product on this drawing: no copying of the answer)
  step 5 resolve    the breakdown is redrawn over the DWG (stages 1-4); for each drawn item no part explains, a resolver
                    proposes a part to add or change; the change is tried on a copy and KEPT only when the geometry check
                    improves and nothing new is unexplained, else UNDONE; at most llm.resolve_rounds rounds; the rest
                    become questions for a person
  step 6 cost       the normal stage 5 (rulebook, buyer table, price book, LibreOffice), in run_product

The result is a DRAFT: run_summary.json carries draft.by = 'claude' and the studio asks a person to accept it before the
parts file is used as the product's own (CLAUDE.md: Claude's proposals are accepted by a person)."""
import concurrent.futures as CF
import copy, hashlib, json, os, re

from . import entities as EN
from . import settings as ST
from . import gateway as G

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
STD = os.path.join(ROOT, 'standards')
AX = {'X': 0, 'Y': 1, 'Z': 2}
MAX_LINES_PER_VIEW = 2500
NEAR_MM = 150
RESOLVE_PER_ROUND = 12


def _norm(s):
    return re.sub(r'\s+', ' ', str(s or '')).strip().upper()


def _code(s):
    return re.sub(r'[^A-Z0-9]', '', str(s or '').upper())


def _sha(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, default=str).encode()).hexdigest()


def _status(statuses):
    if not statuses: return 'nothing to ask'
    if all(s in ('answered', 'cached') for s in statuses): return 'answered'
    return statuses[0] if len(set(statuses)) == 1 else 'partly answered'


# ------------------------------------------------------------------ step 2: readers
def check_quote(fact, texts):
    """A fact is kept only when its quote is found in the drawing text it names (spacing and case ignored)."""
    t = texts.get(fact.get('text_id'))
    q = _norm(fact.get('quote'))
    return bool(t) and len(q) >= 2 and q in _norm(t['text'])


def read_sheets(ent, pngs, gw, dwg_sha):
    texts = {t['id']: t for t in ent['texts']}
    jobs = []
    for s, png in zip(ent['sheets'], pngs):
        ids = set(s['groups'])
        on = [t for t in ent['texts'] if t.get('note') or not t.get('at') or EN._inside(t['at'], s['box'], 0.02 * max(s['box'][2] - s['box'][0], 1))]
        gs = [dict(id=g['id'], w=g['w'], h=g['h'], lines=g['lines']) for g in ent['groups'] if g['id'] in ids]
        q = (f"Sheet {s['id']}. Groups on it (id, width, height in mm, number of lines): {json.dumps(gs)}\n"
             'Texts (id | text):\n' + '\n'.join(f"{t['id']} | {t['text']}" for t in on) +
             '\nReturn the facts (each quoting one text exactly) and what each group shows.')
        with open(png, 'rb') as f: img = f.read()
        jobs.append((s['id'], q, img))

    def one(job):
        sid, q, img = job
        return sid, gw.ask('reader', q, key_inputs=dict(dwg=dwg_sha, sheet=sid), images=[('image/png', img)], stage='2 readers', drawing_content=True)
    with CF.ThreadPoolExecutor(max_workers=min(4, max(1, len(jobs)))) as ex:
        answers = list(ex.map(one, jobs))
    facts, dropped, guesses, notes = [], [], {}, []
    for sid, a in answers:
        if a.note: notes.append(f'{sid}: {a.note}')
        for f in (a.data or {}).get('facts', []):
            (facts if check_quote(f, texts) else dropped).append(dict(f, sheet=sid))
        for g in (a.data or {}).get('groups', []):
            guesses[g['id']] = g['shows']
    return dict(status=_status([a.status for _, a in answers]), facts=facts, dropped=dropped, groups=guesses, notes=notes)


# ------------------------------------------------------------------ step 3: planner
def check_number(value, kind, ref, ent):
    """True when a number equals the dimension it cites (0.5 mm) or the group extent it cites (1 mm). A dimension written as
    plain text counts too (exploded dimensions: a Rhino export or a PDF, 18 Dec 2026: the vanity's H 952 cited text T243
    '952' and was refused): the text's own number ('952', '952 mm', '37 1/2 [952]') must equal the value."""
    if not isinstance(value, (int, float)): return False
    if kind in ('dimension', 'text'):
        d = next((d for d in ent['dims'] if d['id'] == ref), None)
        if d: return abs(d['value'] - value) <= 0.5
        t = next((t for t in ent.get('texts') or [] if t.get('id') == ref), None)
        if t and t.get('at'):
            from .proof import _numbers
            return any(abs(n[2] - value) <= 0.5 for n in _numbers([t]))
        return False
    if kind == 'extent':
        m = re.fullmatch(r'(G\d+)\.(w|h)', str(ref or ''))
        g = m and next((g for g in ent['groups'] if g['id'] == m.group(1)), None)
        return bool(g) and abs(g[m.group(2)] - value) <= 1.0
    return False


def _edge_lines(ent_g, segs, coord, axis):
    """How much drawn length runs along coordinate `coord` (axis 0: vertical lines at x = coord; 1: horizontal at y = coord)."""
    tot = 0.0
    for i in ent_g['seg_idx']:
        a, b = segs[i]
        if axis == 0 and abs(a[0] - b[0]) < 0.5 and abs(a[0] - coord) <= 1.0: tot += abs(a[1] - b[1])
        if axis == 1 and abs(a[1] - b[1]) < 0.5 and abs(a[1] - coord) <= 1.0: tot += abs(a[0] - b[0])
    return tot


FRAME_GAIN = 2.0   # a product span inside the group wins over the edge pick when both its ends are drawn this much more
FRAME_EDGE = 0.5   # ... and each end carries drawn length of at least this share of the view's extent across


def _framed(g, segs, k, sg, want, lo, hi, pick):
    """The product inside a frame drawn round the view (a 4-door console, 17 Dec 2026: the front view's frame stood 112 mm
    left of the product, so every part was drawn off). Both ends of the product are drawn edges: the span of the product's
    size whose two ends carry the most drawn length (the shorter end counts) wins over the edge pick when it carries
    FRAME_GAIN times more. Returns the zero-corner coordinate."""
    run = {}                                             # drawn length along each coordinate (0.1 mm bins), lines across this axis
    for i in g['seg_idx']:
        a, b = segs[i]
        if abs(a[k] - b[k]) < 0.5:
            z = round((a[k] + b[k]) / 2, 1); run[z] = run.get(z, 0.0) + abs(a[1 - k] - b[1 - k])
    zs = sorted(run)
    import bisect
    def edge(z):                                         # as _edge_lines: lines within 1 mm of z
        return sum(run[zs[j]] for j in range(bisect.bisect_left(zs, z - 1.0), bisect.bisect_right(zs, z + 1.0)))
    other = want if sg > 0 else -want
    both = lambda z: min(edge(z), edge(z + other))
    cand = [z for z in zs if (lo - 0.5 <= z <= hi - want + 0.5 if sg > 0 else lo + want - 0.5 <= z <= hi + 0.5)]
    if not cand: return pick
    best = max(cand, key=both)
    across = (g['box'][3] - g['box'][1]) if k == 0 else (g['box'][2] - g['box'][0])
    # only a clear frame: the product's two ends are full drawn edges (at least half the view's extent across each), and FRAME_GAIN
    # times more than at the edge pick; a few millimetres of glide or a knob below the product never move the origin
    return best if both(best) >= FRAME_EDGE * across and both(best) > FRAME_GAIN * both(pick) + 1e-9 else pick


def make_views(plan_views, size, ent, segs):
    """views dict for the redraw (origin, box, axes, sign) from the planner's choice and the measured groups. The origin is the
    product's zero corner: the group edge on the product side, or, when the group is wider than the product (a knob, a
    detail), the end with the longer drawn edge (the carcass), never a protrusion."""
    views, problems = {}, []
    groups = {g['id']: g for g in ent['groups']}
    for pv in plan_views:
        g = groups.get(pv['group'])
        if not g or len(pv['axes']) != 2 or len(set(pv['axes'])) != 2 or len(pv['sign']) != 2:
            problems.append(f"view {pv.get('name')} on {pv.get('group')}: unknown group or bad axes"); continue
        x0, y0, x1, y1 = g['box']
        origin = []
        for k, (ax, sg) in enumerate(zip(pv['axes'], pv['sign'])):
            lo, hi = (x0, x1) if k == 0 else (y0, y1)
            want = size.get({'X': 'W', 'Y': 'D', 'Z': 'H'}[ax])
            near_end = lo if sg > 0 else hi
            if want and (hi - lo) > want + 2:          # the group is larger than the product along this axis
                far_end = hi - want if sg > 0 else lo + want
                if _edge_lines(g, segs, far_end, k) > _edge_lines(g, segs, near_end, k): near_end = far_end
                near_end = _framed(g, segs, k, sg, want, lo, hi, near_end)
            origin.append(round(near_end, 2))
        pad = 0.1 * max(g['w'], g['h'], 50)
        name = pv['name'] if pv['name'] not in views else f"{pv['name']}_{pv['group']}"
        v = dict(axes=list(pv['axes']), origin=origin, sign=[int(s) for s in pv['sign']], box=[round(x0 - pad, 1), round(y0 - pad, 1), round(x1 + pad, 1), round(y1 + pad, 1)], group=g['id'])
        if pv.get('zrange'): v['zrange'] = list(pv['zrange'])[:2]
        views[name] = v
    return views, problems


def plan(ent, read, pngs, gw, dwg_sha):
    gs = [{k: g[k] for k in ('id', 'w', 'h', 'lines', 'texts', 'dims', 'sheet')} for g in ent['groups']]
    q = ('Groups: ' + json.dumps(gs) + '\nDimensions (id, measured value, written text): ' +
         json.dumps([[d['id'], d['value'], d['text']] for d in ent['dims']]) +
         '\nTexts: ' + json.dumps([[t['id'], t['text'][:200]] for t in ent['texts'] if not t.get('note')][:400]) +
         '\nChecked facts: ' + json.dumps([{k: f[k] for k in ('kind', 'statement', 'value', 'text_id')} for f in read['facts']]) +
         '\nReaders say each group shows: ' + json.dumps(read['groups']) +
         '\nChoose the views, give W, D, H and the key numbers, each with its evidence.')
    imgs = []
    for p in pngs[:3]:
        with open(p, 'rb') as f: imgs.append(('image/png', f.read()))
    a = gw.ask('planner', q, key_inputs=dict(dwg=dwg_sha, facts=_sha(read['facts'])), images=imgs, stage='3 planner', drawing_content=True)
    if not a.ok:
        return dict(status=a.status, note=a.note, ok=False, questions=[f'planner: {a.note or a.status}'])
    d = a.data
    size, unchecked = {}, []
    for k in ('W', 'D', 'H'):
        e = d['size'][k]
        if check_number(e['value'], e['evidence'], e['ref'], ent): size[k] = e['value']
        else: unchecked.append(f"{k} = {e['value']} ({e['evidence']} {e['ref']}) does not match the drawing")
    keys = []
    for kn in d['key_numbers']:
        ok = check_number(kn['value'], kn['evidence'], kn['ref'], ent)
        keys.append(dict(kn, checked=ok))
        if not ok: unchecked.append(f"{kn['name']} = {kn['value']} ({kn['evidence']} {kn['ref']}) does not match the drawing")
    return dict(status=a.status, ok=len(size) == 3, product_type=d['product_type'], size=size, key_numbers=keys,
                plan_views=d['views'], unchecked=unchecked, questions=list(d['questions']) + unchecked)


# ------------------------------------------------------------------ step 4: drafter
def load_examples():
    with open(os.path.join(STD, 'drafter_examples.json'), encoding='utf-8') as f:
        return json.load(f)['examples']


def pick_examples(blob, product_type, buyer, only=None, n=2):
    """Known parts files to use as the pattern, never one whose product code appears on this drawing (blob = all its texts
    and the file name). only: codes to restrict to (trial variants)."""
    here = _code(blob)
    out = []
    for e in load_examples():
        if _code(e['code']) and _code(e['code']) in here: continue
        if only and e['code'] not in only: continue
        with open(os.path.join(ROOT, e['file']), encoding='utf-8') as f: b = json.load(f)
        e = dict(e, bom=b, geo=sum(1 for p in b['parts'] if p.get('geo')))
        e['rank'] = ((e['type'] == (product_type or '').lower()) * 4 + (bool(buyer) and e['buyer'] == buyer) * 2 + (e['geo'] > 0))
        out.append(e)
    out.sort(key=lambda e: -e['rank'])
    pick = out[:1]
    if pick and not pick[0]['geo']:
        g = next((e for e in out[1:] if e['geo']), None)
        if g: pick.append(g)
    elif len(out) > 1 and n > 1:
        pick.append(out[1])
    return pick[:n]


def compact_example(e):
    b = e['bom']
    keep = ('id', 'asm', 'name', 'role', 'T', 'W', 'L', 'qty', 'mat', 'fin', 'visible', 'evidence', 'geo', 'shape')
    parts = [{k: (p[k][:100] if k == 'note' else p[k]) for k in keep + ('note',) if k in p} for p in b['parts']]
    head = {k: b.get(k) for k in ('product', 'size', 'layout', 'carton', 'finishing', 'finishing_system', 'material_note')}
    head['hardware'] = b.get('hardware')
    return dict(code=e['code'], buyer=e['buyer'], type=e['type'], header=head, parts=parts)


def view_lines(ent, segs, views):
    """Every drawn axis-aligned line of each chosen view, in product coordinates, merged; text for the drafter."""
    groups = {g['id']: g for g in ent['groups']}
    out, truncated = [], []
    for vn, v in views.items():
        g = groups[v['group']]; a, c = v['axes']; ox, oy = v['origin']; sa, sc = v['sign']
        H, V = {}, {}
        for i in g['seg_idx']:
            p, q = segs[i]
            u0, u1 = sa * (p[0] - ox), sa * (q[0] - ox); w0, w1 = sc * (p[1] - oy), sc * (q[1] - oy)
            if abs(w0 - w1) < 0.3 and abs(u0 - u1) >= 2: H.setdefault(round(w0 * 2) / 2, []).append(sorted((round(u0 * 2) / 2, round(u1 * 2) / 2)))
            elif abs(u0 - u1) < 0.3 and abs(w0 - w1) >= 2: V.setdefault(round(u0 * 2) / 2, []).append(sorted((round(w0 * 2) / 2, round(w1 * 2) / 2)))
        rows = []
        for tag, dd, fixed, run in (('H', H, c, a), ('V', V, a, c)):
            for k in sorted(dd):
                iv = sorted(dd[k]); m = [list(iv[0])]
                for s, e in iv[1:]:
                    if s <= m[-1][1] + 0.5: m[-1][1] = max(m[-1][1], e)
                    else: m.append([s, e])
                rows += [f"{tag} {fixed.lower()}={k:g} {run.lower()}={s:g}..{e:g}" for s, e in m]
        if len(rows) > MAX_LINES_PER_VIEW: truncated.append(f'{vn}: {len(rows)} lines, first {MAX_LINES_PER_VIEW} sent')
        zr = f", height band {v['zrange']}" if v.get('zrange') else ''
        out.append(f"VIEW {vn} (axes {a} across, {c} up{zr}):\n" + '\n'.join(rows[:MAX_LINES_PER_VIEW]))
    return '\n\n'.join(out), truncated


def _fix_geo(geo):
    ok = []
    for b in geo or []:
        if isinstance(b, list) and len(b) == 6 and all(isinstance(x, (int, float)) for x in b):
            ok.append([min(b[0], b[1]), max(b[0], b[1]), min(b[2], b[3]), max(b[2], b[3]), min(b[4], b[5]), max(b[4], b[5])])
    return ok


def clean_part(p, used_ids):
    p = {k: v for k, v in p.items() if v is not None}
    p['asm'] = p.get('asm') or ''; p.setdefault('evidence', 'P'); p.setdefault('note', ''); p.setdefault('visible', None)   # optional in the answer: None = not said (rule B4 then keeps the AI's material, 16 Dec 2026)
    p['geo'] = _fix_geo(p.get('geo'))
    if not p['geo']: p.pop('geo')
    if p.get('role') == 'assembly': p['mat'] = 'asm'; p.pop('geo', None)
    elif not p.get('geo'): p['no_geo'] = True
    for k in ('T', 'W', 'L'):
        if isinstance(p.get(k), float) and p[k].is_integer(): p[k] = int(p[k])
    p['qty'] = int(round(p.get('qty') or 0))
    pid = str(p.get('id') or 'C')
    while pid in used_ids: pid = pid + 'x'
    p['id'] = pid; used_ids.add(pid)
    return p


def draft_bom(d, pl, examples, J, inv):
    """The engine's parts-file shape from the drafter's answer, the checked plan and the pattern product's house settings."""
    # the one general costing standard (owner, 16 Dec 2026), not the pattern product's buyer habits
    head = json.load(open(os.path.join(STD, 'general_standard.json'), encoding='utf-8'))
    used = set()
    parts = [clean_part(p, used) for p in d['parts']]
    must = {n['id'] for n in (inv or {}).get('must_read') or []}
    acks = {a['id']: '[Claude draft] ' + a['text'] for a in d['notes_ack'] if a['id'] in must}
    layout = {k: v for k, v in d['layout'].items() if v is not None}
    layout['drawers'] = [{k: v for k, v in x.items() if v is not None} for x in d['layout']['drawers']]
    for k in pl['key_numbers']:                       # a checked key number from the planner wins over the drafter's
        if k.get('checked') and k['name'] in layout and k['name'] != 'drawers': layout[k['name']] = k['value']
    layout['source'] = 'Claude draft (D-20)'
    return dict(product=J.get('name') or 'drafted product', source_pass='Claude draft (multi-agent run, D-20): a proposal until a person accepts it',
                size=dict(pl['size']), carton=dict(d['carton']), layout=layout,
                spec_boards=head.get('spec_boards', []), veneer=[], veneer_codes=head.get('veneer_codes', {'face': 9, 'back': 31, 'edge': 9}),
                hw_block=head.get('hw_block', 'hardware'), price_factors=head.get('price_factors'), packing=copy.deepcopy(head.get('packing') or {'styro_factor': 0.4, 'middle': 8, 'vboard': None}),
                hardware=[[h['name'], int(round(h['qty'])), None, h['source']] for h in d['hardware']],
                finishing=d['finishing'], finishing_system=d['finishing_system'], material_note=d['material_note'],
                buyer=J.get('buyer') or None, series=head.get('series'), notes_ack=acks, parts=parts,
                drafted_from=dict(patterns=[e['code'] for e in examples]))


def role_names(examples):
    """Role names the rulebook sizes parts by: those of the known products given as patterns, plus the veneer table's."""
    from .checks import VENEER_RULE
    return sorted({p['role'] for e in examples for p in e['bom'].get('parts', []) if p.get('role') and p['role'] != 'assembly'} | set(VENEER_RULE))


def as_drawn():
    """llm.draft_mode (owner, 11 Dec 2026): the AI writes the parts exactly as drawn; R&D's rules are code, afterwards"""
    return ST.get('llm', 'draft_mode') == 'as_drawn'


def draft(ent, segs, views, pl, read, examples, gw, dwg_sha, J, inv):
    lines, truncated = view_lines(ent, segs, views)
    must = [f"{n['id']}: {n['text'][:2000]}" for n in (inv or {}).get('must_read') or []]
    q = ('PATTERNS (parts files the engine holds for other products):\n' + json.dumps([compact_example(e) for e in examples], separators=(',', ':')) +
         f"\n\nTHIS PRODUCT: type {pl['product_type']}, buyer {J.get('buyer') or 'unknown'}, size {json.dumps(pl['size'])}" +
         '\nChecked key numbers: ' + json.dumps([{k: x[k] for k in ('name', 'value', 'why')} for x in pl['key_numbers'] if x.get('checked')]) +
         '\nChecked facts: ' + json.dumps([{k: f[k] for k in ('kind', 'statement', 'value', 'text_id')} for f in read['facts']]) +
         '\nNotes to acknowledge:\n' + '\n'.join(must) +
         '\n\nROLE NAMES (the rulebook finds and sizes parts by role: the drawer box, the top core, klos and more; use one of '
         'these for every part it describes, a new role only for a part none of them describes): ' + ', '.join(role_names(examples)) +
         '\n\nDRAWN LINES (product coordinates, mm):\n' + lines +
         '\n\nDraft the full parts breakdown of THIS PRODUCT.')
    a = gw.ask('drafter', q, key_inputs=dict(dwg=dwg_sha, plan=_sha(pl), patterns=[e['code'] for e in examples]), stage='4 drafter', drawing_content=True,
               prompt_name='drafter_asdrawn' if as_drawn() else None)
    return a, truncated


# ------------------------------------------------------------------ step 5: geometry check + resolve loop
class Geometry:
    """Stages 1-4 of the engine on a parts breakdown (rulebook, redraw, reconcile, sections), to judge a draft or a change."""

    def __init__(self, views, segs, dwg_json, rules, std, inv, res=(), cres=()):
        from . import conventions as CV
        self.views, self.segs, self.rules, self.std, self.inv = views, segs, rules, std, inv
        self.res, self.cres = list(res), list(cres)
        self.conv = CV.read(dwg_json, segs, views) if dwg_json else None

    def check(self, bom):
        from . import ladder as LAD, reconcile as RC, hardware_detect as HD, conventions as CV, exceptions as EX
        from .checks import Finding
        from .checks import DRAFT_RUNGS                  # the draft is checked as drawn: no product- or buyer-learnt rule first
        r = LAD.run(copy.deepcopy(bom), self.rules, self.std, self.inv, rungs=[0, 1, 2], table=DRAFT_RUNGS)
        if r['stopped']:
            return dict(n=10 ** 6, keys=set(), items=[], stopped=r['stopped'], bom=r['bom'])
        b = r['bom']
        rec = RC.run(b, self.views, self.segs)
        hw = HD.classify(HD.detect(self.segs, self.views), b, self.views)
        clo = RC.closure(rec, self.views, b, hw, self.res)
        f6, rows6 = (CV.check(self.conv, b, self.views, Finding, res=self.cres) if self.conv else ([], []))
        items = EX.items(clo, rows6)
        keys = {self.key(it) for it in items}
        return dict(n=len(items), keys=keys, items=items, stopped=None, bom=b, explained={k: v['explained'] for k, v in rec['views'].items()})

    @staticmethod
    def key(it):
        at = {k: ([round(x / 10) for x in v] if isinstance(v, (list, tuple)) else round(v / 10)) for k, v in it['at'].items()}
        return json.dumps([it['kind'], it['view'], at], sort_keys=True)


def _centre(it):
    return {k: (sum(v) / 2 if isinstance(v, (list, tuple)) else v) for k, v in it['at'].items()}


def _near(it, bom, segs, views, ent):
    v = views[it['view']]; a, c = v['axes']; ctr = _centre(it)
    lines = [ln for ln in view_lines(ent, segs, {it['view']: v})[0].split('\n')[1:] if _line_near(ln, a, c, ctr)][:200]
    ia, ic = AX[a], AX[c]
    parts = []
    for p in bom['parts']:
        for b in p.get('geo') or []:
            if b[2 * ia] - NEAR_MM <= ctr[a] <= b[2 * ia + 1] + NEAR_MM and b[2 * ic] - NEAR_MM <= ctr[c] <= b[2 * ic + 1] + NEAR_MM:
                parts.append({k: p.get(k) for k in ('id', 'name', 'role', 'T', 'W', 'L', 'qty', 'mat', 'geo')}); break
    return lines, parts[:25]


def _line_near(ln, a, c, ctr):
    m = re.match(r'([HV]) (\w)=(-?[\d.]+) (\w)=(-?[\d.]+)\.\.(-?[\d.]+)', ln)
    if not m: return False
    fixed_ax, fixed, run_ax, s, e = m.group(2).upper(), float(m.group(3)), m.group(4).upper(), float(m.group(5)), float(m.group(6))
    return abs(fixed - ctr[fixed_ax]) <= NEAR_MM and s - NEAR_MM <= ctr[run_ax] <= e + NEAR_MM


def apply_answer(bom, ans):
    """A copy of the breakdown with one resolver answer applied, or None when the answer is not a part change."""
    b = copy.deepcopy(bom)
    used = {p['id'] for p in b['parts']}
    if ans['action'] == 'add_part' and ans.get('part'):
        p = clean_part(dict(ans['part'], id='C' + str(ans['part'].get('id') or len(used))), used)
        p['evidence'] = 'G'; p['note'] = ('[Claude resolve] ' + (p.get('note') or ''))[:300]
        b['parts'].append(p); return b
    if ans['action'] == 'change_part' and ans.get('change'):
        ch = ans['change']; p = next((x for x in b['parts'] if x['id'] == ch['id']), None)
        if not p: return None
        for k in ('T', 'W', 'L', 'qty'):
            if ch.get(k) is not None: p[k] = ch[k]
        if ch.get('geo'):
            g = _fix_geo(ch['geo'])
            if g: p['geo'] = g; p.pop('no_geo', None)
        p['note'] = ((p.get('note') or '') + ' | [Claude resolve] ' + ans['reason'][:150])[:400]
        return b
    return None


def resolve(bom, geo, ent, segs, views, gw, dwg_sha, rounds):
    """The resolve loop: ask, try each change on a copy, keep it only when the geometry check improves."""
    from . import exceptions as EX
    g = geo.check(bom)
    log, questions, rounds_run = [], [], 0
    budget_note = None
    for rnd in range(rounds):
        if g['stopped'] or g['n'] == 0: break
        rounds_run += 1
        items = g['items'][:RESOLVE_PER_ROUND]
        asks = []
        for it in items:                                   # pictures first (matplotlib is not thread-safe), then ask in parallel
            lines, parts = _near(it, g['bom'], segs, views, ent)
            crop = EX.crop(it, views, segs, g['bom'])
            q = ('Item: ' + json.dumps({k: it.get(k) for k in ('kind', 'view', 'at', 'length', 'size')}) +
                 f"\nView axes: {views[it['view']]['axes']}\nDrawn lines near it:\n" + '\n'.join(lines) + '\nParts near it: ' + json.dumps(parts))
            asks.append((it, q, crop))

        def one(job):
            it, q, crop = job
            try:
                return it, gw.ask('resolver', q, key_inputs=dict(dwg=dwg_sha, parts=_sha(bom['parts']), item=Geometry.key(it)),
                                  images=[('image/png', crop)], stage=f'5 resolve round {rnd + 1}', drawing_content=True)
            except G.BudgetExceeded as e:                  # the cap stops the asking, not the costing: the rest goes to a person
                return it, e
        with CF.ThreadPoolExecutor(max_workers=4) as ex:
            answers = list(ex.map(one, asks))
        capped = next((a for _, a in answers if isinstance(a, G.BudgetExceeded)), None)
        changed = False
        for it, a in answers:
            if isinstance(a, G.BudgetExceeded):
                questions.append(dict(item=it, question=f'not asked: {a}')); continue
            if not a.ok:
                questions.append(dict(item=it, question=f'not answered ({a.status}): {a.note}')); continue
            ans = a.data
            cand = apply_answer(bom, ans)
            if cand is None:
                questions.append(dict(item=it, verdict=ans['action'], kind=ans.get('kind'), reason=ans['reason'], question=ans.get('question')))
                continue
            g2 = geo.check(cand)
            keep = not g2['stopped'] and g2['n'] < g['n'] and not (g2['keys'] - g['keys'])
            log.append(dict(round=rnd + 1, item=Geometry.key(it), action=ans['action'], reason=ans['reason'][:300],
                            part=(ans.get('part') or {}).get('name') or (ans.get('change') or {}).get('id'),
                            before=g['n'], after=g2['n'] if not g2['stopped'] else None, kept=keep,
                            why=('explains more lines, nothing new unexplained' if keep else
                                 g2['stopped'] or ('new unexplained lines' if (g2['keys'] - g['keys']) else 'did not explain more lines'))))
            if keep:
                bom, g, changed = cand, g2, True
        if capped is not None:
            budget_note = str(capped); break
        if not changed: break
    left = [Geometry.key(it) for it in g['items']]
    return bom, dict(rounds=rounds_run, kept=sum(1 for x in log if x['kept']), undone=sum(1 for x in log if not x['kept']),
                     unexplained_before=log[0]['before'] if log else g['n'], unexplained_after=g['n'], log=log,
                     questions=questions, left=left, stopped=g['stopped'], budget=budget_note)


def _compact(p):
    return {k: p.get(k) for k in ('id', 'asm', 'name', 'role', 'T', 'W', 'L', 'qty', 'mat', 'geo') if p.get(k) is not None}


def revise(bom, geo, ent, segs, views, gw, dwg_sha, rounds, g=None, patterns=()):
    """The owner's step 5-6 (D-28): ONE revision by the drafter over every item the redraw does not explain, instead of one resolver
    question per item. Each proposed change is still tried on a copy and kept only when the geometry check improves."""
    from . import exceptions as EX
    g = g or geo.check(bom)
    log, questions, rounds_run, budget_note = [], [], 0, None
    n_max, n_pics = int(ST.get('llm', 'revise_max_items')), int(ST.get('llm', 'revise_pictures'))
    from . import reconcile as RC
    # the part types the known products have and this draft does not (owner, 10 Dec 2026: the drafts kept missing the runner
    # block, the back ledge rail and the small klos); each must be checked against THIS drawing, and an added one is kept only
    # when drawn lines carry its outline
    def missing_roles(b):
        have = {p.get('role') for p in b['parts']}
        out = {}
        for e in patterns:
            for p in e['bom'].get('parts', []):
                r = p.get('role')
                if r and r != 'assembly' and r not in have: out.setdefault(r, set()).add(p['name'])
        return {r: sorted(n)[:3] for r, n in sorted(out.items())}
    min_support = ST.get('llm', 'checklist_min_support')
    for rnd in range(rounds):
        miss = missing_roles(bom) if rnd == 0 else {}
        if g['stopped'] or (g['n'] == 0 and not miss): break
        rounds_run += 1
        items = sorted(g['items'], key=lambda it: -(it.get('length') or 0))[:n_max]
        blocks, crops = [], []
        for i, it in enumerate(items):
            lines, parts = _near(it, g['bom'], segs, views, ent)
            blocks.append(dict(id=it['id'], kind=it['kind'], view=it['view'], view_axes=views[it['view']]['axes'], at=it.get('at'),
                               length=it.get('length'), size=it.get('size'), lines=lines[:60], parts_near=[p['id'] for p in parts]))
            if i < n_pics: crops.append(('image/png', EX.crop(it, views, segs, g['bom'])))
        check = ('\n\nCHECKLIST - part types the known products have and this draft does not (role: their names there). For each, look at the '
                 'drawn lines: if THIS drawing draws such a part, add it (item "role:<role>", sizes from the drawn lines, geo the drawn box); if '
                 'it does not, leave it out. An added part is kept only when drawn lines carry its outline:\n' + json.dumps(miss, separators=(',', ':'))) if miss else ''
        q = ('The draft (' + str(len(bom['parts'])) + ' parts):\n' + json.dumps([_compact(p) for p in bom['parts']], separators=(',', ':')) + check +
             '\n\nItems no part explains (' + str(len(g['items'])) + (f', the {len(items)} longest shown' if len(items) < len(g['items']) else '') + '):\n' +
             json.dumps(blocks, separators=(',', ':')))
        try:
            a = gw.ask('revision', q, prompt_name='revision_asdrawn' if as_drawn() else None,
                       key_inputs=dict(dwg=dwg_sha, parts=_sha(bom['parts']), items=sorted(Geometry.key(it) for it in items)),
                       images=crops, stage=f'5b revise round {rnd + 1}', drawing_content=True)
        except G.BudgetExceeded as e:          # the cap stops the asking, not the costing
            budget_note = str(e); questions += [dict(item=it, question=f'not asked: {e}') for it in items]; break
        if not a.ok:
            questions += [dict(item=it, question=f'not answered ({a.status}): {a.note}') for it in items]; break
        questions += [dict(item={}, question=x) for x in a.data.get('questions') or []]
        by_id = {it['id']: it for it in items}
        changed = False
        for ans in a.data['changes']:
            it = by_id.get(ans.get('item')) or {}
            cand = apply_answer(bom, ans)
            if cand is None:
                if ans['action'] in ('unsure',) or ans.get('question'):
                    questions.append(dict(item=it, verdict=ans['action'], kind=ans.get('kind'), reason=ans['reason'], question=ans.get('question')))
                log.append(dict(round=rnd + 1, item=ans.get('item'), action=ans['action'], reason=ans['reason'][:300], kept=False, why='no part change'))
                continue
            g2 = geo.check(cand)
            from_list = str(ans.get('item') or '').startswith('role:') and ans['action'] == 'add_part'
            if from_list:          # a checklist part explains no listed item: kept when drawn lines carry its outline and nothing new is unexplained
                new_id = next((p['id'] for p in cand['parts'] if p['id'] not in {q['id'] for q in bom['parts']}), None)
                sup = next((r['best'] for r in RC.run(g2['bom'], views, segs)['parts'] if r['id'] == new_id), 0) if not g2['stopped'] else 0
                keep = not g2['stopped'] and not (g2['keys'] - g['keys']) and sup >= min_support
                why = (f'drawn lines carry {round(100 * sup)} % of its outline' if keep else g2['stopped'] or
                       ('new unexplained lines' if (g2['keys'] - g['keys']) else f'only {round(100 * sup)} % of its outline is drawn'))
            else:
                keep = not g2['stopped'] and g2['n'] < g['n'] and not (g2['keys'] - g['keys'])
                why = ('explains more lines, nothing new unexplained' if keep else
                       g2['stopped'] or ('new unexplained lines' if (g2['keys'] - g['keys']) else 'did not explain more lines'))
            log.append(dict(round=rnd + 1, item=ans.get('item'), action=ans['action'], reason=ans['reason'][:300],
                            part=(ans.get('part') or {}).get('name') or (ans.get('change') or {}).get('id'),
                            before=g['n'], after=g2['n'] if not g2['stopped'] else None, kept=keep, why=why))
            if keep:
                bom, g, changed = cand, g2, True
        if not changed: break
    tried = [x for x in log if x.get('after') is not None or x['why'] != 'no part change']
    real = lambda n: None if n is None or n >= 10 ** 6 else n          # 10**6 means the check itself stopped: not a count
    return bom, dict(rounds=rounds_run, kept=sum(1 for x in log if x['kept']), undone=sum(1 for x in tried if not x['kept']),
                     unexplained_before=real(log[0]['before'] if log and 'before' in log[0] else g['n']), unexplained_after=real(g['n']), log=log,
                     questions=questions, left=[Geometry.key(it) for it in g['items']], stopped=g['stopped'], budget=budget_note)


# ------------------------------------------------------------------ the whole draft (steps 1-5)
def run(J, base, work, out, inv, segs, dwg_json, dwg_sha, gw, rules, std, log, views_given=None, res=(), cres=(), mark=None):
    """Steps 1-5. Returns dict(bom, views, stages, questions, draft, blocked). Raises gateway.BudgetExceeded at the cap."""
    if ST.get('llm', 'flow') == 'crew':                 # the multi-agent crew (D-44): code measures, tool-using agents build and inspect
        from .crew import team
        return team.run(J, base, work, out, inv, segs, dwg_json, dwg_sha, gw, rules, std, log, views_given=views_given, res=res, cres=cres, mark=mark)
    stages, questions = {}, []
    mark = mark or (lambda *a, **k: None)
    mark('1 extract')
    ent, pngs = EN.write(work, dwg_json, segs, inv)
    mark('1 extract', 'done', **ent['summary'])
    mark('2 readers (Claude)')
    stages['1 extract'] = ent['summary']
    rd = read_sheets(ent, pngs, gw, dwg_sha)
    json.dump(rd, open(os.path.join(out, 'facts.json'), 'w'), indent=1, default=str)
    stages['2 readers (Claude)'] = dict(status=rd['status'], facts=len(rd['facts']), dropped_unquoted=len(rd['dropped']), sheets=len(pngs))
    if rd['status'] not in ('answered', 'cached', 'partly answered'):
        return dict(stages=stages, questions=questions, blocked=f"readers: {'; '.join(rd['notes']) or rd['status']}", draft=None)
    mark('2 readers (Claude)', 'done', facts=len(rd['facts']))
    mark('3 planner (Claude)')
    pl = plan(ent, rd, pngs, gw, dwg_sha)
    stages['3 planner (Claude)'] = dict(status=pl['status'], checked=len([k for k in pl.get('key_numbers', []) if k.get('checked')]),
                                        unchecked=len(pl.get('unchecked', [])), size=pl.get('size'))
    questions += pl.get('questions', [])
    if not pl.get('ok'):
        json.dump(pl, open(os.path.join(out, 'plan.json'), 'w'), indent=1, default=str)
        return dict(stages=stages, questions=questions, draft=None,
                    blocked='planner: the overall size could not be tied to the drawing - ' + '; '.join(pl.get('unchecked') or [pl.get('note') or pl['status']])[:600])
    views, vprob = make_views(pl['plan_views'], pl['size'], ent, segs)
    if views_given: views = views_given                 # a person's views file wins over the planner's
    pl['views'] = views; pl['view_problems'] = vprob
    json.dump(pl, open(os.path.join(out, 'plan.json'), 'w'), indent=1, default=str)
    if not views:
        return dict(stages=stages, questions=questions + vprob, draft=None, blocked='planner: no usable view of the product')
    blob = ' '.join(t['text'] for t in ent['texts']) + ' ' + os.path.basename(str(J.get('dwg') or '')) + ' ' + str(J.get('name') or '')
    examples = pick_examples(blob, pl['product_type'], J.get('buyer'), only=J.get('drafter_examples'))
    mark('3 planner (Claude)', 'done')
    mark('4 drafter (Claude)')
    a, truncated = draft(ent, segs, views, pl, rd, examples, gw, dwg_sha, J, inv)
    stages['4 drafter (Claude)'] = dict(status=a.status, patterns=[e['code'] for e in examples], **({'note': '; '.join(truncated)} if truncated else {}))
    if not a.ok:
        return dict(stages=stages, questions=questions, draft=None, blocked=f'drafter: {a.note or a.status}')
    bom = draft_bom(a.data, pl, examples, J, inv)
    questions += a.data['questions']
    json.dump(bom, open(os.path.join(out, 'parts_draft.json'), 'w'), indent=1, default=str)
    stages['4 drafter (Claude)']['parts'] = len(bom['parts'])
    mark('4 drafter (Claude)', 'done', parts=len(bom['parts']))
    if ST.get('measure', 'on'):
        # step 4b (code, D-25): every drafted part onto the lines the drawing draws; sizes from the drawing, not the agent
        from . import measure as MS
        mark('4b measure (code)')
        bom, mrep = MS.measure(bom, views, segs)
        json.dump(mrep, open(os.path.join(out, 'measure.json'), 'w'), indent=1, default=str)
        json.dump(bom, open(os.path.join(out, 'parts_measured.json'), 'w'), indent=1, default=str)
        stages['4b measure (code)'] = dict(parts_moved=mrep['parts_moved'], faces_moved=mrep['faces_moved'], unsupported=len(mrep['unsupported']))
        mark('4b measure (code)', 'done', parts_moved=mrep['parts_moved'])
    if ST.get('register', 'on'):                         # views the planner placed a little off: fit them to the draft (code)
        from .reconcile import register_views
        views, reg = register_views(bom, views, segs)
        if reg: stages['4b register views (code)'] = dict(moved=reg)
    geo = Geometry(views, segs, dwg_json, rules, std, inv, res, cres)
    if ST.get('llm', 'flow') == 'revise':
        # the owner's flow (10 Dec 2026, D-28): redraw the draft and reconcile drawing with drawing (code), then ONE revision by the drafter
        mark('5a redraw and reconcile the draft (code)')
        g0 = geo.check(bom)
        stages['5a redraw and reconcile the draft (code)'] = (dict(stopped=str(g0['stopped'])[:200]) if g0['stopped']
                                                              else dict(unexplained=g0['n'], explained=g0.get('explained')))
        mark('5a redraw and reconcile the draft (code)', 'done', unexplained=g0['n'])
        mark('5b revise (drafter + geometry gate)')
        bom, rs = revise(bom, geo, ent, segs, views, gw, dwg_sha, int(ST.get('llm', 'revise_rounds')), g=g0, patterns=examples)
        step = '5b revise (drafter + geometry gate)'
    else:
        mark('5 resolve (Claude + geometry gate)')
        bom, rs = resolve(bom, geo, ent, segs, views, gw, dwg_sha, int(ST.get('llm', 'resolve_rounds')))
        step = '5 resolve (Claude + geometry gate)'
    json.dump(rs, open(os.path.join(out, 'resolve_log.json'), 'w'), indent=1, default=str)
    json.dump(bom, open(os.path.join(out, 'parts_resolved.json'), 'w'), indent=1, default=str)
    stages[step] = {k: rs[k] for k in ('rounds', 'kept', 'undone', 'unexplained_before', 'unexplained_after')}
    questions += [f"{q['item'].get('view')} {q['item'].get('at')}: {q.get('question') or q.get('reason') or q.get('verdict')}" if q.get('item') else (q.get('question') or '')
                  for q in rs['questions']]
    mark(step, 'done', kept=rs['kept'])
    log(f"draft: {len(bom['parts'])} parts from patterns {[e['code'] for e in examples]}; resolve kept {rs['kept']}, undid {rs['undone']}, "
        f"unexplained {rs['unexplained_before']} -> {rs['unexplained_after']}")
    return dict(bom=bom, views=views, stages=stages, questions=questions, blocked=None,
                draft=dict(by='claude', accepted=False, patterns=[e['code'] for e in examples], parts=len(bom['parts']),
                           unexplained_left=rs['unexplained_after'], resolve_kept=rs['kept'], resolve_undone=rs['undone'],
                           proposals=rs['questions']))
