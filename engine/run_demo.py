"""Run the pass ladder on AW 4050-4010 three ways and score each against R&D's NIGHT STAND sheet."""
import json, copy, sys
from ladder import inventory as INV, ladder as LAD, score as SC
B0 = json.load(open('products/aw4050/bom_pass4.json'))
B0['counterweight_kg'] = 5.6
B0['notes_ack'].update({'OLE1': 'reference photo (bar pulls) - spec/drawing knob kept', 'OLE2': 'same photo', 'OLE3': 'same photo'})
rules = json.load(open('standards/house_rules.json'))
std = json.load(open('standards/collection_AW_LaurelHills.json'))
inv = INV.inventory('/home/claude/src/aw/aw.json', 'products/aw4050/img')
rd = SC.rnd_lines('/home/claude/src/awr/dec.xlsx', 'NIGHT STAND')
rnd_layout = dict(B0['layout'], source='rnd', W_in=648, D_in=400, drawers=[dict(face_W=427, face_H=205, depth=365, n=2)])
runs = {
 'input (pass 4 as sent)': (B0, None, False),
 'A ladder, drawing layout, house rules': (B0, None, True),
 'B + R&D layout (5 numbers)': (dict(B0, layout=rnd_layout), None, True),
 'C + collection standard sheet': (dict(B0, layout=rnd_layout), std, True),
}
out = {}
for name, (b, s, do) in runs.items():
    res = LAD.run(b, rules, s, inv) if do else dict(bom=b, log=[], passes=[], open=[], stopped=None)
    sc = SC.score(res['bom'], rd)
    out[name] = dict(res=res, score=sc)
    a = sc['agg']
    print(f"{name:42s} id {a['identified']:.0%} mat {a['mat']:.0%} size {a['size']:.0%} qty {a['q']:.0%} part {a['part']:.0%} prec {a['precision']:.0%} | passes {len(res['passes'])} fixes {len(res['log'])} open {len(res['open'])} {res['stopped'] or ''}")
json.dump({k: dict(score=v['score'], log=v['res']['log'], open=v['res']['open'], passes=[dict(pass_no=p['pass_no'], rung=p['rung'], fixes=p['fixes']) for p in v['res']['passes']],
               bom=v['res']['bom']) for k, v in out.items()}, open('products/aw4050/ladder_runs.json', 'w'), indent=1, default=str)

from ladder import report as REP, mbf as MBF
rc = MBF.build(out['A ladder, drawing layout, house rules']['res']['bom'], 'products/aw4050/AW_4050-4010_NS_engine_runA.xlsx')
print('MBF run A recalc:', rc.get('status'), rc.get('total_errors'))
rcB = MBF.build(out['B + R&D layout (5 numbers)']['res']['bom'], 'products/aw4050/AW_4050-4010_NS_engine_runB.xlsx')
print('MBF run B recalc:', rcB.get('status'), rcB.get('total_errors'))
REP.write('products/aw4050/AW_engine_ladder_report.xlsx', {k: dict(res=v['res'], score=v['score'], inv=inv) for k, v in out.items()},
          title='ENGINE PASS LADDER - AW #4050-4010 NIGHT STAND vs R&D (16 Nov 2026)',
          notes=['Run A = what the engine produces today from the DWG with house rules (no R&D input). Run B adds 5 layout numbers from R&D. '
                 'Run C adds a collection construction standard sheet; it was written from this R&D costing, so C is the ceiling, not a forecast.',
                 'Scores: R&D lines auto-matched to engine lines; material exact; T within 0.5; W, L within 5 mm = 1, within 10% = 0.5; qty exact = 1, within 50% = 0.5.'])
print('report ok')
