"""An R&D working-drawing set as a DWG (D-78, owner 30 Dec 2026: 'look at the dwg as well, the platform just doesnt works with it').

R&D draws in AutoCAD Mechanical / Mechanical Desktop: model space holds a 3D model the open DWG reader cannot open, and every sheet of
the set is a paper-space layout - the same sheets as the PDF plot (Haven 30: 38 layouts named B, 1, 2, C ...). Each layout is read
here by code into the same sheet record the PDF reader makes (pdf_sheets), so everything after it is shared: twins, other views,
colour notes, bought-in items, the AI check of what code cannot complete.

Where a layout keeps what the sheet prints:
  title block labels and an assembly's values  MTEXT (COMP. NAME / QTY / UNIT / MATERIAL; 'RAKITAN SAMPING KIRI', '1 SET')
  a part's name, quantity, material            AutoCAD Mechanical parts-list objects (ACMPARTLIST): the text of their proxy
                                               graphic, on the label's row (proxy_graphics)
  the sizes                                    dimensions in the bold style (setting pdf.dwg_size_style, 'bsr' = 'KD bsr'),
                                               with their measured value - the drawing's own length, so every size is 'drawn'
  sheet number, corner mark, notes             MTEXT by the SHEET label, the balloon's text, the MTEXT starting 'NOTE'
  product code, name and size                  the overview layout ('PRODUCT SIZE : 762 (W) x 560 (D) x 858 (H)')"""
import pickle, re

from . import pdf_sheets as P
from . import proxy_graphics as PG
from . import settings as ST

LABELS = {'name': ('COMP. NAME', 'COMP NAME'), 'qty': ('QTY / UNIT', 'QTY/UNIT'), 'material': ('MATERIAL',)}


def _h(h):
    return h[-1] if isinstance(h, list) else h


def _clean(t):
    """MTEXT without its formatting codes; paragraphs as new lines"""
    t = str(t or '')
    t = re.sub(r'\\U\+2205', '∅', t)
    t = t.replace('\\P', '\n')
    t = re.sub(r'\\[A-Za-z][^;\\]*;', '', t)
    t = re.sub(r'\\[A-Za-z]', '', t)
    return t.replace('{', '').replace('}', '').replace('\t', ' ').strip()


def load(pkl_path):
    objs, _, _ = pickle.load(open(pkl_path, 'rb'))
    return objs


def layouts(objs):
    """[(layout name, tab order, [entities])] for every paper-space layout, in tab order"""
    owners = {}
    for o in objs:
        if 'entity' in o: owners.setdefault(_h(o.get('ownerhandle')), []).append(o)
    out = []
    for L in objs:
        if L.get('object') != 'LAYOUT' or str(L.get('layout_name', '')).upper() == 'MODEL': continue
        es = owners.get(_h(L.get('block_header') or L.get('block_record')), [])
        out.append((str(L.get('layout_name')), L.get('tab_order') or 0, es, L))
    return [x[:3] + (_frame(x[2], x[3]),) for x in sorted(out, key=lambda x: x[1])]


def _frame(es, layout=None):
    """the sheet's border: the largest rectangle drawn on the layout (Haven 30: 26,15 - 211,317), or the plot window. Anything outside
    it is not printed (sheets 12 and 17 carry bold dimensions beside the paper: 706, 32, 24)"""
    best = None
    lab = next(((e.get('ins_pt') or [0, 0])[:2] for e in es if e['entity'] in ('MTEXT', 'TEXT')
                and re.sub(r'\s+', ' ', _clean(e.get('text'))).upper() in LABELS['name']), None)
    for e in es:
        if e['entity'] != 'LWPOLYLINE' or not e.get('points'): continue
        xs, ys = [q[0] for q in e['points']], [q[1] for q in e['points']]
        b = (min(xs), min(ys), max(xs), max(ys))
        if lab and not (b[0] <= lab[0] <= b[2] and b[1] <= lab[1] <= b[3]): continue     # the border holds the title block
        if best is None or (b[2] - b[0]) * (b[3] - b[1]) > (best[2] - best[0]) * (best[3] - best[1]): best = b
    if best and (best[2] - best[0]) > 100 and (best[3] - best[1]) > 100: return best
    ll, ur = (layout or {}).get('plotsettings.plot_window_ll'), (layout or {}).get('plotsettings.plot_window_ur')
    return (ll[0], ll[1], ur[0], ur[1]) if ll and ur and ur[0] > ll[0] else None


def _inside(fr, x, y, m=2.0):
    return fr is None or (fr[0] - m <= x <= fr[2] + m and fr[1] - m <= y <= fr[3] + m)


def _items(es):
    """every piece of text on a layout with its position: MTEXT and TEXT, and the text of proxy graphics (parts list, balloon)"""
    out = []
    for e in es:
        if e['entity'] in ('MTEXT', 'TEXT') and e.get('text'):
            p = e.get('ins_pt') or [0, 0]
            out.append(dict(text=_clean(e['text']), x=p[0], y=p[1], src=e['entity']))
        elif e.get('preview') and (e['entity'] in ('ACMPARTLIST', 'ACMBALLOON') or e['entity'] == 'UNKNOWN_ENT'):
            for t in PG.texts(e['preview']):
                out.append(dict(text=_clean(t['text']), x=t['x'], y=t['y'], src=e['entity']))
    return out


def is_sheet_set(pkl_path, min_sheets=3):
    """a DWG whose layouts carry R&D's title block (COMP. NAME) on at least min_sheets of them"""
    try:
        objs = load(pkl_path)
    except Exception:
        return False
    n = 0
    for _, _, es, _ in layouts(objs):
        if any(e['entity'] in ('MTEXT', 'TEXT') and 'COMP' in str(e.get('text', '')).upper() and 'NAME' in str(e.get('text', '')).upper() for e in es):
            n += 1
            if n >= min_sheets: return True
    return False


def _field(items, label_names, tol=3.0, width=95.0):
    """the value printed right of a title-block label, on its row (a parts-list text or an MTEXT); None when empty"""
    lab = next((i for i in items if i['text'].upper().replace('  ', ' ') in label_names), None)
    if not lab: return None
    labels = {n for v in LABELS.values() for n in v} | P.TITLE_WORDS
    cands = [i for i in items if abs(i['y'] - lab['y']) <= tol and lab['x'] + 5 < i['x'] < lab['x'] + width
             and i['text'].upper() not in labels and i is not lab]
    if not cands: return None
    return ' '.join(i['text'] for i in sorted(cands, key=lambda i: i['x'])).strip() or None


def _dims(es, hmap, style, fr=None):
    """[(value, label)] of the layout's dimensions, split into the bold size style and the others; label: the text written with it"""
    bold, other = [], []
    for e in es:
        if not e['entity'].startswith('DIMENSION'): continue
        st = str((hmap.get(_h(e.get('dimstyle'))) or {}).get('name') or '')
        v = e.get('act_measurement')
        if not isinstance(v, (int, float)): continue
        at = e.get('text_midpt') or e.get('def_pt') or [0, 0]
        if not _inside(fr, at[0], at[1]): continue           # beside the paper: not on the sheet
        ut = str(e.get('user_text') or '')
        ut = '' if ut == st or ut.endswith(st) and ut[:-len(st)].strip() in ('', '<>') else (ut[:-len(st)] if ut.endswith(st) else ut)
        n = re.search(r'(?<![\w.])(\d+(?:[.,]\d+)?)(?![\w.])', ut.replace('<>', ''))
        val = float(n.group(1).replace(',', '.')) if n and '<>' not in ut else round(float(v), 1)
        rec = dict(value=val, measured=round(float(v), 1), label=_clean(ut.replace('<>', f'{v:g}')))
        (bold if style.lower() in st.lower() else other).append(rec)
    return bold, other


def _notes(items):
    """the NOTE text of a layout as lines, without the bullets"""
    n = next((i for i in items if i['src'] == 'MTEXT' and re.match(r'NOTE\s*:', i['text'], re.I) and len(i['text']) > 8), None)
    if not n: return []
    body = re.sub(r'^NOTE\s*:\s*', '', n['text'], flags=re.I)
    return [x.strip(' \u2022\ufffd·-') for x in re.split(r'\n|\u2022|\ufffd|·', body) if x.strip(' \u2022\ufffd·-')]


def _product(lays):
    for _, _, es, _ in lays:
        txt = [_clean(e.get('text')) for e in es if e['entity'] in ('MTEXT', 'TEXT') and e.get('text')]
        size = next((re.search(r'(\d+(?:\.\d+)?)\s*\(\s*W\s*\)\s*x\s*(\d+(?:\.\d+)?)\s*\(\s*D\s*\)\s*x\s*(\d+(?:\.\d+)?)\s*\(\s*H\s*\)', t, re.I) for t in txt
                     if re.search(r'\(\s*W\s*\).*\(\s*D\s*\).*\(\s*H\s*\)', t, re.I)), None)
        if size:
            code = next((t.lstrip('#') for t in txt if re.fullmatch(r'#\d+[.\d]*', t)), None)
            name = next((t for t in txt if re.search(r'[A-Z]{3,}', t) and '"' in t and len(t) < 60), None)
            return dict(code=code, name=name, size=dict(W=float(size.group(1)), D=float(size.group(2)), H=float(size.group(3))))
    return dict(code=None, name=None, size={})


def read(pkl_path):
    """the whole set, in the shape pdf_sheets.read returns: dict(product, sheets, bom, flags, questions, summary)"""
    objs = load(pkl_path)
    hmap = {_h(o.get('handle')): o for o in objs if o.get('handle') is not None}
    lays = layouts(objs)
    asm_words = [w.strip().upper() for w in str(ST.get('pdf', 'assembly_words')).split(',') if w.strip()]
    mats = P._mat_map()
    style = str(ST.get('pdf', 'dwg_size_style') or 'bsr')
    sheets = []
    for i, (lname, tab, es, fr) in enumerate(lays):
        every = _items(es)
        items = [it for it in every if _inside(fr, it['x'], it['y'], 5)]
        # the parts list keeps a row below the sheet that is not printed: its first number is the part's thickness (Haven 30)
        hidden_t = next((P._f(it['text']) for it in sorted(every, key=lambda it: it['x']) if it['src'] == 'ACMPARTLIST' and fr
                         and it['y'] < fr[1] and re.fullmatch(r'\d+(?:[.,]\d+)?', it['text'])), None)
        has_form = any(it['text'].upper() in LABELS['name'] for it in items)
        name = _field(items, LABELS['name'])
        qty_t = _field(items, LABELS['qty'])
        mat_t = _field(items, LABELS['material'])
        lab = next((it for it in items if it['text'].upper() == 'SHEET'), None)
        sheet_no = None
        if lab:
            below = [it for it in items if it['src'] == 'MTEXT' and re.fullmatch(r'\d+[A-Za-z]?', it['text']) and 0 < lab['y'] - it['y'] < 15 and abs(it['x'] - lab['x']) < 15]
            if below: sheet_no = max(below, key=lambda it: it['y'])['text']
        mark = next((it['text'] for it in items if it['src'] == 'ACMBALLOON'), None)
        if mark is None:          # an assembly sheet: its letter written in the top-right corner
            top = [it for it in items if it['src'] == 'MTEXT' and P.MARK.match(it['text']) and it['y'] > 280 and it['x'] > 180]
            mark = top[0]['text'] if top else None
        s = dict(page=i + 1, sheet=sheet_no, name=name, qty_text=qty_t, material_text=mat_t, kind='other', flags=[], mark=mark,
                 layout=lname, source='dwg')
        bold, other = _dims(es, hmap, style, fr)
        sizes_bold = [d['value'] for d in bold if not re.search(r'premil|veneer', d['label'], re.I)]
        if has_form and not name and len(set(sizes_bold)) >= 2:
            name = s['name'] = f"SHEET {sheet_no or lname} (TITLE BLOCK EMPTY)"; s['blank'] = True
        if name and has_form:
            up = name.upper()
            m = re.match(r'^\s*(\d+(?:[.,]\d+)?)\s*([A-Za-z]*)', qty_t or '')
            s['qty'] = P._f(m.group(1)) if m else None
            s['unit'] = (m.group(2).upper() if m and m.group(2) else 'PCS') if m else None
            s['kind'] = 'assembly' if (s['unit'] in ('SET', 'SETS') or any(up.startswith(a) for a in asm_words)) else 'component'
            s['bold'] = sizes_bold
            mat0 = P.material_code(mat_t, mats) if s['kind'] == 'component' else None
            twl, why = P._sizes(s['bold'], mat0)
            s['sizes'] = twl
            if why and hidden_t and hidden_t in s['bold'] and len(set(s['bold'])) > 3:
                rest = sorted({v for v in s['bold'] if v != hidden_t})[-2:]
                s['sizes'] = sorted([hidden_t] + rest)
                why = (f"{why}; costed as {hidden_t:g} x {rest[0]:g} x {rest[1]:g}: the thickness from the parts list, width and length "
                       'the two largest other bold sizes - check')
            if why:
                s['flags'].append(f'sizes unclear: {why}')
                s['numbers'] = sorted({d['value'] for d in bold + other})     # what the AI check may choose sizes from
            s['premilling'] = sorted({d['value'] for d in bold + other if re.search(r'premil', d['label'], re.I)}) or None
            s['notes'] = _notes(items)
            k = next((re.search(r'BAHAN\s+KELIPATAN\s*(\d+)', n, re.I) for n in s['notes'] if re.search(r'KELIPATAN', n, re.I)), None)
            if k: s['strip_yield'] = int(k.group(1))
            y = next((re.search(r'(\d+)\s*LEMBAR\s*JADI\s*(\d+)\s*PCS', n, re.I) for n in s['notes'] if re.search(r'LEMBAR\s*JADI', n, re.I)), None)
            if y: s['yield'] = dict(sheets=int(y.group(1)), pieces=int(y.group(2)))
            cm, cv = P._colour_notes(s['notes'], mats)
            if cm: s['colour_mat'] = cm
            if cv: s['colour_veneer'] = cv
            if s['qty'] is None: s['flags'].append(f'quantity not readable ({qty_t!r})')
            if s['kind'] == 'component':
                s['mat'] = P.material_code(mat_t, mats)
                if not mat_t: s['flags'].append('no material written')
                elif s['mat'] is None: s['flags'].append(f"material {mat_t!r} has no MBF code (setting pdf.materials): not costed")
            if s.get('blank'):
                s['flags'] = [f for f in s['flags'] if f.startswith('sizes unclear')] + [
                    'title block empty: the sheet gives no name, quantity or material (sizes read from its drawing) - not costed until R&D fills them in']
            # a dimension's value is the drawing's own measurement: drawn, unless the text written on it says another number
            s['drawn'] = {f'{d["value"]:g}': ('drawn' if abs(d['value'] - d['measured']) < 0.6 else 'not to scale') for d in bold}
        elif any('PRODUCT SIZE' in it['text'].upper() for it in items):
            s['kind'] = 'overview'
        sheets.append(s)
    if not any(s['kind'] == 'component' for s in sheets):
        raise P.PdfNotASheetSet('No layout of this DWG has a filled-in title block (COMP. NAME, QTY / UNIT, MATERIAL): it is not an R&D sheet set.')
    P._other_views(sheets)
    product = _product(lays)
    r = dict(product=product, sheets=sheets, **P._parts(sheets, product, asm_words))
    r['bom']['source_pass'] = 'R&D working drawing (DWG layouts)'
    for h in r['bom'].get('hardware') or []:
        if isinstance(h, list) and len(h) > 3 and isinstance(h[3], str): h[3] = h[3].replace('PDF sheet', 'DWG sheet', 1)
    for p in r['bom']['parts']:
        if isinstance(p.get('pdf'), dict):
            p['pdf']['source'] = 'dwg'
            p['note'] = p['note'].replace('PDF sheet', 'DWG sheet', 1)
    return r
