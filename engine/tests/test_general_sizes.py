"""R&D's general (Tier 1) conventions on an as-drawn AI draft (D-52, 17 Dec 2026): panel + spare from its own drawn
assembly, the face veneer species the notes name, pallet skids from the carton."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from ladder import general_sizes as GS


def part(i, role, T, W, L, geo, asm=None, mat='m', qty=1, name=None):
    return dict(id=i, name=name or role, role=role, T=T, W=W, L=L, qty=qty, mat=mat, asm=asm, geo=geo)


class PanelSizes(unittest.TestCase):
    def test_a_skin_takes_its_assembly_box_plus_ten(self):
        # a hollow side: two 6 mm skins on a 6 mm frame; the outer skin is drawn shorter than the frame
        b = dict(parts=[part('P1', 'side_skin', 6, 441, 641, [[0, 6, 16, 457, 213, 854]], 'SIDE'),
                        part('P2', 'side_frame_long', 6, 55, 441, [[6, 12, 16, 457, 204, 259], [6, 12, 16, 457, 799, 854]], 'SIDE')])
        ch = GS.panel_sizes(b)
        self.assertEqual((b['parts'][0]['W'], b['parts'][0]['L']), (451.0, 660.0))
        self.assertEqual(ch[0]['basis'], 'assembly')
        self.assertEqual(b['parts'][1]['L'], 441)                               # a frame strip is not a panel: unchanged

    def test_a_drawer_face_takes_width_and_height_never_the_drawer_depth(self):
        b = dict(parts=[part('P1', 'drawer_face', 15, 151, 434, [[0, 434, 0, 15, 0, 151]], 'DRAWER'),
                        part('P2', 'drawer_side', 12, 120, 367, [[10, 22, 15, 382, 10, 130]], 'DRAWER', mat='MX')])
        GS.panel_sizes(b)
        self.assertEqual((b['parts'][0]['W'], b['parts'][0]['L']), (161.0, 444.0))

    def test_a_panel_alone_takes_its_own_drawn_size_and_a_solid_part_is_left(self):
        b = dict(parts=[part('P1', 'door', 15, 524, 641, [[0, 524, 0, 15, 213, 854]], 'DOOR'),
                        part('P2', 'side_skin', 18, 400, 600, [[0, 18, 0, 400, 0, 600]], 'SIDE', mat='M')])
        GS.panel_sizes(b)
        self.assertEqual((b['parts'][0]['W'], b['parts'][0]['L']), (534.0, 651.0))
        self.assertEqual((b['parts'][1]['W'], b['parts'][1]['L']), (400, 600))     # solid wood: not a board skin


    def test_a_panel_inside_its_assembly_keeps_its_drawn_size(self):
        # a dust panel in the base frame's rebate, 1.5 mm under the frame's top face: not a skin (run 45, 17 Dec 2026)
        b = dict(parts=[part('P1', 'dust_panel', 2.5, 300, 700, [[50, 750, 50, 350, 14, 16.5]], 'BASE'),
                        part('P2', 'base_front', 18, 50, 800, [[0, 800, 350, 400, 0, 18], [0, 800, 0, 50, 0, 18]], 'BASE', mat='MX'),
                        part('P3', 'base_side', 18, 50, 300, [[0, 50, 50, 350, 0, 18], [750, 800, 50, 350, 0, 18]], 'BASE', mat='MX')])
        self.assertEqual(GS.panel_sizes(b), [])
        self.assertEqual((b['parts'][0]['W'], b['parts'][0]['L']), (300, 700))


class VeneerSpecies(unittest.TestCase):
    def test_the_species_named_next_to_veneer_is_costed(self):
        b = dict(material_note='MDF panels with sungkai veneer (sengon backer), solid sungkai visible', veneer_codes=dict(face=9, back=31, edge=9))
        self.assertEqual(GS.veneer_species(b)['now'], 56)
        self.assertEqual(b['veneer_codes'], dict(face=56, back=31, edge=56))

    def test_no_veneer_word_or_an_unknown_species_changes_nothing(self):
        for note in ('solid sungkai', 'white oak veneer'):
            b = dict(material_note=note, veneer_codes=dict(face=9, back=31, edge=9))
            self.assertIsNone(GS.veneer_species(b)); self.assertEqual(b['veneer_codes']['face'], 9)


class Pallet(unittest.TestCase):
    def test_skids_from_the_carton_once_with_a_question(self):
        b = dict(carton=dict(L=2197, W=552, H=984), parts=[part('P1', 'side_skin', 6, 441, 641, [])])
        new, q = GS.pallet(b)
        self.assertEqual([(p['role'], p['T'], p['W'], p['L'], p['qty']) for p in new], [('skid_long', 15, 100, 2197, 2), ('skid_short', 15, 100, 552, 6)])
        self.assertTrue(all(p['no_geo'] for p in new))                         # never drawn: left out of "vs drawing"
        self.assertIn('confirm', q)
        self.assertEqual(GS.pallet(b), ([], None))                              # a draft that has skids keeps its own

    def test_no_carton_no_skids(self):
        self.assertEqual(GS.pallet(dict(parts=[])), ([], None))


if __name__ == '__main__':
    unittest.main()


class VeneerRows(unittest.TestCase):
    def test_a_skin_under_another_role_name_is_veneered_like_the_others(self):
        from ladder import checks as CH
        b = dict(veneer=[], parts=[part('P1', 'base_skin', 6, 437, 2074, [], 'BOTTOM', qty=2)])
        f = CH.r2_veneer(b, {})
        self.assertEqual(f[0].change['_bom']['veneer'], [['base_skin', 457, 2094, 2, 2]])


class SwitchedOff(unittest.TestCase):
    def test_with_rnd_sizing_off_only_the_veneer_species_applies(self):
        b = dict(material_note='sungkai veneer', veneer_codes=dict(face=9, back=31, edge=9), carton=dict(L=800, W=500, H=700),
                 parts=[part('P1', 'door', 15, 524, 641, [[0, 524, 0, 15, 213, 854]], 'DOOR')])
        log, qs = GS.apply(b, rnd_sizing=False)
        self.assertEqual((b['parts'][0]['W'], b['parts'][0]['L']), (524, 641)); self.assertEqual(len(b['parts']), 1)
        self.assertEqual(b['veneer_codes']['face'], 56); self.assertEqual(qs, [])


class ErrorRoots(unittest.TestCase):
    def test_the_first_broken_line_is_named_not_the_totals(self):
        import openpyxl, tempfile
        from ladder.run_product import error_roots
        wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'Tgl - Ket'
        ws['B45'] = 'panel pintu'; ws['R45'] = '#VALUE!'; ws['AC1'] = '#VALUE!'
        f = os.path.join(tempfile.mkdtemp(), 'm.xlsx'); wb.save(f)
        self.assertEqual(error_roots(f), ["row 45 'panel pintu' (#VALUE! in R45)"])


class DrawerTypesAndLocks(unittest.TestCase):
    """a 4-drawer chest (17 Dec 2026): faces a few mm apart are one drawer type; drawn sizes are kept on an AI draft"""
    R = dict(drawer_front_minus=15, drawer_height_minus=10, drawer_side_minus_depth=10, drawer_bottom_minus=12, skin_plus=10,
             drawer_face_T=15, hidden_core_board='m', drawer_corner_klos_per_drawer=8, drawer_klos150_per_drawer=4)

    def chest(self):
        faces = [231.17, 230.58, 238.51, 233.9]
        return dict(size=dict(W=1016, D=457, H=1067), layout=dict(top_T=16, feet_H=75, drawers=[dict(face_W=1015, face_H=h, box_depth=350, n=1) for h in faces]),
                    parts=[part('P30', 'drawer_front', 12.5, 150, 953, [[0, 1, 0, 1, 0, 1]] * 8, 'LACI', mat='l', qty=8)])

    def test_near_identical_faces_are_one_type_and_keep_all_drawers(self):
        from ladder import checks as CH
        f = [x for x in CH.r1_drawer(self.chest(), dict(rules=self.R)) if x.code == 'N19' and x.sev == 'FIX']
        self.assertEqual(f[0].change.get('qty', 8), 8)                          # 4 drawers x front and back: kept, not cut to one drawer's 2

    def test_a_drawn_and_sourced_size_is_kept_and_the_rule_only_flags(self):
        from ladder import checks as CH
        b = self.chest(); b['parts'][0]['src'] = dict(T='S94', W='S94', L='D070')
        self.assertGreater(GS.lock_drawn(b), 0)
        out = CH.r1_drawer(b, dict(rules=self.R))
        self.assertEqual([x.code for x in out if x.sev == 'FIX'], [])
        self.assertTrue(any(x.code == 'A16' for x in out))

    def test_different_drawer_types_without_a_type_on_the_parts_only_flag(self):
        from ladder import checks as CH
        b = self.chest(); b['layout']['drawers'] = [dict(face_W=489.5, face_H=175, box_depth=350, n=3), dict(face_W=749.5, face_H=208.5, box_depth=350, n=4)]
        out = CH.r1_drawer(b, dict(rules=self.R))
        self.assertEqual([(x.code, x.sev) for x in out if x.code == 'N19'], [('N19', 'FLAG')])


class VeneeredBoardThickness(unittest.TestCase):
    def test_a_veneered_board_snaps_down_to_the_board_under_its_veneer(self):
        # a veneered skin drawn 4 (board + veneer) is the 3 mm board under it, not the nearer 4.75 (run 45);
        # a plain board still takes the nearest
        from ladder import draft_check as DC
        pb = os.path.join(os.path.dirname(__file__), '..', 'standards', 'price_books', 'april_2025.json')
        st = DC.stocked(pb)['m']
        if not (3 in st and 4.75 in st): self.skipTest('price book without MDF 3 and 4.75')
        b = dict(size=dict(W=900, D=400, H=900), parts=[
            dict(id='P1', name='panel samping (MDF 3 + veneer)', role='side_skin', T=4, W=380, L=850, qty=2, mat='m'),
            dict(id='P2', name='shelf', role='shelf', T=4, W=400, L=900, qty=1, mat='m'),
            dict(id='P3', name='drawer bottom', role='drawer_bottom', T=4.5, W=300, L=800, qty=1, mat='m')])
        out, _ = DC.check(b, pb)
        self.assertEqual([p['T'] for p in out['parts']], [3, 4.75, 3])     # a veneered 4.5: never the thicker 4.75
        self.assertEqual(out['parts'][0]['T_drawn'], 4)


class FinishingSystem(unittest.TestCase):
    def test_the_list_matches_the_form_and_free_text_falls_back_with_a_question(self):
        import openpyxl
        from ladder import finish as FIN
        here = os.path.join(os.path.dirname(__file__), '..', 'templates', 'MBF_rev30-10-26.xlsx')
        ws = openpyxl.load_workbook(here, data_only=True)['Database']
        self.assertEqual(tuple(ws.cell(r, 5).value for r in range(5, 13)), FIN.SYSTEMS)
        b = dict(finishing_system='Low step finish to match the case (N145)', parts=[])   # a chest, 17 Dec 2026: 72 #N/A cells
        q = FIN.assign(b)
        self.assertIn(b['finishing_system'], FIN.SYSTEMS); self.assertTrue(any('not a finishing system' in x for x in q))
