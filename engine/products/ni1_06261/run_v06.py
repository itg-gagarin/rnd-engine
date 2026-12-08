"""Engine v0.6 on NI1-06261-2 - IN-SAMPLE rerun (R&D sheet already seen). Six stages with the new controls:
 stage 4 closure gate (every unexplained cluster resolved: part / hardware / turned / written reason with crop),
 stage 4 hardware layer (drawn fasteners counted vs the hardware list),
 stage 5 second redraw 'as R&D would cost it' (buyer layout habits seen on >= 2 products applied, the rest flagged) + habit parts flagged."""
import json, sys, pickle
sys.path.insert(0, '/home/claude/engine')
from ladder import ladder as LAD, mbf as MBF, redraw as RD, reconcile as RC, hardware_detect as HD, rnd_layout as RL
from ladder.checks import Finding
D = 'products/ni1_06261/'
rules = json.load(open('standards/house_rules.json')); std = json.load(open('standards/buyer_BJS.json'))
inv = json.load(open('/home/claude/src/ni1/inventory.json')); V = json.load(open(D + 'views.json'))
segs = pickle.load(open('/home/claude/src/ni1/segs.pkl', 'rb')); RES = json.load(open(D + 'resolutions.json'))
r = LAD.run(json.load(open(D + 'bom_reader_p3.json')), rules, std, inv, rungs=[0, 1, 2]); b = r['bom']     # stages 0-2
RD.write_dxf(b, V['views'], D + 'NI1_redraw_v06.dxf'); RD.draw_png(b, V['views'], segs, D + 'NI1_redraw_vs_dwg_v06.png', 'NI1-06261-2 v0.6')   # stage 3
rec = RC.run(b, V['views'], segs)                                                                                 # stage 4
hw = HD.classify(HD.detect(segs, V['views']), b, V['views']); sug = HD.suggest(hw)
clo = RC.closure(rec, V['views'], b, hw, RES); RC.crops(clo, V['views'], segs, D + 'NI1_stage4_clusters.png', size=90)
unres = [c for c in clo if c['resolved'] == 'UNRESOLVED']
print('stage 4 clusters', len(clo), 'unresolved', len(unres), '| drawn bolts', sug['bolts_total'])
if unres:
    print('BLOCK: stage 5 not allowed'); sys.exit(1)
# stage 5a: hardware from the drawing - raise the bolt line to the drawn count
f5 = HD.findings(sug, b, Finding)
for h in b['hardware']:
    if 'jcbc' in h[0].lower() and h[1] < sug['bolts_total']:
        h[3] = f"{h[3]}; stage 4 hardware layer: {sug['bolts_total']} threaded fasteners drawn (was {h[1]})"; h[1] = sug['bolts_total']
# stage 5b: second redraw 'as R&D would cost it'
fl, dual = RL.apply(b, std, Finding)
r5 = LAD.run(b, rules, std, inv, rungs=[1, 3])          # re-run sizes (dependent strips) + cost
final = r5['bom']
final['packing'] = dict(final.get('packing', {}), set_rows=dict(carton_rate=25000, rows=[['AKSESORIS', 1, 50000], ['POLYFOAM / STIKER', 20, 600], ['CORNER HONEYCOMB', 8, 8500], ['MIDDLE STYROFOAM', 12, 6500], ['PENGIKAT STRAPING BAND', 1, 500]]))
json.dump(final, open(D + 'bom_final_v06.json', 'w'), indent=1)
rc = MBF.build(final, D + 'NI1-06261-2_NS_engine_v06.xlsx', price_book='standards/price_books/april_2025_bjs.json')
print('MBF', rc.get('status'), rc.get('total_errors'))
for f in fl: print('  L', f.sev, f.msg[:150])
for f in f5: print('  R5', f.sev, f.msg[:150])
print('  r5 log', [(l['code'], l['part'], l['field'], l['old'], l['new']) for l in r5['log']][:20])
pickle.dump(dict(rec=rec, hw=hw, sug=sug, clo=clo, dual=dual, fl=[vars(x) for x in fl], f5=[vars(x) for x in f5], r5=r5, rc=rc), open(D + 'run_v06.pkl', 'wb'))
