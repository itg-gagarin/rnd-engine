import os
"""Fill empty entity names in LibreDWG JSON from type numbers, then cache as jrender pickle.
LibreDWG sometimes writes values that are not JSON (a broken number as nan / -nan / inf, an empty value ": ,", a bad
escape in a text). Such a value is replaced by null (a bad escape by a plain backslash) and counted, so one damaged entity
does not stop the whole drawing; the count is printed and kept in name.json.repairs. Control characters inside texts
(which Excel refuses, and which reached the MBF through the AI's part notes) are removed the same way."""
import json,re,sys,pickle
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from jrender import H
T={1:'TEXT',2:'ATTRIB',3:'ATTDEF',4:'BLOCK',5:'ENDBLK',6:'SEQEND',7:'INSERT',8:'MINSERT',10:'VERTEX_2D',11:'VERTEX_3D',15:'POLYLINE_2D',16:'POLYLINE_3D',17:'ARC',18:'CIRCLE',19:'LINE',20:'DIMENSION_ORDINATE',21:'DIMENSION_LINEAR',22:'DIMENSION_ALIGNED',23:'DIMENSION_ANG3PT',24:'DIMENSION_ANG2LN',25:'DIMENSION_RADIUS',26:'DIMENSION_DIAMETER',27:'POINT',31:'SOLID',34:'VIEWPORT',35:'ELLIPSE',36:'SPLINE',40:'RAY',41:'XLINE',44:'MTEXT',45:'LEADER',77:'LWPOLYLINE',78:'HATCH'}
BAD_NUM = re.compile(r'(?<=[\s\[:,])-?(?:nan|inf|infinity)(?:\([a-z]*\))?(?=\s*[,\]}\n])', re.I)
MAX_FIXES = 5000


CTRL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f]')


def _clean(o, n):
    """drop control characters from every text (escaped ones such as \\u0001 are only visible after parsing)"""
    if isinstance(o, str):
        c = CTRL.sub('', o)
        if c != o: n[0] += 1
        return c
    if isinstance(o, list): return [_clean(x, n) for x in o]
    if isinstance(o, dict): return {k: _clean(v, n) for k, v in o.items()}
    return o


def load(text):
    """(data, repairs): parse LibreDWG JSON, repairing values that are not JSON one by one."""
    text, n = BAD_NUM.subn('null', text)
    fixes = [f'{n} broken numbers (nan / inf)'] if n else []
    for _ in range(MAX_FIXES):
        try:
            d = json.loads(text, strict=False)
            k = [0]; d = _clean(d, k)
            if k[0]: fixes.append(f'{k[0]} texts with control characters cleaned')
            return d, fixes
        except json.JSONDecodeError as e:
            i = e.pos
            line = text.count('\n', 0, i) + 1
            if e.msg.startswith('Expecting value'):
                j = i
                while j < len(text) and text[j] not in ',]}\n': j += 1
                bad = text[i:j].strip()
                text = text[:i] + 'null' + text[j:]
                fixes.append(f'line {line}: value {bad[:40]!r} -> null')
            elif e.msg.startswith('Invalid \\escape'):
                text = text[:i] + '\\' + text[i:]
                fixes.append(f'line {line}: bad escape in a text')
            else:
                raise
    raise ValueError(f'more than {MAX_FIXES} damaged values in the DWG reader output')


def main(p):
    d, repairs = load(open(p,encoding='utf-8',errors='replace').read()); objs=d['OBJECTS']
    if repairs:
        open(p + '.repairs', 'w').write('\n'.join(repairs))
        print(f'repaired {len(repairs)} damaged values in the DWG reader output', file=sys.stderr)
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


if __name__ == '__main__':
    main(sys.argv[1])
