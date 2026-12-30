"""D-78: an R&D working-drawing DWG (AutoCAD Mechanical: one layout per sheet) read by code, on a made-up drawing built here in the
shape LibreDWG writes (no buyer or R&D data): title block MTEXT, parts-list proxy text, dimensions in the bold style, a sheet border."""
import os, pickle, struct, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from ladder import dwg_sheets as D, proxy_graphics as PG


def proxy(*texts):
    """a proxy graphic (hex) holding text records (type 11) at (x, y)"""
    recs = b''
    for t, x, y in texts:
        s = t.encode('latin-1') + bytes(1)
        s += bytes(-len(s) % 4)
        body = struct.pack('<9d', x, y, 0, 0, 0, 1, 1, 0, 0) + s
        recs += struct.pack('<ii', 8 + len(body), 11) + body
    return (struct.pack('<ii', 8 + len(recs), len(texts)) + recs).hex()


class Maker:
    def __init__(self):
        self.objs, self.h = [dict(object='DIMSTYLE', handle=[0, 1, 900], name='zKD bsr$0'), dict(object='DIMSTYLE', handle=[0, 1, 901], name='KD kcl$0')], 1000

    def layout(self, name, tab, block_handle):
        self.objs.append(dict(object='LAYOUT', layout_name=name, tab_order=tab, block_header=[5, 1, block_handle], handle=[0, 1, block_handle + 1]))

    def ent(self, owner, **e):
        self.h += 1
        self.objs.append(dict(e, handle=[0, 1, self.h], ownerhandle=[4, 1, owner]))

    def sheet(self, name, tab, owner, comp=None, qty=None, mat=None, bold=(), plain=(), notes=None, sheet_no='7', mark=None, beside=()):
        self.layout(name, tab, owner)
        self.ent(owner, entity='LWPOLYLINE', points=[[26, 15], [211, 15], [211, 317], [26, 317]])
        for t, y in (('COMP. NAME', 49), ('QTY / UNIT', 43.3), ('MATERIAL', 37.2), ('SHEET', 31.6)):
            self.ent(owner, entity='MTEXT', text=t, ins_pt=[60 if t != 'SHEET' else 201.6, y])
        self.ent(owner, entity='MTEXT', text=sheet_no, ins_pt=[197, 23])
        if comp: self.ent(owner, entity='ACMPARTLIST', preview=proxy((comp, 82.2, 48.0)))
        if qty: self.ent(owner, entity='ACMPARTLIST', preview=proxy((qty, 82.1, 42.0)))
        if mat: self.ent(owner, entity='ACMPARTLIST', preview=proxy((mat, 82.2, 36.0)))
        if mark: self.ent(owner, entity='ACMBALLOON', preview=proxy((mark, 200, 305)))
        if notes: self.ent(owner, entity='MTEXT', text='NOTE :\\P' + '\\P'.join(notes), ins_pt=[36, 165])
        for v in bold: self.ent(owner, entity='DIMENSION_LINEAR', dimstyle=[5, 1, 900], act_measurement=v, user_text='zKD bsr$0', text_midpt=[100, 200])
        for v in plain: self.ent(owner, entity='DIMENSION_LINEAR', dimstyle=[5, 1, 901], act_measurement=v, user_text='KD kcl$0', text_midpt=[100, 150])
        for v in beside: self.ent(owner, entity='DIMENSION_LINEAR', dimstyle=[5, 1, 900], act_measurement=v, user_text='zKD bsr$0', text_midpt=[400, 180])

    def save(self, path):
        pickle.dump((self.objs, {}, {}), open(path, 'wb'))
        return path


class DwgSheets(unittest.TestCase):
    def test_proxy_text_records(self):
        self.assertEqual([(t['text'], t['x'], t['y']) for t in PG.texts(proxy(('PANEL', 82.2, 48.0), ('4', 1, 2)))], [('PANEL', 82.2, 48.0), ('4', 1, 2)])
        self.assertEqual(PG.texts('zz'), [])

    def test_layouts_read_like_pdf_sheets(self):
        m = Maker()
        m.layout('Model', 0, 10)
        m.sheet('B', 1, 100, bold=(40, 547, 782), sheet_no='6', mark=None)
        m.ent(100, entity='MTEXT', text='RAKITAN SAMPING', ins_pt=[83, 49]); m.ent(100, entity='MTEXT', text='1 SET', ins_pt=[83, 43])
        m.sheet('4', 2, 200, comp='PANEL SAMPING KANAN', qty='1', mat='MDF + VENEER', bold=(16, 532, 782), plain=(8, 64, 1220), mark='4', sheet_no='11',
                beside=(706,), notes=['BAHAN KELIPATAN 4'])
        m.sheet('1', 3, 300, bold=(16, 532, 782), sheet_no='7', mark='1')                 # title block left empty: the mirror of sheet 11
        m.sheet('S', 4, 400, comp='SINK', qty='1', mat='CERAMIC', bold=(190, 460, 460), sheet_no='12')
        pk = m.save(os.path.join(tempfile.mkdtemp(), 'drawing.json.pkl'))
        self.assertTrue(D.is_sheet_set(pk))
        r = D.read(pk)
        parts = {p['name']: p for p in r['bom']['parts']}
        asm = parts['RAKITAN SAMPING']
        self.assertEqual((asm['role'], asm['T'], asm['W'], asm['L']), ('assembly', 40, 547, 782))
        kanan = parts['PANEL SAMPING KANAN']
        self.assertEqual((kanan['T'], kanan['W'], kanan['L'], kanan['qty'], kanan['mat'], kanan['asm']), (16, 532, 782, 1, 'm', 'RAKITAN SAMPING'))
        self.assertEqual(kanan['pdf']['source'], 'dwg')
        self.assertIn('one strip makes 4 pieces', kanan['note'])                           # 706 lies beside the paper: not a size
        twin = next(p for p in r['bom']['parts'] if 'NO TITLE' in p['name'])
        self.assertEqual((twin['T'], twin['W'], twin['L'], twin['mat'], twin['qty']), (16, 532, 782, 'm', 1))
        self.assertEqual([h[0] for h in r['bom']['hardware']], ['SINK'])
        self.assertTrue(r['bom']['hardware'][0][3].startswith('DWG sheet'))

    def test_not_a_sheet_set(self):
        m = Maker(); m.layout('Layout1', 1, 100); m.ent(100, entity='LINE')
        pk = m.save(os.path.join(tempfile.mkdtemp(), 'drawing.json.pkl'))
        self.assertFalse(D.is_sheet_set(pk))


if __name__ == '__main__':
    unittest.main()
