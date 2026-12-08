import os
import pickle,sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from jrender import H
n=sys.argv[1]
L=[l.rstrip('\r') for l in open(n+'.dxf',errors='replace').read().split('\n')]
ht={};cur=None;et=None;buf=[]
for i in range(0,len(L)-1,2):
    c=L[i].strip();v=L[i+1]
    if c=='0':
        if cur and buf: ht[cur]=''.join(buf)
        et=v.strip();cur=None;buf=[]
    elif c=='5' and cur is None:
        try: cur=int(v.strip(),16)
        except: pass
    elif c in('1','3') and et in('TEXT','MTEXT','ATTRIB','ATTDEF','DIMENSION'): buf.append(v)
if cur and buf: ht[cur]=''.join(buf)
objs,byh,owned=pickle.load(open(n+'.json.pkl','rb'))
k=0
for o in objs:
    e=o.get('entity')
    if e in('TEXT','MTEXT','ATTRIB') or (e or '').startswith('DIMENSION'):
        h=H(o['handle'])
        if h in ht:
            k+=1
            if e=='MTEXT': o['text']=ht[h]
            elif e in('TEXT','ATTRIB'): o['text_value']=ht[h]
            else: o['user_text']=ht[h]
pickle.dump((objs,byh,owned),open(n+'.json.pkl','wb'))
print(n,'texts',len(ht),'injected',k)
