"""D-62: every size of an AI breakdown proven against the drawing, on a small synthetic drawing (no DWG, no AI)."""
import copy, os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from ladder import proof as PF

SIZE = dict(W=1000, D=400, H=800)
FRONT = {'front': dict(axes=['X', 'Z'], origin=[0.0, 0.0], sign=[1, 1])}
PLAN = {'plan': dict(axes=['X', 'Y'], origin=[0.0, 2000.0], sign=[1, 1])}


def rect(x0, y0, x1, y1):
    return [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]


def dim(i, a, b, value=None, text=''):
    v = value if value is not None else abs(b[0] - a[0]) + abs(b[1] - a[1])
    return dict(id=f'D{i:03d}', value=float(v), text=text, span=[list(a), list(b)])


def part(pid, box, qty=1, asm='RAIL'):
    x0, x1, y0, y1, z0, z1 = box
    T, W, L = sorted([x1 - x0, y1 - y0, z1 - z0])
    return dict(id=pid, name=pid, role='rail', T=T, W=W, L=L, qty=qty, mat='MX', asm=asm, geo=[list(box)])


class Prove(unittest.TestCase):
    def test_a_dimension_on_both_edges_proves_the_length_and_one_view_does_not_prove_the_rest(self):
        bom = dict(size=SIZE, parts=[part('P1', [100, 600, 0, 18, 300, 360])])
        segs = rect(100, 300, 600, 360)
        pr = PF.prove(bom, FRONT, segs, [dim(1, (100, 330), (600, 330))])['P1']
        self.assertEqual(pr['L']['status'], 'dimension')
        self.assertIn(pr['W']['status'], ('own outline', 'edge to edge'))   # 60 high: drawn in one view, its own edges
        self.assertEqual(pr['T']['status'], 'not proven')        # 18 deep: no view shows the depth

    def test_edges_drawn_in_two_views_prove_a_size(self):
        bom = dict(size=SIZE, parts=[part('P1', [100, 600, 0, 18, 300, 360])])
        segs = rect(100, 300, 600, 360) + rect(100, 2000, 600, 2018)
        pr = PF.prove(bom, {**FRONT, **PLAN}, segs, [])['P1']
        self.assertEqual(pr['L']['status'], 'two views')
        self.assertIn(pr['T']['status'], PF.PROVEN)

    def test_a_longer_dimension_covering_the_length_by_a_joint_is_flagged_not_proven(self):
        bom = dict(size=SIZE, parts=[part('P1', [100, 600, 0, 18, 300, 360])])
        segs = rect(100, 300, 600, 360)
        pr = PF.prove(bom, FRONT, segs, [dim(1, (85, 330), (615, 330), text='<> drawer box')])['P1']
        self.assertEqual(pr['L']['status'], 'jointed?')
        self.assertIn('D001 530', pr['L']['by'])

    def test_a_dimension_text_that_is_not_a_number_is_not_read_as_one(self):
        bom = dict(size=SIZE, parts=[part('P1', [100, 600, 0, 18, 300, 360])])
        pr = PF.prove(bom, FRONT, rect(100, 300, 600, 360), [dim(1, (100, 330), (600, 330), text='<> size 1 - 5 for the glass detail')])['P1']
        self.assertEqual(pr['L']['status'], 'dimension')

    def test_summary_counts_and_lists_the_work(self):
        bom = dict(size=SIZE, parts=[part('P1', [100, 600, 0, 18, 300, 360], qty=2)])
        pr = PF.prove(bom, FRONT, rect(100, 300, 600, 360), [dim(1, (100, 330), (600, 330))])
        s = PF.summary(pr, bom)
        self.assertEqual((s['sizes'], s['proven']), (3, 2))
        self.assertEqual(s['copies_short'], 1)
        self.assertTrue(any('T 18 not proven' in w for w in s['work']))


    def test_a_size_written_as_plain_text_between_the_drawn_edges_proves_it(self):
        # an exported drawing whose dimensions became text: '500' written under the part, between its edges
        bom = dict(size=SIZE, parts=[part('P1', [100, 600, 0, 18, 300, 360])])
        segs = rect(100, 300, 600, 360)
        pr = PF.prove(bom, FRONT, segs, [], texts=[((350, 280), '500'), ((900, 280), '500'), ((80, 330), '18 3/8 [60]')])['P1']
        self.assertEqual(pr['L']['status'], 'dimension text')
        self.assertEqual(pr['W']['status'], 'dimension text')               # the mm in brackets after inches
        pr2 = PF.prove(bom, FRONT, segs, [], texts=[((900, 280), '500')])['P1']
        self.assertNotEqual(pr2['L']['status'], 'dimension text')          # a number outside the part's span proves nothing


class Snap(unittest.TestCase):
    def test_a_misplaced_copy_moves_onto_its_lines_and_keeps_its_size(self):
        bom = dict(size=SIZE, parts=[part('P1', [100, 600, 0, 18, 300, 360]), part('P2', [100, 118, 0, 18, 360, 700])])
        segs = rect(110, 291, 610, 351) + rect(110, 351, 128, 691)     # drawn 10 to the right and 9 lower
        before = copy.deepcopy(bom)
        moves = PF.snap(bom, FRONT, segs, [])
        P = {p['id']: p for p in bom['parts']}
        self.assertEqual(P['P1']['geo'][0][:2], [110, 610]); self.assertEqual(P['P1']['geo'][0][4:], [291, 351])
        self.assertEqual(P['P2']['geo'][0][:2], [110, 128])
        for p, q in zip(bom['parts'], before['parts']):                  # sizes never change
            g, h = p['geo'][0], q['geo'][0]
            self.assertEqual([g[1] - g[0], g[3] - g[2], g[5] - g[4]], [h[1] - h[0], h[3] - h[2], h[5] - h[4]])
        self.assertTrue(any(m['axis'] == 'X' and m['mm'] == 10 for m in moves))

    def test_a_copy_never_moves_out_of_the_product(self):
        bom = dict(size=SIZE, parts=[part('P1', [0, 18, 0, 18, 0, 800], asm='SIDE')])
        segs = rect(-8, 0, 10, 800)                                       # lines 8 mm outside the product
        PF.snap(bom, FRONT, segs, [])
        self.assertGreaterEqual(bom['parts'][0]['geo'][0][0], -1)

    def test_a_move_that_loses_a_proven_size_is_undone(self):
        # the part's length is proven by a dimension where it is; brighter lines 5 mm away would not hold that dimension
        bom = dict(size=SIZE, parts=[part('P1', [100, 600, 0, 18, 300, 360])])
        segs = rect(105, 300, 605, 360) + rect(105, 300, 605, 360) + [((100, 300), (100, 360)), ((600, 300), (600, 360))]
        PF.snap(bom, FRONT, segs, [dim(1, (100, 330), (600, 330))])
        pr = PF.prove(bom, FRONT, segs, [dim(1, (100, 330), (600, 330))])['P1']
        self.assertEqual(pr['L']['status'], 'dimension')


if __name__ == '__main__':
    unittest.main()
