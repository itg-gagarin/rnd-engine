"""D-67: an R&D working-drawing set read from its vector PDF (code, no AI), on a made-up set (tests/synthetic_pdf.py)."""
import copy, os, sys, tempfile, unittest
sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import synthetic_pdf as SP
from ladder import pdf_sheets as P, settings as ST


def _set(tmp, sheets, name='set.pdf'):
    return SP.write(os.path.join(tmp, name), sheets)


class Settings:
    """run a block with some pdf settings changed, then put them back"""
    def __init__(self, **kw): self.kw = kw

    def __enter__(self):
        self.was = copy.deepcopy(ST.S['pdf']); ST.S['pdf'].update(self.kw)

    def __exit__(self, *a):
        ST.S['pdf'] = self.was


def assembly(name='RAKITAN LACI', qty='2 SET', sheet=1):
    s = SP.Sheet().title(name, qty, None, sheet)
    s.dim_h(120, 480, 20, 0.5, bold=True).dim_h(260, 480, 300, 0.5, bold=True).dim_v(460, 150, 500, 0.5, bold=True).dim_h(120, 560, 100, 0.5)
    return s


class ReadTheSheets(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def test_title_block_and_bold_sizes_give_name_quantity_material_and_sizes(self):
        r = P.read(_set(self.tmp, [assembly(), SP.component('PANEL LACI', '4', 'MDF', 15, 300, 640, 2),
                                   SP.component('KAKI', '4', 'MAHONI', 40, 40, 700, 3)]))
        parts = {p['name']: p for p in r['bom']['parts']}
        self.assertEqual(set(parts), {'RAKITAN LACI', 'PANEL LACI', 'KAKI'})
        p = parts['PANEL LACI']
        # the length is written vertically: read in its own direction (640, not 046)
        self.assertEqual((p['T'], p['W'], p['L'], p['qty'], p['mat']), (15, 300, 640, 4, 'm'))
        self.assertEqual(p['pdf']['page'], 2)
        self.assertEqual(p['asm'], 'RAKITAN LACI')                     # shares a word with the assembly sheet before it
        k = parts['KAKI']                                                # 40 written twice: a square section
        self.assertEqual((k['T'], k['W'], k['L'], k['mat'], k['asm']), (40, 40, 700, 'M', None))
        a = parts['RAKITAN LACI']
        self.assertEqual((a['role'], a['qty'], a['T'], a['W'], a['L']), ('assembly', 2, 20, 300, 500))
        self.assertEqual(r['summary']['pieces'], 8)
        self.assertEqual(r['product']['code'], '99.001')
        self.assertTrue(all(p['locked'] for p in r['bom']['parts'] if p['role'] != 'assembly'))

    def test_unclear_sizes_and_unknown_material_are_flagged_never_guessed(self):
        four = SP.component('RAK', '1', 'BAMBU', 12, 300, 600, 1, extra=[lambda s: s.dim_h(400, 480, 250, 0.5, bold=True)])
        r = P.read(_set(self.tmp, [four]))
        p = r['bom']['parts'][0]
        self.assertIsNone(p['T'])
        self.assertEqual(p['mat'], 'BAMBU')                            # the written text stays: the draft check holds the part
        msgs = ' '.join(f['msg'] for f in r['flags'])
        self.assertIn('4 different bold sizes', msgs)
        self.assertIn("'BAMBU' has no MBF code", msgs)

    def test_premilling_is_read_and_costed_only_when_the_setting_says_so(self):
        pre = SP.component('PANEL A', '2', 'MDF', 15, 280, 540, 1,
                           extra=[lambda s: s.dim_h(260, 620, 284, 0.5, label='Premilling')])
        path = _set(self.tmp, [pre])
        p = P.read(path)['bom']['parts'][0]
        self.assertEqual(p['pdf']['premilling'], [284])
        self.assertEqual(p['W'], 280)
        with Settings(size='premilling'):
            p = P.read(path)['bom']['parts'][0]
        self.assertEqual((p['W'], p['pdf']['size_from']), (284, 'premilling'))

    def test_quantity_per_set_when_the_owner_says_so(self):
        path = _set(self.tmp, [assembly(), SP.component('PANEL LACI', '2', 'MDF', 15, 300, 640, 2)])
        self.assertEqual(P.read(path)['bom']['parts'][1]['qty'], 2)
        with Settings(qty_is_total=False):
            self.assertEqual(P.read(path)['bom']['parts'][1]['qty'], 4)

    def test_a_bold_size_typed_over_its_dimension_is_not_shown_as_drawn(self):
        typed = SP.component('PANEL', '1', 'MDF', 15, 300, 600, 1)
        typed2 = SP.Sheet().title('PANEL B', '1', 'MDF', 2)
        typed2.dim_h(120, 480, 15, 0.5, bold=True).dim_h(260, 480, 300, 0.5, bold=True).dim_h(120, 560, 100, 0.5).dim_h(300, 560, 200, 0.5)
        typed2.text(460, 150, '600', size=12, bold=True, vertical=True)  # 600 written on a line drawn for 500
        typed2.line(463, 160 - 125, 463, 160 + 125)
        r = P.read(_set(self.tmp, [typed, typed2]))
        b = r['bom']['parts'][1]['pdf']['drawn']
        self.assertEqual(b['300'], 'drawn')
        self.assertTrue(b['600'].startswith('not to scale (its line reads 500'), b)

    def test_answer_key_lines_have_the_compare_shape(self):
        r = P.read(_set(self.tmp, [assembly(), SP.component('PANEL LACI', '4', 'MDF', 15, 300, 640, 2)]))
        k = P.answer_key(r)
        self.assertEqual(len(k), 1)
        self.assertEqual(k[0]['v'][1:], (15, 300, 640, 4))
        self.assertEqual(k[0]['row'], 2)

    def test_a_scan_and_a_pdf_without_title_blocks_stop_with_a_clear_message(self):
        scan = SP.Sheet().line(10, 10, 500, 500)
        with self.assertRaises(P.PdfUnreadable):
            P.read(_set(self.tmp, [scan], 'scan.pdf'))
        plain = SP.Sheet().text(100, 100, 'A BUYER DRAWING WITH A FEW WORDS AND NUMBERS 1200 800')
        with self.assertRaises(P.PdfNotASheetSet):
            P.read(_set(self.tmp, [plain], 'plain.pdf'))

    def test_product_size_with_spaces_in_the_brackets(self):
        over = SP.Sheet().text(60, 100, 'CODE NO : # 99.001 PRODUCT SIZE : 1200 ( W ) x 500 (D) x 800 ( H )')
        r = P.read(_set(self.tmp, [over, SP.component('PANEL', '1', 'MDF', 15, 300, 600, 2)]))
        self.assertEqual(r['product']['size'], dict(W=1200, D=500, H=800))

    def test_a_bold_note_is_not_a_size_and_an_empty_title_block_is_still_a_part(self):
        noted = SP.component('PANEL SUPPORT', '2', 'MDF', 15, 600, 610, 1)
        noted.text(120, 640, 'NOTE :', bold=True).text(130, 656, '1', bold=True).text(140, 656, 'LEMBAR JADI', bold=True).text(220, 656, '8', bold=True).text(232, 656, 'PCS', bold=True)
        blank = SP.Sheet().title(None, None, None, 7)
        blank.dim_h(120, 480, 16, 0.5, bold=True).dim_h(260, 480, 452, 0.5, bold=True).dim_v(460, 150, 576, 0.5, bold=True).dim_h(120, 560, 100, 0.5)
        r = P.read(_set(self.tmp, [noted, blank]))
        parts = {p['name']: p for p in r['bom']['parts']}
        self.assertEqual((parts['PANEL SUPPORT']['T'], parts['PANEL SUPPORT']['W'], parts['PANEL SUPPORT']['L']), (15, 600, 610))   # not 1 or 8
        e = parts['SHEET 7 (TITLE BLOCK EMPTY)']
        self.assertEqual((e['T'], e['W'], e['L'], e['qty']), (16, 452, 576, None))
        self.assertTrue(any('title block empty' in f for f in e['pdf']['flags']))

    def test_membership_and_twin_sheets(self):
        # a part whose words are all in the assembly's name belongs to it; an empty-title sheet drawn among an assembly's sheets
        # belongs to it and, with the same sizes as a named sheet, takes its material and quantity (flagged); made-up sizes
        blank = SP.Sheet().title(None, None, None, 4)
        blank.dim_h(120, 480, 18, 0.5, bold=True).dim_h(260, 480, 100, 0.5, bold=True).dim_v(460, 150, 900, 0.5, bold=True)
        r = P.read(_set(self.tmp, [assembly('RAKITAN FRAME', '1 SET', 1), SP.component('FRAME', '1', 'MAHONI', 18, 100, 900, 2),
                                   assembly('RAKITAN PALET', '1 SET', 3), blank]))
        parts = {p['id']: p for p in r['bom']['parts'] if p['role'] != 'assembly'}
        named, twin = parts['S02'], parts['S04']
        self.assertEqual(named['asm'], 'RAKITAN FRAME')        # 'FRAME' alone is too common to match on: its words are all in the name
        self.assertEqual((twin['asm'], twin['mat'], twin['qty'], twin['T'], twin['W'], twin['L']), ('RAKITAN PALET', 'M', 1, 18, 100, 900))
        self.assertIn('NO TITLE', twin['name'])
        self.assertTrue(any('confirm' in f for f in twin['pdf']['flags']))

    def test_another_view_colour_notes_and_strip_yield(self):
        # D-77 code rules on made-up sheets: an empty-title sheet with a named sheet's corner number AND its width and length is
        # another view of it (not a part); the same number with another size stays a part; colour notes set material choices
        def words(sh, x, top, text, bold=False):
            for w in text.split():
                sh.text(x, top, w, bold=bold); x += len(w) * 8 + 12
            return sh
        named = SP.component('SEKAT', '1', 'MDF', 16, 519, 716, 2).text(540, 60, '6')
        view = SP.Sheet().title(None, None, None, 3).text(540, 60, '6')
        view.dim_h(120, 480, 67, 0.5, bold=True).dim_h(260, 480, 519, 0.5, bold=True).dim_v(460, 150, 716, 0.5, bold=True)
        other = SP.Sheet().title(None, None, None, 4).text(540, 60, '6')
        other.dim_h(120, 480, 67, 0.5, bold=True).dim_h(260, 480, 400, 0.5, bold=True).dim_v(460, 150, 716, 0.5, bold=True)
        klos = SP.component('KLOS', '4', 'PINUS/MAHONI', 18, 18, 100, 5)
        noted = SP.Sheet().title(None, None, None, 6)
        noted.dim_h(120, 480, 18, 0.5, bold=True).dim_h(260, 480, 80, 0.5, bold=True).dim_v(460, 150, 500, 0.5, bold=True)
        noted.text(120, 640, 'NOTE :')
        words(noted, 130, 653, 'WARNA WALNUT MENGGUNAKAN MAHONI'); words(noted, 130, 666, 'WARNA OAK MENGGUNAKAN PINUS'); words(noted, 130, 679, 'BAHAN KELIPATAN 4')
        r = P.read(_set(self.tmp, [named, view, other, klos, noted]))
        kinds = {s['sheet']: s['kind'] for s in r['sheets']}
        self.assertEqual((kinds['3'], kinds['4']), ('view', 'component'))
        self.assertEqual(r['summary']['other_views'], 1)
        self.assertNotIn('SHEET 3 (TITLE BLOCK EMPTY)', [p['name'] for p in r['bom']['parts']])     # not costed twice
        self.assertEqual(r['summary']['colours'], {'WALNUT': 'M', 'OAK': 'P'})
        parts = {p['name']: p for p in r['bom']['parts']}
        self.assertEqual(parts['KLOS']['pdf']['colour_options'], {'WALNUT': 'M', 'OAK': 'P'})        # 'PINUS/MAHONI': both woods
        six = next(p for p in r['bom']['parts'] if p['pdf']['page'] == 5)
        self.assertEqual(six['pdf']['colour_options'], {'WALNUT': 'M', 'OAK': 'P'})
        self.assertIn('one strip makes 4 pieces', six['note'])
        self.assertIsNone(six['qty'])                                                                # a yield is not a quantity
        self.assertTrue(any('depends on the colour' in q for q in r['questions']))
        self.assertTrue(any('another view' in q for q in r['questions']))

    def test_angled_sizes_bought_in_items_and_plywood(self):
        # D-79 on made-up sheets: bold sizes written at 45 degrees read as whole numbers (Bellawyn: 141 and 42 were read as 1, 4, 1 and 4, 2);
        # a sink is a bought-in item (with the hardware, not a wood part); 'PLY SENGON' is the form's plywood code y
        klos = SP.component('KLOS', '1', 'MAHONI', 50, 50, 50, 2)
        klos.ops = [o for o in klos.ops if '(50) Tj' not in o or 'F2' not in o]          # keep its lines, drop its three bold 50s
        klos.dim_h(120, 480, 50, 0.5, bold=True)
        for x, y, txt, a in ((200, 500, '141', 0.7071), (150, 420, '42', -0.7071)):
            klos.ops.append(f'BT /F2 12 Tf 0.7071 {a} {-a} 0.7071 {x} {y} Tm ({txt}) Tj ET')
        sink = SP.component('SINK', '1', 'KERAMIK', 190, 460, 460, 3)
        ply = SP.component('PROTECT', '2', 'PLY SENGON', 12, 100, 1900, 4)
        r = P.read(_set(self.tmp, [klos, sink, ply]))
        parts = {p['name']: p for p in r['bom']['parts']}
        self.assertEqual((parts['KLOS']['T'], parts['KLOS']['W'], parts['KLOS']['L']), (42, 50, 141))
        self.assertNotIn('SINK', parts)
        self.assertEqual([h[0] for h in r['bom']['hardware']], ['SINK'])
        self.assertEqual(parts['PROTECT']['mat'], 'y')
        self.assertEqual(r['summary']['bought_in'], 1)

    def test_veneer_written_with_the_material(self):
        r = P.read(_set(self.tmp, [SP.component('PANEL SHELF', '1', 'MDF + VENEER', 16, 452, 576, 1), SP.component('RAIL', '1', 'PINUS + VENEER', 25, 40, 700, 2),
                                   SP.component('KLOS', '4', 'MAHONI', 18, 18, 100, 3)]))
        v = {p['name']: p.get('veneer') for p in r['bom']['parts']}
        self.assertEqual((v['PANEL SHELF'], v['RAIL'], v['KLOS']), ([1, 1], [1, 0], None))
        self.assertTrue(any('R&D: confirm the sides' in q for q in r['questions']))

    def test_material_names_map_to_mbf_codes(self):
        self.assertEqual(P.material_code('MDF'), 'm')
        self.assertEqual(P.material_code('mdf e1'), 'm')
        self.assertEqual(P.material_code('MAHONI'), 'M')
        self.assertEqual(P.material_code('MIX WOOD'), 'MX')
        self.assertIsNone(P.material_code('ENGINEERED STONE'))

    def test_report_workbook_is_written(self):
        r = P.read(_set(self.tmp, [SP.component('PANEL', '1', 'MDF', 15, 300, 600, 1)]), pictures_dir=os.path.join(self.tmp, 'pages'))
        x = os.path.join(self.tmp, 'pdf_read.xlsx')
        P.to_xlsx(r, x)
        self.assertTrue(os.path.getsize(x) > 1000)
        self.assertTrue(os.path.exists(os.path.join(self.tmp, 'pages', 'page_01.png')))


class CostFromThePdf(unittest.TestCase):
    """F2: a PDF alone runs to the MBF by code (no AI), every component sheet a costed line"""
    def test_a_pdf_set_is_costed_without_any_ai_call(self):
        import json, shutil
        from ladder import run_product as RP
        tmp = tempfile.mkdtemp()
        asm = assembly('RAKITAN LACI', '1 SET', 1)
        sheets = [asm, SP.component('PANEL LACI', '2', 'MDF', 15, 300, 640, 2), SP.component('KAKI LACI', '4', 'MAHONI', 40, 40, 700, 3),
                  SP.component('BATU', '1', 'STONE', 18, 400, 600, 4)]
        _set(tmp, sheets, 'set.pdf')
        json.dump(dict(name='synthetic pdf set', pdf='set.pdf', out='out'), open(os.path.join(tmp, 'product.json'), 'w'))
        was = copy.deepcopy(ST.S)
        try:
            # asked for the AI: every sheet here is complete (BATU's stone is written, only unpriced), so no sheet goes to it (D-77)
            S = RP.run(os.path.join(tmp, 'product.json'), use_llm=True)
        finally:
            ST.S.clear(); ST.S.update(was)
        self.assertIsNone(S['blocked'])
        self.assertNotIn('llm_usage', S)
        self.assertNotIn('pdf_ai', S)
        self.assertEqual(S['stages']['0p read the PDF sheets (code)']['pieces'], 6)        # BATU (stone) is a bought-in item (D-79)
        final = json.load(open(os.path.join(tmp, 'out', 'bom_final.json')))
        costed = {p['name']: (p['T'], p['W'], p['L'], p['qty'], p['mat']) for p in final['parts'] if p['role'] != 'assembly' and p['qty']}
        self.assertEqual(costed, {'PANEL LACI': (15, 300, 640, 2, 'm'), 'KAKI LACI': (40, 40, 700, 4, 'M')})
        self.assertTrue(any('BATU' in q and 'give each a price' in q for q in S['questions']))   # stone: a bought-in item, its price asked
        self.assertTrue(os.path.exists(os.path.join(tmp, 'out', 'pdf_read.xlsx')))
        if shutil.which('soffice') or shutil.which('libreoffice'):
            self.assertEqual(S['stages']['5 cost']['formula_errors'], 0)
            self.assertGreater(S['stages']['5 cost']['totals']['selling'], 0)
        # F5: the costing compared part by part with the PDF as R&D's answer key (no price on a PDF)
        from ladder import compare as CMP
        c = CMP.compare_pdf(final, os.path.join(tmp, 'out', 'MBF_costing.xlsx'), os.path.join(tmp, 'set.pdf'))
        self.assertEqual((c['score']['n_rd'], c['score']['n_mine']), (2, 2))       # the stone is a bought-in item, not a wood line (D-79)
        self.assertEqual([x['manual'] for x in c['missing']], [])                  # nothing missing: the stone is with the hardware
        self.assertIn('no prices', c['warning'])


if __name__ == '__main__':
    unittest.main()
