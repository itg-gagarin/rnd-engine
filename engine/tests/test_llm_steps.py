"""Steps 2 and 6 of the target engine inside a real engine run on the synthetic product, with a fake Claude.
Needs LibreDWG (dwgread); skipped otherwise. Run from engine/:  python -m unittest tests.test_llm_steps -v"""
import json, os, shutil, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from fake_claude import FakeClaude, message                     # noqa: E402
from ladder import gateway as G, settings as ST                 # noqa: E402

SYN = os.path.join(HERE, '..', 'products', '_example_synthetic')


def settings_file(tmp, **llm):
    """A trial settings file (each engine run reloads its settings, so overrides must be in a file)."""
    d = json.load(open(ST.DEFAULT_PATH))
    d.setdefault('llm', {}).update(llm)
    p = os.path.join(tmp, 'settings.json'); json.dump(d, open(p, 'w')); return p


def job(tmp, resolutions=False):
    j = json.load(open(os.path.join(SYN, 'product.json')))
    for k in ('dwg', 'bom', 'views', 'resolutions'):
        if j.get(k): j[k] = os.path.join(SYN, j[k])
    if not resolutions: j.pop('resolutions')
    j.pop('rnd', None); j['out'] = os.path.join(tmp, 'out')
    p = os.path.join(tmp, 'product.json'); json.dump(j, open(p, 'w')); return p


NOTES = {'notes': [{'id': 'N001', 'kind': 'material_list', 'summary': 'material list', 'items': [{'name': 'TOP', 'value': 'CORE PANEL MDF 6 + MAHOGANY VENEER'}],
                    'suggested_ack': 'material list applied to the parts file'},
                   {'id': 'N999', 'kind': 'other', 'summary': 'made up', 'items': [], 'suggested_ack': 'x'}]}
EXC = {'answers': [{'id': 'x1', 'verdict': 'detail', 'reason': 'label box beside the view', 'part': None, 'question_for_rnd': None},
                   {'id': 'x2', 'verdict': 'detail', 'reason': 'top edge of the same box', 'part': None, 'question_for_rnd': None}]}


@unittest.skipUnless(shutil.which('dwgread') or os.environ.get('LIBREDWG_HOME'), 'needs LibreDWG (dwgread)')
class LlmStepsTest(unittest.TestCase):
    def setUp(self):
        from unittest import mock                    # these tests check the switch itself: the synthetic drawing counts as a
        from ladder import gateway as _G             # buyer drawing here (D-21 allows it on the platform)
        _p = mock.patch.object(_G, 'drawing_allowed', lambda sha=None: bool(ST.get('llm', 'send_drawing_content')))
        _p.start(); self.addCleanup(_p.stop)
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        ST.use(ST.DEFAULT_PATH)

    def run_engine(self, gw, resolutions=False, **llm):
        from ladder import run_product as RP
        import io
        from contextlib import redirect_stdout
        with redirect_stdout(io.StringIO()):
            return RP.run(job(self.tmp, resolutions), settings=settings_file(self.tmp, **llm), use_llm=True, gateway=gw)

    def test_drawing_content_off_nothing_is_sent_and_the_run_is_unchanged(self):
        fake = FakeClaude(message({'changes': [], 'questions': []}))
        S = self.run_engine(G.Gateway(client=fake), resolutions=True, send_drawing_content=False)   # switched off (the default since D-34 is on)
        self.assertEqual(S['stages']['0b notes (Claude)']['status'], 'not_sent')
        self.assertAlmostEqual(S['stages']['5 cost']['totals']['selling'], 88.0761, places=3)
        self.assertEqual([r['_endpoint'] for r in fake.requests], ['beta'])        # only the reviser (parts list, allowed by D-02)
        self.assertNotIn('image', json.dumps(fake.requests[0]['messages']))

    def test_steps_2_and_6_with_drawing_content_on_then_cache(self):
        if True:
            fake = FakeClaude(message(NOTES), message(EXC))
            store = G.MemoryStore()
            S = self.run_engine(G.Gateway(client=fake, store=store), send_drawing_content=True)
            self.assertTrue(S['blocked'].startswith('stage 4: 2 unexplained'))       # Claude's answers never clear a block
            facts = json.load(open(os.path.join(self.tmp, 'out', 'notes_facts.json')))
            self.assertEqual([n['id'] for n in facts['notes']], ['N001'])             # made-up id dropped
            props = json.load(open(os.path.join(self.tmp, 'out', 'exception_proposals.json')))['proposals']
            self.assertEqual([(p['kind'], p['view'], p['verdict']) for p in props], [('cluster', 'front', 'detail')] * 2)
            exc_req = fake.requests[1]['messages'][0]['content']
            self.assertEqual(sum(b['type'] == 'image' for b in exc_req), 2)          # one crop per item
            self.assertEqual(S['llm_usage']['answered'], 2)
            # Run again: both answers come from the cache, no new request
            n = len(fake.requests)
            S2 = self.run_engine(G.Gateway(client=fake, store=store), send_drawing_content=True)
            self.assertEqual(len(fake.requests), n)
            self.assertEqual(S2['llm_usage']['cache_hits'], 2)

    def test_token_cap_blocks_the_run_for_a_person(self):
        fake = FakeClaude(message(NOTES, usage=(5000, 500, 0, 0)), message(EXC))
        S = self.run_engine(G.Gateway(client=fake), send_drawing_content=True, max_tokens_per_run=1000, budget_usd_per_run=0)   # no USD cap: tokens count
        self.assertIn('token budget reached', S['blocked'])
        self.assertEqual(len(fake.requests), 1)


if __name__ == '__main__':
    unittest.main()
