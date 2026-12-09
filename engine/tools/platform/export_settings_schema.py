"""Write server/engine_settings.schema.ts: every tunable setting with its default, safe range and meaning, taken from
ladder/settings.py SPEC. The platform's Tuning screen checks values against this file (it cannot run Python).
Run from engine/ after changing SPEC:  python tools/platform/export_settings_schema.py
engine/tests/test_settings_schema.py fails when the file is out of date."""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.abspath(os.path.join(HERE, '..', '..'))
OUT = os.path.abspath(os.path.join(ENGINE, '..', 'server', 'engine_settings.schema.ts'))
sys.path.insert(0, ENGINE)


def schema():
    from ladder.settings import SPEC
    out = {}
    for sec, keys in SPEC.items():
        out[sec] = {}
        for k, (d, lo, hi, meaning) in keys.items():
            kind = 'boolean' if isinstance(d, bool) else 'text' if isinstance(d, str) else 'number'
            out[sec][k] = dict(type=kind, default=d, min=lo, max=hi, meaning=meaning)
    return out


def text():
    # a plain TypeScript module (not a .json import), so every bundler, Vercel's included, can load it
    return ('// GENERATED from engine/ladder/settings.py by engine/tools/platform/export_settings_schema.py - do not edit by hand.\n'
            'const schema = ' + json.dumps(schema(), indent=2) + ' as const;\nexport default schema;\n')


if __name__ == '__main__':
    open(OUT, 'w', encoding='utf-8').write(text())
    print('wrote', OUT)
