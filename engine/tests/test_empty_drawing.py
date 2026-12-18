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
