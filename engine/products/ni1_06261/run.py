"""NI1-06261-2 - six-stage engine run:
 0 read everything  1 parts & sizes (rulebook)  2 material  3 redraw the breakdown  4 reconcile with the DWG  5 adjust and final costing."""
import json, sys, pickle, copy
sys.path.insert(0, '/home/claude/engine')
from ladder import ladder as LAD, mbf as MBF, redraw as RD, reconcile as RC, report as REP
from ladder.checks import Finding, STAGES
D = 'products/ni1_06261/'
rules = json.load(open('standards/house_rules.json')); std = json.load(open('standards/buyer_BJS.json'))
inv = json.load(open('/home/claude/src/ni1/inventory.json')); V = json.load(open(D + 'views.json'))
segs = pickle.load(open('/home/claude/src/ni1/segs.pkl', 'rb'))
out = {}
# control: nothing acknowledged must stop at stage 0
ctl = LAD.run(dict(json.load(open(D + 'bom_reader.json')), notes_ack={}), rules, std, inv, rungs=[0])
print('CONTROL stage 0 stopped:', ctl['stopped'], len(ctl['open']), 'blocks')


def stages_0_4(bom_path, tag):
    B = json.load(open(bom_path))
    r = LAD.run(B, rules, std, inv, rungs=[0, 1, 2])                       # stages 0-2
    b = r['bom']
    RD.write_dxf(b, V['views'], f'{D}NI1_redraw_{tag}.dxf')                  # stage 3
    RD.draw_png(b, V['views'], segs, f'{D}NI1_redraw_vs_dwg_{tag}.png', f'NI1-06261-2 - {tag}: DWG | redraw from breakdown | overlay')
    rec = RC.run(b, V['views'], segs)                                        # stage 4
    f4 = RC.findings(rec, Finding)
    f3, cvn = RC.cost_vs_net(b, Finding)
    lab = RC.labelled(b, {
        '489 drawer box': ('papan muka - blk laci', 'L'), '160 drawer box': ('papan muka - blk laci', 'W'), '350 drawer box': ('papan samp laci', 'L'),
        '475 drawer base': ('papan dasar laci', 'L'), '336 drawer base': ('papan dasar laci', 'W'), '511 drawer face': ('panel muka laci', 'L'), '185 drawer face': ('panel muka laci', 'W'),
        '520 dust panel': ('dust panel', 'L'), '397 dust panel': ('dust panel', 'W'), '560 back panel': ('dinding belakang', 'L'), '190 case back panel': ('dinding belakang', 'W'),
        '432 case side panel': ('panel samp', 'L'), '199 case side panel': ('panel samp', 'W'), '563 base panel': ('panel base', 'L'), '432 bottom side panel': ('panel samp bawah luar', 'L'),
        '210 bottom side panel': ('panel samp bawah luar', 'W'), '573 bottom back panel': ('panel belakang bawah', 'L'), '180 bottom back panel': ('panel belakang bawah', 'W'), '152 bunfeet': ('kaki bunfeet', 'L')})
    return dict(ladder=r, bom=b, reconcile=rec, findings=[vars(f) for f in f4 + f3], cost_vs_net=cvn, labels=lab)


p1 = stages_0_4(D + 'bom_reader.json', 'pass1')
p2 = stages_0_4(D + 'bom_reader_p2.json', 'pass2')
# stage 5: adjusted breakdown -> cost rung -> MBF (BJS price structure, April price sheet as used by BJS R&D)
r5 = LAD.run(p2['bom'], rules, std, inv, rungs=[3])
final = r5['bom']
for k in ('hw_block', 'price_factors'): print(k, final.get(k))
final['packing'] = dict(final.get('packing', {}), set_rows=dict(carton_rate=25000, rows=[['AKSESORIS', 1, 50000], ['POLYFOAM / STIKER', 20, 600], ['CORNER HONEYCOMB', 8, 8500], ['MIDDLE STYROFOAM', 12, 6500], ['PENGIKAT STRAPING BAND', 1, 500]]))
json.dump(final, open(D + 'bom_final.json', 'w'), indent=1)
rc = MBF.build(final, D + 'NI1-06261-2_NS_engine.xlsx', price_book='standards/price_books/april_2025_bjs.json')
print('MBF', rc.get('status'), rc.get('total_errors'), 'price book col', rc.get('price_book', {}).get('column'))
for tag, p in (('pass1', p1), ('pass2', p2)):
    print(f"== {tag}: views", {k: v['explained'] for k, v in p['reconcile']['views'].items()}, '| findings', len(p['findings']))
    for f in p['findings']: print('   ', f['code'], f['msg'][:150])
print('labels pass2:'); [print('   ', l) for l in p2['labels']]
pickle.dump(dict(p1=p1, p2=p2, r5=r5, ctl=ctl, rc=rc), open(D + 'run_all.pkl', 'wb'))
