"""'No finishing' chosen on the Costing page (owner, 18 Dec 2026: R&D's sheet had no finishing, the engine added its default):
no finishing code reaches the MBF form, and the finishing step fills none in. Made-up parts."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from ladder import mbf as MBF, finish as FIN


def bom(system):
    return dict(product='x', size=dict(W=600, D=400, H=700), finishing_system=system, veneer=[], hardware=[], veneer_codes=dict(face=9, back=31, edge=9),
                parts=[dict(id='A1', asm='BODY', name='BODY', role='assembly', T=400, W=600, L=700, qty=1, fin='bc', mat='asm'),
                       dict(id='P1', asm='BODY', name='SIDE', role='part', T=15, W=400, L=700, qty=2, mat='m', fin_member='bc')])


class NoFinishing(unittest.TestCase):
    def test_no_code_reaches_the_form(self):
        src = MBF.spec_source(bom('none'))
        self.assertNotIn("'bc'", src)
        self.assertNotIn('Y16', MBF.header(bom('none')))
        self.assertIn("'bc'", MBF.spec_source(bom('NC Stn 4-Stp High')))       # a system keeps its codes

    def test_the_finishing_step_fills_nothing_in(self):
        b = bom('none'); b['parts'][0]['fin'] = None
        self.assertEqual(FIN.assign(b), [])
        self.assertIsNone(b['parts'][0]['fin'])


class LooseParts(unittest.TestCase):
    def test_parts_without_an_assembly_get_a_heading_that_costs_nothing(self):
        b = bom('none'); b['parts'].append(dict(id='P2', asm=None, name='SHELF', role='part', T=15, W=300, L=500, qty=1, mat='m'))
        C = eval(MBF.spec_source(b).split('\nC = ')[1].split('\nV = ')[0])
        rows = [c for c in C if c]
        i = next(k for k, c in enumerate(rows) if c[1] == MBF.LOOSE_HEADING)
        self.assertEqual(rows[i][:5], ('asm', MBF.LOOSE_HEADING, None, None, None))
        self.assertEqual(rows[i + 1][0], 'SHELF')
        b['parts'] = [p for p in b['parts'] if p['role'] != 'assembly']      # no assembly at all: no heading needed
        self.assertNotIn(MBF.LOOSE_HEADING, MBF.spec_source(b))


if __name__ == '__main__':
    unittest.main()
