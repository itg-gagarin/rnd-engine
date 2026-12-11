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
        r = AT.run_variant('same-buyer', live=False, overrides={'llm.flow': 'crew'})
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
