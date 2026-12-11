"""Section-first reading (branch claude/approach-90, 11 Dec 2026): the pieces a drawing cuts, read by code.

In a section view every cut solid piece is drawn as a HATCHED region: its outline is the piece's exact cross-section
and the hatch pattern tells the material. On NS 3 DRAWER 24 of the 36 parts the team confirmed by hand appear this way
with exactly the right cross-section, many of them sizes the AI draft got wrong (frame top samping 31 x 50, drawer face
frame 29 x 38, drawer bottom 4 x 317). Code reads them; the AI is left to name them and to add what is never cut.

  read(dwg_base, ent, size)  -> pieces: [dict(view, axes, cross=(a, b), along, position, length, pattern)]
    view    'front section' (X, Z) or 'side section' (Y, Z), found by the group's size against the product's W, D, H
    cross   the hatch's width and height (drawing mm), along: the axis the piece runs along (Y for a front section)
    length  the longest span drawn at BOTH long edges of the piece in the view at right angles (None if not found)
Hatch positions come from tools/dwg/dtxt.hatches, which applies each block's placement (the hatches of real drawings
sit inside blocks). First version: length is taken at the same height in the other section, which picks the wrong
lines for a piece behind another (back rails); a plan section at the piece's depth is the next step."""
import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools', 'dwg'))


def _section_groups(ent, size, tol=15):
    """the front section (w ~ W, h ~ H) and side section (w ~ D, h ~ H) with the most lines"""
    W, D, H = size['W'], size['D'], size['H']
    pick = lambda w, h: max((g for g in ent['groups'] if abs(g['w'] - w) <= tol and abs(g['h'] - h) <= tol + 10), key=lambda g: g['lines'], default=None)
    return pick(W, H), pick(D, H)


def _hlines(segs, g):
    x0, y0 = g['box'][0], g['box'][1]; out = []
    for i in g['seg_idx']:
        a, b = segs[i]
        if abs(a[1] - b[1]) < 0.3 and abs(a[0] - b[0]) > 3: out.append((a[1] - y0, min(a[0], b[0]) - x0, max(a[0], b[0]) - x0))
    return out


def _length(L, c0, c1, tol=1.0):
    A = [(s, e) for c, s, e in L if abs(c - c0) <= tol]; B = [(s, e) for c, s, e in L if abs(c - c1) <= tol]
    best = 0
    for s, e in A:
        for s2, e2 in B:
            if abs(s - s2) <= 3 and abs(e - e2) <= 3: best = max(best, round(min(e, e2) - max(s, s2), 1))
    return best or None


def read(dwg_base, ent, segs, size):
    from dtxt import hatches
    H = hatches(dwg_base)
    fs, ss = _section_groups(ent, size)
    pieces = []
    for g, other, lab, axes, along in ((ss, fs, 'side section', ('Y', 'Z'), 'X'), (fs, ss, 'front section', ('X', 'Z'), 'Y')):
        if not g: continue
        x0, y0, x1, y1 = g['box']
        L = _hlines(segs, other) if other else []
        for h in H:
            hb = h['box']
            if not (x0 - 2 <= hb[0] and hb[2] <= x1 + 2 and y0 - 2 <= hb[1] and hb[3] <= y1 + 2): continue
            z0, z1 = hb[1] - y0, hb[3] - y0
            pieces.append(dict(view=lab, axes=axes, along=along, cross=(round(hb[2] - hb[0], 1), round(hb[3] - hb[1], 1)),
                               position=(round(hb[0] - x0, 1), round(z0, 1)), length=_length(L, z0, z1) if L else None, pattern=h['pattern']))
    return pieces
