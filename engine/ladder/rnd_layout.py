"""Second redraw: the breakdown 'as R&D would cost it' for this buyer.
A buyer table may hold layout_habit rules (sizes R&D derives from the OVERALL size rather than from the drawn panel)
with the number of products they were seen on. Habits seen on >= 2 products of the buyer are applied (Tier 2, covered by the
buyer table); the drawn size stays in the part note and in the dual-size table. Habits seen once are flagged only.
habit_parts: parts R&D adds without drawing them - always FLAG (never costed silently)."""
from . import woods as WD
from . import settings as ST



def env(bom):
    L = bom.get('layout', {}); S = bom['size']
    return dict(W=S['W'], D=S['D'], H=S['H'], top_W=L.get('top_W', S['W']), front_T=L.get('front_frame_T', 0), case_label=L.get('case_label'), side_strip_W=L.get('top_side_frame_W', 0))


def side_frame(bom, buyer, Finding):
    """v0.8: BJS costs the case-side built-up frame as 2 full-length stiles per panel + rails between them (NI1, DR1).
    The drawing may show it the other way (DR1: 4 full-depth rails + 6 short stiles per side)."""
    L = buyer.get('side_frame_layout'); out = []
    if not L or len(L['seen_on']) < ST.get('habits', 'min_products'): return out
    P = bom['parts']
    for a in {p['asm'] for p in P if p['role'] == 'side_skin'}:
        skin = next(p for p in P if p['asm'] == a and p['role'] == 'side_skin')
        rails = [p for p in P if p['asm'] == a and p['role'] == 'side_frame_long' and p['qty']]
        stiles = [p for p in P if p['asm'] == a and p['role'] == 'side_frame_short' and p['qty']]
        if not rails or not stiles: continue
        n_pan, mw = skin['qty'], L['member_W']
        drawn_rails = sum(p['qty'] for p in rails) // max(1, n_pan) if (skin['L'] > skin['W']) else sum(p['qty'] for p in stiles) // max(1, n_pan)
        before = [(p['name'], p['W'], p['L'], p['qty']) for p in rails + stiles]
        st, rl = stiles[0], rails[0]
        st.update(W=mw, L=skin['L'], qty=2 * n_pan, offcut=False); st['note'] = st.get('note', '') + ' | v0.8 BJS side frame: stile full skin length'
        rl.update(W=mw, L=skin['W'] - 2 * mw, qty=drawn_rails * n_pan, offcut=True); rl['note'] = rl.get('note', '') + f' | v0.8 BJS side frame: {drawn_rails} rails per panel between the stiles'
        for p in rails[1:] + stiles[1:]:
            p['qty'] = 0; p['note'] = p.get('note', '') + ' | merged into the BJS side-frame layout'
        out.append(Finding('L3', 'FIX', f"{a}: side frame as BJS costs it - stiles {mw} x {skin['L']} x {2 * n_pan}, rails {mw} x {skin['W'] - 2 * mw} x {drawn_rails * n_pan} (drawn: {before}); seen on {', '.join(L['seen_on'])}",
                           st['id'], {}, 'buyer layout habit (Tier 2)'))
    return out


def apply(bom, buyer, Finding):
    out, dual = [], []
    out += side_frame(bom, buyer, Finding)
    E = env(bom)
    P = bom['parts']
    for h in buyer.get('layout_habit', []):
        for p in [q for q in P if q['role'] == h['role']]:
            try:
                new = eval(h['expr'], {}, dict(E, p=p, P=P, skin=lambda role: next(q for q in P if q['role'] == role)))
            except Exception as e:
                continue
            old = p[h['field']]
            if not isinstance(new, (int, float)): continue      # the habit needs a layout number this product does not have
            new = round(new, 1)
            dual.append(dict(part=p['name'], field=h['field'], drawn_cost=old, rnd_style=new, habit=h['text'], seen_on=h['seen_on']))
            if abs(new - old) < ST.get('habits', 'ignore_below_mm'): continue
            hits, contra = len(h['seen_on']), len(h.get('contra', []))
            if hits >= ST.get('habits', 'min_products') and hits / (hits + contra) >= ST.get('habits', 'min_agreement'):
                p[h['field']] = new; p['note'] = p.get('note', '') + f" | L1 {h['field']} {old} -> {new} (drawn-based {old})"
                out.append(Finding('L1', 'FIX', f"{p['name']}: {h['field']} {old} -> {new} ({h['text']}; seen on {', '.join(h['seen_on'])}) - drawn size kept in the dual table",
                                   p['id'], {h['field']: new}, 'buyer layout habit (Tier 2)'))
            else:
                why = (f"seen once ({h['seen_on'][0]})" if hits == 1 else f"seen {hits}x, needs {ST.get('habits', 'min_products')}") if hits < ST.get('habits', 'min_products') else f"seen {hits}, contradicted {contra} ({'; '.join(h['contra'])})"
                out.append(Finding('L1', 'FLAG', f"{p['name']}: R&D habit would cost {h['field']} {new} (now {old}) - {h['text']}; {why}", p['id'], {}, 'buyer layout habit (Tier 3)'))
    for hp in buyer.get('habit_parts', []):
        if not any(hp['match'] in q['name'].lower() for q in P) and hp.get('apply') and len(hp['seen_on']) >= ST.get('habits', 'min_products'):
            ap = hp['apply']; q = eval(ap['qty_expr'], {}, dict(P=P))
            host = next((x for x in P if x['role'] == ap['asm_role'] and x['qty']), None)
            if q and host:
                P.append(dict(id=f"H{len(P) + 1}", asm=host['asm'], name=hp['name'], role=ap['role'], T=ap['T'], W=ap['W'], L=ap['L'], qty=q, mat=ap['mat'], visible=False,
                              evidence='L2', note=f"habit part (BJS, seen on {', '.join(hp['seen_on'])}) - not drawn", offcut=True, geo=[], no_geo=True))
                out.append(Finding('L2', 'FIX', f"added '{hp['name']}' {ap['T']} x {ap['W']} x {ap['L']} x {q} ({hp['where']}; seen on {', '.join(hp['seen_on'])})", '', {}, 'habit part (Tier 2)'))
                continue
        if not any(hp['match'] in q['name'].lower() for q in P):
            out.append(Finding('L2', 'FLAG', f"R&D usually adds '{hp['name']}' {hp['size']} x {hp['qty']} ({hp['where']}; seen on {', '.join(hp['seen_on'])}) - not drawn, not costed: confirm", '', {}, 'habit part'))
    out += finish_per_member(bom, buyer, Finding)
    from . import offcut
    out += offcut.apply(bom, buyer, Finding)
    return out, dual


SKIN = ('top_skin', 'side_skin', 'side_skin_low', 'base_skin', 'drawer_face', 'counterweight_cover')


def finish_per_member(bom, buyer, Finding):
    """v0.8 (BJS NI1 + DR1): an assembly without a skin panel (front frame, back frame, inner frames, base / legs, runners) is not finished
    as one box: R&D finishes each member - visible solids with the assembly code (bc), hidden solids d, boards with the assembly code (back panel c).
    The box formula 2 x (T + W) x L on an open frame counted the opening (DR1 front frame 8.8 vs 4.0 USD)."""
    F = buyer.get('finish_per_member')
    if not F or len(F.get('seen_on', [])) < ST.get('habits', 'min_products'): return []
    P = bom['parts']; out = []
    for a in [p for p in P if p['role'] == 'assembly' and p.get('fin')]:
        kids = [p for p in P if p['role'] != 'assembly' and p.get('asm') == (a.get('asm') or a['name']) and p.get('qty')]   # the heading's asm, as in mbf.spec_source
        if not kids or any(k['role'] in SKIN for k in kids): continue
        for k in kids:
            if WD.is_solid(k['mat']): k['fin_member'] = a['fin'] if k.get('visible') else (k.get('fin') or 'd')
            else: k['fin_member'] = k.get('fin') or a['fin']
        out.append(Finding('L5', 'FIX', f"{a['name']}: finished per member ({', '.join(sorted({k['fin_member'] for k in kids}))}) instead of one box '{a['fin']}' - open frame", a['id'], {}, 'buyer finishing habit (Tier 2)'))
        a['fin_asm_was'] = a['fin']; a['fin'] = None
    return out
