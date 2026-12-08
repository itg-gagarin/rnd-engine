"""Tests for the Claude reviser's safety rules (docs/engine/CLAUDE_API.md). No network: Claude is replaced by a fake.
Run from engine/:  python -m unittest discover -s tests -v"""
import os, unittest
from types import SimpleNamespace
from unittest import mock

from ladder import llm

BOM = dict(product='TEST', size={'W': 600, 'D': 400, 'H': 650}, layout={}, parts=[
    dict(id='A1', name='CARCASS', role='assembly', T=0, W=0, L=0, qty=1, mat=''),
    dict(id='P01', name='SIDE PANEL', role='panel', T=18, W=400, L=600, qty=2, mat='MDF', locked={'L': 'A19 drawn'}),
])
FLAG = [dict(code='R3', msg='side panel W?', part='SIDE PANEL', rule='R3', sev='FLAG')]


class FakeClient:
    def __init__(self, text):
        self.messages = SimpleNamespace(create=lambda **kw: SimpleNamespace(
            content=[SimpleNamespace(text=text)], usage=SimpleNamespace(input_tokens=10, output_tokens=5)))


class ReviserTest(unittest.TestCase):
    def test_validate_rejects_unsafe_changes(self):
        ok, bad = llm.validate(BOM, [
            dict(id='P01', field='W', value=410, why='drawn'),        # safe
            dict(id='P01', field='L', value=610, why='x'),            # locked by drawing
            dict(id='P99', field='W', value=1, why='x'),              # no such part
            dict(id='P01', field='price', value=5, why='x'),          # field not allowed
            dict(id='P01', field='T', value='two', why='x'),          # wrong type
            dict(id='A1', field='W', value=5, why='x'),               # assembly row
            dict(id='P01', field='W', value=-1, why='x'),             # not above 0
        ])
        self.assertEqual([c['value'] for c in ok], [410])
        self.assertEqual(len(bad), 6)

    def test_no_key_returns_questions_for_a_person(self):
        with mock.patch.dict(os.environ, {'ANTHROPIC_API_KEY': ''}), mock.patch.object(llm, 'load_env'):
            r = llm.revise(dict(BOM), FLAG)
        self.assertEqual(r['status'], 'not sent')
        self.assertEqual(r['questions'], ['side panel W?'])

    def test_proposals_not_applied_by_default(self):
        bom = {**BOM, 'parts': [dict(p) for p in BOM['parts']]}
        r = llm.revise(bom, FLAG, apply=False, client=FakeClient('{"changes":[{"id":"P01","field":"W","value":410,"why":"d"}],"questions":[]}'))
        self.assertEqual(r['status'], 'answered')
        self.assertEqual(r['n_changes'], 1)
        self.assertEqual(bom['parts'][1]['W'], 400)          # unchanged

    def test_unreadable_reply_is_kept_not_applied(self):
        r = llm.revise({**BOM}, FLAG, apply=True, client=FakeClient('sorry, no json'))
        self.assertEqual(r['applied'], [])
        self.assertIn('unreadable', r)


if __name__ == '__main__':
    unittest.main()
