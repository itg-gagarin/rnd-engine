"""Engine v0.7 on DR1-06261-1 WIDE DRESSER - BLIND run (no R&D sheet seen). Six stages + v0.7 drawing-convention reader:
 0 read (notes, pictures, material list, HATCH / X-box conventions) | 1 parts & sizes (rulebook gate) | 2 material
 3 redraw from the net boxes | 4 reconcile: lines (closure gate), hatched sections + X-boxes (R6), hardware layer (R5)
 5 adjust: buyer layout habits (L1 / L2) then cost + MBF."""
import json, sys, pickle
sys.path.insert(0, '/home/claude/engine')
from ladder import ladder as LAD, mbf as MBF, redraw as RD, reconcile as RC, hardware_detect as HD, rnd_layout as RL, conventions as CV
from ladder.checks import Finding
D = 'products/dr1_06261/'; S = '/home/claude/src/dr1/'
rules = json.load(open('standards/house_rules.json')); std = json.load(open('standards/buyer_BJS.json'))
inv = json.load(open(S + 'inventory.json')); V = json.load(open(D + 'views.json'))
segs = pickle.load(open(S + 'segs.pkl', 'rb')); RES = json.load(open(D + 'resolutions.json'))
r = LAD.run(json.load(open(D + 'bom_reader_p2.json')), rules, std, inv, rungs=[0, 1, 2]); b = r['bom']          # stages 0-2
conv = CV.read(S + 'dr1.json', segs, V['views'])                                                                  # stage 0b conventions
RD.write_dxf(b, V['views'], D + 'DR1_redraw_v09.dxf'); RD.draw_png(b, V['views'], segs, D + 'DR1_redraw_vs_dwg_v09.png', 'DR1-06261-1 v0.9')   # stage 3
rec = RC.run(b, V['views'], segs)                                                                                 # stage 4 lines
hw = HD.classify(HD.detect(segs, V['views']), b, V['views']); sug = HD.suggest(hw)
clo = RC.closure(rec, V['views'], b, hw, RES); RC.crops(clo, V['views'], segs, D + 'DR1_stage4_clusters_v09.png', size=120)
f6, rows6 = CV.check(conv, b, V['views'], Finding, res=json.load(open(D + 'conv_resolutions.json')))           # stage 4 sections
CV.draw(segs, conv, V['views'], D + 'DR1_hatch_sections_v09.png', ['front', 'side', 'plan_top', 'plan_low'], rows=rows6, dpi=80)
unres = [c for c in clo if c['resolved'] == 'UNRESOLVED']
print('stage 4 clusters', len(clo), 'unresolved', len(unres), '| sections', len(rows6), 'uncovered', len(f6), '| drawn bolts', sug['bolts_total'])
for c in unres: print('  U', c.get('view'), c.get('box') or c.get('bbox'), c.get('n') or c.get('len'))
if unres or f6:
    pickle.dump(dict(clo=clo, rows6=rows6, b=b), open(D + 'stage4_open.pkl', 'wb')); print('BLOCK: stage 5 not allowed'); sys.exit(1)
f5 = HD.findings(sug, b, Finding)
for h in b['hardware']:
    if 'jcbc' in h[0].lower() and h[1] < sug['bolts_total']:
        h[3] = f"{h[3]}; stage 4 hardware layer: {sug['bolts_total']} threaded fasteners drawn (was {h[1]})"; h[1] = sug['bolts_total']
fl, dual = RL.apply(b, std, Finding)                                                                              # stage 5
r5 = LAD.run(b, rules, std, inv, rungs=[1, 3]); final = r5['bom']
final['packing'] = dict(final.get('packing', {}), set_rows=dict(carton_rate=25000, rows=[['AKSESORIS', 1, 50000], ['POLYFOAM / STIKER', 30, 600], ['CORNER HONEYCOMB', 8, 8500], ['MIDDLE STYROFOAM', 16, 6500], ['PENGIKAT STRAPING BAND', 2, 500]]))
json.dump(final, open(D + 'bom_final_v09.json', 'w'), indent=1)
rc = MBF.build(final, D + 'DR1-06261-1_WD_engine_v09.xlsx', price_book='standards/price_books/april_2025_bjs.json')
print('MBF', rc.get('status'), rc.get('total_errors'))
for f in fl: print('  L', f.sev, f.msg[:160])
for f in f5: print('  R5', f.sev, f.msg[:160])
print('  r5 log', [(l['code'], l['part'], l['field'], l['old'], l['new']) for l in r5['log']])
pickle.dump(dict(r=r, conv=conv, rec=rec, hw=hw, sug=sug, clo=clo, rows6=rows6, dual=dual, fl=[vars(x) for x in fl], f5=[vars(x) for x in f5], r5=r5, rc=rc), open(D + 'run_v09.pkl', 'wb'))
from ladder import asdrawn as AD
AD.write_sheet(D + 'DR1-06261-1_WD_engine_v09.xlsx', final)
print('DWG net sheet written')
