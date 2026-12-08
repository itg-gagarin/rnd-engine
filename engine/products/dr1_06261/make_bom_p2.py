"""Reader pass 2 for DR1 (30 Nov 2026) after the team's manual recheck against the DWG.
Rule applied (new A19): a size MEASURED in the view where the part's edges are drawn beats a label and beats a rule;
a part with no measured geometry is not allowed in the as-drawn breakdown (measure it or flag it).
Each fix below names the view and the DWG lines it was measured on (product mm: X width from left, Y depth from front, Z height from floor)."""
import json
D = '/home/claude/engine/products/dr1_06261/'
b = json.load(open(D + 'bom_reader_p1.json')); P = b['parts']; W0 = 1626
mx = lambda g: [W0 - g[1], W0 - g[0]] + g[2:]
def part(name, dw=None):
    return next(p for p in P if p['name'] == name and (dw is None or p.get('dw', 0) == dw))
def fix(name, geo, note, dw=None, **kw):
    p = part(name, dw); p['geo'] = geo; p['note'] = p.get('note', '') + ' | p2: ' + note; p.pop('no_geo', None); p.update(kw)
# front frame: the rails sit between the stiles' inner faces X 46 / 1580 (front section lines y 430.5 / 455.5 span 46-1580). Pass 1 took X 43-1583 from the plan stile.
fix('frame depan datar (antar laci)', [[46, 1580, 3, 43, 430.5, 455.5], [46, 1580, 3, 43, 669, 694]], 'front section rails X 46-1580 = 1534 (team recheck)', L=1534)
fix('frame depan bawah (apron)', [[46, 1580, 3, 18, 152, 217]], 'between the stiles like the rails, X 46-1580', L=1534)
# side panel: the skin hatch (front section, c30 X 6-13) runs Z 152-876 = 724; the label "731 side panel" disagrees with the drawn section -> measured wins, conflict flagged
fix('panel samp', [[6, 13, 18, 495, 152, 876], [W0 - 13, W0 - 6, 18, 495, 152, 876]], 'skin hatch Z 152-876 = 724; label 731 conflicts (FLAG)', label_conflict='731')
# side frame: stiles (plan c6 Y 18-83 / 430-495) run the full skin height; rails (front-section c6 bands) sit between the stiles Y 83-430 = 347 (team recheck)
st = part('penebal samp tegak'); st.update(qty=4, W=65, L=724, offcut=False, geo=[g for y0, y1 in ((18, 83), (430, 495)) for g in ([13, 23, y0, y1, 152, 876], [W0 - 23, W0 - 13, y0, y1, 152, 876])])
st['note'] += ' | p2: stiles full skin height 724 (2 per side)'
r1 = [p for p in P if p['name'].startswith('penebal samp datar')]
r1[0].update(qty=4, W=70, L=347, geo=[g for z0, z1 in ((371, 441), (594, 664)) for g in ([13, 23, 83, 430, z0, z1], [W0 - 23, W0 - 13, 83, 430, z0, z1])]); r1[0]['note'] += ' | p2: rails between the stiles Y 83-430 = 347'
r1[1].update(qty=4, W=65, L=347, geo=[g for z0, z1 in ((152, 217), (818, 883)) for g in ([13, 23, 83, 430, z0, z1], [W0 - 23, W0 - 13, 83, 430, z0, z1])]); r1[1]['note'] += ' | p2: rails between the stiles'
# runner frames: side section lines y 253/298 (and 492/537, 730/775) span Y 18-455 = 437; joint line at Y 430
fix('frame peluncur samping', [g for z0, z1 in ((253, 298), (492, 537), (730, 775)) for g in ([23, 31, 18, 455, z0, z1], mx([23, 31, 18, 455, z0, z1]))], 'side section Y 18-455 = 437 (joint line at Y 430)', L=437)
# drawers - measured in the side section (x = Y) and front section (x = X)
D1 = dict(xs=[(48.5, 538), (568.5, 1058), (1088, 1577.5)], z0=696.5, fr=(702.5, 862.5), sd=(702.5, 859.5), base=(716, 720), sup=(704.5, 715.5))
D2 = dict(xs=[(48.5, 798), (828, 1577.5)], z0s=(219.5, 458), fr=(225.5, 405.5), sd=(225.5, 402.5), base=(238.5, 242.5), sup=(227.5, 238.5))
for k, d in ((0, D1), (1, D2)):
    zoffs = [0] if k == 0 else [0, 458 - 219.5]
    G = lambda f: [g for dz in zoffs for (x0, x1) in d['xs'] for g in f(x0, x1, dz)]
    fix('papan muka - blk laci', G(lambda x0, x1, dz: [[x0 + 11, x1 - 11, 23, 35, d['fr'][0] + dz, d['fr'][1] + dz], [x0 + 11, x1 - 11, 361, 373, d['fr'][0] + dz, d['fr'][1] + dz]]),
        f"front section box front X {d['xs'][0][0] + 11}-{d['xs'][0][1] - 11}, Z {d['fr'][0]}-{d['fr'][1]} = {d['fr'][1] - d['fr'][0]}", dw=k)
    fix('papan samp laci', G(lambda x0, x1, dz: [[x0 + 11, x0 + 23, 23, 373, d['sd'][0] + dz, d['sd'][1] + dz], [x1 - 23, x1 - 11, 23, 373, d['sd'][0] + dz, d['sd'][1] + dz]]),
        f"side section box side Y 23-373 = 350, Z {d['sd'][0]}-{d['sd'][1]} = {d['sd'][1] - d['sd'][0]} (lower than the front: the front section shows {'154' if k == 0 else '174'} - drawing not consistent, side section used)", dw=k)
    fix('papan dasar laci', G(lambda x0, x1, dz: [[x0 + 18, x1 - 18, 30, 366, d['base'][0] + dz, d['base'][1] + dz]]), 'side section base Y 30-366 = 336; front section X 66.5 - (W - 18)', dw=k)
    fix('frame support laci', G(lambda x0, x1, dz: [[(x0 + x1) / 2 - 20, (x0 + x1) / 2 + 20, 35, 361, d['sup'][0] + dz, d['sup'][1] + dz]] if k == 0 else
                                [[x0 + 231, x0 + 271, 35, 361, d['sup'][0] + dz, d['sup'][1] + dz], [x0 + 478.5, x0 + 518.5, 35, 361, d['sup'][0] + dz, d['sup'][1] + dz]]),
        f"side section support Y 35-361 = 326, Z {d['sup'][0]}-{d['sup'][1]} (12); width 40 from the drawer-bottom detail", dw=k, L=326)
    fix('klos segitiga laci', G(lambda x0, x1, dz: [[x0 + 23, x0 + 35, y0, y1, d['sup'][0] + dz, d['sup'][1] + dz] for y0, y1 in ((35, 74.6), (321.4, 361))]),
        'side section blocks Y 35-74.6 / 321.4-361 = 40 long, 11-12 high', dw=k, L=40)
    fh = 175 if k == 0 else 208.5
    fix('lis muka laci tegak', G(lambda x0, x1, dz: [[x0, x0 + 8, 3, 23, (d.get('z0') or d['z0s'][0]) + dz, (d.get('z0') or d['z0s'][0]) + dz + fh], [x1 - 8, x1, 3, 23, (d.get('z0') or d['z0s'][0]) + dz, (d.get('z0') or d['z0s'][0]) + dz + fh]]),
        f'front section x 48.5 runs the full face height {fh} -> the tegak profiles are full height, the datar between', dw=k, L=fh)
    fw = 489.5 if k == 0 else 749.5
    fix('lis muka laci datar', G(lambda x0, x1, dz: [[x0 + 8, x1 - 8, 3, 23, (d.get('z0') or d['z0s'][0]) + dz, (d.get('z0') or d['z0s'][0]) + dz + 8], [x0 + 8, x1 - 8, 3, 23, (d.get('z0') or d['z0s'][0]) + dz + fh - 8, (d.get('z0') or d['z0s'][0]) + dz + fh]]),
        'datar between the tegak profiles', dw=k, L=fw - 16)
json.dump(b, open(D + 'bom_reader_p2.json', 'w'), indent=1); print('p2 written')
