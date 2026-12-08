import json, copy, sys
sys.path.insert(0, '/home/claude/engine')
from ladder import inventory as INV, ladder as LAD, mbf as MBF, report as REP
B = json.load(open('products/ni2_01041/bom_reader.json'))
rules = json.load(open('standards/house_rules.json'))
inv = json.load(open('/home/claude/src/ni2/inventory.json'))
# control: nothing acknowledged -> must stop at rung 0
ctl = LAD.run(dict(B, notes_ack={}), rules, None, inv)
print('CONTROL stopped:', ctl['stopped'], '| open:', [(f['code'], f['sev'], f['msg'][:70]) for f in ctl['open']])
res = LAD.run(B, rules, None, inv)
print('RUN stopped:', res['stopped'], 'passes', [(p['pass_no'], p['rung'], p['fixes']) for p in res['passes']], 'fixes', len(res['log']))
for l in res['log']: print('  ', l['pass_no'], l['code'], l['conf'], l['part'], l['field'], l['old'], '->', l['new'])
print('OPEN:'); [print('  ', f['code'], f['sev'], f['msg'][:200]) for f in res['open']]
json.dump(res['bom'], open('products/ni2_01041/bom_final.json', 'w'), indent=1)
rc_oct = MBF.build(res['bom'], 'products/ni2_01041/NI2-01041_NS_engine_oct2026.xlsx')
print('MBF Oct-2026 prices', rc_oct.get('status'), rc_oct.get('total_errors'))
rc = MBF.build(res['bom'], 'products/ni2_01041/NI2-01041_NS_engine.xlsx', price_book='standards/price_books/april_2025.json')
print('MBF April price book', rc.get('status'), rc.get('total_errors'), 'col', rc['price_book']['column'], 'applied', len(rc['price_book']['applied']), 'missing', rc['price_book']['missing'], 'fx-fix cells', rc['price_book']['fx_fix_cells'])
json.dump(rc['price_book'], open('products/ni2_01041/price_book_applied.json', 'w'), indent=1, default=str)
REP.write('products/ni2_01041/NI2-01041_engine_ladder_report.xlsx', {'Run (NI2-01041)': dict(res=res, score=None, inv=inv)},
          title='ENGINE PASS LADDER - NI2-01041 NIGHTSTAND (BJS COLLECTION), gambar mockup DWG, run 2 (sizes re-measured, April price book), 27 Nov 2026',
          notes=['Rung 0 control: the same run with no notes acknowledged stops with BLOCK on every unread note and the embedded picture.',
                 'No R&D costing exists yet for this product, so there is no score; sizes marked [H] come from labelled dimensions or two views.'])
json.dump(dict(control=ctl['open'], log=res['log'], open=res['open'], passes=[(p['pass_no'], p['rung'], p['fixes']) for p in res['passes']]), open('products/ni2_01041/run_log.json', 'w'), indent=1, default=str)
