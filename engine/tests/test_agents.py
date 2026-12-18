"""Multi-agent run (D-20): the code checks around every Claude answer, and one whole run on the synthetic product with a
scripted Claude (no key, no network). Needs LibreDWG (dwgread) for the run tests; skipped otherwise.
Run from engine/:  python -m unittest tests.test_agents -v"""
import copy, json, os, shutil, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ladder import agents as AG, agent_trial as AT, entities as EN, gateway as G, settings as ST   # noqa: E402

SYN = os.path.join(HERE, '..', 'products', '_example_synthetic')
HAVE_DWG = bool(shutil.which('dwgread') or os.environ.get('LIBREDWG_HOME'))


def ent_stub():
    return dict(texts=[dict(id='N001', text='MATERIAL LIST\nTOP: CORE PANEL MDF 6 + MAHOGANY VENEER', at=None)],
                dims=[dict(id='D001', value=610.0, text=None, at=[0, 0])],
                groups=[dict(id='G3', w=610.0, h=610.0, box=[0, 0, 610, 610], seg_idx=[])])


class Checks(unittest.TestCase):
    def test_quote_must_be_in_the_cited_text(self):
        texts = {t['id']: t for t in ent_stub()['texts']}
        self.assertTrue(AG.check_quote(dict(text_id='N001', quote='core panel  mdf 6'), texts))      # case and spacing ignored
        self.assertFalse(AG.check_quote(dict(text_id='N001', quote='MDF 9'), texts))                 # not written there
        self.assertFalse(AG.check_quote(dict(text_id='N999', quote='MDF 6'), texts))                 # no such text

    def test_numbers_must_match_a_dimension_or_an_extent(self):
        e = ent_stub()
        self.assertTrue(AG.check_number(610.4, 'dimension', 'D001', e))
        self.assertFalse(AG.check_number(612, 'dimension', 'D001', e))
        self.assertTrue(AG.check_number(610, 'extent', 'G3.w', e))
        self.assertFalse(AG.check_number(457, 'extent', 'G3.h', e))
        self.assertFalse(AG.check_number(610, 'extent', 'G9.w', e))

    def test_a_dimension_written_as_text_counts_when_its_number_matches(self):
        # an exploded dimension (Rhino export, PDF): the planner cites the text; its own number must equal the value
        e = dict(dims=[], groups=[], texts=[dict(id='T1', text='800', at=[0, 0]), dict(id='T2', text='31 1/2 [800]', at=[5, 0]),
                                             dict(id='T3', text='DRAWER 800 WIDE', at=[9, 0])])
        self.assertTrue(AG.check_number(800, 'dimension', 'T1', e))
        self.assertTrue(AG.check_number(800, 'dimension', 'T2', e))
        self.assertFalse(AG.check_number(801, 'dimension', 'T1', e))
        self.assertFalse(AG.check_number(800, 'dimension', 'T3', e))      # a note mentioning a number is not a dimension

    def test_the_product_on_the_drawing_is_never_its_own_pattern(self):
        picked = AG.pick_examples('NI1-06261-2 NIGHTSTAND (SYNTHETIC TEST)', 'nightstand', 'BJS')
        self.assertNotIn('NI1-06261', [e['code'] for e in picked])
        self.assertEqual(picked[0]['code'], 'NI2-01041')                 # same type and buyer first
        self.assertTrue(any(e['geo'] for e in picked))                   # and one pattern that shows the geometry format

    def test_answer_changes_apply_to_a_copy(self):
        bom = dict(parts=[dict(id='P1', name='side', role='side', T=15, W=400, L=500, qty=2, geo=[[0, 15, 0, 400, 0, 500]])])
        c = AG.apply_answer(bom, dict(action='change_part', reason='drawn 520', change=dict(id='P1', T=None, W=None, L=520, qty=None, geo=None)))
        self.assertEqual(c['parts'][0]['L'], 520); self.assertEqual(bom['parts'][0]['L'], 500)
        a = AG.apply_answer(bom, dict(action='add_part', reason='x', part=dict(id='9', name='rail', role='rail', T=18, W=40, L=500, qty=1, mat='MX', geo=[[500, 0, 0, 40, 0, 18]])))
        self.assertEqual(a['parts'][-1]['geo'], [[0, 500, 0, 40, 0, 18]])     # boxes put in order
        self.assertIsNone(AG.apply_answer(bom, dict(action='not_a_part', reason='detail')))

    def test_only_the_public_test_drawing_is_allowed_while_drawing_content_is_off(self):
        import hashlib
        ST.use(ST.DEFAULT_PATH)
        self.assertTrue(ST.get('llm', 'send_drawing_content'))             # D-34: approved by the owner as DX lead, 10 Dec 2026
        self.assertTrue(G.drawing_allowed('0' * 64))                       # any buyer drawing may go to the AI now
        d = json.load(open(ST.DEFAULT_PATH)); d['llm']['send_drawing_content'] = False
        off = os.path.join(tempfile.mkdtemp(), 's.json'); json.dump(d, open(off, 'w'))
        try:
            ST.use(off)                                                      # switched off again: only the public test drawing
            sha = hashlib.sha256(open(os.path.join(SYN, 'synthetic_NI1.dwg'), 'rb').read()).hexdigest()
            self.assertTrue(G.drawing_allowed(sha))
            self.assertFalse(G.drawing_allowed('0' * 64)); self.assertFalse(G.drawing_allowed(None))
        finally:
            ST.use(ST.DEFAULT_PATH)

    def test_at_the_token_cap_the_resolve_loop_stops_asking_instead_of_blocking(self):
        from unittest import mock
        item = dict(kind='cluster', view='front', at=dict(X=10, Z=20), length=90)
        geo = mock.Mock(); geo.check.return_value = dict(n=1, keys={'k'}, items=[item], stopped=None, bom={'parts': []})
        gw = mock.Mock(); gw.ask.side_effect = G.BudgetExceeded('token budget reached')
        with mock.patch.object(AG, '_near', return_value=([], [])), mock.patch('ladder.exceptions.crop', return_value=b''):
            bom, rs = AG.resolve({'parts': []}, geo, {}, [], {'front': {'axes': ['X', 'Z']}}, gw, 'sha', 2)
        self.assertEqual(rs['rounds'], 1)                                  # no second round once capped
        self.assertIn('token budget', rs['budget'])
        self.assertTrue(rs['questions'][0]['question'].startswith('not asked'))

    def test_the_draft_check_costs_only_what_the_mbf_can_cost(self):
        from ladder import draft_check as DC
        pb = os.path.join(HERE, '..', 'standards', 'price_books', 'april_2025_bjs.json')
        hand = json.load(open(os.path.join(SYN, 'bom_reader_p3.json')))
        _, rep = DC.check(hand, pb)
        self.assertEqual(rep['not_costed'], [])                            # a correct breakdown is costed whole
        bad = json.loads(json.dumps(hand))
        P = {p['id']: p for p in bad['parts']}
        P['P02']['mat'] = 'PB'; P['P02']['T'] = 9.5                         # a name and a drawn thickness: mapped and snapped
        P['P03']['T'] = 7                                                   # particle board 7: not stocked, too far from 9
        P['P08']['L'] = 2400                                                # longer than the product
        P['P09']['qty'] = 0.5
        P['P01']['veneer'] = [442, 578]                                    # sizes where side counts belong
        b, rep = DC.check(bad, pb)
        B = {p['id']: p for p in b['parts']}
        self.assertEqual((B['P02']['mat'], B['P02']['T']), ('p', 9))
        self.assertEqual({x['id'] for x in rep['not_costed']}, {'P03', 'P08', 'P09'})
        self.assertTrue(all(B[i]['qty'] == 0 for i in ('P03', 'P08', 'P09')))
        self.assertEqual(len(rep['questions']), 3)
        self.assertNotIn('veneer', B['P01'])                               # falls back to the rule's sides
        self.assertIn('veneer', {f['field'] for f in rep['fixed']})
        base = json.loads(json.dumps(hand))
        Q = {p['id']: p for p in base['parts']}
        Q['P39']['L'] = 359                                                # a base cross strip drafted at net + 10
        b2, rep2 = DC.check(base, pb)
        self.assertEqual({p['id']: p for p in b2['parts']}['P39']['L'], 352)   # S04: skin 442 - 2 x 45

    def test_an_unread_picture_stops_a_persons_file_but_is_a_question_on_an_ai_draft(self):
        from ladder.checks import r0_notes
        inv = dict(must_read=[], pictures=[dict(id='OLE1', png='x.png')])
        self.assertEqual([f.sev for f in r0_notes(dict(parts=[], notes_ack={}), dict(inventory=inv))], ['BLOCK'])
        f = r0_notes(dict(parts=[], notes_ack={}, drafted_from=dict(patterns=[])), dict(inventory=inv))
        self.assertEqual([x.sev for x in f], ['FLAG']); self.assertIn('R&D to check', f[0].msg)

    def test_long_answers_are_streamed(self):
        p = G.load_prompt('drafter')
        self.assertGreater(G.Gateway().params(p, 'claude-opus-5-5', 'medium', 'q', [])['max_tokens'], G.MAX_TOKENS_NON_STREAMING)
        self.assertLessEqual(G.Gateway().params(G.load_prompt('reader'), 'claude-opus-5-5', 'medium', 'q', [])['max_tokens'], G.MAX_TOKENS_NON_STREAMING)


class ViewOriginTest(unittest.TestCase):
    """the 4-door console (17 Dec 2026): a frame drawn round the front view put the product's zero corner on the frame"""
    def _rect(self, x0, y0, x1, y1):
        return [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]

    def test_the_product_inside_a_frame_is_found(self):
        segs = self._rect(-100, -20, 1150, 700)                          # the frame round the view
        segs += self._rect(0, 0, 1000, 600) + self._rect(2, 2, 998, 598)  # the product's outline, two faces
        segs += [((500, 0), (500, 600))]
        g = dict(id='G1', box=[-100, -20, 1150, 700], w=1250, h=720, seg_idx=list(range(len(segs))))
        views, _ = AG.make_views([dict(group='G1', name='front', axes=['X', 'Z'], sign=[1, 1])], dict(W=1000, D=400, H=600), dict(groups=[g]), segs)
        self.assertEqual(views['front']['origin'][0], 0)

    def test_a_knob_beyond_the_product_never_moves_the_origin(self):
        segs = self._rect(0, 0, 1000, 600) + [((1000, 280), (1030, 280)), ((1030, 280), (1030, 320)), ((1030, 320), (1000, 320))]
        g = dict(id='G1', box=[0, 0, 1030, 600], w=1030, h=600, seg_idx=list(range(len(segs))))
        views, _ = AG.make_views([dict(group='G1', name='front', axes=['X', 'Z'], sign=[1, 1])], dict(W=1000, D=400, H=600), dict(groups=[g]), segs)
        self.assertEqual(views['front']['origin'][0], 0)


@unittest.skipUnless(HAVE_DWG, 'LibreDWG not installed')
class OnTheSyntheticDrawing(unittest.TestCase):
    def test_step1_finds_the_four_views_where_the_person_put_them(self):
        from ladder import run_product as RP
        tmp = tempfile.mkdtemp()
        inv, segs, dj = RP.convert(os.path.join(SYN, 'synthetic_NI1.dwg'), tmp, lambda m: None)
        ent, pngs = EN.write(tmp, dj, segs, inv)
        self.assertEqual(len(ent['groups']), 4); self.assertEqual(len(pngs), 1)
        plan_views = [dict(group='G3', name='front', axes=['X', 'Z'], sign=[1, 1]), dict(group='G4', name='side', axes=['Y', 'Z'], sign=[1, 1])]
        views, problems = AG.make_views(plan_views, dict(W=610, D=457, H=610), ent, segs)
        person = json.load(open(os.path.join(SYN, 'views.json')))['views']
        self.assertEqual(problems, [])
        for v in ('front', 'side'):
            self.assertEqual([round(x, 1) for x in views[v]['origin']], person[v]['origin'])

    def test_measuring_moves_nothing_on_a_correct_breakdown_and_brings_a_pushed_part_back(self):
        from ladder import run_product as RP, measure as MS
        tmp = tempfile.mkdtemp()
        inv, segs, dj = RP.convert(os.path.join(SYN, 'synthetic_NI1.dwg'), tmp, lambda m: None)
        views = json.load(open(os.path.join(SYN, 'views.json')))['views']
        hand = json.load(open(os.path.join(SYN, 'bom_reader_p3.json')))
        _, rep = MS.measure(hand, views, segs)
        self.assertEqual(rep['parts_moved'], 0)                           # grooved panels and correct parts stay put
        bad = json.loads(json.dumps(hand))
        p = next(q for q in bad['parts'] if q['id'] == 'P08')             # frame depan datar atas, drawn 47-563 x 570-610
        p['geo'][0][0] += 6; p['geo'][0][5] -= 5; p['L'] -= 6; p['W'] -= 5
        m, rep = MS.measure(bad, views, segs)
        q = next(x for x in m['parts'] if x['id'] == 'P08')
        # within 1 mm: the top panel's face (609) and the frame's top (610) are both drawn, 1 mm apart
        for got, want in zip([q['geo'][0][0], q['geo'][0][5]] + sorted([q['T'], q['W'], q['L']]), [47, 610, 18, 40, 516]):
            self.assertLessEqual(abs(got - want), 1)

    def test_a_whole_draft_with_a_scripted_claude(self):
        r = AT.run_variant('same-buyer', live=False, overrides={'llm.flow': 'revise'})   # the earlier flow (the crew is the default since D-44)
        self.assertIsNone(r['blocked'])
        d = r['draft']
        self.assertEqual(d['by'], 'claude'); self.assertFalse(d['accepted'])
        self.assertEqual(d['resolve_kept'], 2)                            # the two parts left out of the draft came back
        self.assertGreater(d['resolve_undone'], 0)                        # a wrong change was tried and undone by the geometry gate
        self.assertIn('5b revise (drafter + geometry gate)', r['stages'])   # the owner's flow: one revision after redraw + reconcile
        self.assertEqual(r['usage']['by_stage'].get('5b revise round 1', {}).get('calls'), 1)
        self.assertLessEqual(d['unexplained_left'], 2)                    # only the two label boxes (not parts) remain
        self.assertIn('2 readers', r['usage']['by_stage'])
        self.assertTrue(all(k in r['timing'] for k in ('1 extract', '4 drafter (Claude)', '5 cost')))   # seconds per step
        self.assertGreaterEqual(r['score']['agg']['part'], 0.9)
        out = os.path.join(SYN, 'out_agents_same-buyer')
        facts = json.load(open(os.path.join(out, 'facts.json')))
        self.assertEqual(len(facts['dropped']), 1)                       # the misquoted slide was dropped
        plan = json.load(open(os.path.join(out, 'plan.json')))
        self.assertEqual(plan['size'], dict(W=610, D=457, H=610))
        self.assertTrue(any('Hc' in u for u in plan['unchecked']))       # a number with the wrong evidence stays unchecked
        shutil.rmtree(out, ignore_errors=True)

    def test_no_draft_while_drawing_content_is_off(self):
        from ladder import run_product as RP
        tmp = tempfile.mkdtemp()
        j = json.load(open(os.path.join(SYN, 'product.json')))
        job = dict(name='t', dwg=os.path.join(SYN, j['dwg']), out=os.path.join(tmp, 'out'), buyer_table=j['buyer_table'], price_book=j['price_book'])
        jp = os.path.join(tmp, 'product.json'); json.dump(job, open(jp, 'w'))
        d = json.load(open(ST.DEFAULT_PATH)); d.setdefault('llm', {})['send_drawing_content'] = False
        sp = os.path.join(tmp, 's.json'); json.dump(d, open(sp, 'w'))
        from unittest import mock
        with mock.patch('ladder.gateway.drawing_allowed', lambda sha=None: False):     # as for any buyer drawing (D-21)
            S = RP.run(jp, settings=sp, use_llm=True, gateway=G.Gateway(client=AT.ScriptedClaude(json.load(open(os.path.join(SYN, j['bom']))))))
        self.assertIn('send_drawing_content', S['blocked'])
        self.assertIsNone(S.get('draft'))


if __name__ == '__main__':
    unittest.main()
