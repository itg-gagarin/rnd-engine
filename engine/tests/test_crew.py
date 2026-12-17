"""The crew (D-44): the drawing board's measured pieces and tools, the source check, the gateway's tool loop, and one whole
crew run on the synthetic product with a scripted Claude (no key, no network; the run test needs LibreDWG).
Run from engine/:  python -m unittest tests.test_crew -v"""
import copy, json, os, shutil, sys, unittest
from types import SimpleNamespace as NS

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ladder import gateway as G, settings as ST, agent_trial as AT   # noqa: E402
from ladder.crew.board import Board                                   # noqa: E402
from ladder.crew import team                                          # noqa: E402

HAVE_DWG = bool(shutil.which('dwgread') or os.environ.get('LIBREDWG_HOME'))


def small_board():
    """A front view (X, Z) at drawing 0..600 and a side SECTION (Y, Z) at drawing 1000..1457. The section cuts one rail
    18 high x 40 deep (hatched); the front view draws the rail's two long edges from x 20 to 580, closed by two short lines."""
    segs = [((20, 500), (580, 500)), ((20, 518), (580, 518)), ((20, 500), (20, 518)), ((580, 500), (580, 518)),   # front view
            ((0, 0), (600, 0)), ((0, 0), (0, 600)),
            ((1000, 500), (1040, 500)), ((1000, 518), (1040, 518)), ((1000, 0), (1457, 0)), ((1000, 0), (1000, 600))]  # side section
    ent = dict(texts=[dict(id='T001', text='RAIL 18 x 40 x 560 SOLID', at=[300, 560])],
               dims=[dict(id='D001', value=560.0, text=None, at=[300, 530], span=[[20, 525], [580, 525]])],
               groups=[dict(id='G1', box=[0, 0, 600, 600], w=600, h=600, seg_idx=[0, 1, 2, 3, 4, 5], dims=['D001'], texts=['T001']),
                       dict(id='G2', box=[1000, 0, 1457, 600], w=457, h=600, seg_idx=[6, 7, 8, 9], dims=[], texts=[])])
    views = {'front': dict(axes=['X', 'Z'], origin=[0, 0], sign=[1, 1], box=[-60, -60, 660, 660], group='G1'),
             'side section': dict(axes=['Y', 'Z'], origin=[1000, 0], sign=[1, 1], box=[940, -60, 1517, 660], group='G2')}
    hatch = [dict(pattern='ANSI31', box=[1000, 500, 1040, 518])]
    return Board(ent, segs, views, dict(W=600, D=457, H=600), hatch_list=hatch)


class TheBoard(unittest.TestCase):
    def test_a_hatched_cut_is_a_piece_with_its_length_from_the_other_view(self):
        b = small_board()
        self.assertEqual(len(b.pieces), 1)
        p = b.pieces[0]
        self.assertEqual(p['id'], 'S01'); self.assertEqual(p['along'], 'X'); self.assertTrue(p['complete'])
        self.assertEqual(p['sizes'], [18.0, 40.0, 560.0])
        self.assertEqual(p['box'], {'Y': [0.0, 40.0], 'Z': [500.0, 518.0], 'X': [20.0, 580.0]})
        self.assertEqual(p['length_from'], 'front')

    def test_measure_gives_the_gaps_between_crossing_lines_with_ids(self):
        b = small_board()
        r = json.loads(b.run_tool('measure', dict(view='front', axis='X', at=509)))
        self.assertEqual(r['crossing_lines'], [0.0, 20.0, 580.0])
        self.assertEqual([g['size'] for g in r['gaps']], [20.0, 560.0])
        self.assertIn('M002', b.measures)
        with self.assertRaises(ValueError): b.run_tool('measure', dict(view='front', axis='Y', at=0))   # the front does not show Y

    def test_dims_and_texts_are_found_in_product_coordinates(self):
        b = small_board()
        d = json.loads(b.run_tool('find_dims', dict(view='front', value=560)))['dims']
        self.assertEqual(d[0]['id'], 'D001'); self.assertEqual(d[0]['between']['X'], [20.0, 580.0])
        self.assertEqual(json.loads(b.run_tool('find_texts', dict(contains='rail')))['texts'][0]['id'], 'T001')
        with self.assertRaises(ValueError): b.run_tool('write_file', {})                                    # only the read tools

    def test_every_size_must_be_backed_by_the_source_it_cites(self):
        b = small_board()
        b.run_tool('measure', dict(view='front', axis='X', at=509))
        good = dict(id='P1', T=18, W=40, L=560, src=dict(T='S01', W='S01', L='D001'), geo=[[20, 580, 0, 40, 500, 518]])
        self.assertEqual(b.audit(good), ([], []))
        self.assertEqual(b.audit(dict(good, src=dict(T='S01', W='S01', L='M002')))[0], [])    # a measurement it asked for
        self.assertEqual(b.audit(dict(good, src=dict(T='S01', W='S01', L='T001')))[0], [])    # a text that states the number
        wrong = b.audit(dict(good, L=600, geo=[[0, 600, 0, 40, 500, 518]]))[0]
        self.assertTrue(any('D001 says [560.0], not 600' in x for x in wrong))
        self.assertTrue(any('does not exist' in x for x in b.audit(dict(good, src=dict(T='D999', W='S01', L='D001')))[0]))
        self.assertEqual(b.audit(dict(good, src=dict(T='none', W='S01', L='D001')))[1], ['T'])  # unsourced: listed, not refused
        self.assertTrue(b.audit(dict(good, geo=[[20, 600, 0, 40, 500, 518]]))[0])            # its box must match its sizes
        self.assertEqual(b.unused_pieces([good]), []); self.assertEqual(b.unused_pieces([]), ['S01'])

    def test_a_wrong_source_becomes_unsourced_after_the_refusals(self):
        b = small_board()
        parts = [dict(id='P1', role='rail', T=18, W=40, L=600, src=dict(T='S01', W='S01', L='D001'))]
        team.drop_bad_sources(b, parts)
        self.assertEqual(parts[0]['src'], dict(T='S01', W='S01', L='none'))


def mitre_board(front_offset=0.0, register=True):
    """A drawer face frame rail 29 deep x 38 high, cut in a side section; in the front view it is mitred: its outer edge runs
    100..568, its inner edge 138..530 (38 shorter at each end). The front view's group may be placed `front_offset` too low."""
    off = front_offset
    segs = [((100, 401 + off), (568, 401 + off)), ((138, 363 + off), (530, 363 + off)),            # front: outer and inner edge
            ((100, 401 + off), (138, 363 + off)), ((568, 401 + off), (530, 363 + off))]             # the two mitre cuts
    segs += [((0, y + off), (700, y + off)) for y in (0, 100, 200, 300, 500, 600, 700)]          # other front lines (to line up)
    segs += [((x, 0 + off), (x, 700 + off)) for x in (0, 700)]
    if off: segs += [((0, 0), (700, 0)), ((350, 0), (350, off))]       # a pallet drawn under the product makes the group taller
    side = [((1000, 363), (1029, 363)), ((1000, 401), (1029, 401))]
    side += [((1000, y), (1457, y)) for y in (0, 100, 200, 300, 500, 600, 700)]
    side += [((1000, 0), (1000, 700))]
    n = len(segs); segs += side
    ent = dict(texts=[], dims=[], groups=[dict(id='G1', box=[0, 0, 700, 700 + off], w=700, h=700 + off, seg_idx=list(range(n)), dims=[], texts=[]),
                                          dict(id='G2', box=[1000, 0, 1457, 700], w=457, h=700, seg_idx=list(range(n, len(segs))), dims=[], texts=[])])
    views = {'front': dict(axes=['X', 'Z'], origin=[0, 0], sign=[1, 1], box=[0, 0, 700, 700], group='G1'),
             'side section': dict(axes=['Y', 'Z'], origin=[1000, 0], sign=[1, 1], box=[1000, 0, 1457, 700], group='G2')}
    return Board(ent, segs, views, dict(W=700, D=457, H=700), hatch_list=[dict(pattern='ANSI31', box=[1000, 363, 1029, 401])], register=register)


class TheBoardOnRealDrawingProblems(unittest.TestCase):
    def test_a_mitred_frame_member_takes_its_outer_edge(self):
        p = mitre_board().pieces[0]
        self.assertEqual(p['sizes'], [29.0, 38.0, 468.0]); self.assertEqual(p['box']['X'], [100.0, 568.0])

    def test_a_view_placed_off_is_lined_up_with_the_others_before_measuring(self):
        b = mitre_board(front_offset=26.0)                      # its group's bottom (a pallet) was taken as the product's zero
        self.assertEqual(b.registered, {'front': {'Z': -26.0}})    # its lines sit 26 too high: moved down
        self.assertEqual(b.pieces[0]['sizes'], [29.0, 38.0, 468.0])
        self.assertFalse(mitre_board(front_offset=26.0, register=False).pieces[0]['complete'])      # without it: no length


def skin_board():
    """A top skin 7 thick, drawn 0..457 deep in a side section but hatched only 0..417 (seen on NS 3 DRAWER), plus a 1 mm
    hatched mark (a washer symbol). The front view draws the skin's faces across 0..712."""
    segs = [((0, 736), (712, 736)), ((0, 743), (712, 743)), ((0, 0), (712, 0)), ((0, 0), (0, 743))]                     # front
    side = [((1000, 736), (1457, 736)), ((1000, 743), (1457, 743)), ((1000, 0), (1457, 0)), ((1000, 0), (1000, 743))]  # side section
    n = len(segs); segs += side
    ent = dict(texts=[], dims=[], groups=[dict(id='G1', box=[0, 0, 712, 743], w=712, h=743, seg_idx=list(range(n)), dims=[], texts=[]),
                                          dict(id='G2', box=[1000, 0, 1457, 743], w=457, h=743, seg_idx=list(range(n, len(segs))), dims=[], texts=[])])
    views = {'front': dict(axes=['X', 'Z'], origin=[0, 0], sign=[1, 1], box=[0, 0, 712, 743], group='G1'),
             'side section': dict(axes=['Y', 'Z'], origin=[1000, 0], sign=[1, 1], box=[1000, 0, 1457, 743], group='G2')}
    hatch = [dict(pattern='ANSI31', box=[1000, 736, 1417, 743]), dict(pattern='SOLID', box=[1200, 300, 1201, 330])]
    return Board(ent, segs, views, dict(W=712, D=457, H=743), hatch_list=hatch)


def banded_board():
    """DR1 (16 Dec 2026): a side SECTION (Y, Z) cuts a top-row drawer face (Z 700-860) and a lower, wider drawer's face
    (Z 460-650), both 13 deep. Two plan sections show the faces' lengths: the upper one (height band 690-880) 470 long, the
    lower one (band 150-690) 730 long."""
    side = [((0, 700), (13, 700)), ((0, 860), (13, 860)), ((0, 460), (13, 460)), ((0, 650), (13, 650))]
    up = [((1050, 2000), (1520, 2000)), ((1050, 2013), (1520, 2013))]
    low = [((1050, 3000), (1780, 3000)), ((1050, 3013), (1780, 3013))]
    segs = side + up + low
    ent = dict(texts=[], dims=[], groups=[dict(id='G1', box=[0, 0, 457, 914], w=457, h=914, seg_idx=[0, 1, 2, 3], dims=[], texts=[]),
                                          dict(id='G2', box=[1000, 2000, 1800, 2457], w=800, h=457, seg_idx=[4, 5], dims=[], texts=[]),
                                          dict(id='G3', box=[1000, 3000, 1800, 3457], w=800, h=457, seg_idx=[6, 7], dims=[], texts=[])])
    views = {'side section': dict(axes=['Y', 'Z'], origin=[0, 0], sign=[1, 1], box=[0, 0, 457, 914], group='G1'),
             'upper section': dict(axes=['X', 'Y'], origin=[1000, 2000], sign=[1, 1], box=[1000, 2000, 1800, 2457], group='G2', zrange=[690, 880]),
             'lower section': dict(axes=['X', 'Y'], origin=[1000, 3000], sign=[1, 1], box=[1000, 3000, 1800, 3457], group='G3', zrange=[150, 690])}
    hatch = [dict(pattern='ANSI31', box=[0, 700, 13, 860]), dict(pattern='ANSI31', box=[0, 460, 13, 650])]
    return Board(ent, segs, views, dict(W=800, D=457, H=914), hatch_list=hatch, register=False)


def hatch_only_board(shift=6.0):
    """DR1's bottom plan (16 Dec 2026) is drawn as hatches with almost no lines, and its zero sat 6 mm off in width. The front
    view (exactly the product's width) draws lines at the four blocks' edges; the plan's blocks are drawn `shift` mm to the left."""
    xs = (100, 150, 250, 300, 420, 500, 600, 680)
    segs = [((x, 0), (x, 700)) for x in (0, 700) + xs] + [((0, y), (700, y)) for y in (0, 700)]
    n = len(segs)
    blocks = [(100, 150), (250, 300), (420, 500), (600, 680)]
    hatch = [dict(pattern='ANSI31', box=[1000 + a - shift, 2000, 1000 + b - shift, 2050]) for a, b in blocks]
    segs += [((990, 2100), (1710, 2100))]                       # a dimension line makes the plan's group wider than the product
    ent = dict(texts=[], dims=[], groups=[dict(id='G1', box=[0, 0, 700, 700], w=700, h=700, seg_idx=list(range(n)), dims=[], texts=[]),
                                          dict(id='G2', box=[990, 2000, 1710, 2100], w=720, h=100, seg_idx=[n], dims=[], texts=[])])
    views = {'front': dict(axes=['X', 'Z'], origin=[0, 0], sign=[1, 1], box=[0, 0, 700, 700], group='G1'),
             'plan': dict(axes=['X', 'Y'], origin=[1000, 2000], sign=[1, 1], box=[990, 2000, 1710, 2100], group='G2', zrange=[0, 150])}
    return Board(ent, segs, views, dict(W=700, D=457, H=700), hatch_list=hatch)


class PlanSectionsAndHatchOnlyViews(unittest.TestCase):
    def test_a_cut_takes_its_length_from_the_plan_section_at_its_own_height(self):
        b = banded_board()
        side = sorted((p for p in b.pieces if p['view'] == 'side section'), key=lambda p: p['box']['Z'][0])
        self.assertEqual([p['sizes'] for p in side], [[13.0, 190.0, 730.0], [13.0, 160.0, 470.0]])   # not 730 for both
        self.assertEqual([p['length_from'] for p in side], ['lower section', 'upper section'])

    def test_a_view_drawn_only_as_hatches_is_lined_up_by_its_hatch_edges(self):
        self.assertEqual(hatch_only_board().registered, {'plan': {'X': 6.0}})
        self.assertEqual(hatch_only_board(shift=0.0).registered, {})


class ReadingTheDrawingsOwnPieces(unittest.TestCase):
    def test_a_hatch_that_stops_short_follows_the_piece_s_own_face_lines(self):
        b = skin_board()
        self.assertEqual(len(b.pieces), 1)                                   # the 1 mm mark is a symbol, not a piece
        self.assertEqual(b.pieces[0]['sizes'], [7.0, 457.0, 712.0])        # hatched to 417, drawn to 457


class HatchLoops(unittest.TestCase):
    def test_one_hatch_with_separate_loops_and_a_hole_gives_one_region_per_solid(self):
        from ladder.crew.board import regions
        sq = lambda x0, y0, x1, y1: [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
        h = dict(pattern='ANSI31', box=(0, 0, 100, 60), loops=[sq(0, 0, 40, 10), sq(60, 0, 100, 60), sq(70, 10, 90, 50),   # 2 solids + a hole
                                                                [[0, 20], [40, 20], [30, 30], [0, 30]]])                     # a mitred piece
        r = regions([h])
        self.assertEqual([x['box'] for x in r], [(0, 0, 40, 10), (60, 0, 100, 60), (0, 20, 40, 30)])
        self.assertEqual([bool(x.get('shaped')) for x in r], [False, False, True])
        self.assertEqual(regions([dict(pattern='ANSI31', box=(0, 0, 5, 5))])[0]['box'], (0, 0, 5, 5))     # no loops: the box

    def test_a_piece_thinner_than_3_mm_is_marked_as_metal(self):
        from ladder.crew import board as BD
        p = dict(id='S01', sizes=[2.5, 20.0, 347.0], box={}, view='v', along='Y', length_from='w', complete=True, pattern='ANSI31')
        self.assertIn('metal', small_board().piece_row(p)['likely'])
        self.assertNotIn('likely', small_board().piece_row(dict(p, sizes=[4.0, 317.0, 431.0])))

    def test_a_solid_fill_is_a_symbol_not_a_piece(self):
        b = skin_board()
        b2 = Board(b.ent, b.segs, {k: dict(v) for k, v in skin_board().views.items()}, b.size,
                   hatch_list=[dict(pattern='SOLID', box=[1000, 736, 1417, 743])], register=False)
        self.assertEqual(b2.pieces, [])


class SnapToMeasuredPieces(unittest.TestCase):
    # live DR1 runs 23-27 (15 Dec 2026): the builder wrote rails "between stiles" (347) where the drawing cuts them at 477
    def test_a_part_on_a_measured_piece_takes_its_length(self):
        from ladder.crew.team import snap_to_pieces
        b = small_board()                                                      # S01: a rail 18 x 40, cut 560 long (X 20..580)
        parts = [dict(id='P1', name='rail', role='rail', T=18, W=40, L=480, qty=1, src=dict(T='S01', W='S01', L='M001'), geo=[[60, 540, 0, 40, 500, 518]])]
        ch = snap_to_pieces(b, parts)
        self.assertEqual(ch[0]['now'], 560.0); self.assertEqual(parts[0]['L'], 560.0)
        self.assertEqual(parts[0]['geo'][0], [20.0, 580.0, 0.0, 40.0, 500.0, 518.0]); self.assertEqual(parts[0]['src']['L'], 'S01')

    def test_a_written_dimension_a_different_cross_section_or_another_place_stays(self):
        from ladder.crew.team import snap_to_pieces
        b = small_board()
        dim = [dict(id='P1', role='rail', T=18, W=40, L=480, src=dict(L='D001'), geo=[[60, 540, 0, 40, 500, 518]])]
        other = [dict(id='P2', role='rail', T=19, W=41, L=480, src={}, geo=[[60, 540, 0, 40, 500, 518]])]      # 2 mm off in total
        away = [dict(id='P3', role='rail', T=18, W=40, L=480, src={}, geo=[[60, 540, 300, 340, 100, 118]])]   # not where S01 is
        self.assertEqual([snap_to_pieces(b, x) for x in (dim, other, away)], [[], [], []])


class EveryCopyIsPlaced(unittest.TestCase):
    # live DR1 run 29 (15 Dec 2026): one box per part row, 53 boxes for 206 pieces - the redraw showed one drawer of seven
    def test_copies_come_from_the_drawings_own_pieces_then_from_the_mirror(self):
        from ladder.crew.team import fill_instances
        b = small_board()
        b.pieces.append(dict(id='S02', sizes=[18.0, 40.0, 560.0], complete=True, box={'X': [20.0, 580.0], 'Y': [400.0, 440.0], 'Z': [500.0, 518.0]}))
        parts = [dict(id='P1', role='rail', T=18, W=40, L=560, qty=2, geo=[[20, 580, 0, 40, 500, 518]]),
                 dict(id='P2', role='klos', T=20, W=20, L=40, qty=2, geo=[[10, 30, 100, 120, 0, 40]])]
        self.assertEqual(fill_instances(b, parts, dict(W=600, D=457, H=600)), 2)
        self.assertEqual(parts[0]['geo'][1], [20.0, 580.0, 400.0, 440.0, 500.0, 518.0])     # the measured copy at the back
        self.assertEqual(parts[1]['geo'][1], [570, 590, 100, 120, 0, 40])                     # the mirror across the width
        self.assertEqual(fill_instances(b, parts, dict(W=600)), 0)                             # nothing more to place


    def test_a_mirror_copy_touching_another_part_is_still_placed(self):
        # the console (17 Dec 2026): the fourth side stile overlapped the back panel's box by a few mm and was never placed
        from ladder.crew.team import fill_instances
        b = small_board()
        parts = [dict(id='P1', role='stile', T=6, W=45, L=540, qty=2, geo=[[6, 12, 412, 457, 259, 799]]),
                 dict(id='P2', role='back_panel', T=13, W=623, L=590, qty=1, geo=[[8, 594, 443, 456, 205, 828]])]
        self.assertEqual(fill_instances(b, parts, dict(W=600, D=457, H=900)), 1)
        self.assertEqual(parts[0]['geo'][1], [588, 594, 412, 457, 259, 799])

    def test_back_copies_are_placed_only_where_a_view_showing_depth_draws_them(self):
        # DR1 run 35 (17 Dec 2026): the plan and side views showed 2 of 4 feet
        from ladder.crew.board import Board
        from ladder.crew.team import fill_instances
        rect = lambda x0, y0, x1, y1: [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]
        segs = rect(0, 0, 40, 100) + rect(560, 0, 600, 100) + rect(1000, 0, 1040, 100) + rect(1417, 0, 1457, 100)   # feet: front, side
        ent = dict(texts=[], dims=[], groups=[dict(id='G1', box=[0, 0, 600, 100], w=600, h=100, seg_idx=list(range(8)), dims=[], texts=[]),
                                             dict(id='G2', box=[1000, 0, 1457, 100], w=457, h=100, seg_idx=list(range(8, 16)), dims=[], texts=[])])
        views = {'front': dict(axes=['X', 'Z'], origin=[0, 0], sign=[1, 1], box=[-60, -60, 660, 660], group='G1'),
                 'side': dict(axes=['Y', 'Z'], origin=[1000, 0], sign=[1, 1], box=[940, -60, 1517, 660], group='G2')}
        b = Board(ent, segs, views, dict(W=600, D=457, H=600), hatch_list=[])
        feet = dict(id='P1', role='foot', T=40, W=40, L=100, qty=4, geo=[[0, 40, 0, 40, 0, 100]])
        face = dict(id='P2', role='drawer_face', T=20, W=100, L=300, qty=3, geo=[[0, 300, 0, 20, 200, 300]])
        fill_instances(b, [feet, face], dict(W=600, D=457, H=600))
        self.assertEqual(sorted(tuple(g[:4]) for g in feet['geo']), [(0, 40, 0, 40), (0, 40, 417, 457), (560, 600, 0, 40), (560, 600, 417, 457)])
        self.assertEqual(len(face['geo']), 2)          # the left / right copy; a face at the back is not drawn, so it is not placed


class CostingAnAsDrawnBreakdown(unittest.TestCase):
    def test_an_assembly_heading_without_a_size_is_written_blank_not_zero(self):
        # live DR1 run 23 (15 Dec 2026): headings with sizes 0 were priced by the form: 40 #N/A cells
        import inspect
        from ladder import mbf
        src = inspect.getsource(mbf)
        self.assertIn("blank = lambda v: None if not v else v", src)

    def test_drawn_boards_are_costed_at_a_stocked_thickness_even_without_a_price_book(self):
        from ladder import draft_check as DC
        bom = dict(size=dict(W=712, D=457, H=743), carton={}, parts=[
            dict(id='P1', name='panel samp', role='side_skin', T=7, W=398.5, L=528, qty=2, mat='m'),
            dict(id='P2', name='penebal', role='side_frame_v', T=9.5, W=75, L=528, qty=4, mat='p'),
            dict(id='P3', name='isi counter weight', role='fill', T=18, W=200, L=200, qty=2, mat='tekel')])
        b, rep = DC.check(bom, None, apply_rules=False)       # live 11 Dec 2026: no price book, 91 formula errors in the MBF
        p = {x['id']: x for x in b['parts']}
        self.assertEqual((p['P1']['T'], p['P1']['T_drawn']), (6, 7))
        self.assertEqual((p['P2']['T'], p['P2']['T_drawn']), (9, 9.5))
        self.assertEqual(p['P3']['qty'], 0); self.assertEqual(rep['not_costed'][0]['id'], 'P3')


# ------------------------------------------------------------------ the gateway's tool loop
def turn(*blocks, stop='tool_use', usage=(500, 100, 2000, 300)):
    i, o, cr, cw = usage
    return NS(content=list(blocks), stop_reason=stop, model='claude-opus-5-5', stop_details=None,
              usage=NS(input_tokens=i, output_tokens=o, cache_read_input_tokens=cr, cache_creation_input_tokens=cw))


def use(name, inp, id_):
    return NS(type='tool_use', id=id_, name=name, input=inp)


class Client:
    def __init__(self, *replies):
        self.replies, self.requests = list(replies), []
        self.messages = NS(create=self._create); self.beta = NS(messages=NS(create=self._create))

    def _create(self, **kw):
        self.requests.append(dict(kw, messages=list(kw['messages']))); return self.replies.pop(0)


FIX = dict(changes=[dict(op='remove', id='P9', why='not drawn', part=None)], questions=[])


class TheToolLoop(unittest.TestCase):
    def setUp(self):
        self.saved = copy.deepcopy(ST.S)              # other test files expect the settings they left: put them back after
        ST.use(ST.DEFAULT_PATH)
        self.tools = team.READ_TOOLS + [team._finish_tool('submit_fixes', 'answer', 'inspector')]

    def tearDown(self):
        ST.S.clear(); ST.S.update(self.saved)

    def ask(self, client, run_tool, store=None, **kw):
        gw = G.Gateway(store=store or G.MemoryStore(), client=client)
        return gw, gw.agent('inspector', 'question', dict(dwg='x'), self.tools, run_tool, 'submit_fixes', stage='5 inspector', **kw)

    def test_tools_run_then_a_refused_answer_is_sent_back_then_accepted(self):
        seen = []

        def run_tool(name, inp):
            seen.append(name)
            if name == 'submit_fixes': return '' if seen.count('submit_fixes') > 1 else 'Fix these: P9 is drawn'
            return json.dumps(dict(ok=name))
        c = Client(turn(use('list_pieces', {}, 'a'), use('measure', dict(view='front', axis='X', at=1), 'b')),
                   turn(use('submit_fixes', FIX, 'c')), turn(use('submit_fixes', FIX, 'd')))
        gw, a = self.ask(c, run_tool)
        self.assertEqual(a.status, 'answered')
        self.assertEqual(a.data['_trace'], dict(turns=3, tools={'list_pieces': 1, 'measure': 1, 'submit_fixes': 2}, refused_answers=1))
        res = c.requests[1]['messages'][-1]['content']                  # both tool results in ONE user message
        self.assertEqual([r['tool_use_id'] for r in res], ['a', 'b'])
        self.assertTrue(c.requests[2]['messages'][-1]['content'][0]['is_error'])
        self.assertEqual(c.requests[0]['cache_control'], {'type': 'ephemeral'})
        self.assertNotIn('format', c.requests[0]['output_config'])      # the answer comes through the finish tool
        self.assertEqual(len(gw.store.calls), 3)
        self.assertEqual(gw.by_stage['5 inspector']['calls'], 3)
        self.assertEqual(gw.capped_tokens, 3 * (500 + 100 + 300))      # cached re-reads are not counted by the token cap

    def test_near_the_last_turn_the_agent_is_asked_for_its_answer(self):
        c = Client(turn(use('list_views', {}, 'a')), turn(use('list_views', {}, 'b')), turn(use('submit_fixes', FIX, 'c')))
        _, a = self.ask(c, lambda n, i: '' if n == 'submit_fixes' else '{}', max_turns=4)      # asked two turns before the end
        self.assertTrue(a.ok)
        last = c.requests[2]['messages'][-1]['content']
        self.assertEqual(last[-1]['type'], 'text'); self.assertIn('submit_fixes NOW', last[-1]['text'])
        self.assertEqual(a.data['_trace']['wrap_up'], 2)
        self.assertNotIn('text', [b.get('type') for b in c.requests[1]['messages'][-1]['content']])     # not earlier

    def test_a_refused_answer_is_taken_when_the_turns_run_out(self):
        # live DR1 run 25 (15 Dec 2026): one answer refused, then 11 turns of looking, then nothing - 1.14 USD lost
        c = Client(turn(use('submit_fixes', FIX, 'a')), turn(use('list_views', {}, 'b')), turn(use('list_views', {}, 'c')))
        _, a = self.ask(c, lambda n, i: 'Fix these: wrong source' if n == 'submit_fixes' else '{}', max_turns=3)
        self.assertEqual(a.status, 'answered'); self.assertIn('turn limit', a.note)
        self.assertTrue(a.data['_trace']['taken_at_limit']); self.assertEqual(a.data['changes'], FIX['changes'])

    def test_a_bad_shape_is_refused_without_running_the_check(self):
        ran = []
        c = Client(turn(use('submit_fixes', dict(changes='all'), 'a')), turn(use('submit_fixes', FIX, 'b')))
        _, a = self.ask(c, lambda n, i: ran.append(n) or '')
        self.assertTrue(a.ok); self.assertEqual(ran, ['submit_fixes'])

    def test_the_same_question_is_answered_from_the_cache(self):
        store = G.MemoryStore()
        self.ask(Client(turn(use('submit_fixes', FIX, 'a'))), lambda n, i: '', store=store)
        c = Client()
        gw, a = self.ask(c, lambda n, i: '', store=store)
        self.assertEqual(a.status, 'cached'); self.assertEqual(c.requests, [])

    def test_no_tool_call_is_nudged_then_given_up(self):
        txt = NS(type='text', text='I think it is fine.')
        _, a = self.ask(Client(turn(txt, stop='end_turn'), turn(txt, stop='end_turn'), turn(txt, stop='end_turn')), lambda n, i: '')
        self.assertEqual(a.status, 'invalid'); self.assertIn('without calling submit_fixes', a.note)

    def test_a_tool_error_goes_back_to_the_agent_and_turns_are_capped(self):
        def run_tool(name, inp):
            raise KeyError('view')
        c = Client(*[turn(use('measure', {}, f't{i}')) for i in range(3)])
        _, a = self.ask(c, run_tool, max_turns=3)
        self.assertEqual(a.status, 'invalid'); self.assertIn('after 3 turns', a.note)
        self.assertTrue(c.requests[1]['messages'][-1]['content'][0]['is_error'])

    def test_the_cost_cap_stops_a_long_loop(self):
        s = json.load(open(ST.DEFAULT_PATH)); s['llm']['budget_usd_per_run'] = 0.001
        p = os.path.join(os.path.dirname(HERE), 'out_test_crew_settings.json'); json.dump(s, open(p, 'w'))
        try:
            ST.use(p)
            c = Client(*[turn(use('list_views', {}, f't{i}')) for i in range(5)])
            with self.assertRaises(G.BudgetExceeded): self.ask(c, lambda n, i: '{}')
            self.assertEqual(len(c.requests), 1)
        finally:
            os.remove(p)

    def test_with_a_usd_cap_the_token_count_does_not_stop_an_agent(self):
        # live 15 Dec 2026: DR1 stopped at 205k tokens with 1.53 of 2.40 USD spent
        ST.S['llm'].update(max_tokens_per_run=1000, budget_usd_per_run=5)
        c = Client(turn(use('list_views', {}, 'a')), turn(use('submit_fixes', FIX, 'b')))
        _, a = self.ask(c, lambda n, i: '' if n == 'submit_fixes' else '{}')
        self.assertTrue(a.ok)
        ST.S['llm'].update(budget_usd_per_run=0)                 # no USD cap: the token cap still applies
        with self.assertRaises(G.BudgetExceeded): self.ask(Client(turn(use('list_views', {}, 'a')), turn(use('list_views', {}, 'b'))), lambda n, i: '{}')

    def test_batch_mode_does_not_run_an_agent(self):
        gw = G.Gateway(client=Client(), mode='collect')
        a = gw.agent('inspector', 'q', dict(dwg='x'), self.tools, lambda n, i: '', 'submit_fixes')
        self.assertEqual(a.status, 'not_sent')

    def test_the_crew_flow_is_a_valid_setting(self):
        self.assertEqual(ST.validate({'llm': {'flow': 'crew'}}), [])
        self.assertTrue(ST.validate({'llm': {'flow': 'swarm'}}))


@unittest.skipUnless(HAVE_DWG, 'needs LibreDWG (dwgread)')
class AWholeCrewRun(unittest.TestCase):
    def setUp(self):
        self.saved = copy.deepcopy(ST.S)

    def tearDown(self):
        ST.S.clear(); ST.S.update(self.saved)

    def test_builder_and_inspector_with_a_scripted_claude(self):
        r = AT.run_variant('same-buyer', live=False, overrides={'llm.flow': 'crew', 'llm.crew_inspect_rounds': 2})   # inspector off by default; tested on
        self.assertIsNone(r['blocked'])
        st = r['stages']
        b = st['4 builder (crew)']
        self.assertEqual(b['refused_answers'], 1)                         # the wrong citation was refused and fixed
        self.assertEqual(b['tools'].get('list_pieces'), 1)
        ins = st['5 verify and inspect (crew)']
        self.assertEqual(ins['kept'], 2)                                  # the two parts left out came back
        self.assertGreaterEqual(ins['undone'], 1)                         # the wrong change was undone by the verifier
        self.assertLess(ins['issues_after'], ins['issues_before'])
        self.assertEqual(r['by_box']['resolved']['found'], r['by_box']['resolved']['hand'])
        self.assertEqual(r['draft']['by'], 'claude crew'); self.assertFalse(r['draft']['accepted'])
        out = os.path.join(AT.os.path.dirname(AT.PRODUCT), 'out_agents_same-buyer')
        self.assertTrue(os.path.exists(os.path.join(out, 'pieces.json')))
        self.assertTrue(os.path.exists(os.path.join(out, 'inspector_log.json')))
        shutil.rmtree(out, ignore_errors=True)


if __name__ == '__main__':
    unittest.main()


class EveryPartReachesTheCostingSheet(unittest.TestCase):
    """NI2 run 31 (16 Dec 2026): the AI's assembly headings were named differently from their parts' asm ('carcass / front frame'
    over parts with asm 'carcass'); the MBF writer grouped by the heading's name and 17 of 30 parts were never costed."""
    def test_parts_are_written_under_their_heading_even_when_the_names_differ(self):
        from ladder import mbf
        parts = [dict(id='A1', role='assembly', name='carcass / front frame', asm='carcass', T=0, W=0, L=0, qty=1, mat='asm'),
                 dict(id='P1', role='stile', name='front stile', asm='carcass', T=18, W=61, L=185, qty=2, mat='M'),
                 dict(id='A2', role='assembly', name='posts and feet', asm='legs', T=0, W=0, L=0, qty=1, mat='asm'),
                 dict(id='P2', role='leg', name='post', asm='legs', T=66, W=66, L=221, qty=4, mat='M'),
                 dict(id='P3', role='block', name='block without a heading', asm='loose', T=15, W=15, L=40, qty=2, mat='MX')]
        b = dict(parts=parts, veneer=[], hardware=[], veneer_codes=dict(face=0, back=0, edge=0), size=dict(W=610, D=457, H=610), product='t')
        C = eval(mbf.spec_source(b).split('\nC = ')[1].split('\nV = ')[0])
        self.assertEqual([t[0] for t in C if t and t[0] != 'asm'], ['front stile', 'post', 'block without a heading'])
        self.assertEqual([t[1] for t in C if t and t[0] == 'asm'], ['carcass / front frame', 'posts and feet'])


class FinishingForAnAIDraft(unittest.TestCase):
    """S1 (16 Dec 2026): NI2 run 31 costed finishing 0 - no code on any line and every assembly heading without a size."""
    def test_boxes_codes_and_questions_are_filled_in_only_where_left_out(self):
        from ladder import finish as FIN
        leg = lambda x: [x, x + 66, 20, 86, 0, 221]
        parts = [dict(role='assembly', name='top panel', asm='top', T=0, W=0, L=0, qty=1),
                 dict(role='top_skin', name='panel top', asm='top', qty=1, visible=True, geo=[[0, 610, 0, 457, 590, 597]]),
                 dict(role='top_core', name='penebal', asm='top', qty=2, visible=None, geo=[[0, 75, 0, 457, 571, 590], [535, 610, 0, 457, 571, 590]]),
                 dict(role='assembly', name='posts', asm='legs', T=0, W=0, L=0, qty=1),
                 dict(role='post', name='post', asm='legs', qty=4, geo=[leg(0), leg(300), leg(450), leg(544)]),
                 dict(role='assembly', name='back assembly', asm='back', T=0, W=0, L=0, qty=1),
                 dict(role='back_panel', name='back panel', asm='back', qty=1, geo=[[25, 585, 450, 457, 405, 590]]),
                 dict(role='assembly', name='RAKITAN TOP', asm='RAKITAN TOP', T=26, W=457, L=610, qty=1, fin='cd'),
                 dict(role='top_skin', name='kept', asm='RAKITAN TOP', qty=1, geo=[[0, 1, 0, 1, 0, 1]])]
        b = dict(parts=parts, hardware=[['handle', 1, None, 'drawn'], ['glides', 4, 1500, 'rule H03']])
        q = FIN.assign(b) + FIN.unpriced_hardware(b)
        top, legs, back, kept = (parts[i] for i in (0, 3, 5, 7))
        self.assertEqual((top['T'], top['W'], top['L'], top['qty'], top['fin']), (26, 457, 610, 1, 'bc'))   # one box from the drawn parts
        self.assertEqual((legs['T'], legs['W'], legs['L'], legs['qty']), (66, 66, 221, 4))                 # four separate copies
        self.assertEqual(back['fin'], 'd')                                                                  # F02 / F03
        self.assertEqual((kept['T'], kept['fin']), (26, 'cd'))                                              # a person's heading untouched
        self.assertEqual(b['finishing_system'], 'NC Stn 4-Stp High')
        self.assertTrue(any('confirm the buyer' in x for x in q)); self.assertTrue(any('1 hardware lines have no price' in x for x in q))

    def test_an_unknown_visibility_keeps_the_ai_s_solid_material(self):
        from ladder import checks
        R = dict(visible_solid='M', hidden_solid='MX', top_skin_T=6, top_core_T=18, top_core_layers=1, hidden_core_board='p', stock_T=[18])
        b = dict(parts=[dict(id='P1', role='post', name='post', mat='M', T=66, W=66, L=221, qty=4, visible=None),
                        dict(id='P2', role='rail', name='rail', mat='M', T=18, W=40, L=500, qty=1, visible=False)], layout=dict(top_T=26, feet_H=399), size=dict(H=610))
        found = [f for f in checks.r2_material(b, dict(rules=R)) if f.code == 'B4']
        self.assertEqual([(f.part, f.change) for f in found], [('P2', {'mat': 'MX'})])


class PricesForACosting(unittest.TestCase):
    """S2 (16 Dec 2026): the product's price book, else the uploaded master price list; the month's IDR/USD rate on top;
    hardware lines without a price are priced from the list by name."""
    def test_the_price_book_and_the_rate_used(self):
        import tempfile
        from ladder import pricing as PR
        std, work = tempfile.mkdtemp(), tempfile.mkdtemp()
        self.assertEqual(PR.book_for(None, work, std), (None, {'price_book': "the form's own month", 'fx': None}))
        json.dump(dict(fx=16000, month='2026-12'), open(os.path.join(std, 'pricing_fx.json'), 'w'))
        path, used = PR.book_for(None, work, std)                               # no price list: the form's prices at this rate
        b = json.load(open(path))
        self.assertEqual((b['fx'], b['month'], b['items']), (16000.0, '2026-12-01', {})); self.assertEqual(used['fx'], {'idr_per_usd': 16000.0, 'month': '2026-12'})
        os.makedirs(os.path.join(std, 'price_books'))
        json.dump(dict(name='master', month='2026-11-01', costing_date='2026-11-01', fx=17500, items={'X': {'value': 1}}, finishing={},
                       hardware={'drawer handle': {'value': 26250, 'unit': 'IDR/pc'}, 'hanger bolt': {'value': 3500}, 'bolt': {'value': 1}}),
                  open(os.path.join(std, 'price_books', 'master.json'), 'w'))
        path, used = PR.book_for(None, work, std)
        b = json.load(open(path))
        self.assertEqual((b['fx'], b['month'], used['price_book']), (16000.0, '2026-11-01', 'price_books/master.json'))
        own = os.path.join(std, 'price_books', 'own.json'); json.dump(dict(name='own', month='2025-04-01', costing_date='2025-04-01', fx=15000, items={}), open(own, 'w'))
        self.assertEqual(PR.book_for('price_books/own.json', tempfile.mkdtemp(), std)[1]['price_book'], 'price_books/own.json')   # the product's own wins
        bom = dict(hardware=[['Drawer handle A4238', 1, None, 'drawn'], ['Hanger bolt M8 x 2"', 12, None, 'drawn'], ['Plat connector', 2, None, ''],
                             ['Adjustable leveler M6', 4, 1500, 'R&D']])
        priced, unpriced = PR.price_hardware(bom, path)
        self.assertEqual([h[2] for h in bom['hardware']], [26250, 3500, None, 1500])      # the longest matching name wins (not 'bolt')
        self.assertEqual(unpriced, ['Plat connector']); self.assertIn('price list: hanger bolt', bom['hardware'][1][3])


class RulesSwitchedOffByTheOwner(unittest.TestCase):
    """S5 (16 Dec 2026): a rule the owner switches off (engine setting ladder.rules_off) never changes a number; it is a flag."""
    def test_a_switched_off_rule_only_flags_by_its_code_or_the_rule_it_names(self):
        from ladder import rulebook as RB
        from ladder.checks import Finding
        was = ST.S['ladder']['rules_off']
        try:
            ST.S['ladder']['rules_off'] = 'none'
            f = Finding('B4', 'FIX', 'post: mat M -> MX', 'P1', {'mat': 'MX'}, 'visible solid = mahogany, hidden = mixwood', 'Medium')
            self.assertEqual(RB.gate(f, {}).sev, 'FIX')
            ST.S['ladder']['rules_off'] = 'b4; N16'
            g = RB.gate(f, {})
            self.assertEqual((g.sev, g.change), ('FLAG', {})); self.assertIn('B4 switched off', g.msg)
            named = Finding('A12', 'FIX', 'side', 'P2', {'L': 1}, 'side = one full skin per side (N16)', 'High')
            self.assertEqual(RB.gate(named, {'std': {'member_W': 1}}).sev, 'FLAG')               # by the rulebook rule it names
            self.assertEqual(RB.gate(Finding('P1', 'FIX', 'carton', '(sheet)', {'carton': 1}, 'Tier 1 carton', 'High'), {}).sev, 'FIX')
        finally:
            ST.S['ladder']['rules_off'] = was
