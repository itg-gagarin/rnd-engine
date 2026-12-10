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
            MBF.fit([], [], [(f'item {i}', 1, None, '') for i in range(80)])
        self.assertIn('hardware: 80 lines, the form holds 67', str(e.exception))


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
