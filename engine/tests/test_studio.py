"""Tests for the Costing studio files (ladder/studio.py). Confidence rules use fixed small inputs; the costing reader runs
on the synthetic product's recalculated MBF when it exists (needs a prior engine run)."""
import json, os, unittest

from ladder import studio as STU

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'products', '_example_synthetic', 'out')
P = dict(id='P1', name='side panel', role='panel', T=18, W=400, L=600, qty=2, mat='m', evidence='G')


class ConfidenceTest(unittest.TestCase):
    # strict since 17 Dec 2026 (owner: 'high should be 100 %, not around 80 %')
    two = lambda self, b: dict(best=b, support={'front': b, 'side': b})

    def test_levels(self):
        self.assertEqual(STU.confidence(P, self.two(0.97), [], True)[0], 'high')
        self.assertEqual(STU.confidence(P, self.two(0.80), [], True)[0], 'medium')          # was high (>= 60 %)
        self.assertEqual(STU.confidence(P, dict(best=1.0, support={'front': 1.0}), [], True)[0], 'medium')   # one view only
        self.assertEqual(STU.confidence(P, self.two(0.45), [], True)[0], 'medium')
        self.assertEqual(STU.confidence(P, self.two(0.10), [], True)[0], 'low')
        self.assertEqual(STU.confidence(P, None, [], True)[0], 'low')                       # no position on the drawing
        self.assertEqual(STU.confidence(P, self.two(0.97), [], False)[0], 'not checked')
        self.assertEqual(STU.confidence(dict(P, role='assembly'), self.two(1), [], True)[0], None)
        self.assertEqual(STU.confidence(P, self.two(0.97), [], True)[2], [])

    def test_high_needs_every_copy_every_source_and_nothing_open(self):
        level, reasons, _ = STU.confidence(dict(P, qty=4, geo=[[0, 1, 0, 1, 0, 1]] * 3), self.two(1.0), [], True)
        self.assertEqual(level, 'medium'); self.assertIn('3 of 4 pieces drawn', ' '.join(reasons))
        level, reasons, _ = STU.confidence(dict(P, src=dict(T='S01', W='S01', L='none')), self.two(1.0), [], True)
        self.assertEqual(level, 'medium'); self.assertIn('no source on the drawing for L', ' '.join(reasons))
        flags = [dict(sev='FLAG', part='side panel', msg='Tier 2 rule not covered by the buyer table'), dict(sev='FLAG', part='', msg='general')]
        level, reasons, own = STU.confidence(P, self.two(1.0), flags, True)
        self.assertEqual(level, 'medium'); self.assertEqual(own, ['Tier 2 rule not covered by the buyer table'])
        self.assertIn('1 open question(s) for R&D', ' '.join(reasons))

    def test_a_written_dimension_alone_is_not_high(self):
        level, reasons, _ = STU.confidence(P, dict(best=0.2, support={'front': 0.2}, dimensioned={'side': ['600 up']}), [], True)
        self.assertEqual(level, 'medium')
        self.assertTrue(any('written dimension' in r and '600 up' in r for r in reasons))

    def test_a_round_part_says_so(self):
        _, reasons, _ = STU.confidence(dict(P, name='kaki bunfeet'), dict(best=1.0, shape='round', support={'front': 1.0}), [], True)
        self.assertIn('round part', reasons[0])

    def test_odd_flags_and_log_entries_do_not_lose_the_parts_list(self):
        # owner, 10 Dec 2026: a finished AI costing opened as a blank page because its parts list could not be built
        flags = [dict(sev='FLAG', part='side panel', msg=None), dict(sev='FLAG', part=['P1', 'P2'], msg='two parts'),
                 dict(sev='BLOCK', part=None, msg=None), 'not a dict']
        log = [dict(part=['P1'], rule='S04', field='W', old=1, new=2), 'not a dict']
        b = STU.breakdown(dict(parts=[P, dict(P, id='P2', name='top')]), [dict(id='P1', best=0.9, support={'front': 0.9})], flags, log, True)
        self.assertEqual([p['confidence'] for p in b['parts']], ['medium', 'low'])
        self.assertEqual(b['parts'][0]['open'], [''])
        self.assertEqual(b['open_general'], [''])

    def test_breakdown_counts_and_changes(self):
        bom = dict(parts=[dict(P, id='A1', role='assembly', name='ASM'), P, dict(P, id='P2', name='top')])
        b = STU.breakdown(bom, [dict(id='P1', best=0.9, support={'front': 0.9})], [], [dict(part='side panel', rule='S01', field='W', old=400, new=410)], True)
        self.assertEqual(b['counts'], {'medium': 1, 'low': 1})            # one view at 90 %: not high (strict, 17 Dec 2026)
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


@unittest.skipUnless(os.path.exists(os.path.join(OUT, 'MBF_costing.xlsx')), 'needs a synthetic engine run (products/_example_synthetic/out)')
class CompareDownloadTest(unittest.TestCase):
    """The comparison download (owner, 10 Dec 2026): a manual costing that differs in one width shows that width in red,
    and the engine's confidence is checked against R&D per level."""
    def test_a_changed_width_is_red_in_the_workbook_and_confidence_is_scored(self):
        import shutil, tempfile, openpyxl
        from ladder import compare as CMP
        d = tempfile.mkdtemp()
        man = os.path.join(d, 'manual.xlsx'); shutil.copy(os.path.join(OUT, 'MBF_costing.xlsx'), man)
        wb = openpyxl.load_workbook(man); ws = wb['Tgl - Ket']
        self.assertEqual(ws['B19'].value, 'panel top')
        ws['E19'] = 300; wb.save(man)                                       # R&D's width of the top: 300 instead of 449
        bom = json.load(open(os.path.join(OUT, 'bom_final.json')))
        bd = json.load(open(os.path.join(OUT, 'breakdown.json')))
        c = CMP.write(d, bom, os.path.join(OUT, 'MBF_costing.xlsx'), man, breakdown=bd, title='test')
        top = next(p for p in c['parts'] if p['manual'] == 'panel top')
        self.assertIn('W', top['differs'])
        self.assertTrue(c['by_confidence'])
        self.assertEqual(sum(b['paired'] for b in c['by_confidence'].values()), sum(1 for p in c['parts'] if p['engine'] and p['confidence']))
        x = openpyxl.load_workbook(os.path.join(d, 'compare.xlsx'))
        self.assertEqual(x.sheetnames, ['Summary', 'Where it went wrong', 'All lines', 'Only in the engine'])
        al = x['All lines']
        r = next(i for i in range(2, al.max_row + 1) if al.cell(i, 1).value == 'panel top')
        self.assertEqual(al.cell(r, 4).value, 300)
        self.assertEqual(al.cell(r, 4).fill.fgColor.rgb[-6:], CMP.RED)      # manual W red
        self.assertEqual(al.cell(r, 10).fill.fgColor.rgb[-6:], CMP.RED)     # engine W red
        self.assertNotEqual(al.cell(r, 3).fill.fgColor.rgb[-6:], CMP.RED)   # T is the same: not red


class RoundAndDimensionTest(unittest.TestCase):
    """reconcile: round parts are judged by the sides of their box; written dimensions are matched to drawn spans."""
    def test_a_turned_foot_drawn_as_a_curve_reaches_its_box(self):
        import numpy as np
        from ladder import reconcile as RC
        # a turned foot 75 wide, 152 high, drawn as a polyline profile (no straight outline on the box edges)
        prof = [(0, 0), (10, 30), (0, 60), (37.5, 152), (75, 60), (65, 30), (75, 0)]
        S = np.array([(a[0], a[1], b[0], b[1]) for a, b in zip(prof, prof[1:])])
        self.assertEqual(RC.box_reach(S, (0, 0, 75, 152), 1.0, 3.0), 1.0)
        self.assertEqual(RC.box_reach(S, (0, 0, 90, 152), 1.0, 3.0), 0.75)       # a box 15 mm too wide misses one side
        self.assertTrue(RC.is_round(dict(name='kaki bunfeet', role='leg')))
        self.assertTrue(RC.is_round(dict(name='leg', shape='turned')))
        self.assertFalse(RC.is_round(dict(name='side panel', shape='box')))

    def test_a_dimension_matches_only_its_own_span_in_the_view(self):
        from ladder import reconcile as RC
        view = (0, 0, 1000, 1000)
        dims = [((200, 520), 400.0, ''), ((50, 300), 600.0, ''), ((800, 520), 400.0, ''), ((200, 520), 18.0, ''), ((200, 1500), 400.0, '')]
        # box 100..500 wide, 0..600 high: the 400 across it and the 600 beside it; not the 400 outside its span, not 18, not outside the view
        self.assertEqual(RC.dimensioned((100, 0, 500, 600), dims, view), ['400 across', '600 up'])
        self.assertEqual(RC.dimensioned((100, 0, 482, 600), dims[:1], view), [])  # 382 wide: the 400 does not state it


@unittest.skipUnless(os.path.exists(os.path.join(OUT, 'MBF_costing.xlsx')), 'needs a synthetic engine run (products/_example_synthetic/out)')
class ManualSheetLayoutTest(unittest.TestCase):
    """NI2-01041 comparison 32 (16 Dec 2026): R&D's workbook had its price summary on other rows than the engine's template; the
    fixed cells read a selling price below the material cost and the tracker showed +166 %. The summary is found by its labels,
    and totals that cannot be a costing show no price difference."""
    def _values_copy(self, d, shift=0, sheet='Tgl - Ket'):
        import openpyxl
        wb = openpyxl.load_workbook(os.path.join(OUT, 'MBF_costing.xlsx'), data_only=True)    # the recalculated values only
        ws = wb['Tgl - Ket']
        if shift: ws.insert_rows(250, shift)                    # a sheet with more rows above its summary than the template
        ws.title = sheet
        p = os.path.join(d, f'manual_{shift}.xlsx'); wb.save(p)
        return p

    def test_the_summary_is_read_by_its_labels_on_a_shifted_sheet(self):
        import tempfile
        from ladder.run_product import read_totals
        d = tempfile.mkdtemp()
        base = read_totals(os.path.join(OUT, 'MBF_costing.xlsx'))
        moved = read_totals(self._values_copy(d, shift=3, sheet='NI2'), 'NI2')
        for k in ('dm', 'price', 'selling', 'fx'): self.assertEqual(moved[k], base[k], k)
        a = {x['key']: x['usd'] for x in STU.costing(os.path.join(OUT, 'MBF_costing.xlsx'))['summary']}
        b = {x['key']: x['usd'] for x in STU.costing(self._values_copy(d, shift=3, sheet='NI2'), 'NI2')['summary']}
        for k in ('packing', 'dm', 'dlc', 'selling'): self.assertEqual(b[k], a[k], k)

    def test_totals_that_cannot_be_a_costing_show_no_price_difference(self):
        import tempfile, openpyxl
        from ladder import compare as CMP, mbf_read as MR
        d = tempfile.mkdtemp()
        man = self._values_copy(d)
        wb = openpyxl.load_workbook(man); ws = wb['Tgl - Ket']
        ws[MR.summary_cells(ws)['selling'][0]] = 1.0; wb.save(man)            # a selling price below its own material cost
        self.assertFalse(MR.plausible(dict(dm=17.04, selling=13.16))); self.assertTrue(MR.plausible(dict(dm=17.0, selling=40.0)))
        c = CMP.write(d, json.load(open(os.path.join(OUT, 'bom_final.json'))), os.path.join(OUT, 'MBF_costing.xlsx'), man, title='test')
        self.assertIsNone(c['totals']['selling']['diff_pct']); self.assertIn('could not be read', c['warning'])


class RndRevisionOfTheFormTest(unittest.TestCase):
    """R&D's other revision of the MBF (NI2-01041, 16 Dec 2026), made up here with round numbers: the summary three rows lower,
    a DM line without hardware and packing, 'MARGINT', 'Agen com', no PRICE / ADDED COST lines, sheet 'Sheet1'."""
    def test_its_totals_are_read_and_the_direct_material_is_whole(self):
        import tempfile, openpyxl
        from ladder.run_product import read_totals
        from ladder import mbf_read as MR
        wb = openpyxl.Workbook(); ws = wb.active; ws.title = 'Sheet1'
        rows = {267: ('Wood', 0), 268: ('Wood', 0.01), 271: ('MDF', 3), 275: ('VENEER', 2), 276: ('FINISHING', 13), 277: ('HARDWARE', 20),
                278: ('PACKING', 17), 279: ('1 US $ = ', 16000), 280: ('NET HPP atau DM tanpa hw dan packing', 30), 286: ('FOH', 10),
                287: ('DLC', 18), 288: ('MARGINT', 13), 289: ('TOTAL PRICE', 136), 290: ('Agen com', 0), 291: ('SELLING PRICE', 136)}
        for r, (label, v) in rows.items(): ws[f'P{r}'] = label; ws[f'W{r}'] = v
        p = os.path.join(tempfile.mkdtemp(), 'rnd.xlsx'); wb.save(p)
        t = read_totals(p, 'Sheet1')
        self.assertEqual((t['dm'], t['selling'], t['price'], t['added']), (67.0, 136.0, 136.0, None))   # 30 + hardware 20 + packing 17
        self.assertTrue(MR.plausible(t))
        s = {x['key']: x['usd'] for x in STU.costing(p, 'Sheet1')['summary']}
        self.assertEqual((s['packing'], s['margin'], s['dm'], s['defect']), (17, 13, 67.0, None))      # no line read from a template row
