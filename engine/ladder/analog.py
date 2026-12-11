"""Analog costing from R&D's own past costings (branch claude/approach-90, 11 Dec 2026). Experimental: not in the run.

Why: on the first two real comparisons the gap to R&D is mostly R&D's costing convention (gross sizes with tenon,
groove and cutting allowances: a dust panel at 450 x 600 where the drawing shows 397 x 520), not misreading. Even the
hand-built NI1 parts file reaches only 71 % sizing against R&D's real sheet. The engine's patterns today are hand-built
files (net sizes), so the drafter copies our convention, not R&D's. Here R&D's own sheets are the patterns.

An R&D example: R&D's costing lines (name, material, T, W, L, qty) of one product plus the key numbers of that product's
drawing (overall W, D, H, case height Hc, inner width and depth, top thickness, feet height, drawer face W x H, box depth).
  transfer(example, keys)   R&D's line list for a new product: each W and L keeps R&D's allowance against the key
                            number it follows (name words decide which: 'tegak' -> case height, 'laci' -> drawer sizes ...);
                            a size that follows no key number is R&D's standard (40 member widths, 15 x 15 klos) and stays
  learn(examples)           with two or more examples of the same buyer: the allowance each line keeps in all of them
                            (a convention), or the size they share (a standard); the rest is left to the drawing
  evaluate(examples)        leave-one-out: each example predicted from the others, scored with ladder.score
R&D sheets are confidential: examples are read from a folder outside the repository (never committed)."""
import json, os, re

from . import score as SC

KEYS = ('W', 'D', 'H', 'Hc', 'W_in', 'D_in', 'top_T', 'feet_H', 'face_W', 'face_H', 'box')


def keys_of(bom):
    """key numbers from a parts file's size and layout (what the planner and drafter read from the drawing)"""
    s, l = bom.get('size') or {}, bom.get('layout') or {}
    d = (l.get('drawers') or [{}])[0]
    k = dict(W=s.get('W'), D=s.get('D'), H=s.get('H'), Hc=l.get('Hc'), W_in=l.get('W_in'), D_in=l.get('D_in'), top_T=l.get('top_T'),
             feet_H=l.get('feet_H'), face_W=d.get('face_W'), face_H=d.get('face_H'), box=d.get('box_depth'))
    return {a: b for a, b in k.items() if isinstance(b, (int, float))}


# which key number a size follows, by the words of R&D's line name (W = the width field, L = the length field)
PRIOR = [  # (words that must all be in the name, key for W, key for L)
    (('dasar', 'laci'), 'box', 'face_W'), (('samp', 'laci'), 'face_H', 'box'), (('muka', 'laci'), 'face_H', 'face_W'),
    (('blk', 'laci'), 'face_H', 'face_W'), (('laci', 'tegak'), None, 'face_H'), (('laci', 'datar'), None, 'face_W'),
    (('panel', 'top'), 'D', 'W'), (('dust',), 'D', 'W'), (('dinding', 'belakang'), 'Hc', 'W'), (('panel', 'samp'), 'D', 'Hc'),
    (('tegak',), None, 'Hc'), (('samp', 'datar'), None, 'D'), (('samp', 'tgh'), None, 'D'), (('peluncur',), None, 'D'),
    (('kaki',), None, 'feet_H'), (('bunfeet',), None, 'feet_H'), (('depan',), None, 'W'), (('belakang',), None, 'W'),
    (('blk',), None, 'W'), (('skid', 'panjang'), None, 'W'), (('skid', 'pendek'), None, 'D')]


def follows(name):
    toks = SC._toks(name)
    for words, kw, kl in PRIOR:
        if all(SC.NAME_SYN.get(w, w) in toks for w in words): return kw, kl
    return None, None


def transfer(example, keys):
    """R&D's lines of the example, resized for a product with these key numbers. Returns score-style lines."""
    src = example['keys']; out = []
    for ln in example['lines']:
        mat, T, W, L, q = ln['v']
        kw, kl = follows(ln['name'])
        nw = W + keys[kw] - src[kw] if kw and kw in keys and kw in src and W is not None else W
        nl = L + keys[kl] - src[kl] if kl and kl in keys and kl in src and L is not None else L
        out.append(dict(name=ln['name'], v=(mat, T, nw, nl, q)))
    return out


def learn(examples):
    """Conventions shared by every example: {line words: {'W': ('const', v) | ('key', k, allowance), 'L': ...}}"""
    from collections import defaultdict
    by = defaultdict(list)
    for e in examples:
        for ln in e['lines']: by[' '.join(sorted(SC._toks(ln['name'])))].append((e, ln))
    conv = {}
    for k, items in by.items():
        if len(items) < 2: continue
        c = {}
        for i, fld in ((2, 'W'), (3, 'L')):
            vals = [ln['v'][i] for _, ln in items]
            if any(v is None for v in vals): continue
            if max(vals) - min(vals) <= 3: c[fld] = ('const', round(sum(vals) / len(vals), 1)); continue
            for key in KEYS:
                al = [ln['v'][i] - e['keys'][key] for e, ln in items if key in e['keys']]
                if len(al) == len(items) and max(al) - min(al) <= 3: c[fld] = ('key', key, round(sum(al) / len(al), 1)); break
        if c: conv[k] = c
    return conv


def to_bom(lines):
    """score-style lines as a minimal parts file (ladder.score input)"""
    inv = {v: k for k, v in {**SC.MATB, **SC.MATW}.items()}
    return dict(parts=[dict(id=f'A{i}', name=l['name'], role='analog', mat=inv.get(l['v'][0], l['v'][0] or 'm'), T=l['v'][1], W=l['v'][2], L=l['v'][3],
                            qty=l['v'][4]) for i, l in enumerate(lines, 1)])


def evaluate(examples):
    """leave-one-out: each example predicted from each other example (one-shot transfer). Rows of scores."""
    rows = []
    for t in examples:
        for s in examples:
            if s is t: continue
            agg = SC.score(to_bom(transfer(s, t['keys'])), t['lines'])['agg']
            rows.append(dict(target=t['code'], source=s['code'], same_buyer=s.get('buyer') == t.get('buyer'),
                             found=agg['identified'], size=agg['size'], part=agg['part']))
    return rows


def example(code, buyer, product_type, bom, manual_xlsx, sheet='Tgl - Ket'):
    """An R&D example from a comparison: R&D's lines from the uploaded costing, key numbers from the costing run's parts
    file (what was read from the drawing). Written by the compare job as rnd_example.json (kept in the database)."""
    lines = [dict(name=l['name'], v=list(l['v'])) for l in SC.rnd_lines(manual_xlsx, sheet)]
    return dict(code=code, buyer=buyer, type=product_type, keys=keys_of(bom), lines=lines)


def load(folder):
    """R&D examples from a folder outside the repository: one JSON per product
    {code, buyer, type, keys: {...}, lines: [{name, v: [mat, T, W, L, qty]}]}"""
    out = []
    for f in sorted(os.listdir(folder)):
        if f.endswith('.json'):
            with open(os.path.join(folder, f), encoding='utf-8') as fh: out.append(json.load(fh))
    return out


if __name__ == '__main__':
    import sys
    ex = load(sys.argv[1])
    for r in evaluate(ex): print(r)
