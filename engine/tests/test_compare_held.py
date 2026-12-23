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


class Volumes(unittest.TestCase):
    def test_m3_per_material_both_sides(self):
        rows = [dict(manual='A', manual_v=['MDF', 15, 500, 1000, 2], engine_v=['MDF', 15, 500, 1000, 2]),
                dict(manual='B', manual_v=['Mahoni', 18, 90, 1715, 4], engine_v=None),
                dict(manual='C', manual_v=['Mahoni', 40, 40, 858, 1], engine_v=['Mahoni', 40, 40, 858, 1])]
        v = {x['material']: x for x in CMP.volumes(CMP._row_m3(rows), CMP._row_m3([dict(engine='X', engine_v=['MDF', 6, 100, 1000, 1])]))}
        self.assertAlmostEqual(v['Mahoni']['manual_m3'] - v['Mahoni']['engine_m3'], 18 * 90 * 1715 * 4 / 1e9, delta=2e-5)   # totals are kept to 5 decimals
        self.assertAlmostEqual(v['MDF']['engine_m3'] - v['MDF']['manual_m3'], 6 * 100 * 1000 / 1e9, delta=2e-5)   # an engine-only part counts
        self.assertEqual(CMP.volumes([])[:1], [])
        self.assertEqual(rows[0]['manual_m3'], 0.015)


class SheetSizes(unittest.TestCase):
    def test_a_size_read_from_a_sheet_passes_the_product_size_guard(self):
        from ladder import draft_check as DC
        part = lambda pid, **kw: dict(id=pid, name=pid, role='part', mat='M', T=18, W=90, L=1715, qty=4, **kw)
        b, _ = DC.check(dict(size=dict(W=1524, D=560, H=952), parts=[part('read', pdf=dict(page=52)), part('drafted')]), None, apply_rules=False)
        q = {p['id']: p['qty'] for p in b['parts']}
        self.assertEqual((q['read'], q['drafted']), (4, 0))         # the AI's oversize part is still held


if __name__ == '__main__':
    unittest.main()
