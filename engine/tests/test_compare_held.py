"""An R&D line the engine has as a part it did not cost (held at qty 0 by the draft check) is named with the reason, not
'missing in the engine' (owner, 18 Dec 2026). Made-up parts."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from ladder import compare as CMP


class Held(unittest.TestCase):
    def test_a_held_part_is_named_with_its_reason(self):
        bom = dict(parts=[dict(id='P1', name='PAPAN SAMPING KIRI LACI', role='drawer_side', T=12, W=150, L=353, qty=0, qty_drafted=3, mat='PINUS',
                               note="[draft check] not costed: material 'PINUS' is not one the MBF can cost (M, MX, m, p, l)"),
                          dict(id='P2', name='PAPAN DASAR LACI', role='drawer_bottom', T=7, W=216, L=341, qty=3, mat='m')])
        rows = [dict(manual='PAPAN SAMPING KIRI LACI', manual_v=[None, 12.5, 150.5, 363, 3], engine=None),
                dict(manual='KLOS LACI', manual_v=['Mahoni', 18, 18, 100, 6], engine=None)]
        CMP._held(bom, rows)
        self.assertEqual(rows[0]['held']['name'], 'PAPAN SAMPING KIRI LACI')
        self.assertIn("'PINUS'", rows[0]['held']['why'])
        self.assertEqual(rows[0]['held']['v'], ['PINUS', 12, 150, 353, 3])
        self.assertNotIn('held', rows[1])                    # nothing like it in the engine: still missing


if __name__ == '__main__':
    unittest.main()
