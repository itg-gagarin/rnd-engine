import sys,re; import os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from jrender import *
def clean(s):
    s=re.sub(r'\\[ACcfFHQTWpL][^;\\{}]*;','',s); s=re.sub(r'\\[Pp]',' | ',s); s=re.sub(r'\\S([^;]*)#([^;]*);',r'\1/\2',s)
    return re.sub(r'[{}]','',s).strip()
MIN_MODEL_LINES=50
def space(n):
    """the entities the drawing is drawn in, and where: model space, or, when model space holds (almost) no lines, the layout
    sheet that holds the most (18 Dec 2026: a vanity file kept the buyer's drawing on its 'SAMPLE' layout and only hatches in
    model space). Returns (entities, name)."""
    import json as _j
    objs,byh,owned=load(n+'.json')
    side=n+'.space'
    if os.path.exists(side):
        name=open(side).read()
        if name=='model': return model(objs),'model'
        lay=[o for o in objs if o.get('object')=='LAYOUT' and o.get('layout_name')==name]
        if lay: return owned.get(H(lay[0]['block_header']),[]),'layout '+name
    segs=[]; walk(model(objs),I,byh,owned,segs,[],[])
    best=('model',model(objs),len(segs))
    if len(segs)<MIN_MODEL_LINES:
        for o in objs:
            if o.get('object')!='LAYOUT' or o.get('layout_name')=='Model' or o.get('block_header') is None: continue
            ents=owned.get(H(o['block_header']),[]); ss=[]
            walk(ents,I,byh,owned,ss,[],[])
            if len(ss)>best[2]: best=(o.get('layout_name'),ents,len(ss))
    try: open(side,'w').write(best[0])
    except OSError: pass
    return best[1],('model' if best[0]=='model' else 'layout '+best[0])
def hatches(n):
    """hatched regions in drawing coordinates, with every block's placement applied: [dict(pattern, box)]"""
    objs,byh,owned=load(n+'.json')
    opts={'hatch_list': []}
    walk(space(n)[0],I,byh,owned,[],[],[],0,opts)
    return opts['hatch_list']
def get(n):
    objs,byh,owned=load(n+'.json')
    segs,texts,dims=[],[],[]
    walk(space(n)[0],I,byh,owned,segs,texts,dims)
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
