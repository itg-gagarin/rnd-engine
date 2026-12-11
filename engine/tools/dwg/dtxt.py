import sys,re; import os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from jrender import *
def clean(s):
    s=re.sub(r'\\[ACcfFHQTWpL][^;\\{}]*;','',s); s=re.sub(r'\\[Pp]',' | ',s); s=re.sub(r'\\S([^;]*)#([^;]*);',r'\1/\2',s)
    return re.sub(r'[{}]','',s).strip()
def hatches(n):
    """hatched regions in drawing coordinates, with every block's placement applied: [dict(pattern, box)]"""
    objs,byh,owned=load(n+'.json')
    opts={'hatch_list': []}
    walk(model(objs),I,byh,owned,[],[],[],0,opts)
    return opts['hatch_list']
def get(n):
    objs,byh,owned=load(n+'.json')
    segs,texts,dims=[],[],[]
    walk(model(objs),I,byh,owned,segs,texts,dims)
    return segs,texts,dims
if __name__=='__main__':
    n=sys.argv[1]; pat=sys.argv[2] if len(sys.argv)>2 else '.'
    segs,texts,dims=get(n)
    xs=sorted(p[0] for s in segs for p in s); ys=sorted(p[1] for s in segs for p in s); k=len(xs)
    print('segs',k,'p1-99 box',int(xs[k//100]),int(ys[k//100]),int(xs[-k//100]),int(ys[-k//100]),'dims',len(dims))
    seen=set()
    for p,s,h in sorted(texts,key=lambda t:(-round(t[0][1],-2),t[0][0])):
        c=clean(s)
        if not re.search(pat,c,re.I) or not re.search('[A-Za-z0-9]{2}',c): continue
        key=c[:60]
        if key in seen: continue
        seen.add(key); print(int(p[0]),int(p[1]),c[:150])
