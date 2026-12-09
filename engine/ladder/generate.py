"""Steps 3-4 of the target engine (D-14): key numbers from the drawing -> the list of parts, from a template of R&D's
parametric formulas. The existing rulebook rules (rung 1) then size each part exactly as they size a reader's parts file,
and stage 4 redraws the generated parts over the DWG to verify them (step 5).

Key numbers (a product file of kind key_numbers, JSON):
  {"product_type": "nightstand", "size": {"W": 610, "D": 457, "H": 610},
   "layout": {"top_T": 38, "feet_H": 380, "Hc": 192, "W_in": 562, "D_in": 432, "front_frame_T": 18,
              "drawers": [{"face_W": 511, "face_H": 185, "box_depth": 360, "n": 1, "x0": 49.5, "z0": 382.5}]},
   "source": {"W": "label 610 front view", ...}}
Product coordinates: X across the width from the left, Y from the front backwards, Z up from the floor (as the parts file).

Template (standards/templates/<product_type>.json): slots with role, name, mat, qty / T / W / L and geo boxes as formulas
over the key numbers (W, D, H, the layout names, hr_<house rule>, and per drawer face_W, face_H, box_depth, n, x0, z0).
A slot's "status" is "rulebook" (sizes come from Tier 1 rules / house rules) or "needs_rnd" (R&D's formula is missing):
any needs_rnd slot stops the generator with the list, so a carcass is never invented."""
import ast, json, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
STD = os.path.join(ROOT, 'standards')
_OK_NODES = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Constant, ast.Name, ast.Load, ast.Add, ast.Sub, ast.Mult, ast.Div,
             ast.FloorDiv, ast.Mod, ast.Pow, ast.USub, ast.UAdd, ast.Call, ast.IfExp, ast.Compare, ast.Gt, ast.Lt, ast.GtE, ast.LtE, ast.Eq)
_FUNCS = {'min': min, 'max': max, 'round': round, 'abs': abs}


class TemplateError(ValueError):
    pass


def check_expr(expr, names=None):
    """Plain-language problem with a formula, or None. Only arithmetic, comparisons, min/max/round/abs and known names."""
    try:
        tree = ast.parse(str(expr), mode='eval')
    except SyntaxError as e:
        return f'{expr!r}: {e.msg}'
    for n in ast.walk(tree):
        if not isinstance(n, _OK_NODES): return f'{expr!r}: {type(n).__name__} is not allowed in a formula'
        if isinstance(n, ast.Call) and not (isinstance(n.func, ast.Name) and n.func.id in _FUNCS): return f'{expr!r}: only min, max, round, abs may be called'
        if names is not None and isinstance(n, ast.Name) and n.id not in names and n.id not in _FUNCS: return f'{expr!r}: unknown name {n.id!r}'
    return None


def ev(expr, env):
    if isinstance(expr, (int, float)): return expr
    err = check_expr(expr)
    if err: raise TemplateError(err)
    try:
        return eval(compile(ast.parse(str(expr), mode='eval'), '<formula>', 'eval'), {'__builtins__': {}, **_FUNCS}, env)
    except NameError as e:
        raise TemplateError(f'{expr!r}: {e} (missing key number?)')


def load_template(product_type):
    p = os.path.join(STD, 'templates', f'{product_type}.json')
    if not os.path.exists(p): raise TemplateError(f'no template for product type {product_type!r} (standards/templates/)')
    with open(p, encoding='utf-8') as f: return json.load(f)


def house_env(house):
    return {f'hr_{k}': v for k, v in house.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}


def check_key_numbers(k):
    """Problems with a key-numbers file (empty list = usable)."""
    errs = []
    s = k.get('size') or {}
    for n in ('W', 'D', 'H'):
        if not isinstance(s.get(n), (int, float)) or s[n] <= 0: errs.append(f'size.{n} must be a number above 0')
    for i, d in enumerate((k.get('layout') or {}).get('drawers') or []):
        for n in ('face_W', 'face_H', 'box_depth', 'n', 'x0', 'z0'):
            if not isinstance(d.get(n), (int, float)) or (d[n] <= 0 and n not in ('x0', 'z0')): errs.append(f'drawers[{i}].{n} must be a number' + ('' if n in ('x0', 'z0') else ' above 0'))
    if not k.get('product_type'): errs.append('product_type is missing')
    return errs


def generate(key, template=None, house=None):
    """Returns {bom, missing, generated}. missing = slots whose R&D formula is not in the template yet (the run must stop)."""
    errs = check_key_numbers(key)
    if errs: raise TemplateError('key numbers: ' + '; '.join(errs))
    template = template or load_template(key['product_type'])
    if house is None:
        with open(os.path.join(STD, 'house_rules.json'), encoding='utf-8') as f: house = json.load(f)
    layout = dict(key.get('layout') or {})
    base = dict(key['size'], **{k: v for k, v in layout.items() if isinstance(v, (int, float))}, **house_env(house))
    missing = [dict(role=s['role'], name=s['name'], why=s.get('needs', "R&D's formula for this part")) for s in template['slots'] if s.get('status') == 'needs_rnd']
    parts, n_id, asm_rows = [], 0, {}
    for s in template['slots']:
        if s.get('status') == 'needs_rnd': continue
        envs = [(None, base)]
        if s.get('foreach') == 'drawers':
            envs = [(i, dict(base, **{k: v for k, v in d.items() if isinstance(v, (int, float))}, i=i)) for i, d in enumerate(layout.get('drawers') or [])]
        for dw, env in envs:
            asm = s.get('asm', 'LOOSE')
            if asm not in asm_rows:
                asm_rows[asm] = dict(id=f'A{len(asm_rows) + 1}', asm=asm, name=asm, role='assembly', T=0, W=0, L=0, qty=1, mat='asm')
            n_id += 1
            p = dict(id=f'G{n_id:02d}', asm=asm, name=s['name'], role=s['role'], mat=s.get('mat', 'MX'), evidence='GEN',
                     T=ev(s['T'], env), W=ev(s['W'], env), L=ev(s['L'], env), qty=ev(s.get('qty', 1), env),
                     note=f"[GEN] template {template['version']} slot {s['role']} ({s.get('status')}: {s.get('basis', '')})")
            if dw is not None: p['dw'] = dw
            if s.get('geo'): p['geo'] = [[round(ev(x, env), 1) for x in box] for box in s['geo']]
            parts.append(p)
    bom = dict(product=key.get('name') or key['product_type'], source_pass=f"generated ({template['version']})", size=key['size'], layout=layout,
               notes_ack=key.get('notes_ack') or {}, parts=list(asm_rows.values()) + parts, hardware=key.get('hardware') or [], packing=key.get('packing') or {},
               buyer=key.get('buyer'), generated_from=dict(template=template['version'], key_source=key.get('source')))
    return dict(bom=bom, missing=missing, generated=len(parts))


def check_template(t):
    """Used by `python -m ladder.tune check-all`: every formula compiles and uses known names."""
    errs = []
    with open(os.path.join(STD, 'house_rules.json'), encoding='utf-8') as f: hr = house_env(json.load(f))
    names = set(hr) | {'W', 'D', 'H', 'top_T', 'feet_H', 'Hc', 'W_in', 'D_in', 'front_frame_T', 'case_label', 'top_side_frame_W', 'n_posts', 'i'}
    for k in ('version', 'product_type', 'slots'):
        if k not in t: errs.append(f'missing "{k}"')
    for j, s in enumerate(t.get('slots', [])):
        for k in ('role', 'name', 'status'):
            if k not in s: errs.append(f'slots[{j}] missing "{k}"')
        if s.get('status') not in ('rulebook', 'needs_rnd'): errs.append(f'slots[{j}].status must be rulebook or needs_rnd')
        if s.get('status') == 'needs_rnd': continue
        nm = names | ({'face_W', 'face_H', 'box_depth', 'n', 'x0', 'z0'} if s.get('foreach') == 'drawers' else set())
        for f in ('T', 'W', 'L', 'qty'):
            if f not in s and f != 'qty': errs.append(f'slots[{j}] ({s.get("role")}) has no {f}'); continue
            e = check_expr(s.get(f, 1), nm)
            if e: errs.append(f'slots[{j}].{f} {e}')
        for b in s.get('geo') or []:
            if len(b) != 6: errs.append(f'slots[{j}].geo boxes need 6 values (x0, x1, y0, y1, z0, z1)')
            for x in b:
                e = check_expr(x, nm)
                if e: errs.append(f'slots[{j}].geo {e}')
    return errs


def suggest(inv, gateway, dwg_sha, stage='3 key numbers (Claude)'):
    """Ask Claude for the key numbers from the labelled sizes and notes (a suggestion: a person confirms them on the
    Product page before anything is generated). Drawing content: only when llm.send_drawing_content is on."""
    labels = list((inv or {}).get('labelled_dims') or [])[:150]
    notes = [f"{n['id']}: {n.get('text', '')[:1500]}" for n in (inv or {}).get('must_read') or []]
    if not labels and not notes: return dict(status='nothing to read')
    q = ('Labelled sizes: ' + '; '.join(labels) + '\nNotes:\n' + '\n'.join(notes) +
         '\nKey numbers wanted: W, D, H, top_T, feet_H, Hc (carcass height), W_in, D_in, front_frame_T, and for each drawer face_W, face_H, box_depth, x0, z0.')
    a = gateway.ask('key_numbers', q, key_inputs=dict(dwg=dwg_sha), stage=stage, drawing_content=True)
    return dict(status=a.status, note=a.note, suggestion=a.data)
