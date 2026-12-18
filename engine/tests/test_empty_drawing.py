"""A drawing the reader cannot turn into lines stops before any AI spend, with a reason a person can act on (18 Dec 2026)."""
import json, os, pickle, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from ladder.run_product import empty_drawing_reason


def fake(objs, text=''):
    d = tempfile.mkdtemp()
    p = os.path.join(d, 'drawing.json')
    open(p, 'w').write(json.dumps({'CLASSES': [{'appname': text}] if text else [], 'OBJECTS': objs}))
    pickle.dump((objs, {}, {}), open(p + '.pkl', 'wb'))
    return p


class EmptyDrawing(unittest.TestCase):
    def test_only_the_header_was_read(self):
        msg = empty_drawing_reason(fake([{'object': 'BLOCK_HEADER'}]), 0)
        self.assertIn('read only the file header', msg)

    def test_views_made_of_mechanical_desktop_objects(self):
        objs = [{'entity': 'UNKNOWN_ENT', 'entmode': 2} for _ in range(30)] + [{'entity': 'INSERT', 'entmode': 2}]
        msg = empty_drawing_reason(fake(objs, 'AcMechDwgViewMgmt'), 0)
        self.assertIn('30 Autodesk Mechanical Desktop', msg)
        self.assertIn('Nothing was sent to the AI', msg)

    def test_a_drawing_in_paper_space_only(self):
        msg = empty_drawing_reason(fake([{'entity': 'LINE', 'entmode': 1}]), 3)
        self.assertIn('only 3 drawn lines', msg)


if __name__ == '__main__':
    unittest.main()


class DrawingOnALayout(unittest.TestCase):
    def test_a_drawing_kept_on_a_layout_sheet_is_read_from_that_sheet(self):
        # model space holds one hatch only; the layout 'SAMPLE' holds the drawing as lines and one old-style polyline
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'tools', 'dwg'))
        import dtxt
        objs = [dict(object='LAYOUT', layout_name='Model', block_header=1, handle=10),
                dict(object='LAYOUT', layout_name='SAMPLE', block_header=2, handle=11),
                dict(object='LAYOUT', layout_name='EMPTY', block_header=3, handle=12)]
        objs += [dict(entity='LINE', entmode=0, ownerhandle=2, handle=100 + i, start=[0, i * 10], end=[500, i * 10]) for i in range(60)]
        objs += [dict(entity='POLYLINE_2D', entmode=0, ownerhandle=2, handle=300, flag=1),
                 dict(entity='VERTEX_2D', ownerhandle=300, handle=301, point=[0, 0, 0]), dict(entity='VERTEX_2D', ownerhandle=300, handle=302, point=[100, 0, 0]),
                 dict(entity='VERTEX_2D', ownerhandle=300, handle=303, point=[100, 50, 0])]
        objs += [dict(entity='HATCH', entmode=2, ownerhandle=1, handle=400)]
        byh = {o['handle']: o for o in objs}
        owned = {}
        for o in objs:
            if 'entity' in o: owned.setdefault(o.get('ownerhandle'), []).append(o)
        d = tempfile.mkdtemp(); n = os.path.join(d, 'drawing')
        open(n + '.json', 'w').write('{}')
        pickle.dump((objs, byh, owned), open(n + '.json.pkl', 'wb'))
        ents, where = dtxt.space(n)
        self.assertEqual(where, 'layout SAMPLE')
        segs, _, _ = dtxt.get(n)
        self.assertEqual(len(segs), 60 + 3)                     # 60 lines + the closed polyline's 3 sides


class NotesOfTheDrawingSheet(unittest.TestCase):
    def test_only_the_drawing_sheet_and_its_blocks_give_notes(self):
        from ladder import inventory as INV
        objs = [dict(object='LAYOUT', layout_name='Model', block_header=1, handle=10),
                dict(object='LAYOUT', layout_name='SAMPLE', block_header=2, handle=11),
                dict(object='LAYOUT', layout_name='OTHER', block_header=3, handle=12),
                dict(object='BLOCK_HEADER', name='TITLE', handle=50), dict(object='BLOCK_HEADER', name='UNUSED', handle=51),
                dict(entity='INSERT', ownerhandle=2, block_header=50, handle=60, ins_pt=[0, 0]),
                dict(entity='MTEXT', ownerhandle=2, handle=70, text='Material: MDF with oak veneer, see note', ins_pt=[0, 0]),
                dict(entity='MTEXT', ownerhandle=50, handle=71, text='Finish note: NC lacquer on every visible face', ins_pt=[0, 0]),
                dict(entity='MTEXT', ownerhandle=3, handle=72, text='Material note of another sheet entirely', ins_pt=[0, 0]),
                dict(entity='MTEXT', ownerhandle=51, handle=73, text='Material note in a block placed nowhere', ins_pt=[0, 0])]
        d = tempfile.mkdtemp(); p = os.path.join(d, 'drawing.json')
        json.dump({'OBJECTS': objs}, open(p, 'w'))
        texts = {n['text'] for n in INV.inventory(p, layout='SAMPLE')['notes']}
        self.assertEqual(texts, {'Material: MDF with oak veneer, see note', 'Finish note: NC lacquer on every visible face'})
        self.assertEqual(len(INV.inventory(p)['notes']), 4)                     # a drawing in model space keeps every note
