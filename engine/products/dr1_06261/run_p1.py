import json,sys,pickle
sys.path.insert(0,'/home/claude/engine')
from ladder import ladder as LAD, redraw as RD, reconcile as RC, conventions as CV
from ladder.checks import Finding
D='products/dr1_06261/'
rules=json.load(open('standards/house_rules.json')); std=json.load(open('standards/buyer_BJS.json'))
inv=json.load(open('/home/claude/src/dr1/inventory.json')); V=json.load(open(D+'views.json'))
segs=pickle.load(open('/home/claude/src/dr1/segs.pkl','rb'))
src=sys.argv[1] if len(sys.argv)>1 else 'bom_reader_p1.json'
r=LAD.run(json.load(open(D+src)),rules,std,inv,rungs=[0,1,2]); b=r['bom']
print('stopped',r['stopped'])
for f in r['open']: print('  open',f.get('code'),f.get('sev'),str(f.get('msg'))[:160])
print('log',len(r['log']))
for l in r['log']: print('  ',l['code'],l['part'],l['field'],l['old'],'->',l['new'])
conv=json.load(open('/home/claude/src/dr1/conventions.json'))
f6,rows=CV.check(conv,b,V['views'],Finding,res=json.load(open(D+'conv_resolutions.json')))
print('hatch/xbox rows',len(rows),'uncovered',len(f6))
for f in f6: print('  ',f.msg[:170])
pickle.dump(dict(b=b,r=r,f6=f6,rows=rows),open(D+'p1.pkl','wb'))
