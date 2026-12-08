"""v0.8 offcut model (R&D 'AMBIL SISA POTONGAN'): a board line is taken from the offcut of earlier lines of the same board
and thickness when its area fits in what is left of the sheets already opened.
Lines are processed in descending piece area; a line uses qty / pieces_per_sheet sheets (R&D's own yield formula, 1225 x 2445, 4 mm kerf);
the leftover area of the opened sheets = ceil(used) x sheet area - area of the pieces cut; a line whose total area is <= fit x leftover is offcut."""
import math
SW, SL, K = 1225, 2445, 4
AREA = SW * SL / 1e6


def per_sheet(W, L, kind='board'):
    W, L = float(W), float(L)
    if kind == 'lvl':
        return max(math.floor(SL / (L + K)) * math.floor(SW / (W + K)), 0)
    a = math.floor(SW / (W + K)) * math.floor(SL / (L + K)) + math.floor(SW / (K + L)) * math.floor((SL - math.floor(SL / (K + L)) * (L + K)) / (W + K))
    b = math.floor(SL / (W + K)) * math.floor(SW / (L + K)) + math.floor((SW - math.floor(SW / (L + K)) * (L + K)) / (K + W)) * math.floor(SL / (K + L))
    return max(a, b, 0)


def plan(lines, fit=0.8):
    """lines: dicts with key (board, T), W, L, qty. Returns list of (index, offcut bool, why)."""
    out = {}
    groups = {}
    for i, l in enumerate(lines): groups.setdefault(l['key'], []).append(i)
    for key, idx in groups.items():
        used_sheets, cut_area = 0.0, 0.0
        for i in sorted(idx, key=lambda i: -(lines[i]['W'] * lines[i]['L'])):
            l = lines[i]; a = l['W'] * l['L'] / 1e6 * l['qty']
            opened = math.ceil(used_sheets - 1e-9) * AREA
            left = opened - cut_area
            if used_sheets > 0 and a <= fit * left:
                out[i] = (True, f"fits the offcut of {key}: {a:.2f} m2 <= {fit} x {left:.2f} m2 left")
                cut_area += a; continue
            n = per_sheet(l['W'], l['L'], 'lvl' if key[0] == 'l' else 'board')
            used_sheets += l['qty'] / n if n else 0
            cut_area += a
            out[i] = (False, f"{l['qty']} / {n} per sheet")
    return [out[i] for i in range(len(lines))]


def apply(bom, buyer, Finding):
    """Buyer table key offcut_model {fit, seen_on}: re-decide every board part's offcut flag with plan();
    never offcut: LVL, skid boards, boards 12 mm and thicker (faces, MDF 15 frames, PB 18) - fitted on BJS NI1 + DR1 (38 / 44 lines agree)."""
    M = buyer.get('offcut_model')
    if not M: return []
    P = [p for p in bom['parts'] if p['role'] != 'assembly' and p.get('qty') and p.get('mat') in ('m', 'p', 'l')]
    lines = [dict(key=(p['mat'], p['T']), W=p['W'], L=p['L'], qty=p['qty']) for p in P]
    res = plan(lines, M.get('fit', 0.5)); out = []
    for p, (oc, why) in zip(P, res):
        never = p['mat'] == 'l' or p['role'].startswith('skid') or p['T'] >= 12
        new = bool(oc and not never)
        if new != bool(p.get('offcut')):
            out.append(Finding('L4', 'FIX', f"{p['name']}: offcut {bool(p.get('offcut'))} -> {new} ({why if not never else 'never offcut: LVL / skid / >= 12 mm'})", p['id'], {}, 'buyer offcut model (Tier 2)'))
            p['offcut'] = new
    return out
