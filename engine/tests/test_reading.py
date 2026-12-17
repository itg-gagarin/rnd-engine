"""Reading real drawings (owner, 11 Dec 2026): views joined by a center line or a border are split; a sheet border owns
no dimension; an AI draft can be snapped to the drawing's dimensions (off by default: no gain on two real drawings)."""
import copy, unittest

from ladder import entities as E, dim_snap as DS


def view(x0, y0, w=100, h=100, n=40):
    """a box with n inside lines (a view with enough lines to count)"""
    s = [((x0, y0), (x0 + w, y0)), ((x0 + w, y0), (x0 + w, y0 + h)), ((x0 + w, y0 + h), (x0, y0 + h)), ((x0, y0 + h), (x0, y0))]
    s += [((x0 + 5, y0 + 2 + k * (h - 4) / n), (x0 + w - 5, y0 + 2 + k * (h - 4) / n)) for k in range(n)]
    return s


class SplitTest(unittest.TestCase):
    def test_two_views_joined_by_a_center_line_are_split(self):
        segs = view(0, 0) + view(0, 300) + [((50, -20), (50, 420))]          # a center line through both views
        g = E.groups_of(segs, cell=4)
        self.assertEqual(len(g), 1)
        s = E.split_merged(segs, g, cell=4)
        views = [x for x in s if not x.get('split_from')]
        self.assertEqual(sorted(round(x['box'][1]) for x in views), [0, 300])
        self.assertEqual(sum(1 for x in s if x.get('split_from')), 1)

    def test_views_joined_by_shorter_lines_across_empty_paper_are_split(self):
        """the 4-door console (17 Dec 2026): a centre line through the plan and front views and a floor line out to the side
        view, both shorter than 90 % of the sheet, had made the whole sheet one group"""
        segs = view(0, 0, 1000, 400, 60) + view(0, 500, 1000, 300) + view(1150, 0, 400, 400)
        segs += [((500, -150), (500, 950)), ((0, 0), (1200, 0))]           # centre line; floor line out to the side view
        g = E.groups_of(segs, cell=4)
        self.assertEqual(len(g), 1)
        s = E.split_merged(segs, g, cell=4)
        views = sorted((round(x['box'][0]), round(x['box'][1])) for x in s if not x.get('split_from'))
        self.assertEqual(views, [(0, 0), (0, 500), (1150, 0)])
        self.assertEqual(sum(len(x['seg_idx']) for x in s), len(segs))      # no line is lost

    def test_a_single_view_is_never_cut_along_its_own_outline(self):
        segs = view(0, 0, 600, 400)
        g = E.groups_of(segs, cell=4)
        self.assertEqual(E.split_merged(segs, g, cell=4), g)


class OwnerTest(unittest.TestCase):
    def test_a_border_owns_nothing_and_a_view_with_a_knob_is_not_a_border(self):
        G = lambda i, b, lines: dict(id=i, box=b, w=b[2] - b[0], h=b[3] - b[1], lines=lines)
        groups = [G('border', [0, 0, 1000, 1000], 4), G('front', [100, 100, 400, 400], 900), G('knob', [200, 200, 220, 220], 20),
                  G('centre line', [500, 0, 500.1, 1000], 1)]
        groups[3]['kind'] = 'long lines'
        own = E.owners_of(groups)
        self.assertEqual(own.border, {'border'})
        self.assertEqual(own((250, 420))['id'], 'front')                     # a dimension just above the front view
        self.assertEqual(own((210, 210))['id'], 'knob')                      # the smallest group around the point
        o = own((500, 500))                                                   # on the centre line: never its owner
        self.assertTrue(o is None or o['id'] != 'centre line')


class SnapTest(unittest.TestCase):
    V = {'front': dict(axes=['X', 'Z'], origin=[0, 0], sign=[1, 1], box=[-60, -60, 700, 700])}
    TOP = dict(id='P01', name='panel top', role='top_skin', T=6, W=442, L=606, qty=1, mat='m', geo=[[7, 603, 0, 432, 603, 610]])

    def dims(self, y=612, v=610.0, x0=0, x1=610):
        return [dict(id='D1', value=v, span=[[x0, y], [x1, y]], at=[305, 650])]

    def test_edges_close_to_a_dimension_drawn_at_the_part_snap_and_the_size_moves_with_them(self):
        b, log = DS.snap(dict(parts=[copy.deepcopy(self.TOP)]), self.V, self.dims(), tol=8, beside=20)
        p = b['parts'][0]
        self.assertEqual(p['geo'][0][:2], [0, 610])
        self.assertEqual((p['L'], p['W'], p['T']), (620.0, 442, 6))        # 606 + 14: the drafter's spare is kept

    def test_far_away_scaled_or_thickness_dimensions_are_not_used(self):
        for d in (self.dims(y=100), self.dims(v=305.0), [dict(id='D2', value=10.0, span=[[300, 600], [300, 610]], at=[0, 0])]):
            b, log = DS.snap(dict(parts=[copy.deepcopy(self.TOP)]), self.V, d, tol=8, beside=20)
            self.assertEqual(b['parts'][0]['L'], 606)
            self.assertEqual(b['parts'][0]['T'], 6)


if __name__ == '__main__':
    unittest.main()


class SectionAndRegisterTest(unittest.TestCase):
    def test_a_plan_section_shows_the_parts_below_the_cut_not_those_above(self):
        from ladder.redraw import in_view
        v = dict(zrange=[380, 570])
        self.assertTrue(in_view([0, 10, 0, 10, 400, 500], v))         # cut
        self.assertTrue(in_view([0, 10, 0, 10, 150, 190], v))         # below the cut: seen from above
        self.assertFalse(in_view([0, 10, 0, 10, 600, 610], v))        # above the cut: removed by the section

    def test_a_view_placed_off_is_moved_onto_the_drawn_lines(self):
        from ladder import reconcile as RC
        bom = dict(size=dict(W=400, D=300, H=200), parts=[dict(id='P1', name='side', role='side', qty=1, T=18, W=300, L=200, geo=[[0, 18, 0, 300, 0, 200]]),
                                                          dict(id='P2', name='top', role='top', qty=1, T=18, W=300, L=400, geo=[[0, 400, 0, 300, 182, 200]])])
        drawn = [((0, 0), (18, 0)), ((18, 0), (18, 200)), ((0, 0), (0, 200)), ((0, 200), (400, 200)), ((0, 182), (400, 182)), ((400, 182), (400, 200))]
        v = dict(axes=['X', 'Z'], origin=[-20, 0], sign=[1, 1], box=[-50, -50, 450, 250])           # placed 20 mm off
        out, log = RC.register_views(bom, {'front': v}, drawn, max_shift=40, min_gain=0.05)
        self.assertEqual(out['front']['origin'], [0.0, 0.0])
        self.assertEqual(log[0]['shift'], [20.0, 0.0])
        same, log2 = RC.register_views(bom, {'front': out['front']}, drawn, max_shift=40, min_gain=0.05)
        self.assertEqual(log2, [])                                     # a view in place does not move


class AsDrawnTest(unittest.TestCase):
    """Owner, 11 Dec 2026: the AI reads the drawing; R&D's rules are code, afterwards. The team's check of NS 3 DRAWER found
    most corrections came from R&D rules the drafter applied."""
    def test_the_as_drawn_instructions_carry_no_rulebook_sizing(self):
        from ladder import gateway as G
        d, r = G.load_prompt('drafter_asdrawn'), G.load_prompt('revision_asdrawn')
        for p in (d, r):
            self.assertNotIn('COSTING sizes', p['system'])
            self.assertIn('AS DRAWN', p['system'])
        self.assertNotIn('nominal board', d['system'])
        self.assertEqual(d['schema'], G.load_prompt('drafter')['schema'])          # same answer shape: everything after works
        self.assertNotEqual(d['version'], G.load_prompt('drafter')['version'])     # its own answers in the cache

    def test_the_drawn_thickness_stays_on_the_part_when_costing_needs_a_stock_board(self):
        import json, os, tempfile
        from ladder import draft_check as DC
        pb = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'standards', 'price_books', 'april_2025_bjs.json')
        self.assertIn(9.0, DC.stocked(pb).get('p', []))
        b, dc = DC.check(dict(size=dict(W=712, D=457, H=737), carton=dict(L=807, W=552, H=857), parts=[
            dict(id='P1', name='penebal samp', role='side_frame', T=9.5, W=75, L=528, qty=4, mat='p')]), pb, apply_rules=False)
        p = b['parts'][0]
        self.assertEqual((p['T'], p['T_drawn']), (9, 9.5))

    def test_the_draft_mode_setting_takes_only_its_two_values(self):
        from ladder import settings as ST
        self.assertEqual(ST.validate({'llm': {'draft_mode': 'as_drawn'}}), [])
        self.assertTrue(ST.validate({'llm': {'draft_mode': 'r&d'}}))


class SectionReadTest(unittest.TestCase):
    def test_a_hatched_piece_gives_its_cross_section_and_the_length_drawn_at_its_edges_in_the_other_section(self):
        from ladder import section_read as SR
        L = [(100.0, 31.5, 576.5), (118.0, 31.5, 576.5), (300.0, 0.0, 712.0)]      # two long edges at the rail's height, another line
        self.assertEqual(SR._length(L, 100.2, 118.1), 545.0)
        self.assertIsNone(SR._length(L, 50.0, 60.0))
        ent = dict(groups=[dict(id='G1', w=712, h=743, lines=900), dict(id='G2', w=457, h=743, lines=800), dict(id='G3', w=712, h=457, lines=50)])
        fs, ss = SR._section_groups(ent, dict(W=712, D=457, H=737))
        self.assertEqual((fs['id'], ss['id']), ('G1', 'G2'))

    def test_hatches_inside_blocks_get_the_block_placement(self):
        import json, os, tempfile, sys
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'dwg'))
        import jfix, dtxt
        d = tempfile.mkdtemp(); p = os.path.join(d, 'drawing.json')
        hatch = {"entity": "HATCH", "type": 78, "handle": [0, 1, 20], "ownerhandle": [0, 1, 10], "name": "ANSI31", "entmode": 0,
                 "paths": [{"segs": [{"first_endpoint": [0, 0], "second_endpoint": [40, 0]}, {"first_endpoint": [40, 0], "second_endpoint": [40, 18]}]}]}
        objs = [{"object": "BLOCK_HEADER", "type": 49, "handle": [0, 1, 10], "name": "A$C1"},
                {"entity": "BLOCK", "type": 4, "handle": [0, 1, 11], "ownerhandle": [0, 1, 10], "base_pt": [0, 0, 0], "entmode": 0}, hatch,
                {"entity": "INSERT", "type": 7, "handle": [0, 1, 30], "entmode": 2, "block_header": [5, 1, 10], "ins_pt": [1000, 500, 0],
                 "scale": [1, 1, 1], "rotation": 0}]
        json.dump({"OBJECTS": objs}, open(p, 'w')); jfix.main(p)
        h = dtxt.hatches(p[:-5])
        self.assertEqual([x['box'] for x in h], [(1000, 500, 1040, 518)])
