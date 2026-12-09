"""Settings helper for the team.
  python -m ladder.tune show [path]       every setting: value, default, safe range, meaning (values that differ from v0.9 are marked *)
  python -m ladder.tune check [path]      stop with plain-language errors if the file is wrong
  python -m ladder.tune check-all         check every file the team edits: settings, house rules, buyer / collection tables, rulebooks
  python -m ladder.tune write-defaults    write standards/engine_settings.json with every setting at its v0.9 value (overwrites)"""
import json, os, sys
from . import settings as ST


def show(path=None):
    s = ST.load(path)
    d = ST.defaults()
    print(f"Settings file: {s['_path'] or '(none - all defaults)'}\n")
    for sec, keys in ST.SPEC.items():
        print(f'[{sec}]')
        for k, (dv, lo, hi, meaning) in keys.items():
            v = s[sec][k]; mark = '*' if v != d[sec][k] else ' '
            rng = f'{lo} to {hi}' if lo is not None else ''
            print(f'  {mark} {k:28s} = {v!r:<18} default {dv!r:<10} {rng:14s} {meaning}')
        print()


def check(path=None):
    try:
        s = ST.load(path)
    except ValueError as e:
        print('NOT OK - fix these before running the engine:\n' + str(e)); return 1
    changed = [f'{sec}.{k}' for sec in ST.SPEC for k in ST.SPEC[sec] if s[sec][k] != ST.defaults()[sec][k]]
    print(f"OK: {s['_path'] or 'no settings file, defaults used'}")
    print('Changed from v0.9 defaults: ' + (', '.join(changed) if changed else 'none'))
    return 0


def write_defaults(path=None):
    path = path or ST.DEFAULT_PATH
    out = {'_about': 'Engine thresholds. Edit a value, then run: python -m ladder.tune check  and  python -m ladder.regress. '
                     'Every change goes in docs/DECISIONS.md and CHANGELOG.md. Meanings and safe ranges: docs/engine/TUNING.md or python -m ladder.tune show.'}
    for sec, keys in ST.SPEC.items():
        out[sec] = {}
        for k, (dv, lo, hi, m) in keys.items():
            out[sec]['_' + k] = m + (f' Safe range {lo} to {hi}.' if lo is not None else '')
            out[sec][k] = dv
    with open(path, 'w', encoding='utf-8') as f: json.dump(out, f, indent=2, ensure_ascii=False)
    print('written', os.path.abspath(path))


def check_all():
    import glob
    std = os.path.join(os.path.dirname(ST.DEFAULT_PATH))
    bad = check()
    for f in sorted(glob.glob(os.path.join(std, '*.json')) + glob.glob(os.path.join(std, 'price_books', '*.json'))):
        name = os.path.relpath(f, std)
        if name == 'engine_settings.json': continue
        try:
            d = json.load(open(f, encoding='utf-8'))
        except json.JSONDecodeError as e:
            print(f'NOT OK {name}: not valid JSON at line {e.lineno}, column {e.colno}: {e.msg}'); bad = 1; continue
        errs = []
        if name.startswith('rulebook_v'):
            for k, t in d.get('engine_gate', {}).items():
                if t not in (1, 2, 3): errs.append(f'engine_gate.{k} = {t!r} must be 1, 2 or 3')
        if name.startswith(('buyer_', 'collection_')):
            for i, h in enumerate(d.get('layout_habit', [])):
                for k in ('role', 'field', 'expr', 'seen_on'):
                    if k not in h: errs.append(f'layout_habit[{i}] has no "{k}"')
                try: compile(h.get('expr', '0'), name, 'eval')
                except SyntaxError as e: errs.append(f'layout_habit[{i}] expr {h.get("expr")!r}: {e.msg}')
                if h.get('field') not in (None, 'T', 'W', 'L', 'qty'): errs.append(f'layout_habit[{i}] field {h.get("field")!r} must be T, W, L or qty')
        if name == 'llm_prices.json':
            for m, pr in d.get('models', {}).items():
                for k in ('input', 'output', 'cache_read', 'cache_write_5m'):
                    if not isinstance(pr.get(k), (int, float)) or pr[k] < 0: errs.append(f'models.{m}.{k} must be a number >= 0')
        print(('NOT OK ' if errs else 'OK     ') + name + ('' if not errs else ':\n  - ' + '\n  - '.join(errs)))
        bad = bad or bool(errs)
    # prompts for the LLM gateway (D-14): each needs a version, a system text and a schema the API accepts
    for f in sorted(glob.glob(os.path.join(std, 'prompts', '*.json'))):
        name = os.path.relpath(f, std); errs = []
        try:
            d = json.load(open(f, encoding='utf-8'))
        except json.JSONDecodeError as e:
            print(f'NOT OK {name}: not valid JSON at line {e.lineno}, column {e.colno}: {e.msg}'); bad = 1; continue
        for k in ('version', 'system', 'schema'):
            if not d.get(k): errs.append(f'missing "{k}"')
        txt = json.dumps(d.get('schema', {}))
        for word in ('"type": [', '"minimum"', '"maximum"', '"minLength"', '"maxLength"'):
            if word in txt: errs.append(f'schema uses {word.strip(chr(34))}, which structured outputs do not support (use anyOf)')
        print(('NOT OK ' if errs else 'OK     ') + name + ('' if not errs else ':\n  - ' + '\n  - '.join(errs)))
        bad = bad or bool(errs)
    # parametric templates (D-14 step 4): formulas compile and use known names
    from .generate import check_template
    for f in sorted(glob.glob(os.path.join(std, 'templates', '*.json'))):
        name = os.path.relpath(f, std)
        try:
            errs = check_template(json.load(open(f, encoding='utf-8')))
        except json.JSONDecodeError as e:
            errs = [f'not valid JSON at line {e.lineno}, column {e.colno}: {e.msg}']
        print(('NOT OK ' if errs else 'OK     ') + name + ('' if not errs else ':\n  - ' + '\n  - '.join(errs)))
        bad = bad or bool(errs)
    return 1 if bad else 0


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'show'
    arg = sys.argv[2] if len(sys.argv) > 2 else None
    if cmd == 'show': show(arg)
    elif cmd == 'check': sys.exit(check(arg))
    elif cmd == 'check-all': sys.exit(check_all())
    elif cmd == 'write-defaults': write_defaults(arg)
    else: print(__doc__); sys.exit(2)
