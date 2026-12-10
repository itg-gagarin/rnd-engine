"""What the engine read from a DWG (owner, 10 Dec 2026): drawing_read.xlsx and .png after step 1, and the comparison's
pairing that no longer lists the engine's part as missing when it is there under another name."""
import os, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, '..', 'products', '_example_synthetic', 'out', 'work')


@unittest.skipUnless(os.path.exists(os.path.join(WORK, 'drawing.json.pkl')), 'needs a synthetic engine run')
class ExtractReportTest(unittest.TestCase):
    def test_views_dimensions_and_measured_points_are_written(self):
        import sys
        sys.path.insert(0, os.path.join(HERE, '..', 'tools', 'dwg'))
        import openpyxl
        from dtxt import get
        from ladder import extract_report as XR, inventory as INV
        segs, _, dims = get(os.path.join(WORK, 'drawing'))
        segs = [(tuple(a[:2]), tuple(b[:2])) for a, b in segs]
        self.assertTrue(all(len(d) == 4 for d in dims))                 # value, place, text and the measured points
        d = tempfile.mkdtemp()
        inv = INV.inventory(os.path.join(WORK, 'drawing.json'), os.path.join(d, 'img'))
        ent = XR.write(d, os.path.join(WORK, 'drawing.json'), segs, inv)
        wb = openpyxl.load_workbook(os.path.join(d, 'drawing_read.xlsx'))
        self.assertEqual(wb.sheetnames, ['Summary', 'Views', 'Dimensions', 'Texts', 'Notes and pictures', 'Blocks'])
        self.assertEqual(wb['Views'].max_row - 1, len(ent['groups']))
        self.assertEqual([c.value for c in wb['Dimensions'][1]][:4], ['Id', 'Value (mm)', 'View group', 'Measures'])
        self.assertTrue(os.path.getsize(os.path.join(d, 'drawing_read.png')) > 10000)

    def test_mtext_codes_are_cleaned(self):
        from ladder.extract_report import clean
        self.assertEqual(clean('\\fArial|b0|i0;\\H7.6200;Grain'), 'Grain')


class PairingTest(unittest.TestCase):
    def test_r_and_d_abbreviations_and_longer_engine_names_pair(self):
        from ladder import score as SC
        self.assertEqual(SC.name_sim('penebal tegak', 'penebal samp tegak (panjang)'), 1.0)
        self.assertEqual(SC.name_sim('frame depan datar tgh', 'frame depan datar tengah'), 1.0)
        mine = dict(parts=[dict(id='P1', name='penebal samp tegak (panjang)', role='x', mat='p', T=9, W=80, L=528, qty=4),
                           dict(id='P2', name='frame depan datar tengah', role='x', mat='M', T=18, W=40, L=648.5, qty=1)])
        theirs = [dict(name='frame depan datar tgh', v=('Mahoni', 18, 70, 648, 2)), dict(name='penebal tegak', v=('PB', 9, 80, 595, 4))]
        s = SC.score(mine, theirs)
        self.assertEqual([r['mine'] for r in s['rows']], ['frame depan datar tengah', 'penebal samp tegak (panjang)'])
        self.assertEqual(s['agg']['identified'], 1.0)


if __name__ == '__main__':
    unittest.main()
