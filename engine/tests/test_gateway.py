"""Tests for the LLM gateway (ladder/gateway.py, D-14): cache, prompt caching, schema check, caps, drawing-content switch,
fallbacks, cost, batch mode. A fake Claude client is used; nothing goes over the network.
Run from engine/:  python -m unittest tests.test_gateway -v"""
import contextlib, json, os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fake_claude import FakeClaude, message                      # noqa: E402
from ladder import gateway as G, settings as ST                # noqa: E402

REVISER_OK = {'changes': [{'id': 'P01', 'field': 'W', 'value': 410, 'why': 'drawn'}], 'questions': ['q?']}


@contextlib.contextmanager
def setting(**kw):
    old = {k: ST.S['llm'][k] for k in kw}
    ST.S['llm'].update(kw)
    try: yield
    finally: ST.S['llm'].update(old)


class GatewayTest(unittest.TestCase):
    def ask(self, gw, q='question 1', images=()):
        return gw.ask('reviser', q, key_inputs={'file': 'abc'}, images=images, stage='t')

    def test_answer_then_cache_hit_without_a_second_call(self):
        fake = FakeClaude(message(REVISER_OK))
        gw = G.Gateway(client=fake)
        a = self.ask(gw)
        self.assertEqual((a.status, a.data), ('answered', REVISER_OK))
        b = self.ask(gw)
        self.assertEqual(b.status, 'cached')
        self.assertEqual(len(fake.requests), 1)
        self.assertEqual(gw.summary()['cache_hits'], 1)
        self.assertEqual(self.ask(gw, q='another question').status, 'answered')     # different question -> new call
        self.assertEqual(len(fake.requests), 2)

    def test_cache_key_changes_with_prompt_model_effort_and_rulebook(self):
        gw = G.Gateway(client=FakeClaude())
        p = G.load_prompt('reviser')
        k = gw.key('reviser', p, 'claude-opus-5-5', 'medium', 'q', {}, [])
        self.assertNotEqual(k, gw.key('reviser', dict(p, version='reviser-2'), 'claude-opus-5-5', 'medium', 'q', {}, []))
        self.assertNotEqual(k, gw.key('reviser', p, 'claude-haiku-5-5', 'medium', 'q', {}, []))
        self.assertNotEqual(k, gw.key('reviser', p, 'claude-opus-5-5', 'low', 'q', {}, []))
        from ladder import rulebook as RB
        RB.BOOK['version'], old = 'test-changed', RB.BOOK.get('version')
        try: self.assertNotEqual(k, gw.key('reviser', p, 'claude-opus-5-5', 'medium', 'q', {}, []))
        finally: RB.BOOK['version'] = old

    def test_request_shape_frozen_prefix_cached_structured_output_fallback(self):
        fake = FakeClaude(message(REVISER_OK))
        self.ask(G.Gateway(client=fake))
        r = fake.requests[0]
        self.assertEqual(r['_endpoint'], 'beta')
        self.assertEqual((r['betas'], r['fallbacks']), ([G.FALLBACK_BETA], 'default'))
        self.assertEqual(r['model'], 'claude-opus-5-5')
        self.assertEqual(r['system'][0]['cache_control'], {'type': 'ephemeral'})
        self.assertEqual(r['system'][0]['text'], G.standards_prefix())                 # byte-identical every time
        self.assertNotIn('cache_control', r['system'][1])
        self.assertEqual(r['output_config']['effort'], 'medium')
        self.assertEqual(r['output_config']['format']['type'], 'json_schema')
        self.assertNotIn('thinking', r)                                               # Opus 5.5: thinking always on, effort is the control
        with setting(use_fallbacks=False):
            fake2 = FakeClaude(message(REVISER_OK)); self.ask(G.Gateway(client=fake2))
            self.assertEqual(fake2.requests[0]['_endpoint'], 'messages')
            self.assertNotIn('fallbacks', fake2.requests[0])

    def test_simple_flags_use_simple_model_and_effort(self):
        fake = FakeClaude(message(REVISER_OK))
        with setting(simple_model='claude-haiku-5-5', simple_effort='low'):
            G.Gateway(client=fake).ask('reviser', 'q', {}, simple=True)
        self.assertEqual((fake.requests[0]['model'], fake.requests[0]['output_config']['effort']), ('claude-haiku-5-5', 'low'))

    def test_bad_answers_are_rejected_and_never_cached(self):
        for reply, why in ((message(text='not json'), 'not JSON'), (message({'changes': [{'id': 'P1'}], 'questions': []}), 'shape'),
                           (message(REVISER_OK, stop='max_tokens'), 'cut off')):
            gw = G.Gateway(client=FakeClaude(reply, message(REVISER_OK)))
            a = self.ask(gw)
            self.assertEqual(a.status, 'invalid', why)
            self.assertEqual(self.ask(gw).status, 'answered', why)                   # asked again, not served from cache

    def test_refusal_goes_to_a_person(self):
        a = self.ask(G.Gateway(client=FakeClaude(message(stop='refusal', category='cyber', data={}))))
        self.assertEqual(a.status, 'refused')
        self.assertIn('person', a.note)

    def test_drawing_content_only_when_switched_on(self):
        img = [('image/png', b'\x89PNG fake')]
        fake = FakeClaude(message(REVISER_OK))
        with setting(send_drawing_content=False):          # switched off here: the default is on since D-34 (this test relied on test order)
            a = self.ask(G.Gateway(client=fake), images=img)
        self.assertEqual(a.status, 'not_sent')
        self.assertIn('llm.send_drawing_content', a.note)
        self.assertEqual(fake.requests, [])
        with setting(send_drawing_content=True):
            self.assertEqual(self.ask(G.Gateway(client=fake), images=img).status, 'answered')
        block = fake.requests[0]['messages'][0]['content'][0]
        self.assertEqual((block['type'], block['source']['media_type']), ('image', 'image/png'))

    def test_token_cap_blocks_the_run(self):
        fake = FakeClaude(message(REVISER_OK, usage=(3000, 500, 0, 0)), message(REVISER_OK))
        with setting(max_tokens_per_run=1000, budget_usd_per_run=0):     # the token cap applies when no USD cap is set (15 Dec 2026)
            gw = G.Gateway(client=fake)
            self.ask(gw, q='a')
            with self.assertRaises(G.BudgetExceeded):
                self.ask(gw, q='b')
        self.assertEqual(len(fake.requests), 1)

    def test_cost_per_call_from_the_price_table(self):
        gw = G.Gateway(client=FakeClaude(message(REVISER_OK, usage=(1_000_000, 100_000, 2_000_000, 0))))
        self.ask(gw)
        self.assertAlmostEqual(gw.cost, 4.0 + 2.0 + 0.4, places=4)                   # Opus 5.5: $4 in, $20 out, $0.20 cache read
        self.assertEqual(G.cost_usd('unknown-model', {'input_tokens': 5}), None)
        self.assertAlmostEqual(G.cost_usd('claude-opus-5-5', {'input_tokens': 1_000_000}, batch=True), 2.0)

    def test_no_key_means_not_sent(self):
        gw = G.Gateway(client=None)
        gw._client_err = 'no ANTHROPIC_API_KEY in the environment or .env'
        a = self.ask(gw)
        self.assertEqual(a.status, 'not_sent')
        self.assertIn('person', a.note)

    def test_batch_mode_collect_submit_then_cache(self):
        fake = FakeClaude(message(REVISER_OK), message(REVISER_OK))
        gw = G.Gateway(client=fake, mode='collect')
        self.assertEqual(self.ask(gw, q='a').status, 'queued')
        self.assertEqual(self.ask(gw, q='b').status, 'queued')
        bid = gw.submit_batch()
        self.assertTrue(all('fallbacks' not in r['params'] and 'betas' not in r['params'] for r in fake.batch_requests))  # Batch API rejects fallbacks
        done = gw.collect_batch(bid, poll_s=0)
        self.assertEqual(sorted(a.status for a in done.values()), ['answered', 'answered'])
        self.assertTrue(all(c['batch'] for c in gw.store.calls))
        gw.mode = 'live'
        self.assertEqual(self.ask(gw, q='a').status, 'cached')
        self.assertAlmostEqual(gw.cost, 2 * G.cost_usd('claude-opus-5-5', {'input_tokens': 1000, 'output_tokens': 200}, batch=True))

    def test_schema_checker(self):
        s = G.load_prompt('exceptions')['schema']
        good = {'answers': [{'id': 'c1', 'verdict': 'detail', 'reason': 'r', 'part': None, 'question_for_rnd': None}]}
        self.assertEqual(G.check_schema(good, s), [])
        bad = {'answers': [{'id': 'c1', 'verdict': 'maybe', 'reason': 'r', 'part': {'name': 'x'}, 'question_for_rnd': None, 'extra': 1}]}
        errs = G.check_schema(bad, s)
        self.assertTrue(any('maybe' in e for e in errs) and any('extra' in e for e in errs) and any('part' in e for e in errs), errs)

    def test_every_prompt_file_is_complete_and_uses_only_supported_schema_features(self):
        import glob
        for f in glob.glob(os.path.join(G.STD, 'prompts', '*.json')):
            p = G.load_prompt(os.path.basename(f)[:-5])
            text = json.dumps(p['schema'])
            for bad in ('"type": [', 'minimum', 'maximum', 'minLength', 'maxLength'):
                self.assertNotIn(bad, text, f)

            def objects(n):
                if isinstance(n, dict):
                    if n.get('type') == 'object': yield n
                    for v in n.values(): yield from objects(v)
                elif isinstance(n, list):
                    for v in n: yield from objects(v)
            for o in objects(p['schema']):
                self.assertIs(o.get('additionalProperties'), False, f)


if __name__ == '__main__':
    unittest.main()
