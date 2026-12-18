"""Finishing for an AI draft (S1, 16 Dec 2026): the MBF costs finishing on each assembly heading's box, 2 x (T + W) x L x qty,
at the price of its code (column V) in the finishing system (Y16). An AI draft gave neither: NI2 run 31 had no code on any line
and every heading's size blank, so finishing cost 0 (R&D costs it on every product). The old drafter had the same gap until
drafter-8 (10 Dec 2026).

What this does, only where the draft left it out (a person's parts file, or a heading that already has a code and a size, is
never changed):
  - the heading's box: from the parts' drawn boxes (geo). The boxes of one assembly fall into separate clusters (the four legs,
    the two sides); when every cluster has the same size the heading gets that size and qty = the number of clusters.
    When they differ (a post and a foot under one heading) each part is finished on its own box instead (fin_member),
    the same way the MBF already finishes the members of an open frame;
  - the code: the AI's own code on the heading or its parts, else the general rulebook (F01 visible assemblies, F02 inner
    frames, F03 back) with the codes in engine_settings 'finishing';
  - the finishing system, when the draft names none: engine_settings 'finishing.system'.
Every default it used becomes a question for R&D."""
from . import settings as ST

TOUCH = 3.0          # mm: two drawn boxes this close belong to the same cluster (one copy of the assembly)
SAME = 2.0           # mm: two clusters this close in every size are the same copy
INNER = ('inner', 'dalam', 'runner', 'peluncur', 'kicker', 'dust', 'klos', 'cleat', 'block', 'support')
BACK = ('back', 'belakang')
BASE = ('base', 'dasar', 'bottom', 'dust')
PACK = ('packing', 'protect', 'pallet', 'skid', 'carton', 'karton')   # packing is not finished (D-67: the vanity's protect boards)


# the finishing systems the MBF form prices (rev 30-10-26, sheet Database E5:E12)
SYSTEMS = ('ME', 'NC Solid High', 'NC Solid Low', 'NC Stn 3-Stp High', 'NC Stn 3-Stp Low', 'NC Stn 4-Stp High', 'NC Stn 4-Stp Low', 'Solid lead content')


def _F():
    return {k: ST.get('finishing', k) for k in ('system', 'visible_code', 'inner_code', 'base_code')}


def _clusters(boxes):
    """group [x0, x1, y0, y1, z0, z1] boxes that touch into clusters -> list of envelopes"""
    groups = []
    for b in boxes:
        hit = [g for g in groups if any(all(b[2 * k] <= o[2 * k + 1] + TOUCH and o[2 * k] <= b[2 * k + 1] + TOUCH for k in range(3)) for o in g)]
        merged = [b] + [o for g in hit for o in g]
        groups = [g for g in groups if g not in hit] + [merged]
    return [[min(o[0] for o in g), max(o[1] for o in g), min(o[2] for o in g), max(o[3] for o in g), min(o[4] for o in g), max(o[5] for o in g)] for g in groups]


def _code_for(head, parts):
    """the code by the general rulebook when the AI gave none: back -> F02/F03, base / dust -> base code, inner frames -> F02,
    everything else visible -> F01"""
    F = _F()
    name = (str(head.get('name', '')) + ' ' + str(head.get('asm', ''))).lower()
    if any(w in name for w in BACK): return F['inner_code'], 'F02/F03 back'
    if any(w in name for w in BASE) and not any(p.get('visible') for p in parts): return F['base_code'], 'base'
    if parts and all(any(w in (str(p.get('role', '')) + ' ' + str(p.get('name', ''))).lower() for w in INNER) for p in parts):
        return F['inner_code'], 'F02 inner frame'
    return F['visible_code'], 'F01 visible assembly'


def assign(bom):
    """fill in the finishing an AI draft left out (see the module text). Returns the questions for R&D."""
    F = _F()
    questions, defaulted = [], []
    if bom.get('finishing_system') == 'none':        # no finishing on this costing (chosen on the Costing page): nothing to fill in
        return []
    if not bom.get('finishing_system'):
        bom['finishing_system'] = F['system']
        questions.append(f"No finishing system on the drawing: costed as '{F['system']}' (general default). R&D: confirm the buyer's system.")
    elif bom['finishing_system'] not in SYSTEMS:      # the form prices only its own systems: any other text breaks every
        said = bom['finishing_system']                # finishing line (#N/A) and the totals (17 Dec 2026: 'Low step finish ...')
        near = next((x for x in SYSTEMS if x.lower() == str(said).strip().lower()), None)
        bom['finishing_system'] = near or F['system']
        if not near:
            questions.append(f"The drawing's finish '{str(said)[:80]}' is not a finishing system of the MBF form ({', '.join(SYSTEMS)}): costed as "
                             f"'{F['system']}' (general default). R&D: which system is it?")
    parts = bom.get('parts', [])
    for head in [p for p in parts if p.get('role') == 'assembly']:
        key = head.get('asm') or head.get('name')
        kids = [p for p in parts if p.get('role') != 'assembly' and p.get('asm') == key and p.get('qty')]
        if not kids: continue
        if any(w in (str(head.get('name', '')) + ' ' + str(key)).lower() for w in PACK):
            head['fin'] = None
            head['note'] = ((head.get('note') or '') + ' | [finishing] packing: not finished')[:500]
            continue
        has_size = all(isinstance(head.get(k), (int, float)) and head.get(k) > 0 for k in ('T', 'W', 'L'))
        if head.get('fin') and has_size: continue                 # a person's file, or already complete
        code = head.get('fin') or next((p.get('fin') for p in kids if p.get('fin')), None)
        why = 'the AI'
        if not code:
            code, why = _code_for(head, kids)
            defaulted.append(f"{head.get('name')}: {code} ({why})")
        boxes = [g for p in kids for g in (p.get('geo') or []) if isinstance(g, (list, tuple)) and len(g) == 6]
        env = _clusters(boxes)
        sizes = [sorted(e[2 * k + 1] - e[2 * k] for k in range(3)) for e in env]
        if sizes and all(all(abs(a - b) <= SAME for a, b in zip(s, sizes[0])) for s in sizes):
            head['T'], head['W'], head['L'] = [round(x, 1) for x in sizes[0]]
            head['qty'] = len(sizes)
            head['fin'] = code
            head['note'] = ((head.get('note') or '') + f' | [finishing] box from the drawn parts ({len(sizes)} x), code {code} from {why}')[:500]
        elif sizes:                                                 # copies of different shapes: each member on its own box
            head['fin'] = None
            for p in kids:
                inner = not p.get('visible', True) or any(w in (str(p.get('role', '')) + ' ' + str(p.get('name', ''))).lower() for w in INNER)
                p['fin_member'] = p.get('fin') or (F['inner_code'] if inner else code)
            head['note'] = ((head.get('note') or '') + f' | [finishing] members of different shapes: each finished on its own box, code {code} from {why}')[:500]
        elif has_size:                                               # no drawn box, but the assembly's own size is given (a PDF assembly sheet)
            head['fin'] = code
            head['note'] = ((head.get('note') or '') + f' | [finishing] size from the assembly\'s own sheet, code {code} from {why}')[:500]
        else:                                                        # no drawn box at all: R&D must size the finishing
            head['fin'] = code
            questions.append(f"{head.get('name')}: no drawn box, so its finishing area is unknown (costed 0). R&D: give the assembly's size.")
    if defaulted:
        questions.append('Finishing codes set by the general rulebook (no code from the drawing or the AI): ' + '; '.join(defaulted) + '. R&D: confirm.')
    return questions


def unpriced_hardware(bom):
    """hardware lines without a price: listed as one question (they cost 0 until a hardware price list holds them)"""
    miss = [h[0] for h in bom.get('hardware') or [] if isinstance(h, (list, tuple)) and len(h) > 2 and h[2] in (None, 0, '')]
    return [f"{len(miss)} hardware lines have no price and cost 0: {', '.join(map(str, miss[:12]))}. Upload a hardware price list in Master data."] if miss else []
