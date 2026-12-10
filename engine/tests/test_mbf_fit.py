"""The MBF form has fixed room (owner's failed run, 10 Dec 2026: the costing step stopped with "exit status 1").
An AI draft is fitted into it without changing totals, control characters are dropped, and what cannot fit says why."""
import os, subprocess, sys, tempfile, unittest

from ladder import mbf as MBF

HERE = os.path.dirname(os.path.abspath(__file__))
P = lambda name, q=1, T=18, W=40, L=500: (name, T, W, L, q, 'M', None, '')


class FitTest(unittest.TestCase):
    def test_what_fits_is_left_alone(self):
        C = [('asm', 'RAKITAN A', 0, 0, 0, 1, None, ''), P('rail'), None]
        self.assertEqual(MBF.fit(C, [], []), (C, [], [], []))

    def test_too_long_drops_blank_rows_then_merges_the_same_part_in_the_same_assembly(self):
        C = []
        for a in range(3):
            C += [('asm', f'RAKITAN {a}', 0, 0, 0, 1, None, '')] + [P('rail', 2)] * 50 + [P('post', 1)] + [None]
        C2, _, _, notes = MBF.fit(C, [], [])
        self.assertEqual(notes, ['blank rows between assemblies dropped', 'repeated parts merged'])
        self.assertEqual(len(C2), 9)                       # 3 assemblies x (heading, rail, post)
        self.assertEqual([c[4] for c in C2 if c[0] == 'rail'], [100, 100, 100])   # quantities added inside each assembly

    def test_veneer_and_hardware_merge_with_every_count_added(self):
        V = [('top', 450, 600, 1, 1, 0)] * 60
        HW = [('Screw 4x30', 8, None, 'rule'), ('screw 4x30 ', 4, None, 'rule')] * 40
        _, V2, HW2, _ = MBF.fit([], V, HW)
        self.assertEqual(V2, [('top', 450, 600, 60, 60, 0)])
        self.assertEqual(HW2, [('Screw 4x30', 480, None, 'rule')])

    def test_what_cannot_fit_says_which_list_and_by_how_much(self):
        with self.assertRaises(ValueError) as e:
            MBF.fit([], [(f'panel {i}', 400, 500 + i, 1, 1, 0) for i in range(60)], [])
        self.assertIn('veneer: 60 lines, the form holds 50', str(e.exception))

    def test_hardware_beyond_the_added_cost_block_is_combined_with_the_same_total(self):
        # owner's failed run, 10 Dec 2026: "merged B293" - the ADDED COST block has 12 rows (281-292)
        HW = [(f'item {i}', 2, 1000 * (i + 1), 'price list') for i in range(15)] + [('dowel', 40, None, 'drafter')]
        _, _, HW2, notes = MBF.fit([], [], HW, MBF.ADDED_ROWS)
        self.assertEqual(len(HW2), 12)
        total = lambda L: sum((h[1] or 0) * (h[2] or 0) for h in L)
        self.assertEqual(total(HW2), total(HW))
        self.assertIn('item 14', [h[0] for h in HW2])                           # the costliest stay as they are
        self.assertIn('dowel x40 (no price)', HW2[-1][3])
        self.assertTrue(any('combined' in n for n in notes))

class BuilderTextTest(unittest.TestCase):
    def test_control_characters_from_a_drawing_do_not_stop_the_form(self):
        b = dict(product='T\x01EST', size=dict(W=500, D=400, H=600), parts=[
            dict(id='A', asm='RAKITAN\x02 A', name='RAKITAN\x02 A', role='assembly', T=0, W=0, L=0, qty=1, mat='asm', note='x\x0b'),
            dict(id='P1', asm='RAKITAN\x02 A', name='rail\x03', role='rail', T=18, W=40, L=500, qty=2, mat='M', note='quoted\x01 text')],
            veneer=[], hardware=[('glide\x04', 4, None, 'rule H03\x05')], veneer_codes=dict(face=25, back=15, edge=15))
        d = tempfile.mkdtemp(); sp = os.path.join(d, 'spec.py'); out = os.path.join(d, 'mbf.xlsx')
        open(sp, 'w').write(MBF.spec_source(b))
        r = subprocess.run([sys.executable, os.path.join(HERE, '..', 'ladder', 'mbf_builder.py'), out, sp], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr[-300:])
        import openpyxl
        ws = openpyxl.load_workbook(out)['Tgl - Ket']
        self.assertEqual((ws['B18'].value, ws['B19'].value, ws['B197'].value), ('RAKITAN A', 'rail', 'glide'))


if __name__ == '__main__':
    unittest.main()


class TotalsTest(unittest.TestCase):
    def test_a_cell_error_in_the_totals_is_read_as_empty_never_as_text(self):
        import openpyxl
        from ladder.run_product import read_totals
        d = tempfile.mkdtemp(); x = os.path.join(d, 'm.xlsx')
        wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'Tgl - Ket'
        ws['W278'] = 55.04761; ws['W288'] = '#VALUE!'; ws['W283'] = 'n/a'; wb.save(x)
        t = read_totals(x)
        self.assertEqual((t['dm'], t['selling'], t['price'], t['added']), (55.0476, None, None, None))
