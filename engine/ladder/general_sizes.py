"""R&D's general costing conventions applied in code to an AI draft (D-52, 17 Dec 2026).

The AI reads the drawing AS DRAWN (net sizes, only the parts that are drawn). R&D costs what the factory cuts and ships,
which differs from the drawing in a few ways that hold for every buyer (rulebook Tier 1). This step adds only those, so the
costing can later be compared against R&D's own sheet without the engine having copied R&D's habits product by product
(owner, 17 Dec 2026: 'read the way it is drawn, then we can go against R&D using their own costing').

  S01  a board skin or panel is cut at its assembly's size + 10 on both sides. The assembly's size is the drawn box of the
       copy the skin belongs to (its parts' drawn boxes that touch); a panel alone in its assembly (a door, a back panel) takes
       its own drawn size + 10. The drawn (net) size stays in the part's drawn box (geo), so "R&D sizing off" undoes it.
       Only a panel on its assembly's outer face is a skin: one set inside the assembly (a dust panel) keeps its drawn size.
  S02  veneer = board + 20 (already in the rules ladder, B7). Here: the face veneer's SPECIES, from the drawing's notes
       (a note saying 'sungkai veneer' costs sungkai, not the form's default mahogany).
  S15  every costing has pallet skids: 2 long = carton L, short = carton W, 15 thick. A draft without skids gets them; their
       width and how many short skids are not general, so R&D is asked to confirm.

Nothing here runs on a person's parts file. With R&D sizing off only the veneer species (read from the notes) applies."""
import json, math, os, re

from . import finish as FIN

HERE = os.path.dirname(os.path.abspath(__file__))
GENERAL = os.path.join(HERE, '..', 'standards', 'general_standard.json')
BOARDS = ('m', 'p')                       # MDF, particle board: the boards R&D skins and veneers
PANEL_WORDS = ('skin', 'panel', 'door', 'pintu', 'drawer_face', 'face')
CORE_WORDS = ('core', 'frame', 'penebal', 'strip', 'rail', 'stile', 'lis', 'klos')
FACE_MM = 0.5                             # a skin's outer face IS its assembly's face (drawn to the same line)


def _std():
    return json.load(open(GENERAL)).get('general_sizes', {})


def _is_panel(p):
    r, n = str(p.get('role') or '').lower(), str(p.get('name') or '').lower()
    return p.get('mat') in BOARDS and any(w in r or w in n for w in PANEL_WORDS) and not any(w in r for w in CORE_WORDS)


def _touch(a, b):
    return all(a[2 * k] <= b[2 * k + 1] + FIN.TOUCH and b[2 * k] <= a[2 * k + 1] + FIN.TOUCH for k in range(3))


def panel_sizes(bom):
    """S01. Returns the changes [dict(id, name, was, now, basis)]."""
    spare = float(_std().get('panel_spare_mm', 10))
    parts = [p for p in bom['parts'] if p.get('role') != 'assembly']
    out = []
    for p in parts:
        if not _is_panel(p) or not p.get('geo') or not all(isinstance(p.get(k), (int, float)) for k in ('T', 'W', 'L')): continue
        g = p['geo'][0]
        mates = [q for q in parts if q is not p and q.get('asm') and q.get('asm') == p.get('asm') and q.get('geo')]
        # the copy of the assembly this panel belongs to: every drawn box of its assembly that touches it, then what touches those
        box, grew = list(g), True
        while grew:
            grew = False
            for q in mates:
                for b in q['geo']:
                    if len(b) == 6 and _touch(b, box) and any(b[2 * k] < box[2 * k] or b[2 * k + 1] > box[2 * k + 1] for k in range(3)):
                        box = [min(box[0], b[0]), max(box[1], b[1]), min(box[2], b[2]), max(box[3], b[3]), min(box[4], b[4]), max(box[5], b[5])]
                        grew = True
        # the panel's two face directions (not its thickness): the assembly is measured along those only, so a drawer face
        # takes the drawer's width and height, never its depth
        thin = min(range(3), key=lambda k: g[2 * k + 1] - g[2 * k])
        # a skin covers its assembly: it lies on one of the assembly's outer faces. A panel set INSIDE its assembly (a dust
        # panel in the base frame's rebate, a bottom in a groove) is cut at its own drawn size, not at the frame's
        # (run 45, 17 Dec 2026: a chest's dust panel inside the base frame was costed at the whole frame's size + 10)
        if not (g[2 * thin] <= box[2 * thin] + FACE_MM or g[2 * thin + 1] >= box[2 * thin + 1] - FACE_MM): continue
        face = [k for k in range(3) if k != thin]
        own = sorted(g[2 * k + 1] - g[2 * k] for k in face)
        ext = sorted(box[2 * k + 1] - box[2 * k] for k in face)
        if ext[0] < own[0] - 0.5 or ext[1] < own[1] - 0.5: continue          # not an envelope: leave it
        basis = 'assembly' if any(abs(a - b) > 0.5 for a, b in zip(ext, own)) else 'own drawn size'
        small, big = sorted(('W', 'L'), key=lambda k: p[k])
        now = {small: round(ext[0] + spare, 1), big: round(ext[1] + spare, 1)}
        was = {k: p[k] for k in ('W', 'L')}
        if all(abs(now[k] - was[k]) < 0.05 for k in now): continue
        p.update(now)
        out.append(dict(id=p['id'], name=p.get('name'), was=was, now=now, basis=basis))
    return out


def veneer_species(bom, facts_text=''):
    """S02 species: the face veneer code from the species the notes name next to 'veneer'. Returns a change or None."""
    text = ' '.join([str(bom.get('material_note') or ''), facts_text]).lower()
    if 'veneer' not in text and 'venir' not in text: return None
    # only species whose row in the form's Matrix Price is unambiguous (one 0.6 mm face grade); others are asked, not guessed
    codes = {'sungkai': 56, 'mahony': 9, 'mahogany': 9, 'mahoni': 9}
    near = []
    for name, code in codes.items():
        for m in re.finditer(re.escape(name), text):
            window = text[max(0, m.start() - 40): m.end() + 40]
            if 'veneer' in window or 'venir' in window: near.append((m.start(), name, code))
    if not near: return None
    pos, name, code = min(near)                   # the first species named next to 'veneer'
    vc = bom.setdefault('veneer_codes', {'face': 9, 'back': 31, 'edge': 9})
    if vc.get('face') == code: return None
    was = vc.get('face'); vc['face'] = code; vc['edge'] = code
    return dict(was=was, now=code, species=name)


def pallet(bom):
    """S15: skids when the draft has none. Returns (added parts, question) or ([], None)."""
    if any(str(p.get('role') or '').startswith('skid') for p in bom['parts']): return [], None
    c = bom.get('carton') or {}
    if not c.get('L') or not c.get('W'): return [], None
    sk = _std().get('skid', {})
    T, W, mat, spacing = sk.get('T', 15), sk.get('W', 100), sk.get('mat', 'm'), sk.get('short_spacing_mm', 400)
    n_short = max(2, math.ceil(c['L'] / spacing))
    used = {p['id'] for p in bom['parts']}
    nid = lambda: next(f'K{i}' for i in range(1, 99) if f'K{i}' not in used and not used.add(f'K{i}'))
    new = [dict(id=nid(), name='pallet skid panjang', role='skid_long', T=T, W=W, L=c['L'], qty=2, mat=mat, asm=None, visible=False, no_geo=True,
                src=dict(T='rule S15', W='rule S15v', L='carton L'), note='[code] rulebook S15: every costing ships on 2 long skids = carton L'),
           dict(id=nid(), name='pallet skid pendek', role='skid_short', T=T, W=W, L=c['W'], qty=n_short, mat=mat, asm=None, visible=False, no_geo=True,
                src=dict(T='rule S15', W='rule S15v', L='carton W'), note=f'[code] rulebook S15: short skids = carton W, one per {spacing} mm of carton L')]
    bom['parts'] += new
    q = (f"Pallet skids added by the general rule (S15): 2 long x {c['L']} and {n_short} short x {c['W']}, {T} x {W} board. "
         f"The width and the number of short skids differ by buyer: confirm them.")
    return new, q


def apply(bom, facts_text='', rnd_sizing=True):
    """On an AI draft. The veneer species is read from the drawing's notes, so it applies either way; the panel spare and the
    pallet are R&D's conventions, so only with R&D sizing on. Returns (log lines, questions)."""
    log, qs = [], []
    for ch in (panel_sizes(bom) if rnd_sizing else []):
        log.append(f"S01 {ch['name']}: {ch['was']['W']} x {ch['was']['L']} -> {ch['now'].get('W')} x {ch['now'].get('L')} ({ch['basis']} + spare)")
    v = veneer_species(bom, facts_text)
    if v: log.append(f"S02 face veneer: code {v['was']} -> {v['now']} ({v['species']}, named in the notes)")
    new, q = pallet(bom) if rnd_sizing else ([], None)
    if new: log.append(f"S15 pallet skids added: {', '.join(f'{p['qty']} x {p['name']}' for p in new)}"); qs.append(q)
    return log, qs


def lock_drawn(bom):
    """On an AI draft, a size the AI cited from the drawing (a measured piece, a dimension, a measurement or a text) and a
    quantity whose every copy is drawn are locked: a convention rule may then only FLAG what it would change (A16), as with
    R&D sizing off (17 Dec 2026: on a 4-drawer chest the nightstand drawer rules rewrote drawn drawer boxes that were
    closer to R&D, and cut 8 boards to 2). Returns how many fields were locked."""
    n = 0
    for p in bom['parts']:
        if p.get('role') == 'assembly': continue
        src = p.get('src') if isinstance(p.get('src'), dict) else {}
        if not isinstance(p.get("locked"), dict): p["locked"] = {}
        lk = p["locked"]
        for k in ('T', 'W', 'L'):
            v = str(src.get(k) or '').strip()
            if v and v.lower() != 'none' and not v.lower().startswith(('rule', 'carton')) and k not in lk:
                lk[k] = f'drawn ({v})'; n += 1
        try: q = int(round(float(p.get('qty') or 0)))
        except (TypeError, ValueError): q = 0
        if q and len(p.get('geo') or []) >= q and 'qty' not in lk:
            lk['qty'] = f'{q} copies drawn'; n += 1
        if not lk: p.pop('locked', None)
    return n
