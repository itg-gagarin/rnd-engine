"""A0 - read EVERYTHING in the DWG before any part is drawn up.
Counts entities by type and returns every note: MTEXT/TEXT anywhere (also outside sheet frames and inside blocks, no de-duplication),
block ATTRIB values (title block), MULTILEADER text, OLE embedded pictures (saved as PNG), PDF / image underlays (listed).
Input: LibreDWG JSON (dwgread -O JSON) prepared by tools/dwgprep.sh (adds .pkl with text injected from the DXF)."""
import os, re, sys, json, pickle, struct, collections, io

FMT = [(r'\\P', '\n'), (r'\\[Ll]', ''), (r'\\[ACcfFHQTWp][^;\\{}]*;', ''), (r'\\S([^;]*)#([^;]*);', r'\1/\2'), (r'\\S([^;]*);', r'\1'), (r'[{}]', '')]


def clean(s):
    s = str(s or '')
    for a, b in FMT: s = re.sub(a, b, s)
    return s.strip()


def _h(h):
    return h[-1] if isinstance(h, list) and h else h


def load(path):
    pk = path + '.pkl'
    if os.path.exists(pk):
        objs = pickle.load(open(pk, 'rb'))[0]
    else:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'dwg'))
        import jfix                                        # repairs damaged values in LibreDWG's output
        objs = jfix.load(open(path, encoding='utf-8', errors='replace').read())[0]['OBJECTS']
    return objs


def dxf_mtext(dxf_path):
    """Full MTEXT strings from the DXF (LibreDWG JSON truncates long MTEXT; back-test #2 lost the hardware list that way).
    Repairs broken multi-line values (continuation lines without a group code) before reading."""
    raw = open(dxf_path, 'rb').read().decode('utf-8', 'replace').split('\n')
    isint = re.compile(r'^\s*-?\d+\s*$'); L = []; i = 0
    while i < len(raw):
        if not isint.match(raw[i]) and L: L[-1] = L[-1].rstrip('\r') + '\\P' + raw[i].rstrip('\r'); i += 1; continue
        L.append(raw[i].rstrip('\r'))
        if i + 1 < len(raw): L.append(raw[i + 1].rstrip('\r'))
        i += 2
    out, i = [], 0
    while i < len(L) - 1:
        if L[i].strip() == '0' and L[i + 1].strip() == 'MTEXT':
            j = i + 2; parts = []
            while j < len(L) - 1 and L[j].strip() != '0':
                if L[j].strip() in ('3', '1'): parts.append(L[j + 1])
                j += 2
            out.append(''.join(parts)); i = j
        else:
            i += 1
    return out


def inventory(json_path, img_dir=None, dxf_path=None, layout=None):
    """layout: the sheet the drawing is read from when model space is empty (dtxt.space): only the texts on that sheet and in
    the blocks placed on it are read (18 Dec 2026: a vanity file's 43 sheets gave 1,301 notes to acknowledge, mostly other
    sheets' title blocks and blocks placed nowhere on the drawing's sheet)"""
    objs = load(json_path)
    byh = {_h(o.get('handle')): o for o in objs if o.get('handle') is not None}
    keep = None                                 # owners whose texts belong to the drawing's sheet
    if layout:
        sheet = next((_h(o.get('block_header')) for o in objs if o.get('object') == 'LAYOUT' and o.get('layout_name') == layout), None)
        if sheet is not None:
            placed = collections.defaultdict(set)
            for o in objs:
                if o.get('entity') == 'INSERT' and o.get('block_header') is not None: placed[_h(o.get('ownerhandle'))].add(_h(o.get('block_header')))
            keep, todo = {sheet}, [sheet]
            while todo:
                for b in placed.get(todo.pop(), ()):
                    if b not in keep: keep.add(b); todo.append(b)
    types = collections.Counter(o.get('entity') or o.get('object') for o in objs)
    inserts = collections.defaultdict(list)
    for o in objs:
        if o.get('entity') == 'INSERT':
            inserts[_h(o.get('block_header'))].append([round(v) for v in (o.get('ins_pt') or [0, 0])[:2]])
    notes, n = [], 0

    def where(o):
        own = _h(o.get('ownerhandle'))
        bh = byh.get(own)
        if bh is not None and bh.get('object') == 'BLOCK_HEADER' and not str(bh.get('name', '')).startswith('*Model'):
            return dict(block=bh.get('name'), placed_at=inserts.get(own, []))
        return dict(at=[round(v) for v in (o.get('ins_pt') or [0, 0])[:2]])

    for o in objs:
        t = o.get('entity')
        txt = None
        if keep is not None and o.get('entity') and _h(o.get('ownerhandle')) not in keep: continue
        if t in ('MTEXT', 'TEXT'):
            txt = o.get('text') or o.get('text_value')
        elif t == 'ATTRIB':
            txt = f"{o.get('tag')}: {o.get('text_value') or o.get('text') or ''}"
        elif t == 'MULTILEADER':
            txt = o.get('ctx.content.txt.default_text')
            ctx = o.get('ctx') if isinstance(o.get('ctx'), dict) else {}
            if not txt and isinstance(ctx.get('content'), dict):
                txt = (ctx['content'].get('txt') or {}).get('default_text')
            if not txt:
                m = re.search(r"default_text'?:? '([^']*)'", str(o))
                txt = m.group(1) if m else '(leader text not decoded - open in CAD)'
        if txt is None: continue
        c = clean(txt)
        if not c: continue
        n += 1
        kind = 'leader' if t == 'MULTILEADER' else ('attribute' if t == 'ATTRIB' else 'text')
        bhn = (byh.get(_h(o.get('ownerhandle'))) or {}).get('name', '')
        if kind == 'text' and str(bhn).startswith('*D'):
            kind = 'dim_label'          # text inside a dimension block: a labelled size, read with the dimensions
        long = len(c) > 60 or '\n' in c
        notes.append(dict(id=f'N{n:03d}', kind=kind, text=c, long=long, **where(o)))
    if dxf_path and os.path.exists(dxf_path):
        full = [clean(re.sub(r'\\p[^;]*;', '', t)) for t in dxf_mtext(dxf_path)]
        for x in notes:
            head = x['text'][:40]
            for t in full:
                if len(t) > len(x['text']) + 5 and t.startswith(head):
                    x['text'] = t; x['completed_from_dxf'] = True; x['long'] = True; break
    pics = []
    for o in objs:
        if o.get('entity') == 'OLE2FRAME' and o.get('data'):
            b = bytes.fromhex(o['data']); k = b.find(bytes.fromhex('D0CF11E0A1B11AE1'))
            info = dict(id=f'OLE{len(pics)+1}', bytes=len(b), at=[round(struct.unpack('<d', b[2 + 8 * i:10 + 8 * i])[0]) for i in range(2)])
            if k >= 0 and img_dir:
                try:
                    import olefile
                    from PIL import Image
                    of = olefile.OleFileIO(io.BytesIO(b[k:]))
                    names = ['/'.join(x) for x in of.listdir()]
                    if '\x01Ole10Native' in names:
                        nat = of.openstream('\x01Ole10Native').read()[4:]
                    elif 'CONTENTS' in names:          # 'Picture (Device Independent Bitmap)'
                        nat = of.openstream('CONTENTS').read()
                    else:
                        nat = b''
                    info['streams'] = names
                    if nat[:2] == b'BM':
                        os.makedirs(img_dir, exist_ok=True); p = os.path.join(img_dir, info['id'] + '.png')
                        Image.open(io.BytesIO(nat)).save(p); info['png'] = p
                except Exception as e:
                    info['error'] = str(e)[:80]
            pics.append(info)
    underlays = [dict(kind=o.get('object'), file=o.get('filename')) for o in objs if o.get('object') in ('PDFDEFINITION', 'IMAGEDEF', 'DWFDEFINITION', 'DGNDEFINITION')]
    must_read = [x for x in notes if x['kind'] != 'dim_label' and (x['kind'] in ('leader', 'attribute') or x['long'] or re.search(r'note|material|catatan|hardware|finish|veneer|solid|mdf|pb |lvl|felt|coakan|cut ?out|connector|hardware|plat', x['text'], re.I))]
    labels = sorted({x['text'] for x in notes if x['kind'] == 'dim_label' and re.search('[A-Za-z]{3}', x['text'])})
    return dict(entity_types=dict(types.most_common()), notes=notes, must_read=must_read, labelled_dims=labels, pictures=pics, underlays=underlays,
                summary=dict(n_notes=len(notes), n_must_read=len(must_read), n_pictures=len(pics), n_underlays=len(underlays)))


if __name__ == '__main__':
    import sys
    r = inventory(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None, sys.argv[3] if len(sys.argv) > 3 else None)
    print(json.dumps(r['summary']))
    for x in r['must_read']: print(x['id'], x['kind'], x.get('block') or x.get('at'), '|', x['text'][:120].replace('\n', ' / '))
    for p in r['pictures']: print(p)
    for u in r['underlays']: print(u)
