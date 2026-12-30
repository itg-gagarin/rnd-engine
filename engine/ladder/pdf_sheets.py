"""Read an R&D working-drawing set from its vector PDF (code, no AI; D-67, plan F1 and F4).

R&D draws a knock-down set with one sheet per component on the form FR/IG/ITG/IN/RNDV/022. Each sheet's title block states
the component: COMP. NAME, QTY / UNIT and MATERIAL. Its finished sizes are written in bold above the title block. A cut
size, where there is one, is written next to the word "Premilling". An assembly sheet (RAKITAN ..., unit SET) shows how its
components go together. A PDF plotted from AutoCAD keeps all of this as text and lines, so code reads it exactly.

What this module does with each page:
  - words: horizontal words as pdfplumber gives them; vertical (rotated) numbers are put together from their characters and
    read in their own direction (a vertical "640" otherwise comes out as "046");
  - title block: the text to the right of each label, on the label's row;
  - sizes: the distinct bold numbers above the title block: 3 numbers = thickness, width, length (smallest first);
    2 numbers = a square section (the number written more often is the doubled one); anything else is unclear and
    flagged, never guessed;
  - premilling: numbers written next to "Premilling" (the cut size before the part is trimmed to finish);
  - notes: the NOTE lines (sheet yield "1 LEMBAR JADI 8 PCS", edge veneer, assembly instructions);
  - F4 drawn check: every number with its own dimension line gives a scale (line length / number); a bold size agrees
    when its line, at a scale used by at least two other dimensions on the sheet, gives the same number within
    pdf.drawn_tol_mm. A number typed over a dimension does not; nor does a long part R&D drew shortened to fit the sheet, so
    such a size is listed for a person to look at, not flagged as an error.

Output (read()): product (code, name, size), sheets (every page, what was read and what was unclear), parts (an engine parts
file: assemblies, components with T/W/L/qty/mat and their sheet), flags. Nothing is invented: a value the sheet does not
give stays empty and becomes a question."""
import math, os, re
from collections import Counter

from . import settings as ST

NUM = re.compile(r'^\d+(?:[.,]\d+)?$')
# labels of the title block (the form's own words; a set on another form fails loudly, see PdfNotASheetSet)
LABELS = {'name': ('COMP. NAME', 'COMP NAME', 'COMPONENT NAME'), 'qty': ('QTY / UNIT', 'QTY/UNIT', 'QTY / UNIT :'), 'material': ('MATERIAL',)}
TITLE_WORDS = {'REVISE', 'ITEM', 'COMP.', 'QTY', 'MATERIAL', 'DWG', 'DATE', 'MADE', 'BY', 'START', 'PROD.', 'NOTE', 'CHECK.', 'APRVD.', 'SHEET'}
PREMILL = ('PREMILLING', 'PREMILL', 'PRE-MILLING')


class PdfUnreadable(Exception):
    """The PDF has no text to read (a scan or a picture): code cannot read it."""


class PdfNotASheetSet(Exception):
    """The PDF has text but no component title blocks: it is not an R&D working-drawing set on the known form."""


def _f(s):
    try:
        return float(str(s).replace(',', '.'))
    except (TypeError, ValueError):
        return None


def _bold(fontname):
    return 'bold' in str(fontname or '').lower()


def _vertical_words(chars):
    """vertical numbers and words from rotated characters: characters in one column, touching, same font; read in the
    text's own direction (rotated anticlockwise = read upwards, so the lowest character on the page comes first)"""
    cols = {}
    for c in chars:          # not keyed by size: a '.' in '576.5' is a smaller character than the digits (Haven, 23 Dec 2026)
        cols.setdefault((round(c['x0'] * 2) / 2, c['fontname']), []).append(c)
    out = []
    for (x0, font), cs in cols.items():
        cs.sort(key=lambda c: c['top'])
        run = [cs[0]]
        for c in cs[1:] + [None]:
            size = max(ch['size'] for ch in run)
            if c is not None and c['top'] - run[-1]['bottom'] <= 0.35 * max(size, 1):
                run.append(c); continue
            m = run[0].get('matrix') or (0, 1, -1, 0, 0, 0)
            seq = run[::-1] if m[1] > 0 else run          # anticlockwise (b > 0): read from the bottom up
            piece = []
            for ch in seq + [None]:                        # one word per space-separated piece: '506 Finish + Edging' -> 506, Finish ...
                if ch is not None and ch['text'].strip():
                    piece.append(ch); continue
                if piece:
                    out.append(dict(text=''.join(x['text'] for x in piece), x0=min(x['x0'] for x in piece), x1=max(x['x1'] for x in piece),
                                    top=min(x['top'] for x in piece), bottom=max(x['bottom'] for x in piece),
                                    size=max(x['size'] for x in piece), bold=_bold(font), vertical=True))
                piece = []
            if c is not None: run = [c]
    return out


def _angled(c):
    """a character written at an angle (neither horizontal nor vertical): both a and b of its matrix count"""
    m = c.get('matrix') or (1, 0, 0, 1, 0, 0)
    return abs(m[0]) > 0.15 * (abs(m[0]) + abs(m[1])) and abs(m[1]) > 0.15 * (abs(m[0]) + abs(m[1]))


def _angled_words(chars):
    """words written at an angle (Bellawyn sheet 46, 30 Dec 2026: the bold sizes 141 and 42 run at 45 degrees and were read as 1, 4, 1
    and 4, 2): characters of one font and direction on one baseline, in their own reading order, split at gaps and spaces"""
    import math
    groups = {}
    for c in chars:
        m = c['matrix']
        ang = round(math.degrees(math.atan2(m[1], m[0])))
        cos, sin = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        along, across = m[4] * cos + m[5] * sin, -m[4] * sin + m[5] * cos
        groups.setdefault((ang, c['fontname'], round(across / max(0.4 * (c.get('size') or 10), 1))), []).append((along, c))
    out = []
    for (ang, font, _), cs in groups.items():
        cs.sort(key=lambda t: t[0])
        run = []
        for i, (along, c) in enumerate(cs + [(None, None)]):
            gap = along - cs[i - 1][0] if (along is not None and i) else 0
            if c is not None and c['text'].strip() and (not run or gap <= 0.9 * max(c.get('size') or 10, 1)):
                run.append(c); continue
            if run:
                out.append(dict(text=''.join(x['text'] for x in run), x0=min(x['x0'] for x in run), x1=max(x['x1'] for x in run),
                                top=min(x['top'] for x in run), bottom=max(x['bottom'] for x in run),
                                size=max(x.get('size') or 0 for x in run), bold=_bold(font), vertical=True, angled=ang))
            run = [c] if c is not None and c['text'].strip() else []
    return out


def words(page):
    """every word on the page: dict(text, x0, x1, top, bottom, size, bold, vertical); angled text comes as one word (angled=degrees)"""
    up = page.filter(lambda o: o.get('object_type') != 'char' or (o.get('upright', True) and not _angled(o)))
    ws = [dict(text=w['text'], x0=w['x0'], x1=w['x1'], top=w['top'], bottom=w['bottom'], size=w.get('size') or 0,
               bold=_bold(w.get('fontname')), vertical=False)
          for w in up.extract_words(extra_attrs=['fontname', 'size'])]
    return (ws + _vertical_words([c for c in page.chars if not c.get('upright', True) and not _angled(c)])
            + _angled_words([c for c in page.chars if _angled(c)]))


def _rows(ws, tol=3):
    rows = []
    for w in sorted((w for w in ws if not w['vertical']), key=lambda w: (w['top'], w['x0'])):
        for r in rows:
            if abs(r[0]['top'] - w['top']) <= tol: r.append(w); break
        else:
            rows.append([w])
    return [sorted(r, key=lambda w: w['x0']) for r in rows]


def _field(rows, labels):
    """the text right of a label on the label's row, up to a gap of more than 40 pt or the next title-block label"""
    for r in rows:
        toks = [w['text'].upper() for w in r]
        for lab in labels:
            lt = lab.split()
            for i in range(len(toks) - len(lt) + 1):
                if toks[i:i + len(lt)] == lt:
                    last, out = r[i + len(lt) - 1], []
                    for w in r[i + len(lt):]:
                        prev = out[-1] if out else last
                        if w['x0'] - prev['x1'] > 40 or (out and w['text'].upper() in TITLE_WORDS): break
                        if w['text'] in (':',) and not out: continue
                        out.append(w)
                    txt = ' '.join(w['text'] for w in out).strip(' :.')
                    return txt or None, (last['top'] if out or True else None)
    return None, None


def _title_top(ws, page_h):
    tops = [w['top'] for w in ws if not w['vertical'] and w['text'].upper() in ('REVISE', 'ITEM', 'COMP.', 'MATERIAL')]
    return min(tops) - 6 if tops else page_h


def _sizes(bold_nums, mat=None):
    """thickness, width, length from the distinct bold numbers (None when unclear) and why. Two numbers written equally
    often: a sheet board (MDF, PB, LVL, ply) is a square panel (15 x 600 x 600), a solid wood part a square section
    (40 x 40 x 858); with no material it stays unclear (D-69, 18 Dec 2026: a sink support panel was flagged)"""
    vals = [round(v, 1) for v in bold_nums]
    cnt = Counter(vals)
    d = sorted(cnt)
    if len(d) == 3: return d, None
    if len(d) == 2:
        a, b = d
        if cnt[a] == cnt[b]:
            if mat in ('m', 'p', 'l', 'y'): return [a, b, b], None
            from . import woods as WD
            if WD.is_solid(mat): return [a, a, b], None
            return None, f'two sizes {a:g} and {b:g} written equally often: which one is doubled is unclear'
        return ([a, a, b] if cnt[a] > cnt[b] else [a, b, b]), None
    if not d: return None, 'no bold size on the sheet'
    if len(d) == 1: return None, f'only one bold size ({d[0]:g})'
    return None, f'{len(d)} different bold sizes ({", ".join(f"{x:g}" for x in d[:8])}): which three are the part is unclear'


def _premilling(ws, area_top):
    """numbers written next to the word Premilling (same row, or same column for vertical text)"""
    out = []
    marks = [w for w in ws if w['text'].upper().strip('()') in PREMILL and w['top'] < area_top]
    nums = [w for w in ws if NUM.match(w['text']) and w['top'] < area_top]
    for m in marks:
        if m['vertical']:
            near = [n for n in nums if n['vertical'] and abs(n['x0'] - m['x0']) < 2 and 0 <= n['top'] - m['bottom'] < 15 + 0 * n['size']]
            near += [n for n in nums if n['vertical'] and abs(n['x0'] - m['x0']) < 2 and 0 <= m['top'] - n['bottom'] < 15]
        else:
            near = [n for n in nums if not n['vertical'] and abs(n['top'] - m['top']) < 3 and 0 <= m['x0'] - n['x1'] < 15]
        if near: out.append(_f(min(near, key=lambda n: abs(n['x0'] - m['x0']) + abs(n['top'] - m['top']))['text']))
    return sorted({v for v in out if v})


def _note_rows(ws, area_top):
    """the rows of the NOTE block (its heading and the lines under it, as far as they keep its left edge): (rows, left)"""
    rows = _rows([w for w in ws if w['top'] < area_top])
    start = next((i for i, r in enumerate(rows) if r[0]['text'].upper().startswith('NOTE')), None)
    if start is None: return [], None
    left = rows[start][0]['x0']
    out = [rows[start]]
    for r in rows[start + 1:start + 12]:
        prev = out[-1]
        h = max(w['bottom'] - w['top'] for w in prev)
        # a note is a run of closely spaced lines: it ends at a wider gap (Haven page 49 has its NOTE above the drawing)
        if r[0]['x0'] < left - 5 or r[0]['top'] - max(w['bottom'] for w in prev) > 1.0 * h: break
        out.append(r)
    return out, left


def _in_notes(w, note_rows, left):
    """a word of the NOTE block ('1 LEMBAR JADI 8 PCS' written in bold is not a size: Haven, 23 Dec 2026)"""
    return left is not None and not w['vertical'] and w['x0'] >= left - 5 and any(abs(r[0]['top'] - w['top']) <= 2 for r in note_rows)


def _notes(ws, area_top):
    """the NOTE lines of the drawing area, as text"""
    rows = _rows([w for w in ws if w['top'] < area_top])
    start = next((i for i, r in enumerate(rows) if r[0]['text'].upper().startswith('NOTE')), None)
    if start is None: return []
    left = rows[start][0]['x0']
    out = []
    for r in rows[start + 1:start + 12]:
        if r[0]['x0'] < left - 5: break
        t = ' '.join(w['text'] for w in r if w['x0'] >= left - 5).replace('·', '').strip()
        if not t or (NUM.match(t.split()[0]) and len(t.split()) == 1): continue
        out.append(t)
    return out


# ---------------- F4: bold sizes against their own dimension lines
def _segments(page):
    """axis-aligned straight pieces of the page's lines, curves and rectangles: (x0, y0, x1, y1) in pt, top-down y"""
    out = []
    for l in page.lines:
        out.append((l['x0'], l['top'], l['x1'], l['bottom']))
    for c in page.curves:
        pts = c.get('pts') or []
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            out.append((min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)))
    for r in page.rects:
        x0, x1, t, b = r['x0'], r['x1'], r['top'], r['bottom']
        out += [(x0, t, x1, t), (x0, b, x1, b), (x0, t, x0, b), (x1, t, x1, b)]
    h = [s for s in out if abs(s[3] - s[1]) < 0.2 and s[2] - s[0] > 0.5]
    v = [s for s in out if abs(s[2] - s[0]) < 0.2 and s[3] - s[1] > 0.5]
    return _merge(h, 0), _merge(v, 1)


def _merge(segs, axis):
    """join collinear pieces that touch (a line drawn in pieces is one line)"""
    if axis == 0: key = lambda s: (round(s[1], 1), s[0], s[2])
    else: key = lambda s: (round(s[0], 1), s[1], s[3])
    out = []
    for at, a, b in sorted(key(s) for s in segs):
        if out and out[-1][0] == at and a <= out[-1][2] + 0.3: out[-1][2] = max(out[-1][2], b)
        else: out.append([at, a, b])
    return [tuple(s) for s in out]


def _dim_line(w, H, V):
    """the dimension line a number is written on: parallel to the text, just beside it, running past its middle. How far
    'beside' is grows with the text size (a sheet plotted at a large paper size has large text: 1:1 model plots)"""
    h = (w['x1'] - w['x0']) if w['vertical'] else w['size']      # a rotated text's height is its box across
    a, b = 0.15 * max(h, 10), 0.4 * max(h, 10)
    if not w['vertical']:
        cx = (w['x0'] + w['x1']) / 2
        c = [s for s in H if w['bottom'] - a <= s[0] <= w['bottom'] + b and s[1] < cx < s[2] and s[2] - s[1] > (w['x1'] - w['x0'])]
        return max(c, key=lambda s: -abs(s[0] - w['bottom']), default=None)
    cy = (w['top'] + w['bottom']) / 2
    c = [s for s in V if w['x1'] - a <= s[0] <= w['x1'] + b and s[1] < cy < s[2] and s[2] - s[1] > (w['bottom'] - w['top'])]
    c += [s for s in V if w['x0'] - b <= s[0] <= w['x0'] + a and s[1] < cy < s[2] and s[2] - s[1] > (w['bottom'] - w['top'])]
    return max(c, key=lambda s: s[2] - s[1], default=None)


def _fit(found, tol):
    """the sheet's scales: line length = k x number - c (c: the arrowheads, where the line stops short of the extension
    lines). Each scale is fitted on the dimensions it explains (at least 3), the largest group first; a sheet with views at
    different scales gets one per view"""
    left, models = list(range(len(found))), []
    while len(left) >= 3:
        best = None
        for a in left:
            for b in left:
                va, La, vb, Lb = found[a][1], found[a][2], found[b][1], found[b][2]
                if vb - va < 5: continue
                k = (Lb - La) / (vb - va)
                if k <= 0: continue
                c = k * va - La
                inl = [m for m in left if abs((found[m][2] + c) / k - found[m][1]) <= tol]
                err = sum(abs((found[m][2] + c) / k - found[m][1]) for m in inl)
                if best is None or (len(inl), -err) > (len(best[2]), -best[3]): best = (k, c, inl, err)
        if best is None or len(best[2]) < 3: break
        models.append(best[:3])
        left = [m for m in left if m not in best[2]]
    return models


def drawn_check(page, ws, area_top, bold_words, tol=None):
    """F4: each bold number against its own dimension line. Returns {value: 'drawn' | 'not to scale (its line reads N)' | 'no line'}: a long part drawn shortened to fit the sheet is 'not to scale', so this lists sizes for a person to look at; it is not an error"""
    tol = ST.get('pdf', 'drawn_tol_mm', tol)
    H, V = _segments(page)
    found = []                                         # (word, value, line length pt)
    for w in ws:
        if w['top'] >= area_top or not NUM.match(w['text']): continue
        v = _f(w['text'])
        if not v or v <= 0: continue
        s = _dim_line(w, H, V)
        if s: found.append((w, v, s[2] - s[1]))
    models = _fit(found, tol)
    # a dimension with its arrows outside is drawn the full distance (no arrowhead gap): also plain ratio groups (c = 0)
    left = list(range(len(found)))
    while len(left) >= 3:
        best = None
        for a in left:
            k = found[a][2] / found[a][1]
            inl = [m for m in left if abs(found[m][2] / k - found[m][1]) <= tol]
            if best is None or len(inl) > len(best[2]): best = (k, 0.0, inl)
        if len(best[2]) < 3: break
        models.append(best)
        left = [m for m in left if m not in best[2]]
    out = {}
    for b in bold_words:
        v = _f(b['text'])
        i = next((j for j, f in enumerate(found) if f[0] is b), None)
        if i is None:
            out.setdefault(v, 'no line'); continue
        L = found[i][2]
        reads = [(k, c, inl) for k, c, inl in models if len([m for m in inl if m != i]) >= 2]
        if any(abs((L + c) / k - v) <= tol for k, c, _ in reads):
            out[v] = 'drawn'
        elif out.get(v) != 'drawn':
            near = min(((L + c) / k for k, c, _ in reads), key=lambda x: abs(x - v), default=None)
            out[v] = f'not to scale (its line reads {near:.0f})' if near is not None else 'no scale (too few dimensions on the sheet)'
    return out


# ---------------- the whole set
def _mat_map():
    m = {}
    for pair in str(ST.get('pdf', 'materials')).split(','):
        if '=' in pair:
            k, v = pair.split('=', 1); m[k.strip().upper()] = v.strip()
    return m


def material_code(text, table=None):
    """the MBF code for a material written on a sheet; None when the table does not list it"""
    t = re.sub(r'\s+', ' ', str(text or '').upper()).strip()
    if not t: return None
    table = table or _mat_map()
    if t in table: return table[t]
    # the word that comes first decides ('LVL SENGON' is LVL, 'MDF 15 + VENEER' is MDF), the longer one on a tie
    hits = [(m.start(), -len(k), table[k]) for k in table for m in [re.search(r'(^|\W)' + re.escape(k) + r'(\W|$)', t)] if m]
    if hits: return min(hits)[2]
    from . import woods as WD                                # any wood the MBF form prices, by its name (D-69): 'PINUS' -> P
    return WD.code_for(t)


def _product(pages_words):
    """product code, name and size: the overview sheet's PRODUCT SIZE line and the title block's item name (#code NAME)"""
    code = name = None
    size = {}
    for ws in pages_words:
        for r in _rows(ws):
            txt = ' '.join(w['text'] for w in r)
            m = re.search(r'PRODUCT SIZE\s*:?\s*(\d+)\s*\(\s*W\s*\)\s*x\s*(\d+)\s*\(\s*D\s*\)\s*x\s*(\d+)\s*\(\s*H\s*\)', txt, re.I)
            if m and not size: size = dict(W=float(m.group(1)), D=float(m.group(2)), H=float(m.group(3)))
            h = next((j for j, w in enumerate(r) if w['bold'] and w['size'] > 12 and w['text'].startswith('#')), None)
            if not name and h is not None:
                bold = [w['text'] for w in r[h:] if w['bold']]
                name, code = ' '.join(bold), bold[0].lstrip('#') or (bold[1] if len(bold) > 1 else None)
    return dict(code=code, name=name, size=size)


def _shares_word(a, b, skip, asm_words=()):
    """a component belongs to the assembly sheet before it when they share a telling word, or when every word of the component's
    name is in the assembly's name ('FRAME BELAKANG ATAS' in 'RAKITAN FRAME BELAKANG ATAS': all its words are common ones; Haven)"""
    A = {w for w in re.findall(r'[A-Z]+', a.upper()) if w not in skip and len(w) > 2}
    B = {w for w in re.findall(r'[A-Z]+', b.upper()) if w not in skip and len(w) > 2}
    if A & B: return True
    all_a = {w for w in re.findall(r'[A-Z]+', a.upper()) if len(w) > 2 and w not in asm_words}
    all_b = {w for w in re.findall(r'[A-Z]+', b.upper()) if len(w) > 2 and w not in asm_words}
    return bool(all_a) and all_a <= all_b


def _empty_title(s):
    return any(f.startswith('title block empty') for f in s.get('flags') or [])


def _fill_empty(s, current_sheet, named):
    """an empty-title sheet (Haven, 24 Dec 2026: 16 of 43): the drawing still says something. A named sheet with exactly the same
    three sizes is its twin (the left part drawn again for the right, title block not filled): its material and quantity are used, and
    its name with KIRI/KANAN swapped to the assembly's side. Otherwise the assembly sheet's material note ('BAHAN PALET KAYU MAHONI')
    gives the material; the quantity stays unknown. Everything taken this way is flagged for R&D to confirm."""
    t = s.get('sizes')
    twin = next((n for n in named if t and n.get('sizes') == t and n.get('mat')), None) if t else None
    if twin:
        name = twin['name']
        side = (current_sheet or {}).get('name', '').upper()
        for a, b in (('KANAN', 'KIRI'), ('KIRI', 'KANAN')):
            if re.search(rf'\b{a}\b', name) and re.search(rf'\b{b}\b', side) and not re.search(rf'\b{a}\b', side):
                name = re.sub(rf'\b{a}\b', b, name); break
        s['flags'] = [f'title block empty: material and quantity taken from sheet {twin.get("sheet")} ({twin["name"]}), drawn with the same sizes - R&D: confirm']
        return dict(name=f"{name} (SHEET {s.get('sheet') or s['page']}, NO TITLE)", mat=twin['mat'], qty=twin.get('qty'), material_text=twin.get('material_text'))
    mats = _mat_map()
    for n in (current_sheet or {}).get('notes') or []:
        if re.search(r'\bBAHAN\b', n, re.I):
            code = material_code(n, mats)
            if code:
                s['flags'] = [f"title block empty: material from the assembly's note ({n.strip()[:60]}); quantity not written - not costed until R&D fills it in"]
                return dict(name=s['name'], mat=code, qty=None, material_text=n.strip()[:60])
    return None


MARK = re.compile(r'^(?:[A-Z]\d?|\d+[a-z]?)$')


def _mark(ws, page):
    """the part number R&D circles in the top-right corner of a sheet ('B' an assembly, '6' a part, '12a' one added later); None
    when there is none. Not unique on its own: Serena carries 54 on two different parts (30 Dec 2026)."""
    c = [w for w in ws if not w['vertical'] and w['top'] < 0.12 * page.height and w['x0'] > 0.8 * page.width and MARK.match(w['text'])]
    return min(c, key=lambda w: w['top'])['text'] if c else None


COLOUR = re.compile(r'WARNA\s+(.+?)\s+(?:MENGGUNAKAN|PAKAI)\s+(.+)$', re.I)


def _colour_notes(notes, mats):
    """'WARNA WARM WALNUT MENGGUNAKAN MAHONI' / 'WARNA SIERRA OAK MENGGUNAKAN PINUS' (Haven sheets 16, 27): the material depends on
    the colour of the order. Returns ({colour: material code}, {colour: veneer text})."""
    mat, ven = {}, {}
    for n in notes or []:
        for part in re.split(r'[·•]', n):
            m = COLOUR.search(part.strip())
            if not m: continue
            colour, rest = re.sub(r'\s+', ' ', m.group(1).upper()).strip(), m.group(2).strip()
            if re.match(r'VE+NE*R|VEN\b', rest, re.I): ven[colour] = rest      # veneer, also misspelt 'VEENER' (Haven sheet 19b)
            else:
                code = material_code(rest, mats)
                if code: mat[colour] = code
    return mat, ven


def read(pdf_path, pictures_dir=None):
    """the whole set: dict(product, sheets, parts (engine parts file), flags, summary). Raises PdfUnreadable or PdfNotASheetSet."""
    import pdfplumber
    asm_words = [w.strip().upper() for w in str(ST.get('pdf', 'assembly_words')).split(',') if w.strip()]
    mats = _mat_map()
    check = ST.get('pdf', 'check_drawn')
    sheets, all_words = [], []
    with pdfplumber.open(pdf_path) as pdf:
        n_chars = sum(len(p.chars) for p in pdf.pages)
        if n_chars < 20:
            raise PdfUnreadable(f'The PDF has {len(pdf.pages)} page(s) but no text: it is a scan or a picture, which code cannot read. '
                                'Plot the drawing set to PDF from AutoCAD (vector), or upload the DWG.')
        for i, page in enumerate(pdf.pages):
            ws = words(page)
            all_words.append(ws)
            rows = _rows(ws)
            name, _ = _field(rows, LABELS['name'])
            qty_t, _ = _field(rows, LABELS['qty'])
            mat_t, _ = _field(rows, LABELS['material'])
            sheet_no = None
            lab = next((w for w in ws if not w['vertical'] and w['text'].upper() == 'SHEET'), None)
            if lab:
                below = [w for w in ws if not w['vertical'] and re.fullmatch(r'\d+[A-Za-z]?', w['text']) and 0 < w['top'] - lab['bottom'] < 40 and abs(w['x0'] - lab['x0']) < 25]
                if below: sheet_no = min(below, key=lambda w: w['top'])['text']
            area_top = _title_top(ws, page.height)
            s = dict(page=i + 1, sheet=sheet_no, name=name, qty_text=qty_t, material_text=mat_t if mat_t and mat_t.strip('. ') else None,
                     kind='other', flags=[], mark=_mark(ws, page))
            blank = False
            if not name and any(not w['vertical'] and w['text'].upper() == 'COMP.' for w in ws):
                # the form's title block with nothing written in it (Haven sheet 19b, 23 Dec 2026: the right shelf panel was drawn but
                # its name, quantity and material were left out, and the part disappeared): a drawing with sizes is still a part
                nrows, nleft = _note_rows(ws, area_top)
                if len({_f(w['text']) for w in ws if w['bold'] and w['top'] < area_top and NUM.match(w['text']) and _f(w['text']) and not _in_notes(w, nrows, nleft)}) >= 2:
                    name = s['name'] = f"SHEET {sheet_no or i + 1} (TITLE BLOCK EMPTY)"; blank = True; s['blank'] = True
            if name:
                up = name.upper()
                m = re.match(r'^\s*(\d+(?:[.,]\d+)?)\s*([A-Za-z]*)', qty_t or '')
                s['qty'] = _f(m.group(1)) if m else None
                s['unit'] = (m.group(2).upper() if m and m.group(2) else 'PCS') if m else None
                s['kind'] = 'assembly' if (s['unit'] in ('SET', 'SETS') or any(up.startswith(a) for a in asm_words)) else 'component'
                nrows, nleft = _note_rows(ws, area_top)
                bold = [w for w in ws if w['bold'] and w['top'] < area_top and NUM.match(w['text']) and _f(w['text']) and not _in_notes(w, nrows, nleft)]
                s['bold'] = [_f(w['text']) for w in bold]
                mat0 = material_code(s['material_text'], mats) if s['kind'] == 'component' else None
                twl, why = _sizes(s['bold'], mat0)
                s['sizes'] = twl
                if why:
                    s['flags'].append(f'sizes unclear: {why}')
                    # every number written in the drawing area (any font or angle), outside the notes: the AI check may only pick sizes
                    # from these (D-79: Bellawyn writes the sizes of 7 sheets in plain text)
                    s['numbers'] = sorted({_f(w['text']) for w in ws if w['top'] < area_top and NUM.match(w['text']) and _f(w['text'])
                                           and not _in_notes(w, nrows, nleft)})
                s['premilling'] = _premilling(ws, area_top)
                s['notes'] = _notes(ws, area_top)
                y = next((re.search(r'(\d+)\s*LEMBAR\s*JADI\s*(\d+)\s*PCS', n, re.I) for n in s['notes'] if re.search(r'LEMBAR\s*JADI', n, re.I)), None)
                if y: s['yield'] = dict(sheets=int(y.group(1)), pieces=int(y.group(2)))
                k = next((re.search(r'BAHAN\s+KELIPATAN\s*(\d+)', n, re.I) for n in s['notes'] if re.search(r'KELIPATAN', n, re.I)), None)
                if k: s['strip_yield'] = int(k.group(1))         # 'one strip makes n pieces': a cutting yield, not the quantity
                cm, cv = _colour_notes(s['notes'], mats)
                if cm: s['colour_mat'] = cm
                if cv: s['colour_veneer'] = cv
                if s['qty'] is None: s['flags'].append(f'quantity not readable ({qty_t!r})')
                if s['kind'] == 'component':
                    s['mat'] = material_code(s['material_text'], mats)
                    if not s['material_text']: s['flags'].append('no material written')
                    elif s['mat'] is None: s['flags'].append(f"material {s['material_text']!r} has no MBF code (setting pdf.materials): not costed")
                if blank:          # one clear question instead of three: the sheet itself has no name, quantity or material
                    s['flags'] = [f for f in s['flags'] if f.startswith('sizes unclear')] + [
                        'title block empty: the sheet gives no name, quantity or material (sizes read from its drawing) - not costed until R&D fills them in']
                if check and bold:
                    s['drawn'] = {f'{k:g}': v for k, v in drawn_check(page, ws, area_top, bold).items()}
            elif any(w['text'].upper() == 'PRODUCT' for w in ws):
                s['kind'] = 'overview'
            sheets.append(s)
        if pictures_dir and ST.get('pdf', 'page_pictures'):
            os.makedirs(pictures_dir, exist_ok=True)
            for i, page in enumerate(pdf.pages):
                try:
                    im = page.to_image(resolution=130).original.convert('L')     # grey: a line drawing; 130 dpi so the page can be zoomed
                    im.save(os.path.join(pictures_dir, f'page_{i + 1:02d}.png'), optimize=True)
                except Exception:                  # a picture is for the screen only: a page that will not render is skipped
                    pass
    _other_views(sheets)
    comps = [s for s in sheets if s['kind'] == 'component']
    if not comps:
        raise PdfNotASheetSet('No component sheet found: no page has a title block with COMP. NAME, QTY / UNIT and MATERIAL filled in. '
                              'The PDF reader reads R&D working-drawing sets on form FR/IG/ITG/IN/RNDV/022 (one sheet per part). This looks like a mock-up '
                              'or buyer drawing (views with dimensions): its breakdown has to be worked out from the views, which PDFs cannot do yet '
                              '(plan F6). Upload its DWG for the AI flow.')
    product = _product(all_words)
    return dict(product=product, sheets=sheets, **_parts(sheets, product, asm_words))


def _two_woods(text, colours):
    """a material written as alternatives ('PINUS/MAHONI') whose woods are the colour choices' materials"""
    if not text or not colours or not re.search(r'[/,]|\bATAU\b|\bOR\b', str(text), re.I): return False
    mats = _mat_map()
    found = {material_code(x, mats) for x in re.split(r'[/,]|\bATAU\b|\bOR\b', str(text), flags=re.I) if x.strip()}
    return len(found & set(colours.values())) >= 2


def _other_views(sheets):
    """an empty-title sheet that carries a named sheet's corner number and its width and length is another view of that part (Haven
    14a and 15a: the partition panels drawn again with the drawer rails fitted, 67 = 16 + the rail): not a second part. Both checks
    are needed - Serena has one corner number on two different parts."""
    named = {}
    for s in sheets:
        if s['kind'] == 'component' and not s.get('blank') and s.get('mark') and s.get('sizes'):
            named.setdefault(s['mark'], []).append(s)
    for s in sheets:
        if s['kind'] != 'component' or not s.get('blank') or not s.get('mark') or not s.get('sizes'): continue
        hit = next((n for n in named.get(s['mark'], []) if sorted(n['sizes'])[1:] == sorted(s['sizes'])[1:]), None)
        if hit:
            w, l = sorted(hit['sizes'])[1:]
            s['kind'], s['view_of'] = 'view', hit['name']
            s['flags'] = [f"another view of {hit['name']} (sheet {hit.get('sheet')}): the same part number {s['mark']} in the corner and the "
                          f"same {w:g} x {l:g}; not a separate part"]


def _parts(sheets, product, asm_words):
    """an engine parts file from the sheets (see the module note), with flags"""
    use_pre = ST.get('pdf', 'size') == 'premilling'
    total = ST.get('pdf', 'qty_is_total')
    skip = set(asm_words) | {'PANEL', 'FRAME', 'KLOS', 'LIS', 'PROFIL', 'DEPAN', 'BELAKANG', 'ATAS', 'BAWAH', 'TEGAK', 'DATAR', 'KECIL'}
    parts, flags, current, names, veneered = [], [], None, Counter(), []
    for s in sheets:
        names[s['name']] += 1 if s.get('name') else 0
    named = [s for s in sheets if s['kind'] == 'component' and s.get('name') and not _empty_title(s)]
    colours = {}                                  # the product's colour -> material notes, all sheets together
    for s in sheets:
        for c, m in (s.get('colour_mat') or {}).items(): colours.setdefault(c, m)
    colour_parts = []
    bought_words = [w.strip().upper() for w in str(ST.get('pdf', 'bought_words') or '').split(',') if w.strip()]
    bought = []                                   # bought-in items: [name, qty, price, source] like the engine's hardware lines
    current_sheet, chain = None, False         # chain: every component sheet since the assembly sheet belonged to it
    for s in sheets:
        if s['kind'] == 'assembly':
            current_sheet, chain = s, True
            t = s.get('sizes') or [None, None, None]
            current = dict(id=f"A{s['page']:02d}", asm=s['name'], name=s['name'], role='assembly', T=t[0], W=t[1], L=t[2],
                           qty=s.get('qty') or 1, mat='asm', note=f"PDF sheet {s.get('sheet') or '?'} (page {s['page']})",
                           pdf=dict(page=s['page'], sheet=s.get('sheet')))
            parts.append(current)
            continue
        if s['kind'] != 'component': continue
        txt = f"{s.get('name') or ''} {s.get('material_text') or ''}".upper()
        # bought-in only when the material is not a wood or board the form prices (PANEL SUPPORT SINK is MDF: a part, Serena/Haven)
        if not _empty_title(s) and not s.get('mat') and any(re.search(rf'\b{re.escape(w)}\b', txt) for w in bought_words):
            # a stone top, a sink, a metal handle: the sheet is read in full, the item is bought, not cut from wood (Bellawyn sheets 7, 8, 77)
            t = s.get('sizes') or []
            bought.append([s['name'], s.get('qty') or 1, None, f"PDF sheet {s.get('sheet') or '?'} (page {s['page']}): bought-in, "
                           f"{s.get('material_text') or 'material not written'}" + (f", {' x '.join(f'{v:g}' for v in t)} mm" if t else '')])
            s['kind'], s['flags'] = 'bought', ['bought-in item: listed with the hardware for a price, not costed as wood']
            continue
        if _empty_title(s):
            # no name to match: it belongs to the assembly when it is drawn among that assembly's own sheets
            asm = current['asm'] if current and chain else None
            got = _fill_empty(s, current_sheet if asm else None, named)
            if got:
                s = dict(s, name=got['name'], mat=got['mat'], qty=got['qty'], material_text=got['material_text'])
        else:
            asm = current['asm'] if current and _shares_word(s['name'], current['asm'], skip, set(asm_words)) else None
        chain = bool(asm)
        t = s.get('sizes')
        size_from = 'finished (bold)'
        if use_pre and t and s.get('premilling'):
            pre = s['premilling']
            t2 = list(t)                                   # a premilling number replaces the finished size it is closest to
            for v in pre:
                j = min(range(3), key=lambda k: abs(t2[k] - v))
                if 0 < v - t2[j] <= 20: t2[j] = v
            t, size_from = sorted(t2), 'premilling'
        q = s.get('qty')
        if q is not None and not total and asm and current: q = q * (current.get('qty') or 1)
        why = list(s['flags'])
        note = f"PDF sheet {s.get('sheet') or '?'} (page {s['page']}): {s['name']}, {s.get('qty_text') or '?'}, {s.get('material_text') or 'no material'}"
        if s.get('premilling'): note += f"; premilling {', '.join(f'{v:g}' for v in s['premilling'])}"
        if s.get('strip_yield'): note += f"; one strip makes {s['strip_yield']} pieces (BAHAN KELIPATAN)"
        if s.get('notes'): note += '; ' + ' | '.join(s['notes'])[:200]
        p = dict(id=f"S{s['page']:02d}", asm=asm, name=s['name'], role='part', T=t[0] if t else None, W=t[1] if t else None,
                 L=t[2] if t else None, qty=int(q) if q is not None and float(q).is_integer() else q,
                 mat=s.get('mat') or s.get('material_text') or '?', visible=True, note=note[:480],
                 pdf=dict(page=s['page'], sheet=s.get('sheet'), name=s['name'], qty=s.get('qty_text'), material=s.get('material_text'),
                          bold=s.get('bold'), premilling=s.get('premilling'), size_from=size_from, notes=s.get('notes'),
                          drawn=s.get('drawn'), flags=why, mark=s.get('mark'), numbers=s.get('numbers'), **({'yield': s['yield']} if s.get('yield') else {})),
                 locked={k: f"R&D working drawing, sheet {s.get('sheet') or s['page']}" for k in ('T', 'W', 'L')})
        # veneer written with the material ('MDF + VENEER', 'PINUS + VEN'; owner, 23 Dec 2026: 'where is the veneer?'): a board is
        # costed with face and back (as R&D costs a veneered core), solid wood with one face; the sides are not on the sheet, so asked
        if re.search(r'\bVEN(EER)?\b', str(s.get('material_text') or ''), re.I) and p['mat'] not in ('?', None):
            p['veneer'] = [1, 1] if p['mat'] in ('m', 'p', 'l', 'y') else [1, 0]
            p['note'] = (p['note'] + f"; veneer: {'face and back' if p['veneer'] == [1, 1] else 'one face'} (the sheet says {s['material_text']})")[:480]
            veneered.append(p['name'])
        # the material follows the colour of the order: the sheet's own colour note, or a material written as two woods the product's
        # colour notes name ('PINUS/MAHONI' on Haven's back frame). The screen offers the colour once and fills these materials in.
        opts = s.get('colour_mat') or (dict(colours) if _two_woods(s.get('material_text'), colours) else None)
        if opts:
            p['pdf']['colour_options'] = opts
            colour_parts.append(p['name'])
        parts.append(p)
        for f in why: flags.append(dict(page=s['page'], part=s['name'], msg=f))
    for n, c in names.items():
        if n and c > 1: flags.append(dict(page=None, part=n, msg=f'{c} sheets carry the name {n}: check whether one is a revision'))
    loose = [p['name'] for p in parts if p['role'] != 'assembly' and not p['asm']]
    edge = [s['name'] for s in sheets if s.get('kind') in ('component', 'assembly') and any('EDGING' in n.upper() for n in s.get('notes') or [])]
    comps = [p for p in parts if p['role'] != 'assembly']
    pieces = sum(p['qty'] for p in comps if isinstance(p.get('qty'), (int, float)))
    questions = []
    if loose: questions.append(f"{len(loose)} parts have no assembly sheet of their own ({', '.join(loose[:10])}): they are costed without "
                               'assembly finishing. R&D: which assembly do they finish with?')
    if bought:
        questions.append(f"{len(bought)} bought-in item{'s' if len(bought) != 1 else ''} read from their sheets ({', '.join(b[0] for b in bought[:6])}): "
                         'listed with the hardware; give each a price (master data price list or the Costing page).')
    if colour_parts:
        questions.append('The material depends on the colour of the order (' + ', '.join(f'{c} = {m}' for c, m in colours.items()) + f') on {len(colour_parts)} part'
                         f"{'s' if len(colour_parts) != 1 else ''} ({', '.join(colour_parts[:8])}{' ...' if len(colour_parts) > 8 else ''}): choose the colour on the Costing page.")
    views = [s for s in sheets if s['kind'] == 'view']
    if views:
        questions.append(f"{len(views)} sheet{'s are' if len(views) != 1 else ' is'} another view of a part already listed (" +
                         ', '.join(f"sheet {v.get('sheet')} = {v['view_of']}" for v in views) + '): not costed again. R&D: confirm.')
    if veneered: questions.append(f"Veneer is written with the material on {', '.join(veneered[:10])}{' ...' if len(veneered) > 10 else ''}: costed on face and back "
                                  'for boards, one face for solid wood (the sheet does not say which sides). R&D: confirm the sides.')
    if edge: questions.append(f"Edge veneer is written on {', '.join(edge)}: the PDF reader does not cost edge veneer yet. R&D: add it.")
    sz = dict(product.get('size') or {})
    if not sz:                                     # no PRODUCT SIZE line: the largest part, so the size checks have a bound (said below)
        big = sorted((x for p in comps for x in (p.get('T'), p.get('W'), p.get('L')) if isinstance(x, (int, float))), reverse=True)[:3]
        sz = dict(zip(('H', 'W', 'D'), big + [None] * (3 - len(big))))
        questions.append('No PRODUCT SIZE line on the overview sheet: the size checks used the largest parts instead. R&D: give the product size.')
    bom = dict(product=product.get('name') or product.get('code') or 'PDF drawing set', source_pass='R&D working drawing (PDF)',
               size=dict(W=sz.get('W'), D=sz.get('D'), H=sz.get('H')), parts=parts, veneer=[],
               layout=dict(top_T=0, feet_H=0, drawers=[], source='R&D working drawing (PDF): the layout numbers of a buyer drawing do not apply'),
               veneer_codes={'face': 9, 'back': 31, 'edge': 9}, hardware=bought, packing={}, hw_block='hardware', price_factors={},
               from_pdf=dict(code=product.get('code'), sheets=len(sheets), components=len(comps), pieces=pieces))
    summary = dict(pages=len(sheets), component_sheets=len(comps), assembly_sheets=sum(1 for p in parts if p['role'] == 'assembly'),
                   pieces=pieces, unclear=sum(1 for p in comps if p['pdf']['flags']), other_views=len(views), colours=colours or None,
                   bought_in=len(bought),
                   sizes=sum(3 for p in comps if p.get('T') is not None),
                   sizes_drawn=sum(1 for p in comps for v in (p['pdf'].get('drawn') or {}).values() if v == 'drawn'),
                   sizes_not_checked=sum(1 for p in comps for v in (p['pdf'].get('drawn') or {}).values() if v != 'drawn'))
    return dict(bom=bom, flags=flags, questions=questions, summary=summary)


def answer_key(read_result):
    """F5: the parts of an R&D PDF as comparison lines (the same shape as score.rnd_lines)"""
    from .score import MATW, MATB
    out = []
    for p in read_result['bom']['parts']:
        if p['role'] == 'assembly' or not p.get('qty') or p.get('T') is None: continue
        m = p['mat']
        from .score import wood_or_board
        out.append(dict(row=p['pdf']['page'], name=p['name'], v=(wood_or_board(m) or m, p['T'], p['W'], p['L'], p['qty'])))
    return out


def to_xlsx(r, path):
    """what was read from every sheet, for a person to check against the PDF"""
    import openpyxl
    from openpyxl.styles import Font, PatternFill
    wb = openpyxl.Workbook()
    ws = wb.active; ws.title = 'Parts from PDF'
    head = ['Page', 'Sheet', 'Kind', 'Name', 'Qty / unit', 'Material', 'Code', 'T', 'W', 'L', 'Bold numbers', 'Premilling', 'Drawn check', 'Unclear', 'Notes']
    ws.append(head)
    for c in ws[1]: c.font = Font(bold=True)
    red = PatternFill('solid', fgColor='F8D7DA')
    for s in r['sheets']:
        t = s.get('sizes') or [None] * 3
        drawn = s.get('drawn') or {}
        ws.append([s['page'], s.get('sheet'), s['kind'], s.get('name'), s.get('qty_text'), s.get('material_text'), s.get('mat'), *t,
                   ', '.join(f'{v:g}' for v in s.get('bold') or []), ', '.join(f'{v:g}' for v in s.get('premilling') or []),
                   ', '.join(f'{k}: {v}' for k, v in drawn.items()), '; '.join(s.get('flags') or []), ' | '.join(s.get('notes') or [])[:300]])
        if s.get('flags'):
            for c in ws[ws.max_row]: c.fill = red
    for col, w in zip('ABCDEFGHIJKLMNO', (6, 6, 11, 30, 10, 18, 6, 7, 7, 7, 22, 12, 34, 40, 60)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = 'A2'
    wb.save(path)
