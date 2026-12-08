import os
"""Fill empty entity names in LibreDWG JSON from type numbers, then cache as jrender pickle."""
import json,sys,pickle
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from jrender import H
T={1:'TEXT',2:'ATTRIB',3:'ATTDEF',4:'BLOCK',5:'ENDBLK',6:'SEQEND',7:'INSERT',8:'MINSERT',10:'VERTEX_2D',11:'VERTEX_3D',15:'POLYLINE_2D',16:'POLYLINE_3D',17:'ARC',18:'CIRCLE',19:'LINE',20:'DIMENSION_ORDINATE',21:'DIMENSION_LINEAR',22:'DIMENSION_ALIGNED',23:'DIMENSION_ANG3PT',24:'DIMENSION_ANG2LN',25:'DIMENSION_RADIUS',26:'DIMENSION_DIAMETER',27:'POINT',31:'SOLID',34:'VIEWPORT',35:'ELLIPSE',36:'SPLINE',40:'RAY',41:'XLINE',44:'MTEXT',45:'LEADER',77:'LWPOLYLINE',78:'HATCH'}
p=sys.argv[1]
d=json.load(open(p,encoding='utf-8',errors='replace')); objs=d['OBJECTS']
for o in objs:
    if 'entity' in o and not o['entity']: o['entity']=T.get(int(o['type']),'T%s'%o['type'])
    if 'object' in o and not o['object']:
        o['object']={48:'BLOCK_CONTROL',49:'BLOCK_HEADER',42:'DICTIONARY',51:'LAYER',53:'STYLE',57:'LTYPE',69:'DIMSTYLE',82:'LAYOUT'}.get(int(o['type']),'O%s'%o['type'])
byh={};owned={}
for o in objs: byh[H(o.get('handle'))]=o
for o in objs:
    if 'entity' in o:
        ow=H(o.get('ownerhandle')) if o.get('ownerhandle') is not None else None
        owned.setdefault(ow,[]).append(o)
pickle.dump((objs,byh,owned),open(p+'.pkl','wb'))
print('ok',len(objs))
