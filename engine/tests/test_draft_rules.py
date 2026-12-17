"""An AI draft is the drawing's own breakdown (owner, 17 Dec 2026: 'a correct breakdown and plain sizing from the drawing, no other
things involved'): the rules learnt from R&D's costings of particular products and buyers never run on it, not even as flags."""
import copy, json, os, sys, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..'))
from ladder import ladder as LAD
from ladder.checks import DRAFT_RUNGS

SYN = os.path.join(HERE, '..', 'products', '_example_synthetic')
STD = os.path.join(HERE, '..', 'standards')
LEARNT = {'A11', 'A12', 'A16', 'N18', 'N19', 'N20', 'N22', 'S11', 'S12', 'S13', 'B4', 'B8', 'B1', 'B3', 'STD', 'C9'}


class DraftRules(unittest.TestCase):
    def setUp(self):
        self.rules = json.load(open(os.path.join(STD, 'house_rules.json')))
        self.bom = json.load(open(os.path.join(SYN, 'bom_reader_p3.json')))

    def test_a_person_file_still_meets_the_learnt_rules(self):
        r = LAD.run(copy.deepcopy(self.bom), self.rules, None, None, rungs=[1, 2, 3])
        codes = {x['code'] for x in r['log']} | {x['code'] for x in r['open']}
        self.assertTrue(codes & LEARNT)                     # otherwise the next test proves nothing

    def test_an_ai_draft_keeps_every_drawn_size_and_gets_no_learnt_rule(self):
        r = LAD.run(copy.deepcopy(self.bom), self.rules, None, None, rungs=[1, 2, 3], table=DRAFT_RUNGS)
        codes = {x['code'] for x in r['log']} | {x['code'] for x in r['open']}
        self.assertEqual(codes & LEARNT, set())
        # the section is compared in either order: a solid member is only WRITTEN thinner side first (r2_section, same volume)
        size = lambda b: {p['id']: (sorted((p['T'], p['W'])), p['L'], p['qty'], p['mat']) for p in b['parts'] if p.get('role') != 'assembly'}
        self.assertEqual(size(r['bom']), size(self.bom))


if __name__ == '__main__':
    unittest.main()
