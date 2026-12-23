"""Step 5c CHECK THE DRAFT (code, no AI; D-29): an AI draft goes into the MBF only with values the MBF can cost.

Live scenarios on 10 Dec 2026 showed two failures the AI can cause and nothing caught: a draft costed at 1,720 USD against R&D's 94
(a part far larger than the product, or a huge quantity), and drafts whose MBF came out as #VALUE! (a sheet board at a thickness
the price book does not stock, or a material code the MBF does not know). This step uses only the drawing's own overall size and
the price book, so it adds no product, buyer or R&D information:
  - material: M / MX (solid) or a sheet board the price book stocks (m MDF, p particle board, l LVL); common names are mapped
    (MDF -> m, PB -> p, LVL -> l); anything else is not costed and becomes a question;
  - thickness of a sheet board: snapped to the nearest thickness the price book stocks for that board when within
    draft_check.board_snap_mm, else the part is not costed; a veneered board snaps to the thickest stocked board at or under
    the drawn size (the drawing includes the veneer, the board is never thicker than drawn);
  - size: numbers above 0, none larger than the product's (or its carton's) largest size plus draft_check.size_margin_mm;
  - quantity: a whole number from 1 to draft_check.max_qty;
  - veneer sides: [face, backer], each 0, 1 or 2, else the role's standard (the rulebook's veneer rule);
  - S04 for every skin with long and cross strips: cross strip L = skin W - 2 x long strip W (Tier 1).
A part that fails is kept in the breakdown with qty 0 (so it is not costed) and a note, and the reason goes to R&D."""
import json, os, re
from . import settings as ST, woods as WD

TEMPLATE_BOOK = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'standards', 'price_books', 'april_2025.json')
ALIAS = {'mdf': 'm', 'pb': 'p', 'particle': 'p', 'particleboard': 'p', 'lvl': 'l', 'm': 'm', 'p': 'p', 'l': 'l', 'M': 'M', 'MX': 'MX',
         'solid': 'M', 'mahogany': 'M', 'mixwood': 'MX'}
FAMILY = {'MDF': 'm', 'PB': 'p', 'LVL': 'l'}


def stocked(price_book_path):
    """thicknesses the price book stocks per sheet board code, e.g. {'m': [3, 6, 9], 'p': [9, 12]}"""
    out = {}
    try:
        items = json.load(open(price_book_path, encoding='utf-8')).get('items') or {}
    except (OSError, ValueError, TypeError):
        return out
    for name, it in items.items():
        m = re.search(r'T=\s*([\d.]+)', name)
        fam = FAMILY.get(name.split()[0].upper()) if name.split() else None
        # only a board with a price: a 0 or empty price is 'No Price' in the form and breaks the row (run 40, 17 Dec 2026:
        # MDF 4 listed at 0, the side skins kept 4 mm, 67 cells #VALUE! up to the selling price)
        v = it.get('value') if isinstance(it, dict) else it
        if m and fam and isinstance(v, (int, float)) and v > 0: out.setdefault(fam, set()).add(float(m.group(1)))
    return {k: sorted(v) for k, v in out.items()}


def _veneered(p):
    """a board part that carries veneer: a skin, a drawer face or door, veneer sides set, or 'veneer' in its name"""
    from .checks import VENEER_RULE
    r, n = str(p.get('role') or ''), str(p.get('name') or '').lower()
    return bool(p.get('veneer')) or r in VENEER_RULE or r.endswith('_skin') or 'veneer' in n or 'vinir' in n


def _num(x):
    try:
        v = float(x)
        return v if v == v else None          # NaN
    except (TypeError, ValueError):
        return None


def check(bom, price_book_path, apply_rules=True):
    """Returns (checked copy of bom, report). See the module note."""
    import copy
    b = copy.deepcopy(bom)
    snap, margin, max_qty = ST.get('draft_check', 'board_snap_mm'), ST.get('draft_check', 'size_margin_mm'), int(ST.get('draft_check', 'max_qty'))
    st = stocked(price_book_path or TEMPLATE_BOOK)     # no price book on the product: the form prices from its template month
    for fam, ts in stocked(TEMPLATE_BOOK).items():    # a price list without boards of a kind (only an exchange rate, or only
        st.setdefault(fam, ts)                        # hardware: S2, 16 Dec 2026) keeps the form's own stocked thicknesses
    size = b.get('size') or {}
    carton = b.get('carton') or {}                  # packing parts (pallet skids) run under the carton, which is larger than the product
    biggest = max([_num(size.get(k)) or 0 for k in ('W', 'D', 'H')] + [_num(carton.get(k)) or 0 for k in ('L', 'W', 'H')] + [0])
    fixed, held, questions = [], [], []
    for p in b['parts']:
        if p.get('role') == 'assembly': continue
        why = []
        mat = p.get('mat')
        m0 = str(mat).strip()
        code = ALIAS.get(m0)
        if code is None and WD.is_solid(m0): code = m0.upper()        # any wood of the form, exact code (D-69): 'P' is pine, not PB
        if code is None: code = ALIAS.get(m0.lower())
        if code is None: code = WD.code_for(mat)                      # 'PINUS', 'solid pine'
        if code is None: why.append(f"material {mat!r} is not one the MBF can cost (a wood of the form, or m, p, l)")
        elif code != mat: fixed.append(dict(id=p['id'], name=p['name'], field='mat', was=mat, now=code)); p['mat'] = code
        v = p.get('veneer')                     # [face sides, backer sides], each 0, 1 or 2 (live 10 Dec: sizes written here gave 955 USD veneer)
        if v is not None and not (isinstance(v, (list, tuple)) and len(v) == 2 and all(_num(x) in (0, 1, 2) for x in v)):
            fixed.append(dict(id=p['id'], name=p['name'], field='veneer', was=v, now='rule default')); p.pop('veneer', None)
        if p.get('veneer_total') is not None:
            fixed.append(dict(id=p['id'], name=p['name'], field='veneer_total', was=p['veneer_total'], now='removed')); p.pop('veneer_total', None)
        dims = {k: _num(p.get(k)) for k in ('T', 'W', 'L')}
        if any(v is None or v <= 0 for v in dims.values()): why.append(f"size {p.get('T')} x {p.get('W')} x {p.get('L')} is not three numbers above 0")
        # a size larger than the product catches an AI misreading; a size read from an R&D sheet is the sheet's own (D-71, 23 Dec
        # 2026: the Serena pallet's 1715 mm frames were held once the product size, 1524, was read right)
        elif biggest and max(dims.values()) > biggest + margin and not p.get('pdf'):
            why.append(f"size {p['T']} x {p['W']} x {p['L']} is larger than the product and its carton ({biggest:g} mm)")
        q = _num(p.get('qty'))
        if q is None or q < 1 or q > max_qty or q != int(q): why.append(f"quantity {p.get('qty')!r} is not a whole number from 1 to {max_qty}")
        if not why and code in st and st[code]:
            t = dims['T']
            near = min(st[code], key=lambda x: abs(x - t))
            # a veneered board is drawn with its veneer on, so the board is never thicker than drawn: take the thickest
            # stocked board at or under the drawn size (run 45, 17 Dec 2026: a side skin drawn as board + veneer was costed
            # at the next board up, the nearest, instead of the board the drawing names)
            under = [x for x in st[code] if x <= t + 0.05]          # 0.05: rounding in the drawing only
            if _veneered(p) and under and t - max(under) <= snap: near = max(under)
            if abs(near - t) > 1e-6:
                if abs(near - t) <= snap:
                    fixed.append(dict(id=p['id'], name=p['name'], field='T', was=p['T'], now=near))
                    p.setdefault('T_drawn', p['T'])                   # the drawn thickness stays on the part (shown on screen)
                    p['T'] = int(near) if float(near).is_integer() else near
                else:
                    why.append(f"thickness {t:g} is not a {dict(m='MDF', p='particle board', l='LVL')[code]} thickness the price book stocks ({', '.join(f'{x:g}' for x in st[code])})")
        if why:
            held.append(dict(id=p['id'], name=p['name'], why='; '.join(why), qty=p.get('qty')))
            questions.append(f"{p['name']} ({p['id']}): not costed - {'; '.join(why)}. R&D: give the right value.")
            p['qty_drafted'] = p.get('qty'); p['qty'] = 0
            p['note'] = ((p.get('note') or '') + ' | [draft check] not costed: ' + '; '.join(why))[:500]
    # S04 (Tier 1, 'cross strips are net: L = skin W - 2 x long strip') for EVERY skin with long and cross strips, not only the top
    # (the engine's code applied it to the top only; live 10 Dec: drafted base cross strips 359 where the rule gives 352)
    skin_plus = ST.get('measure', 'skin_plus_mm')
    for asm in ({p.get('asm') for p in b['parts'] if p.get('asm')} if apply_rules else ()):   # R&D sizing rules switched off: sizes as drawn
        grp = [p for p in b['parts'] if p.get('asm') == asm and p.get('qty') and p.get('role') != 'assembly']
        skins = [p for p in grp if str(p.get('role', '')).endswith('_skin')]
        longs = [p for p in grp if str(p.get('role', '')).endswith('_core_long')]
        cross = [p for p in grp if str(p.get('role', '')).endswith('_core_cross')]
        if len(skins) != 1 or not longs or not cross: continue
        skin_w = sorted([_num(skins[0]['W']) or 0, _num(skins[0]['L']) or 0])[0]          # the skin's costing width (shorter side)
        lw = max(_num(x['W']) or 0 for x in longs)
        want = skin_w - 2 * lw
        for p in cross:
            if want > 0 and abs((_num(p['L']) or 0) - want) > 0.5:
                fixed.append(dict(id=p['id'], name=p['name'], field='L', was=p['L'], now=want, rule='S04'))
                p['L'] = int(want) if float(want).is_integer() else want
    # the form has four wood slots: a fifth wood cannot be priced (D-69), so its parts are asked, not costed at 0
    _, extra = WD.slots([p.get('mat') for p in b['parts'] if p.get('role') != 'assembly' and p.get('qty')])
    for p in b['parts']:
        if p.get('role') != 'assembly' and p.get('qty') and str(p.get('mat')).upper() in extra:
            w = f"wood {p['mat']} is a fifth wood: the MBF form prices four woods per product"
            held.append(dict(id=p['id'], name=p['name'], why=w, qty=p.get('qty')))
            questions.append(f"{p['name']} ({p['id']}): not costed - {w}. R&D: which wood should it be costed as?")
            p['qty_drafted'] = p.get('qty'); p['qty'] = 0
            p['note'] = ((p.get('note') or '') + ' | [draft check] not costed: ' + w)[:500]
    return b, dict(fixed=fixed, not_costed=held, questions=questions, stocked={k: v for k, v in st.items()})
