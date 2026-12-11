"""Analog costing from R&D's own costings (branch claude/approach-90): a line keeps R&D's allowance against the key number
it follows; conventions shared by two examples are learned; leave-one-out scores every example from the others."""
import unittest

from ladder import analog as AN

A = dict(code='A', buyer='X', keys=dict(W=610, D=457, H=610, Hc=190), lines=[
    dict(name='panel top', v=['MDF', 6, 467, 620, 1]), dict(name='frame belakang tegak', v=['Mixwood', 18, 40, 230, 2]),
    dict(name='klos 350', v=['Mixwood', 15, 15, 350, 4])])
B = dict(code='B', buyer='X', keys=dict(W=712, D=457, H=737, Hc=528), lines=[
    dict(name='panel top', v=['MDF', 6, 467, 722, 1]), dict(name='frame belakang tegak', v=['Mixwood', 18, 40, 568, 2]),
    dict(name='klos 350', v=['Mixwood', 15, 15, 350, 4])])


class AnalogTest(unittest.TestCase):
    def test_a_line_keeps_r_and_d_allowance_against_its_key_number(self):
        out = {l['name']: l['v'] for l in AN.transfer(A, B['keys'])}
        self.assertEqual(out['panel top'][3], 722)                  # W + 10 in both
        self.assertEqual(out['frame belakang tegak'][3], 568)       # Hc + 40 ('tegak' follows the case height)
        self.assertEqual(out['klos 350'][2:4], (15, 350))           # a standard stays

    def test_conventions_shared_by_examples_are_learned(self):
        c = AN.learn([A, B])
        top = c[' '.join(sorted(AN.SC._toks('panel top')))]
        self.assertEqual(top['L'], ('key', 'W', 10))
        self.assertEqual(top['W'], ('const', 467))

    def test_leave_one_out_predicts_each_example_from_the_others(self):
        rows = AN.evaluate([A, B])
        self.assertEqual({(r['target'], r['source']) for r in rows}, {('A', 'B'), ('B', 'A')})
        self.assertTrue(all(r['size'] == 1.0 for r in rows))


if __name__ == '__main__':
    unittest.main()


class ExampleTest(unittest.TestCase):
    def test_a_comparison_gives_an_example_with_r_and_d_lines_and_the_drawing_key_numbers(self):
        import json, os
        HERE = os.path.dirname(os.path.abspath(__file__))
        P = os.path.join(HERE, '..', 'products', '_example_synthetic')
        if not os.path.exists(os.path.join(P, 'out', 'bom_final.json')): self.skipTest('needs a synthetic engine run')
        bom = json.load(open(os.path.join(P, 'out', 'bom_final.json')))
        e = AN.example('NI1', 'BJS', 'nightstand', bom, os.path.join(P, 'fake_RnD_NI1.xlsx'))
        self.assertEqual((e['keys']['W'], e['keys']['D']), (610, 457))
        self.assertEqual(len(e['lines']), 47)
        self.assertEqual(e['lines'][0]['name'], 'panel top')
