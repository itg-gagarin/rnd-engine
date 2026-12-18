"""A made-up R&D working-drawing set as a vector PDF, written by hand (no buyer or R&D data, no PDF library).

Each sheet has the title block of form FR/IG/ITG/IN/RNDV/022 (COMP. NAME, QTY / UNIT, MATERIAL, SHEET), bold sizes with
their dimension lines, optional vertical (rotated) text and a "Premilling" label, as an AutoCAD plot has them. Coordinates
are given top-down in points (as pdfplumber reports them) and turned into PDF coordinates here."""
H, W = 936.0, 612.0


def _esc(s):
    return s.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')


class Sheet:
    def __init__(self):
        self.ops = []

    def text(self, x, top, s, size=10.0, bold=False, vertical=False):
        """horizontal: x left, top of the letters; vertical (read upwards): x of the baseline, top = where the text ends"""
        f = '/F2' if bold else '/F1'
        if vertical:
            base_y = H - top - 0.72 * size * 0 - len(s) * 0.556 * size     # the text runs upwards from here
            self.ops.append(f'BT {f} {size:g} Tf 0 1 -1 0 {x:.2f} {base_y:.2f} Tm ({_esc(s)}) Tj ET')
        else:
            self.ops.append(f'BT {f} {size:g} Tf 1 0 0 1 {x:.2f} {H - top - 0.72 * size:.2f} Tm ({_esc(s)}) Tj ET')
        return self

    def line(self, x0, top0, x1, top1, width=0.4):
        self.ops.append(f'{width:g} w {x0:.2f} {H - top0:.2f} m {x1:.2f} {H - top1:.2f} l S')
        return self

    def dim_h(self, x, top, value, scale, bold=False, size=12.0, label=None):
        """a horizontal dimension: the number, and under it a line value x scale long, centred on the number"""
        s = f'{value:g}'
        tw = len(s) * 0.556 * size
        base = top + 0.72 * size                    # baseline in top-down points
        self.text(x, top, s, size=size, bold=bold)
        if label: self.text(x + tw + 4, top, label, size=size, bold=bold)
        L = value * scale
        cx = x + tw / 2
        self.line(cx - L / 2, base + 3, cx + L / 2, base + 3)
        return self

    def dim_v(self, x, top, value, scale, bold=False, size=12.0):
        """a vertical dimension read upwards: the number at baseline x, a line value x scale long just right of it"""
        s = f'{value:g}'
        th = len(s) * 0.556 * size
        self.text(x, top, s, size=size, bold=bold, vertical=True)
        cy = top + th / 2
        L = value * scale
        self.line(x + 3, cy - L / 2, x + 3, cy + L / 2)
        return self

    def title(self, name=None, qty=None, material=None, sheet=1, item='#99.001 TEST CHEST 1'):
        self.text(53, 778, 'REVISE').text(60, 790, 'NO.').text(143, 777, 'ITEM')
        x = 207
        for w in item.split():
            self.text(x, 774, w, size=15.8, bold=True); x += len(w) * 0.67 * 15.8 + 8
        self.text(144, 797, 'COMP.').text(182, 797, 'NAME').text(470, 797, 'DWG').text(500, 797, 'DATE')
        self.text(144, 814, 'QTY').text(168, 814, '/').text(174, 814, 'UNIT')
        self.text(144, 832, 'MATERIAL').text(528, 847, 'SHEET').text(530, 868, str(sheet), size=19.8)
        for top, v in ((798, name), (815, qty), (832, material)):
            if v:
                x = 222
                for w in v.split():
                    self.text(x, top, w); x += len(w) * 0.67 * 10 + 4
        self.text(432, 906, 'FR/IG/ITG/IN/RNDV/022', size=5.8)
        return self


def write(path, sheets):
    """sheets: list of Sheet. Writes a minimal PDF 1.4 with Helvetica and Helvetica-Bold."""
    objs = ['<< /Type /Catalog /Pages 2 0 R >>', None,
            '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>', '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>']
    kids = []
    for s in sheets:
        stream = '\n'.join(s.ops).encode('latin-1')
        objs.append(f'<< /Length {len(stream)} >>\nstream\n'.encode('latin-1') + stream + b'\nendstream')
        objs.append(f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {W:g} {H:g}] /Contents {len(objs)} 0 R '
                    '/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> >>')
        kids.append(len(objs))
    objs[1] = f'<< /Type /Pages /Kids [{" ".join(f"{k} 0 R" for k in kids)}] /Count {len(kids)} >>'
    out, offs = bytearray(b'%PDF-1.4\n'), []
    for i, o in enumerate(objs, 1):
        offs.append(len(out))
        body = o if isinstance(o, bytes) else o.encode('latin-1')
        out += f'{i} 0 obj\n'.encode() + body + b'\nendobj\n'
    x = len(out)
    out += f'xref\n0 {len(objs) + 1}\n0000000000 65535 f \n'.encode() + b''.join(f'{o:010d} 00000 n \n'.encode() for o in offs)
    out += f'trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n'.encode()
    open(path, 'wb').write(bytes(out))
    return path


def component(name, qty, material, t, w, l, sheet, scale=0.5, extra=()):
    """a component sheet: thickness and width as horizontal bold dimensions, length as a vertical one; plus two plain
    dimensions so the sheet's scale is known"""
    s = Sheet().title(name, qty, material, sheet)
    s.dim_h(120, 480, t, scale, bold=True).dim_h(260, 480, w, scale, bold=True).dim_v(460, 150, l, scale, bold=True)
    s.dim_h(120, 560, 100, scale).dim_h(300, 560, 200, scale)
    for f in extra: f(s)
    return s
