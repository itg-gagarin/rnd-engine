"""Tests for the Costing studio files (ladder/studio.py). Confidence rules use fixed small inputs; the costing reader runs
on the synthetic product's recalculated MBF when it exists (needs a prior engine run)."""
import json, os, unittest

from ladder import studio as STU

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'products', '_example_synthetic', 'out')
P = dict(id='P1', name='side panel', role='panel', T=18, W=400, L=600, qty=2, mat='m', evidence='G')


class ConfidenceTest(unittest.TestCase):
    def test_levels(self):
        sup = lambda b: dict(best=b, support={'front': b})
        self.assertEqual(STU.confidence(P, sup(0.95), [], True)[0], 'high')
        self.assertEqual(STU.confidence(P, sup(0.45), [], True)[0], 'medium')
        self.assertEqual(STU.confidence(P, sup(0.10), [], True)[0], 'low')
        self.assertEqual(STU.confidence(P, None, [], True)[0], 'low')                       # no position on the drawing
        self.assertEqual(STU.confidence(P, sup(0.95), [], False)[0], 'not checked')
        self.assertEqual(STU.confidence(dict(P, role='assembly'), sup(1), [], True)[0], None)

    def test_an_open_flag_on_the_part_lowers_high_to_medium_and_is_listed(self):
        flags = [dict(sev='FLAG', part='side panel', msg='Tier 2 rule not covered by the buyer table'), dict(sev='FLAG', part='', msg='general')]
        level, reasons = STU.confidence(P, dict(best=1.0, support={'front': 1.0}), flags, True)
        self.assertEqual(level, 'medium')
        self.assertTrue(any('Tier 2' in r for r in reasons))
        self.assertFalse(any('general' in r for r in reasons))

    def test_breakdown_counts_and_changes(self):
        bom = dict(parts=[dict(P, id='A1', role='assembly', name='ASM'), P, dict(P, id='P2', name='top')])
        b = STU.breakdown(bom, [dict(id='P1', best=0.9, support={'front': 0.9})], [], [dict(part='side panel', rule='S01', field='W', old=400, new=410)], True)
        self.assertEqual(b['counts'], {'high': 1, 'low': 1})
        self.assertEqual(b['parts'][1]['changes'], [dict(rule='S01', code=None, field='W', old=400, new=410)])


@unittest.skipUnless(os.path.exists(os.path.join(OUT, 'MBF_costing.xlsx')), 'needs a synthetic engine run (products/_example_synthetic/out)')
class CostingTest(unittest.TestCase):
    def test_summary_adds_up_to_direct_material_and_selling_price_matches(self):
        c = STU.costing(os.path.join(OUT, 'MBF_costing.xlsx'))
        s = {x['key']: x['usd'] for x in c['summary']}
        parts = sum(v for k, v in s.items() if k.startswith('wood_')) + sum(s[k] for k in ('mdf', 'particle_board', 'plywood', 'lvl', 'veneer', 'finishing', 'hardware', 'packing'))
        self.assertAlmostEqual(parts, s['dm'], places=3)
        self.assertAlmostEqual(s['selling'], json.load(open(os.path.join(OUT, 'run_summary.json')))['stages']['5 cost']['totals']['selling'], places=3)
        self.assertTrue(any(l['kind'] == 'part' and l['wood'] and l['material_usd'] for l in c['lines']))   # solid priced per m3
        self.assertEqual(c['fx_idr_per_usd'], 16000)


if __name__ == '__main__':
    unittest.main()
