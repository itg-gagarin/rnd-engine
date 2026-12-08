"""Command line: python -m ladder.cli --bom bom.json --dwg-json x.json [--std collection.json] [--rnd rnd.xlsx --sheet "NIGHT STAND"] --out outdir"""
import argparse, json, os
from . import inventory as INV, ladder as LAD, score as SC, mbf as MBF, report as REP

ap = argparse.ArgumentParser()
ap.add_argument('--bom', required=True); ap.add_argument('--dwg-json'); ap.add_argument('--rules', default=os.path.join(os.path.dirname(__file__), '..', 'standards', 'house_rules.json'))
ap.add_argument('--std'); ap.add_argument('--rnd'); ap.add_argument('--sheet', default='NIGHT STAND'); ap.add_argument('--out', required=True); ap.add_argument('--no-mbf', action='store_true')
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
bom = json.load(open(a.bom)); rules = json.load(open(a.rules)); std = json.load(open(a.std)) if a.std else None
inv = INV.inventory(a.dwg_json, os.path.join(a.out, 'img')) if a.dwg_json else None
res = LAD.run(bom, rules, std, inv)
sc = SC.score(res['bom'], SC.rnd_lines(a.rnd, a.sheet)) if a.rnd else None
json.dump(res['bom'], open(os.path.join(a.out, 'bom_final.json'), 'w'), indent=1)
rc = None if a.no_mbf or res['stopped'] else MBF.build(res['bom'], os.path.join(a.out, 'MBF.xlsx'))
REP.write(os.path.join(a.out, 'ladder_report.xlsx'), {'run': dict(res=res, score=sc, inv=inv, recalc=rc)})
print(json.dumps(dict(stopped=res['stopped'], passes=len(res['passes']), fixes=len(res['log']), open=len(res['open']), score=sc['agg'] if sc else None, recalc=(rc or {}).get('status'))))
