"""Checks for the pass ladder. Each check returns Findings; a FIX finding carries the exact change and is applied automatically,
FLAG needs a person (or the LLM reviser) to decide, BLOCK stops the ladder until it is resolved.
Rungs follow the user's order: 0 read everything, 1 parts, 2 material, 3 cost."""
from . import woods as WD
from . import settings as ST
from dataclasses import dataclass, field
import math, re


@dataclass
class Finding:
    code: str
    sev: str            # FIX / FLAG / BLOCK / PASS
    msg: str
    part: str = ''
    change: dict = field(default_factory=dict)   # {'T': new, ...} | {'_remove': True} | {'_add': part}
    rule: str = ''
    conf: str = 'High'


def lay(b):
    L = dict(b['layout'])
    L.setdefault('Hc', b['size']['H'] - L['top_T'] - L['feet_H'])
    return L


def parts(b, role=None):
    return [p for p in b['parts'] if p['role'] != 'assembly' and (role is None or p['role'] == role or (isinstance(role, tuple) and p['role'] in role))]


def setf(p, code, rule, conf='High', **kw):
    if code == 'A12' and p.get('evidence') in ('H', 'ML') and conf == 'High':
        conf = 'Medium'; rule = rule + ' (overrides a labelled / listed size - R&D did this on AW)'
    ch = {k: v for k, v in kw.items() if v is not None and (p.get(k) is None or (isinstance(v, (int, float)) and isinstance(p.get(k), (int, float)) and abs(p[k] - v) > 0.01) or (not isinstance(v, (int, float)) and p.get(k) != v))}
    if not ch: return []
    # A16: a size confirmed on the drawing by a label AND a geometry measurement is locked.
    # A convention rule may only FLAG it, never change it (NI2: dust 317 and back panel 183 were wrongly 'fixed').
    lk = {k: v for k, v in ch.items() if k in (p.get('locked') or {})}
    out = []
    if lk:
        out.append(Finding('A16', 'FLAG', f"{p['name']}: rule {code} wants {lk} but the drawing measures {{{', '.join(f'{k}: {p[k]}' for k in lk)}}} ({'; '.join(p['locked'][k] for k in lk)}) - kept the drawing size", p['id'], {}, rule, conf))
        ch = {k: v for k, v in ch.items() if k not in lk}
        if not ch: return out
    old = {k: p.get(k) for k in ch}
    return out + [Finding(code, 'FIX', f"{p['name']}: {old} -> {ch}", p['id'], ch, rule, conf)]


# ---------------- RUNG 0 - read everything
def r0_notes(b, ctx):
    inv = ctx.get('inventory')
    if not inv: return [Finding('A0', 'BLOCK', 'No DWG inventory: run ladder.inventory on the DWG first')]
    out = []
    # A person's parts file is stopped until every note and picture is acknowledged. An AI draft is a proposal a person accepts
    # (D-20): what it did not acknowledge becomes a question for R&D and the draft is still costed (live 10 Dec 2026: a real
    # drawing's embedded picture stopped the whole AI costing).
    draft = bool(b.get('drafted_from'))
    sev = 'FLAG' if draft else 'BLOCK'
    for n in inv['must_read']:
        if n['id'] not in b.get('notes_ack', {}):
            out.append(Finding('A0', sev, (f"R&D to check note {n['id']} (the AI draft did not use it): {n['text'][:90]!r}" if draft
                                           else f"Note {n['id']} not acknowledged: {n['text'][:90]!r}"), rule='A0 read every note'))
    for p in inv['pictures']:
        if p['id'] not in b.get('notes_ack', {}):
            out.append(Finding('A0', sev, (f"R&D to check embedded picture {p['id']}: the AI draft did not read it (it can carry hardware, finish or knob notes)" if draft
                                           else f"Embedded picture {p['id']} not read - pictures can carry notes (NI2: hardware, finish, knob)"), rule='A0 read every picture'))
    if not out: out.append(Finding('A0', 'PASS', f"{len(inv['must_read'])} must-read notes and {len(inv['pictures'])} pictures acknowledged"))
    return out


# ---------------- RUNG 1 - parts
def r1_layout(b, ctx):
    L = lay(b); out = []
    if L.get('source') != 'rnd':
        out.append(Finding('A11', 'FLAG', 'Sizes come from the DWG construction sheets. R&D may cost its own layout (back-test #2: drawer 427 vs 468). '
                           'Ask R&D for 5 numbers: carcass height, inner width, inner depth, drawer face W x H, drawer depth.', rule='N27'))
    for d in L.get('drawers', []):
        if d.get('box_W_confirm') and abs(d['box_W_confirm'] - (d['face_W'] - ctx['rules']['drawer_front_minus'])) > ST.get('checks', 'drawer_box_confirm_tol_mm'):
            out.append(Finding('A11', 'FLAG', f"Drawer box confirmation {d['box_W_confirm']} != face {d['face_W']} - 15. R&D builds the box from the face; confirm which is current.", rule='N19/N27'))
    return out


def r1_conventions(b, ctx):
    R, L, S = ctx['rules'], lay(b), ctx.get('std') or {}
    Hc, Win, Din = L.get('Hc'), L.get('W_in'), L.get('D_in')
    if not all(isinstance(x, (int, float)) for x in (Hc, Win, Din)):     # an AI draft written as drawn may not state them (D-44)
        return [Finding('A12', 'FLAG', 'Carcass height, inner width or inner depth not known: the one-size rules (N16, N17) were not applied. '
                        'Ask R&D for these numbers if R&D sizing is wanted.', rule='N16/N17')]
    plus, dplus = R['carcass_plus'], R['depth_members_use_inner_depth_plus']
    out = []
    for p in parts(b):
        r = p['role']
        if r in ('side_frame_v', 'front_stile', 'back_frame_v'):
            out += setf(p, 'A12', 'N16 one carcass height for verticals', L=Hc + plus)
        elif r == 'post':
            out += setf(p, 'A12', 'N16', L=Hc + plus)
        elif r in ('back_frame_h', 'front_rail_mid'):
            out += setf(p, 'A12', 'N17 one inner width', 'High' if r == 'back_frame_h' else 'Medium', L=Win)
        elif r == 'back_panel':
            out += setf(p, 'A12', 'N16/N17', W=Hc + plus, L=Win)
        elif r == 'dust_panel':
            out += setf(p, 'A12', 'N17 inner depth x inner width', W=Din + dplus, L=Win)
        elif r == 'runner_frame':
            out += setf(p, 'A12', 'depth members = inner depth + 10', 'Medium', L=Din + dplus)
        elif r == 'side_skin':
            out += setf(p, 'A12', 'side = one full skin per side (N16)', W=Din + dplus, L=Hc + plus, qty=2, T=6)
        elif r == 'side_frame_h':
            fw = p['W']
            out += setf(p, 'A12', 'side rails = inner depth - 2 x frame + 10', 'Medium', L=Din - 2 * fw + dplus)
    return out


def r1_counterweight(b, ctx):
    R, L = ctx['rules'], lay(b); out = []
    if not R['counterweight_full_back']: return out
    if not all(isinstance(L.get(k), (int, float)) for k in ('Hc', 'W_in')): return out     # not stated in an as-drawn AI draft (D-44)
    for p in parts(b, 'counterweight_cover'):
        out += setf(p, 'N15', 'counterweight = full back, 2 covers MDF 6', T=R['counterweight_cover_T'], W=L['Hc'] + R['carcass_plus'], L=L['W_in'], qty=R['counterweight_cover_qty'], mat='m')
    for p in parts(b, 'counterweight_frame'):
        out += setf(p, 'N15', 'counterweight frame MDF 21', T=R['counterweight_frame_T'], mat='m')
    return out


def r1_drawer(b, ctx):
    """v0.7: several drawer types per product. A drawer part carries dw = index into layout['drawers'] (default 0);
    each type is sized from its own face and quantities use that type's n. S11/S12/S13: a drawer wider than ~650
    gets 12 corner klos + 6 klos 150 + 2 centre supports (Tier 1, 6 buyers)."""
    R, L = dict(ctx['rules']), lay(b); out = []
    R.update((ctx.get('std') or {}).get('drawer_num', {}))     # buyer offsets (Tier 2 exact values) when a buyer table is given
    if not L.get('drawers'): return out
    wide_at = R.get('drawer_wide_W', 650)
    keepT = lambda p, t: None if p.get('evidence') == 'ML' else t      # a listed thickness (material list) is never overwritten by a rule
    label = L.get('drawer_from') == 'label'
    # drawers whose faces differ only by a few mm are one type (a chest's 4 faces 230.6 to 238.5 high: 17 Dec 2026, the
    # rule took the first as a type with n 1 and cut every drawer board's quantity to one drawer's)
    types = []
    for d in L['drawers']:
        t = next((t for t in types if abs(t['face_W'] - d['face_W']) <= 2 and abs(t['face_H'] - d['face_H']) <= R.get('drawer_same_type_mm', 10)), None)
        if t: t['n'] = t.get('n', 1) + d.get('n', 1)
        else: types.append(dict(d, n=d.get('n', 1)))
    tagged = any('dw' in p for p in b['parts'])
    if len(types) > 1 and not tagged:                # parts not tied to a drawer type: sizes per type cannot be told apart
        out.append(Finding('N19', 'FLAG', f"{len(types)} drawer types but no drawer part says which type it is: the drawer rules only flag (quantities and sizes kept)", rule='N19', conf='Medium'))
        return out
    L = dict(L, drawers=types)
    for k, d in enumerate(L['drawers']):
        n = d.get('n', 1) if len(L['drawers']) > 1 else sum(x.get('n', 1) for x in L['drawers'])
        mine = lambda role: [p for p in parts(b, role) if p.get('dw', 0) == k]
        fW, fH = d['face_W'], d['face_H']
        front = fW - R['drawer_front_minus']; hgt = fH - R['drawer_height_minus']
        side = d.get('box_depth') or (d['depth'] - R['drawer_side_minus_depth'])
        tag = f" [drawer type {k + 1}: face {fW} x {fH}, n {n}]" if len(L['drawers']) > 1 else ''
        if L.get('drawer_from') == 'label' and d.get('box_W_confirm'):
            out.append(Finding('N19', 'FLAG', f"Drawer box from the drawing labels {d['box_W_confirm']} x {d.get('box_H_confirm')} x {side}: the face rule gives {front} x {hgt}, which "
                               f"{'does not fit the slide clearance' if d.get('slide_clear') and front > d['slide_clear'] else 'differs'} - confirm with R&D{tag}", rule='N19/N27', conf='Medium'))
            front, hgt = d['box_W_confirm'], d.get('box_H_confirm') or hgt
        for p in mine('drawer_face'):
            if p.get('laminated'):
                out += setf(p, 'N20', 'laminated face layers + 10' + tag, W=fH + R['skin_plus'], L=p['L'])
            elif p.get('evidence') == 'ML':
                if p.get('face_net'):       # face board inside a solid profile frame: board = net board (drawn) + 10
                    out += setf(p, 'N20', 'drawer face board inside the profile frame: drawn board + 10' + tag, W=p['face_net'][1] + R['skin_plus'], L=p['face_net'][0] + R['skin_plus'], qty=n)
                else:
                    out += setf(p, 'N20', 'drawer face + 10 (listed board kept)' + tag, W=fH + R['skin_plus'], L=fW + R['skin_plus'], qty=n)
            else:
                out += setf(p, 'N20', 'drawer face = full 15 board + 10' + tag, T=R['drawer_face_T'], W=fH + R['skin_plus'], L=fW + R['skin_plus'], mat=R['hidden_core_board'], qty=n)
        for p in mine('drawer_front'):
            out += setf(p, 'N19', f"box front/back = face - {R['drawer_front_minus']}, height = face - {R['drawer_height_minus']}" + tag, T=keepT(p, 9), W=hgt, L=front, qty=2 * n, mat='l')
        for p in mine('drawer_side'):
            out += setf(p, 'N19', 'box sides run full box depth' + tag, T=keepT(p, 12), W=hgt, L=side, qty=2 * n, mat='l')
        for p in mine('drawer_bottom'):
            if not label:
                out += setf(p, 'N19', 'bottom = (side - 12) x (front - 12)' + tag, T=3, W=side - R['drawer_bottom_minus'], L=front - R['drawer_bottom_minus'], qty=n, mat='m')
        wide = fW > wide_at
        for p in mine('drawer_support'):
            out += setf(p, 'S13', f"support = side length, {2 if wide else 1} per drawer" + tag, L=side, qty=(2 if wide else 1) * n)
        for p in mine('drawer_klos'):
            out += setf(p, 'S11', f"{12 if wide else R['drawer_corner_klos_per_drawer']} corner klos per drawer" + tag, qty=(12 if wide else R['drawer_corner_klos_per_drawer']) * n)
        for p in mine('drawer_klos150'):
            out += setf(p, 'S12', f"{6 if wide else R['drawer_klos150_per_drawer']} klos 150 per drawer" + tag, qty=(6 if wide else R['drawer_klos150_per_drawer']) * n)
    if not parts(b, ('drawer_band_h', 'drawer_band_v', 'drawer_band', 'drawer_profile')):
        out.append(Finding('N20', 'FLAG', 'No applied band on the drawer face (R&D always costs one: Hollan MDF 3 x 80, AW solid 18 x 40)', rule='N20', conf='Medium'))
    return out


def r1_top(b, ctx):
    R, S = ctx['rules'], ctx.get('std') or {}; out = []
    W, D = b['size']['W'], b['size']['D']
    for p in parts(b, 'top_skin'):
        out += setf(p, 'N18', 'top skin MDF 6 + 10', T=R['top_skin_T'], W=D + R['skin_plus'], L=W + R['skin_plus'], mat='m')
    mw = S.get('member_W', {})
    longW = mw.get('top_core_long')
    core_need = lay(b)['top_T'] - R['top_skin_T'] - 1.2
    if abs(core_need - R['top_core_T'] * R['top_core_layers']) > ST.get('checks', 'top_core_tol_mm'):
        out.append(Finding('N18', 'FLAG', f"Top {lay(b)['top_T']} thick leaves {core_need:.1f} for the core: the 2 x 15 rule does not fit, the drawn / listed core is kept", rule='N18 thickness guard', conf='High'))
        return out
    for p in parts(b, 'top_core_long'):
        out += setf(p, 'N18', 'core strips 2 layers x 15, sheet board family', T=R['top_core_T'], L=W + R['skin_plus'], qty=2 * R['top_core_layers'], mat=R['hidden_core_board'], W=longW)
    for p in parts(b, 'top_core_cross'):
        lw = longW or max([q['W'] for q in parts(b, 'top_core_long')] or [100])
        ncross = mw.get('top_core_cross_n', 2)
        out += setf(p, 'N18', 'cross strips = skin depth - 2 x long strip', T=R['top_core_T'], L=D + R['skin_plus'] - 2 * lw, qty=ncross * R['top_core_layers'], mat=R['hidden_core_board'], W=mw.get('top_core_cross'))
    return out


def r1_klos(b, ctx):
    R = ctx['rules']; out = []; k = R['small_klos_section']
    for p in parts(b, 'klos_small'):
        out += setf(p, 'N22', 'small fixing klos 15 x 15', T=k, W=k)
    drawn = [p for p in parts(b, 'klos_small') if p.get('locked')]
    if not parts(b, 'klos350') and drawn:
        out.append(Finding('N22', 'FLAG', f"house rule 'klos 350 x {R['klos350_qty']}' NOT added: the drawing shows its own fixing klos ({', '.join(f"{p['W']} x {p['T']} x {p['L']} q{p['qty']}" for p in drawn)}) measured on geometry - adding both would double count", rule='A16 drawing beats house rule when measured'))
    elif not parts(b, 'klos350'):
        out.append(Finding('N22', 'FIX', 'add klos 350 x 4', change={'_add': dict(name='klos 350', role='klos350', T=15, W=15, L=350, qty=R['klos350_qty'], mat='MX', visible=False, evidence='R')}, rule='N22'))
    if not parts(b, 'corner_block') and lay(b).get('base_corner_blocks', True):
        out.append(Finding('N22', 'FIX', 'add 4 corner blocks at the base', change={'_add': dict(name='klos corner bunfeet', role='corner_block', T=30, W=50, L=100, qty=4, mat='MX', visible=False, evidence='R')}, rule='N22', conf='Medium'))
    return out


def r1_collection(b, ctx):
    S = ctx.get('std'); out = []
    if not S: return [Finding('STD', 'FLAG', 'No collection construction standard: member widths (stiles, rails, strips, skid, moldings) and blank allowances fall back to the drawing.', rule='ask R&D once per collection', conf='High')]
    mw = S.get('member_W', {})
    simple = {'front_stile': ('W', mw.get('front_stile')), 'front_rail_mid': ('W', mw.get('front_rail_mid')), 'side_frame_v': ('W', mw.get('side_frame')),
              'side_frame_h': ('W', mw.get('side_frame')), 'skid_long': ('W', mw.get('skid')), 'skid_short': ('W', mw.get('skid'))}
    for r, (f, v) in simple.items():
        if v:
            for p in parts(b, r): out += setf(p, 'STD', f'collection standard {r}', **{f: v})
    if mw.get('front_rail_top'):
        for p in parts(b, 'front_rail_top'): out += setf(p, 'STD', 'collection standard top rail', T=mw.get('front_rail_top_T'), W=mw['front_rail_top'])
    if mw.get('base_front'):
        for p in parts(b, 'base_front'): out += setf(p, 'STD', 'collection standard base rail', T=mw.get('base_front_T'), W=mw['base_front'])
    if mw.get('runner_holder'):
        T, W, L, q = mw['runner_holder']
        for p in parts(b, 'runner_holder'): out += setf(p, 'STD', 'collection runner holder', T=T, W=W, L=L, qty=q)
    if mw.get('corner_block'):
        T, W, L = mw['corner_block']
        for p in parts(b, 'corner_block'): out += setf(p, 'STD', 'collection corner block', T=T, W=W, L=L)
    if mw.get('drawer_band'):
        T, W = mw['drawer_band']
        for p in parts(b, ('drawer_band_h', 'drawer_band_v')): out += setf(p, 'STD', 'collection drawer band', T=T, W=W)
    if mw.get('molding'):
        T, W = mw['molding']; Lr = lay(b)
        nm = S.get('molding_wraps', {}).get('n_moldings', 2)
        for p in parts(b, 'molding_side'): out += setf(p, 'STD', 'side molding = inner depth + 10', T=T, W=W, L=Lr['D_in'] + 10)
    bl = S.get('blank', {})
    for p in parts(b, 'post'):
        if 'post' in bl and not p.get('_blank'):
            out += setf(p, 'A13', 'shaped solid at blank size', 'Low', T=p['T'] + bl['post']['T'], W=p['W'] + bl['post']['W'], _blank=True)
    for p in parts(b, 'foot'):
        if 'foot' in bl and not p.get('_blank'):
            r5 = bl['foot']['round_to']; up = lambda x: math.ceil(x / r5) * r5
            out += setf(p, 'A13', 'turned foot at blank size', 'Low', T=up(p['T']), W=up(p['W']), L=p['L'] + bl['foot']['L'], _blank=True)
    mwr = S.get('molding_wraps')
    if mwr and parts(b, 'post') and not parts(b, 'molding_wrap'):
        np_ = sum(p['qty'] for p in parts(b, 'post'))
        T, W = mw.get('molding', [10, 20])
        out.append(Finding('A14', 'FIX', 'add molding wraps round the posts', change={'_add': dict(name='tempelan profil tiang tegak depan', role='molding_wrap', T=T, W=W, L=mwr['L'],
                            qty=mwr['n_moldings'] * mwr['faces_per_post'] * np_, mat='M', visible=True, evidence='STD')}, rule='N24', conf='Low'))
    for r in S.get('no_parts', []):
        for p in parts(b, r):
            out.append(Finding('A15', 'FIX', f"remove {p['name']} - R&D builds this zone from panels / rails", p['id'], {'_remove': True}, 'N25', 'Low'))
    if S.get('side_runs_to_feet'):
        n_side = sum(p['qty'] for p in parts(b, 'molding_side'))
        ms = parts(b, 'molding_side')
        if n_side and S.get('molding_wraps'):
            out += setf(ms[0], 'STD', 'side moldings: one line, n moldings x 2 sides', qty=S['molding_wraps']['n_moldings'] * 2)
            for p in ms[1:]:
                out.append(Finding('A15', 'FIX', f"merge {p['name']} into {ms[0]['name']}", p['id'], {'_remove': True}, 'N24', 'Low'))
    return out


# ---------------- RUNG 2 - material
def r2_material(b, ctx):
    R = ctx['rules']; out = []
    for p in parts(b):
        if WD.is_solid(p['mat']) and p['role'] not in ('top_core_long', 'top_core_cross', 'top_core_cross_centre'):
            if p.get('visible') is None: continue        # not known (an AI draft that did not say): keep its material, do not call it
            want = R['visible_solid'] if p.get('visible') else R['hidden_solid']   # hidden (NI2 16 Dec 2026: legs went mixwood)
            out += setf(p, 'B4', 'visible solid = mahogany, hidden = mixwood', 'Medium', mat=want)
    core_need = lay(b)['top_T'] - R['top_skin_T'] - 1.2
    for p in (parts(b, ('top_core_long', 'top_core_cross', 'top_core_cross_centre')) if abs(core_need - R['top_core_T'] * R['top_core_layers']) <= ST.get('checks', 'top_core_tol_mm') else []):
        out += setf(p, 'B8', 'hidden core = R&D standard board, not the material-list solid frame (N26)', T=R['top_core_T'], mat=R['hidden_core_board'])
    used = sorted({f"{ {'m': 'MDF', 'p': 'PB', 'l': 'LVL'}.get(p['mat'], p['mat'])} {p['T']:g}" for p in parts(b) if p['mat'] in ('m', 'p', 'l')})
    spec = set(b.get('spec_boards', []))
    extra = [u for u in used if u not in spec and not u.startswith('MDF 21')]
    unused = [s for s in spec if s not in used]
    if extra: out.append(Finding('B1', 'FLAG', f'boards used but not in spec: {extra}', rule='B1', conf='Medium'))
    if unused: out.append(Finding('B1', 'FLAG', f'spec boards not used: {unused}', rule='B1', conf='Medium'))
    stock = set(R['stock_T'])
    for p in parts(b):
        if p['mat'] in ('m', 'p', 'l') and p['T'] not in stock:
            out.append(Finding('B3', 'FLAG', f"{p['name']}: board thickness {p['T']} not a stock thickness", p['id'], rule='B3', conf='Medium'))
    return out


# ---------------- RUNG 3 - cost structure (fields used by the MBF builder)
def r3_cost(b, ctx):
    R = ctx['rules']; out = []
    S = ctx.get('std') or {}
    if S.get('price_factors'):   # buyer table (Tier 2): price structure, hardware block and price list of THIS buyer
        return r3_cost_buyer(b, S)
    if b.get('hw_block') != R['hardware_block']:
        out.append(Finding('C9', 'FIX', f"hardware block {b.get('hw_block')} -> {R['hardware_block']} (R&D: ADDED COST)", change={'_bom': {'hw_block': R['hardware_block']}}, rule='N21'))
    if b.get('price_factors') != R['price_factors']:
        out.append(Finding('C9', 'FIX', f"price factors -> {R['price_factors']} (price = DM / 0.66 + added cost)", change={'_bom': {'price_factors': R['price_factors']}}, rule='N21'))
    pk = b.get('packing', {})
    if not pk.get('vboard'):
        out.append(Finding('C9', 'FIX', 'V-board 50 x 50 at product length, price = length x 8.5 IDR', change={'_bom': {'packing': dict(pk, vboard=dict(W=b['size']['W'], D=b['size']['D'], H=b['size']['H'], rate=R['vboard_price_per_mm']))}}, rule='N28', conf='Medium'))
    kg = b.get('counterweight_kg')
    hw = [list(h) for h in b.get('hardware', [])]
    changed = False
    P = R['prices_idr']
    for h in hw:
        n = h[0].lower()
        if 'tekel' in n and kg:
            q = round(kg / R['tekel_kg_each'])
            if h[1] != q or h[2] != R['tekel_price']: h[1], h[2] = q, R['tekel_price']; h[3] = f'N29 tekel by weight {kg} kg'; changed = True
        for key, price in (('knob', P['knob HOONE']), ('side mount', P['runner side mount 45x300']), ('floor glide', P['floor glide']), ('power hub', P['power hub VANTAGE']),
                           ('name plate', P['name plate']), ('anti tip', P['anti tipping'])):
            if key in n and h[2] != price: h[2] = price; h[3] = 'N30 R&D price list Nov 2026'; changed = True
        if 'felt' in n and h[2] is None: h[1], h[2] = 0.4, P['felt per m2']; h[3] = 'N30 felt 0.4 m2 x 45,000'; changed = True
    if changed: out.append(Finding('C9', 'FIX', 'hardware quantities / prices from the R&D list (N29, N30)', change={'_bom': {'hardware': hw}}, rule='N29/N30'))
    return out


def r3_cost_buyer(b, S):
    if 'finishing_uplift' in S: b['finishing_uplift'] = S['finishing_uplift']
    out = []
    if b.get('hw_block') != S['hardware_block']:
        out.append(Finding('C9', 'FIX', f"hardware block -> {S['hardware_block']} ({S['name']}: {S.get('price_structure')})", change={'_bom': {'hw_block': S['hardware_block']}}, rule='buyer table'))
    if b.get('price_factors') != S['price_factors']:
        out.append(Finding('C9', 'FIX', f"price factors -> {S['price_factors']} ({S['name']})", change={'_bom': {'price_factors': S['price_factors']}}, rule='buyer table'))
    hw = [list(h) for h in b.get('hardware', [])]; changed = False
    for h in hw:
        n = h[0].lower()
        keys = sorted((k for k in S.get('prices_idr', {}) if k in n), key=len, reverse=True)   # v0.8: longest key wins ('insert nut' before 't nut')
        if keys and h[2] != S['prices_idr'][keys[0]]:
            h[2] = S['prices_idr'][keys[0]]; h[3] = f"{S['name']} R&D price ({keys[0]})"; changed = True
        if 'sekrup' in n and S.get('sekrup_qty') and h[1] != S['sekrup_qty']: h[1] = S['sekrup_qty']; changed = True
    if changed: out.append(Finding('C9', 'FIX', f"hardware prices from the {S['name']} R&D sheet", change={'_bom': {'hardware': hw}}, rule='buyer table'))
    for h in hw:
        if h[2] is None: out.append(Finding('C9', 'FLAG', f"no price for '{h[0]}' in the {S['name']} table - ask purchasing", rule='buyer table'))
    return out


VENEER_RULE = {  # role: (face sides per piece, backer sides per piece) - R&D practice (Hollan + AW)
 'top_skin': (1, 1), 'top_core_long': (0, 0.5), 'top_core_cross': (0, 0.5), 'side_skin': (1, 1), 'side_frame_v': (0, 1), 'side_frame_h': (0, 1),
 'back_panel': (0, 2), 'dust_panel': (0, 2), 'drawer_face': (1, 1), 'drawer_bottom': (0, 2),
 'shelf_skin': (1, 1), 'shelf_core_long': (0, 2), 'shelf_core_cross': (0, 2)}


def r1_packing(b, ctx):
    """v0.8 carton (Tier 1: +95 / +95 / +120) and skids. Feet K/D (hanger bolts): carton H = H - feet + 120 (DR1 R&D: '=(N6-152)+120').
    A product packed K/D in another way (NI1 split case) keeps its own carton. Skids: 2 long = carton L; short = carton W,
    count = ceil(carton L / buyer skid.short_per_mm) when the buyer table has it (BJS: NI1 2, DR1 5)."""
    import math
    L, S, out = lay(b), ctx.get('std') or {}, []
    sz, c = b['size'], b.get('carton') or {}
    if L.get('feet_kd'):
        new = dict(L=sz['W'] + 95, W=sz['D'] + 95, H=sz['H'] - L.get('feet_H', 0) + 120)
        if any(abs(c.get(k, 0) - v) > ST.get('checks', 'carton_tol_mm') for k, v in new.items()):
            out.append(Finding('P1', 'FIX', f"carton {c} -> {new} (W + 95, D + 95, H - K/D feet {L.get('feet_H')} + 120)", '(sheet)', {'carton': new}, 'Tier 1 carton', 'High'))
            b['carton'] = new; c = new
    for p in parts(b, 'skid_long'):
        out += setf(p, 'P2', 'long skid = carton L, 2 pcs', L=c.get('L'), qty=2)
    for p in parts(b, 'skid_short'):
        q = math.ceil(c['L'] / S['skid']['short_per_mm']) if S.get('skid') and c.get('L') else None
        out += setf(p, 'P2', f"short skid = carton W{', ceil(L / ' + str(S['skid']['short_per_mm']) + ')' if q else ''}", L=c.get('W'), qty=q)
    return out


def r2_section(b, ctx):
    """v0.8: a solid member is written T x W with T the smaller section size (R&D: front rails 25 x 40, not 40 x 25). Volume unchanged."""
    out = []
    for p in b['parts']:
        if p['role'] != 'assembly' and WD.is_solid(p.get('mat')) and isinstance(p.get('T'), (int, float)) and isinstance(p.get('W'), (int, float)) and p['T'] > p['W']:
            out += setf(p, 'B9', 'solid section written T <= W (R&D convention)', T=p['W'], W=p['T'])
    return out


def r2_veneer(b, ctx):
    rows = []
    for p in parts(b):
        if p.get('veneer_total'):
            g, m = p['veneer_total']; rows.append([p['name'], p['W'] + 20, p['L'] + 20, g, m]); continue
        # a board skin by another role name (an AI draft's 'base_skin', 'divider_skin') is veneered like the other skins
        # (17 Dec 2026: the console's bottom skins had no veneer row because the role was not in the table)
        rule = VENEER_RULE.get(p['role']) or (VENEER_RULE['side_skin'] if str(p['role']).endswith('_skin') else None)
        # a part read from an R&D sheet carries the veneer the sheet writes, on any material (solid PINUS + VENEER, D-72)
        if (rule or p.get('veneer')) and (p['mat'] in ('m', 'p') or (p.get('pdf') and p.get('veneer'))) and p['qty']:
            g, m = p.get('veneer') or rule
            rows.append([p['name'], p['W'] + 20, p['L'] + 20, round(g * p['qty']), round(m * p['qty'])])
    rows += [list(x) for x in b.get('veneer_extra', [])]
    norm = lambda rs: [[round(float(x), 1) if isinstance(x, (int, float)) else x for x in r] for r in rs]
    if norm(rows) != norm(b.get('veneer', [])):
        return [Finding('B7', 'FIX', f'veneer rows regenerated from {len(rows)} veneered parts (board + 20; face / backer sides per R&D practice)', change={'_bom': {'veneer': rows}}, rule='V01 + R&D veneer sides', conf='Medium')]
    return []


RUNGS = {0: [r0_notes], 1: [r1_layout, r1_conventions, r1_counterweight, r1_drawer, r1_top, r1_klos, r1_collection, r1_packing], 2: [r2_material, r2_section, r2_veneer], 3: [r3_cost]}
# An AI draft is the drawing's own breakdown at its drawn sizes (owner, 17 Dec 2026: 'make sure we generate a correct breakdown
# and plain sizing from the drawing, no other things involved'). The rules learnt from R&D's costings of particular products
# and buyers do not run on it at all - not even as flags: A11 (R&D layout), A12 / N16 / N17 (one carcass height, inner width
# and depth), the counterweight cover, N19 / S11-S13 (drawer box and its klos), N18 (top skin and core), N22 (klos section),
# the collection's member widths, B4 / B8 (visible mahogany / hidden mixwood, top core board) and B1 / B3 (spec boards).
# What still runs is what every costing needs and does not change the breakdown: the notes check, packing (carton, skids),
# the section written smaller-first, the veneer rows of the veneered boards, and a chosen buyer table's price structure.
# A parts file a person writes still goes through every rule (RUNGS).
def r3_cost_draft(b, ctx):
    """An AI draft carries the general standard's price structure; a buyer table a person chose for the product still sets
    its own. The house rules' fallbacks (one buyer's hardware prices, V-board, price factors) are not offered on a draft."""
    S = ctx.get('std') or {}
    return r3_cost_buyer(b, S) if S.get('price_factors') else []


DRAFT_RUNGS = {0: [r0_notes], 1: [r1_packing], 2: [r2_section, r2_veneer], 3: [r3_cost_draft]}
RUNG_NAME = {0: 'Read everything', 1: 'Parts and sizes', 2: 'Material', 3: 'Cost'}
STAGES = {0: 'Read everything (notes, lists, pictures)', 1: 'Parts and sizes (rulebook)', 2: 'Material', 3: 'Redraw the breakdown', 4: 'Reconcile with the DWG', 5: 'Adjust and final costing'}
