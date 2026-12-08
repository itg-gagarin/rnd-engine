import sys,collections; import os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from dtxt import get
def lines(n,box,minlen=20):
    segs,texts,dims=get(n)
    x0,y0,x1,y1=box
    H=collections.Counter();V=collections.Counter();Hs=collections.defaultdict(list);Vs=collections.defaultdict(list)
    for (a,b) in segs:
        if not(x0<=a[0]<=x1 and y0<=a[1]<=y1 and x0<=b[0]<=x1 and y0<=b[1]<=y1): continue
        if abs(a[1]-b[1])<0.3 and abs(a[0]-b[0])>=minlen:
            y=round(a[1],1); H[y]+=abs(a[0]-b[0]); Hs[y].append((round(min(a[0],b[0]),1),round(max(a[0],b[0]),1)))
        if abs(a[0]-b[0])<0.3 and abs(a[1]-b[1])>=minlen:
            x=round(a[0],1); V[x]+=abs(a[1]-b[1]); Vs[x].append((round(min(a[1],b[1]),1),round(max(a[1],b[1]),1)))
    return Hs,Vs
if __name__=='__main__':
    n=sys.argv[1]; box=[float(v) for v in sys.argv[2].split(',')]; ref=[float(v) for v in sys.argv[3].split(',')] if len(sys.argv)>3 else [box[0],box[1]]
    Hs,Vs=lines(n,box,float(sys.argv[4]) if len(sys.argv)>4 else 20)
    print('HORIZONTAL (y rel to ref y=%g): spans x rel'%ref[1])
    for y in sorted(Hs,reverse=True): print(' y=%7.1f'%(y-ref[1]),[(round(a-ref[0],1),round(b-ref[0],1)) for a,b in sorted(set(Hs[y]))][:6])
    print('VERTICAL (x rel to ref x=%g): spans y rel'%ref[0])
    for x in sorted(Vs): print(' x=%7.1f'%(x-ref[0]),[(round(a-ref[1],1),round(b-ref[1],1)) for a,b in sorted(set(Vs[x]))][:6])
