"""D-68 (plan F6): a PDF drawing (a mock-up or buyer drawing: views with dimensions, no R&D title blocks) made into the engine's
drawing file at true size, on a made-up page (tests/synthetic_pdf.py, no buyer data)."""
import json, math, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'tools', 'dwg'))
import synthetic_pdf as SP
from ladder import pdf_drawing as D

K = 0.5            # 0.5 pt per mm: a 1:2 plot (a mm on paper is 2.83 pt)


def mockup():
    """a front view: a 600 x 400 panel, its width dimensioned "600 Top panel", its height 400, a 300 x 40 rail hatched at
    45 degrees inside it, and 60 shelf lines (a drawing has at least 50 lines)"""
    s = SP.Sheet()
    x0, top = 100, 200                                   # pt: panel at (100, 200) .. (400, 400)
    for a, b, c, d in ((x0, top, x0 + 600 * K, top), (x0 + 600 * K, top, x0 + 600 * K, top + 400 * K),
                       (x0 + 600 * K, top + 400 * K, x0, top + 400 * K), (x0, top + 400 * K, x0, top)):
        s.line(a, b, c, d)
    rx, ry = x0 + 150 * K, top + 100 * K                 # rail 300 x 40 mm, outline and 45-degree hatch inside it
    for a, b, c, d in ((rx, ry, rx + 300 * K, ry), (rx + 300 * K, ry, rx + 300 * K, ry + 40 * K),
                       (rx + 300 * K, ry + 40 * K, rx, ry + 40 * K), (rx, ry + 40 * K, rx, ry)):
        s.line(a, b, c, d)
    h = 40 * K
    for i in range(0, int(300 * K - h), 3):              # lines from the bottom edge up to the top edge at 45 degrees
        s.line(rx + i, ry + h, rx + i + h, ry, width=0.1)
    for i in range(60):
        s.line(x0 + 10, top + 250 * K + i * 1.2, x0 + 200, top + 250 * K + i * 1.2, width=0.1)
    s.dim_h(x0 + 300 * K / 1 - 40, top - 30, 600, K, label='Top panel')
    s.dim_v(x0 + 600 * K + 20, top + 200 * K - 10, 400, K)
    s.dim_h(x0 + 20, top + 400 * K + 20, 150, K)
    s.text(60, 700, 'MATERIAL LIST: TOP PANEL MDF 15 mm + VENEER OAK')
    return s


class PdfDrawing(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.pdf = SP.write(os.path.join(self.tmp, 'mockup.pdf'), [mockup()])

    def test_a_drawing_pdf_is_not_a_sheet_set(self):
        self.assertFalse(D.is_sheet_set(self.pdf))
        sheet = SP.write(os.path.join(self.tmp, 'sheet.pdf'), [SP.component('PANEL', '1', 'MDF', 15, 300, 600, 1)])
        self.assertTrue(D.is_sheet_set(sheet))

    def test_lines_dimensions_and_texts_come_out_in_mm(self):
        from dtxt import get
        base = os.path.join(self.tmp, 'drawing')
        rep = D.to_drawing([self.pdf], base)
        self.assertAlmostEqual(rep['pages'][0]['scale_pt_per_mm'], K, places=3)
        segs, texts, dims = get(base)
        lens = sorted(round(math.dist(a, b)) for a, b in segs)
        self.assertIn(600, lens); self.assertIn(400, lens)              # the panel's edges at true size
        by = {d[2]: d for d in dims}
        self.assertIn('600 Top panel', by)                              # the label stays with its dimension
        self.assertEqual(by['600 Top panel'][1], 600)
        self.assertAlmostEqual(math.dist(*by['600 Top panel'][3]), 600, delta=1)
        self.assertAlmostEqual(math.dist(*by['400'][3]), 400, delta=1)   # a vertical dimension, read upwards
        self.assertTrue(any('MATERIAL LIST' in t[1] for t in texts))    # one text per written line

    def test_hatching_becomes_a_hatched_section_and_leaves_the_lines(self):
        from dtxt import get, hatches
        base = os.path.join(self.tmp, 'drawing')
        D.to_drawing([self.pdf], base)
        hs = hatches(base)
        self.assertEqual(len(hs), 1)
        x0, y0, x1, y1 = hs[0]['box']
        self.assertAlmostEqual(x1 - x0, 300, delta=4); self.assertAlmostEqual(y1 - y0, 40, delta=4)
        segs, _, _ = get(base)
        diag = [s for s in segs if abs(abs(s[1][0] - s[0][0]) - abs(s[1][1] - s[0][1])) < 0.5 and abs(s[1][0] - s[0][0]) > 1]
        self.assertEqual(diag, [])                                      # the hatch lines are not drawn edges

    def test_a_pdf_drawing_runs_the_dwg_read_step(self):
        from ladder import run_product as RP, settings as ST
        import copy
        json.dump(dict(name='synthetic mock-up', pdf=['mockup.pdf'], out='out'), open(os.path.join(self.tmp, 'product.json'), 'w'))
        was = copy.deepcopy(ST.S)
        try:
            S = RP.run(os.path.join(self.tmp, 'product.json'), until=0)
        finally:
            ST.S.clear(); ST.S.update(was)
        self.assertIsNone(S['blocked'])
        self.assertEqual(S['stages']['0 PDF drawing to mm (code)']['dimensions'], 3)
        self.assertGreaterEqual(S['stages']['0 read']['segments'], 60)
        self.assertNotIn('pdf', S)                                      # not a sheet set: no parts read from title blocks


if __name__ == '__main__':
    unittest.main()
