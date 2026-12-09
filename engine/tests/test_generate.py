"""Tests for the parametric generator (ladder/generate.py, D-14 steps 3-4).
The key check: drawer parts generated from the key numbers, then sized by the rulebook, equal the reader's drawer parts
sized by the same rules (synthetic NI1). Run from engine/:  python -m unittest tests.test_generate -v"""
import copy, json, os, unittest

from ladder import generate as GEN

HERE = os.path.dirname(os.path.abspath(__file__))
SYN = os.path.join(HERE, '..', 'products', '_example_synthetic')
READER = json.load(open(os.path.join(SYN, 'bom_reader_p3.json')))


def ni1_key():
    lay = copy.deepcopy(READER['layout'])
    lay['drawers'][0].update(x0=49.5, z0=382.5)
    return dict(product_type='nightstand', size=READER['size'], layout=lay, notes_ack=READER['notes_ack'], source=dict(W='synthetic NI1'))


def drawer_only(t):
    """The draft template restricted to the drawer box slots that are filled in (for a complete generation)."""
    return dict(t, slots=[s for s in t['slots'] if s['role'].startswith('drawer') and s['status'] == 'rulebook'])


def sized(bom):
    from ladder import ladder as LAD
    with open(os.path.join(HERE, '..', 'standards', 'house_rules.json')) as f: rules = json.load(f)
    with open(os.path.join(HERE, '..', 'standards', 'buyer_BJS.json')) as f: std = json.load(f)
    r = LAD.run(copy.deepcopy(bom), rules, std, None, rungs=[1, 2])
    return {p['role']: (p['T'], p['W'], p['L'], p['qty']) for p in r['bom']['parts'] if p['role'] in ('drawer_face', 'drawer_front', 'drawer_side', 'drawer_bottom', 'drawer_klos150')}


class GenerateTest(unittest.TestCase):
    def test_draft_nightstand_stops_with_the_list_of_missing_rnd_formulas(self):
        g = GEN.generate(ni1_key())
        roles = [m['role'] for m in g['missing']]
        self.assertIn('side_skin', roles); self.assertIn('back_panel', roles); self.assertIn('foot', roles)
        self.assertGreater(g['generated'], 0)

    def test_generated_drawer_box_sized_by_the_rules_equals_the_readers_drawer_box(self):
        g = GEN.generate(ni1_key(), drawer_only(GEN.load_template('nightstand')))
        self.assertEqual(g['missing'], [])
        gen, reader = sized(g['bom']), sized(READER)
        for role in ('drawer_front', 'drawer_side', 'drawer_bottom', 'drawer_klos150'):
            self.assertEqual(gen[role][1:], reader[role][1:], role)          # W, L, qty set by the rulebook from the face
        # The face keeps its drawn size: the face + 10 rule (N20) is Tier 2 and the BJS table does not cover it, so it is
        # flagged, not applied (the reader's face was already drawn at + 10: 195 x 521).
        self.assertEqual(gen['drawer_face'][1:3], (185, 511))

    def test_geometry_follows_the_key_numbers(self):
        g = GEN.generate(ni1_key(), drawer_only(GEN.load_template('nightstand')))
        face = next(p for p in g['bom']['parts'] if p['role'] == 'drawer_face')
        self.assertEqual(face['geo'], [[49.5, 560.5, 0, 15, 382.5, 567.5]])  # x0..x0+511, z0..z0+185
        self.assertEqual(face['dw'], 0)
        self.assertTrue(all(p['evidence'] == 'GEN' for p in g['bom']['parts'] if p['role'] != 'assembly'))

    def test_bad_key_numbers_and_unsafe_formulas_are_refused(self):
        k = ni1_key(); k['size'] = dict(k['size'], W=-1)
        with self.assertRaises(GEN.TemplateError): GEN.generate(k)
        for bad in ('__import__("os")', '(1).__class__', 'open("x")', '[x for x in W]', 'W if W else lambda: 0'):
            self.assertIsNotNone(GEN.check_expr(bad), bad)
        self.assertIsNone(GEN.check_expr('max(W, 10) - hr_skin_plus / 2', {'W', 'hr_skin_plus'}))
        self.assertIn('unknown name', GEN.check_expr('Q + 1', {'W'}))

    def test_the_shipped_template_passes_its_own_check(self):
        self.assertEqual(GEN.check_template(GEN.load_template('nightstand')), [])


if __name__ == '__main__':
    unittest.main()
