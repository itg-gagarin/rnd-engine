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
