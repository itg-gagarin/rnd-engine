"""D-69: every solid wood the MBF form prices can be costed (a pine drawer box was held as 'not costable'), R&D's board codes
read in either case ('M1' is MDF), a square panel is told from a square stick by its material. Made-up values."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from ladder import woods as WD, score as SC, pdf_sheets as P, draft_check as DC


class Woods(unittest.TestCase):
    def test_codes_and_names(self):
        self.assertTrue(WD.is_solid('P')); self.assertTrue(WD.is_solid('MX')); self.assertFalse(WD.is_solid('p')); self.assertFalse(WD.is_solid('m'))
        self.assertEqual(WD.code_for('SOLID PINUS'), 'P'); self.assertEqual(WD.code_for('Mahoni'), 'M'); self.assertIsNone(WD.code_for('STONE'))
        self.assertEqual(P.material_code('PINUS'), 'P'); self.assertEqual(P.material_code('LVL SENGON'), 'l')

    def test_the_four_wood_slots_follow_the_parts(self):
        self.assertEqual(WD.slots(['M', 'm']), (['M', 'MX', 'K', 'MA'], []))
        self.assertEqual(WD.slots(['M', 'P'])[0][:2], ['M', 'MX']); self.assertIn('P', WD.slots(['M', 'P'])[0])
        self.assertEqual(WD.slots(['M', 'MX', 'P', 'SU', 'J'])[1], ['J'])

    def test_pine_is_costed_and_a_fifth_wood_is_asked(self):
        parts = [dict(id=f'X{i}', name=f'part {m}', role='part', mat=m, T=12, W=150, L=353, qty=1) for i, m in enumerate(('P', 'M', 'MX', 'SU', 'J', 'm'))]
        b, r = DC.check(dict(size=dict(W=1000, D=600, H=900), parts=parts), None, apply_rules=False)
        q = {p['mat']: p['qty'] for p in b['parts']}
        self.assertEqual((q['P'], q['M'], q['MX'], q['SU'], q['m']), (1, 1, 1, 1, 1))
        self.assertEqual(q['J'], 0)
        self.assertTrue(any('fifth wood' in x for x in r['questions']))

    def test_rnd_board_codes_in_either_case(self):
        self.assertEqual(SC.board('M1'), 'MDF'); self.assertEqual(SC.board('m'), 'MDF'); self.assertEqual(SC.board('P1'), 'PB')
        self.assertEqual(SC.wood_or_board('P'), SC.MATW['P']); self.assertEqual(SC.wood_or_board('p'), 'PB')

    def test_two_sizes_written_equally_often_by_material(self):
        self.assertEqual(P._sizes([15, 600, 15, 600], 'm')[0], [15, 600, 600])   # a square MDF panel
        self.assertEqual(P._sizes([40, 858, 40, 858], 'M')[0], [40, 40, 858])    # a square-section solid leg
        self.assertIsNone(P._sizes([15, 600, 15, 600], None)[0])


if __name__ == '__main__':
    unittest.main()
