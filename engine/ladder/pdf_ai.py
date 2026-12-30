"""PDF sheet check by Claude (D-77, owner 30 Dec 2026: 'add AI to help mapping it rather than plainly using the engine').

Code reads an R&D working-drawing PDF first (pdf_sheets, D-67). Only the component sheets it could not complete - an empty title
block, or a quantity or material it could not read - go to Claude, each with two pictures: the sheet and the assembly sheet it is
drawn with (or the overview). Claude proposes the name, the quantity for one product (counted in the drawings) and the material, each
with where it saw it. Code checks every answer: a whole quantity, a material code the MBF form prices, no size ever changed.
The proposals are stored on the part (p['ai']) for a person to accept on the Costing page; only with llm.auto_apply on are they used
at once (and marked). Sheets read in full are never sent. Nothing here runs unless the run asked for AI (use_llm)."""
import concurrent.futures as CF
import hashlib, os

from . import settings as ST
from . import woods as WD
from .gateway import BudgetExceeded

BOARDS = {'m': 'MDF', 'm1': 'MDF (M1)', 'p': 'particle board', 'p1': 'particle board (P1)', 'l': 'LVL', 'y': 'plywood'}


def allowed_materials():
    """codes the MBF form prices: the boards and every wood of the form (woods.CODES)"""
    out = dict(BOARDS)
    for c, (_, n) in WD.CODES.items(): out[c] = n
    return out


def needs_check(p):
    """a component part the code could not complete: an empty title block, no quantity, or no material written. A material that is
    written but has no price in the MBF form (stone) is not sent: the AI cannot change that, R&D or the price list can."""
    if p.get('role') == 'assembly' or not isinstance(p.get('pdf'), dict): return False
    flags = [str(f) for f in p['pdf'].get('flags') or []]
    if any(f.startswith(('title block empty', 'sizes unclear')) for f in flags): return True
    # judged on what the sheet says, not on the costing's quantity (a part the MBF cannot price is set to 0 there)
    return any(f.startswith('quantity not readable') for f in flags) or not p['pdf'].get('material')


def _picture(pictures_dir, page):
    f = os.path.join(pictures_dir or '', f'page_{int(page):02d}.png')
    return open(f, 'rb').read() if pictures_dir and os.path.exists(f) else None


def question(p, asm_part, overview_page, mats):
    """the text Claude gets with the two pictures: what code already read"""
    pdf = p['pdf']
    second = (f"Picture 2: the assembly sheet '{asm_part['name']}' (PDF page {asm_part['pdf']['page']}), which this sheet is drawn with."
              if asm_part else f'Picture 2: the product overview (PDF page {overview_page}); this sheet belongs to no assembly sheet.')
    lines = [
        f"Picture 1: sheet {pdf.get('sheet') or '?'} (PDF page {pdf['page']}), corner part number {pdf.get('mark') or 'none'}. {second}",
        f"Code read: sizes {p.get('T')} x {p.get('W')} x {p.get('L')} mm (thickness x width x length, finished)."
        if p.get('T') is not None else 'Code could not read three sizes on this sheet.',
        f"Title block: name {pdf.get('name')!r}, quantity {pdf.get('qty')!r}, material {pdf.get('material')!r}.",
        f"Code's current values: name {p['name']!r}, quantity {p.get('qty')!r}, material code {p.get('mat')!r}.",
        f"What code could not settle: {'; '.join(pdf.get('flags') or []) or 'quantity or material missing'}.",
    ]
    if pdf.get('notes'): lines.append('Notes on the sheet: ' + ' | '.join(pdf['notes'])[:600])
    if pdf.get('numbers'):
        lines.append('Code could not tell which numbers are the part\'s sizes. Numbers written on this sheet: ' + ', '.join(f'{v:g}' for v in pdf['numbers'])
                     + '. Give T, W and L (finished sizes, mm) only from these; null when the drawing does not show which they are.')
    else:
        lines.append('The sizes are already read by code: give T, W and L as null.')
    if pdf.get('colour_options'): lines.append('Colour notes: ' + ', '.join(f'{c} -> {m}' for c, m in pdf['colour_options'].items()) + ' (the material follows the colour of the order).')
    lines.append('Allowed material codes: ' + ', '.join(f'{c} = {n}' for c, n in mats.items()) + '.')
    return '\n'.join(lines)


def checked(ans, mats, numbers=None):
    """the answer as code accepts it: a whole quantity from 1 to 500, a known material code, a short name, and sizes only when each
    is a number written on the sheet; anything else dropped"""
    d = dict(ans or {})
    nums = [float(v) for v in numbers or []]
    sz = [d.get(k) for k in ('T', 'W', 'L')]
    ok_sz = bool(nums) and all(isinstance(v, (int, float)) and not isinstance(v, bool) and any(abs(v - n) < 0.051 for n in nums) for v in sz)
    q = d.get('qty')
    qty = int(q) if isinstance(q, (int, float)) and not isinstance(q, bool) and float(q).is_integer() and 1 <= q <= 500 else None
    m = d.get('material')
    mat = m if isinstance(m, str) and m in mats else (m.lower() if isinstance(m, str) and m.lower() in BOARDS else None)
    name = ' '.join(str(d.get('name') or '').upper().split())[:60] or None
    dropped = [k for k, v, ok in (('qty', q, qty is not None), ('material', m, mat is not None)) if v not in (None, '') and not ok]
    if any(v is not None for v in sz) and not ok_sz: dropped.append('sizes')
    sizes = sorted(float(v) for v in sz) if ok_sz else None
    return dict(name=name, qty=qty, mat=mat, sizes=sizes, size_evidence=str(d.get('size_evidence') or '')[:300], qty_evidence=str(d.get('qty_evidence') or '')[:300],
                material_evidence=str(d.get('material_evidence') or '')[:300], confidence=d.get('confidence') if d.get('confidence') in ('high', 'medium', 'low') else 'low',
                **({'dropped': dropped} if dropped else {}))


def propose(bom, read_result, pictures_dir, gateway, pdf_bytes=None, log=print):
    """ask Claude about each sheet code could not complete; store the checked answers on the parts. Returns a summary."""
    parts = bom['parts']
    todo = [p for p in parts if needs_check(p)][:int(ST.get('pdf', 'ai_max_sheets') or 0)]
    out = dict(asked=0, answered=0, proposals=0, applied=0, not_sent=0, sheets=len(todo))
    if not todo: return out
    mats = allowed_materials()
    asm = {p['asm']: p for p in parts if p.get('role') == 'assembly' and isinstance(p.get('pdf'), dict)}
    overview = next((s['page'] for s in read_result.get('sheets', []) if s.get('kind') == 'overview'), 1)
    sha = hashlib.sha256(pdf_bytes).hexdigest() if pdf_bytes else None
    auto = bool(ST.get('llm', 'auto_apply'))

    def one(p):
        a = asm.get(p.get('asm'))
        own = _picture(pictures_dir, p['pdf']['page'])
        if not own: return p, None, 'no page picture'           # never asked without the sheet itself
        pics = [x for x in (own, _picture(pictures_dir, a['pdf']['page'] if a else overview)) if x]
        ans = gateway.ask('pdf_sheet', question(p, a, overview, mats), dict(pdf=sha, page=p['pdf']['page']),
                          images=[('image/png', b) for b in pics], stage='0p AI check of incomplete sheets')
        return p, ans, None

    with CF.ThreadPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(one, p) for p in todo]
        for f in futs:
            try:
                p, ans, why = f.result()
            except BudgetExceeded as e:
                log(f'  AI check stopped: {e}'); out['stopped'] = str(e); continue
            out['asked'] += 1
            if why or ans is None or not ans.ok:
                out['not_sent'] += 1
                p['pdf']['ai_note'] = why or (ans.note if ans is not None else 'not asked'); continue
            out['answered'] += 1
            c = checked(ans.data, mats, p['pdf'].get('numbers'))
            if c['qty'] is None and c['mat'] is None and not c['name'] and not c['sizes']: continue
            p['ai'] = dict(c, model=None)
            out['proposals'] += 1
            if auto:                                   # llm.auto_apply: used at once, and said so on the part
                if c['qty'] is not None and not p.get('qty'): p['qty'] = c['qty']
                if c['mat'] and p.get('mat') in (None, '?', ''): p['mat'] = c['mat']
                if c['sizes'] and p.get('T') is None: p['T'], p['W'], p['L'] = c['sizes']
                p['ai']['applied'] = True
                p['pdf'].setdefault('flags', []).append('quantity / material proposed by AI and used (llm.auto_apply): check')
                out['applied'] += 1
    return out
