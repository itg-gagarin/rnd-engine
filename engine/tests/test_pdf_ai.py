"""D-77: the AI check of PDF sheets code could not complete, with a stand-in for Claude (fixed answers: no API call, no cost)."""
import copy, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from ladder import pdf_ai as PA, settings as ST
from ladder.gateway import Answer, BudgetExceeded


class FakeGateway:
    """answers by PDF page; records what it was asked"""
    def __init__(self, answers): self.answers, self.asked = answers, []

    def ask(self, task, question, key_inputs, images=(), stage='', **kw):
        self.asked.append(dict(task=task, question=question, page=key_inputs['page'], images=len(images)))
        a = self.answers.get(key_inputs['page'])
        if isinstance(a, Exception): raise a
        return a or Answer('error', note='no answer')


def part(pid, page, qty=None, mat='?', asm='RAKITAN PALET', flags=('title block empty: ...',), name=None, material=None):
    return dict(id=pid, asm=asm, name=name or f'SHEET {page} (TITLE BLOCK EMPTY)', role='part', T=18, W=90, L=1715, qty=qty, mat=mat,
                pdf=dict(page=page, sheet=str(page), flags=list(flags), mark=str(page), notes=['BAHAN KELIPATAN 4'], material=material))


class AiCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        for pg in (1, 10, 11, 12, 13, 20): open(os.path.join(self.tmp, f'page_{pg:02d}.png'), 'wb').write(b'\x89PNG made-up')
        self.was = copy.deepcopy(ST.S)

    def tearDown(self):
        ST.S.clear(); ST.S.update(self.was)

    def bom(self):
        return dict(parts=[dict(id='A10', asm='RAKITAN PALET', name='RAKITAN PALET', role='assembly', qty=1, mat='asm', pdf=dict(page=10)),
                           part('S11', 11), part('S12', 12), part('S13', 13),
                           part('S20', 20, qty=2, mat='M', flags=(), name='PAPAN ATAS', material='MAHONI')])          # read in full: never sent

    def test_only_incomplete_sheets_are_asked_and_every_answer_is_checked(self):
        gw = FakeGateway({
            11: Answer('answered', dict(name='papan atas  palet', qty=5, qty_evidence='5 boards in the plan view of sheet 48', material='M',
                                        material_evidence='note BAHAN PALET KAYU MAHONI', confidence='high')),
            12: Answer('answered', dict(name='X', qty=2.5, qty_evidence='', material='TEAK', material_evidence='', confidence='sure')),
            13: Answer('not_sent', note='sending drawing content to Claude is off')})
        b = self.bom()
        out = PA.propose(b, dict(sheets=[dict(page=1, kind='overview')]), self.tmp, gw, b'%PDF made-up')
        self.assertEqual(sorted(a['page'] for a in gw.asked), [11, 12, 13])              # S20 was read in full
        self.assertTrue(all(a['images'] == 2 for a in gw.asked))                         # the sheet and its assembly sheet
        self.assertIn('18 x 90 x 1715', gw.asked[0]['question'])
        p = {x['id']: x for x in b['parts']}
        self.assertEqual((p['S11']['ai']['name'], p['S11']['ai']['qty'], p['S11']['ai']['mat']), ('PAPAN ATAS PALET', 5, 'M'))
        self.assertEqual((p['S11']['qty'], p['S11']['mat']), (None, '?'))                 # a proposal only: auto_apply is off
        self.assertEqual((p['S12']['ai']['qty'], p['S12']['ai']['mat'], p['S12']['ai']['confidence']), (None, None, 'low'))
        self.assertEqual(sorted(p['S12']['ai']['dropped']), ['material', 'qty'])          # 2.5 and TEAK are not accepted
        self.assertIn('off', p['S13']['pdf']['ai_note'])
        self.assertEqual((out['asked'], out['answered'], out['proposals'], out['not_sent']), (3, 2, 2, 1))
        self.assertEqual((p['S20']['qty'], 'ai' in p['S20']), (2, False))

    def test_sizes_only_from_numbers_written_on_the_sheet(self):
        # D-79: a sheet with plain (not bold) sizes; the AI may only pick sizes the sheet writes
        b = dict(parts=[part('S11', 11, qty=2, mat='M', flags=('sizes unclear: no bold size on the sheet',), material='MAHONI', name='STOPER'),
                        part('S12', 12, qty=2, mat='M', flags=('sizes unclear: no bold size on the sheet',), material='MAHONI', name='KLOS')])
        for x in b['parts']: x['T'] = x['W'] = x['L'] = None
        b['parts'][0]['pdf']['numbers'] = [4, 5, 9, 18, 32, 60, 222]
        b['parts'][1]['pdf']['numbers'] = [18, 60]
        ok = dict(name='STOPER', qty=None, qty_evidence='', material=None, material_evidence='', confidence='high', T=18, W=18, L=60, size_evidence='front and side view')
        bad = dict(ok, T=18, W=20, L=60)                                                  # 20 is not written on the sheet
        gw = FakeGateway({11: Answer('answered', ok), 12: Answer('answered', bad)})
        PA.propose(b, dict(sheets=[]), self.tmp, gw)
        self.assertIn('Numbers written on this sheet: 4, 5, 9, 18, 32, 60, 222', next(a['question'] for a in gw.asked if a['page'] == 11))
        self.assertEqual(b['parts'][0]['ai']['sizes'], [18, 18, 60])
        self.assertIsNone(b['parts'][1]['ai']['sizes'])
        self.assertIn('sizes', b['parts'][1]['ai']['dropped'])
        self.assertIsNone(b['parts'][0]['T'])                                             # a proposal: a person accepts it

    def test_auto_apply_uses_the_answer_and_says_so(self):
        ST.S['llm']['auto_apply'] = True
        gw = FakeGateway({11: Answer('answered', dict(name='PAPAN', qty=5, qty_evidence='seen', material='M', material_evidence='note', confidence='high'))})
        b = self.bom(); b['parts'] = b['parts'][:2]
        out = PA.propose(b, dict(sheets=[]), self.tmp, gw)
        s11 = b['parts'][1]
        self.assertEqual((s11['qty'], s11['mat'], s11['ai']['applied'], out['applied']), (5, 'M', True, 1))
        self.assertTrue(any('proposed by AI' in f for f in s11['pdf']['flags']))

    def test_the_spend_cap_stops_it_and_the_sheet_limit_holds(self):
        ST.S['pdf']['ai_max_sheets'] = 2
        gw = FakeGateway({11: BudgetExceeded('spend cap reached'), 12: Answer('answered', dict(name='', qty=None, qty_evidence='', material=None,
                                                                                               material_evidence='', confidence='low'))})
        b = self.bom()
        out = PA.propose(b, dict(sheets=[]), self.tmp, gw)
        self.assertEqual(len(gw.asked), 2)
        self.assertIn('spend cap', out['stopped'])
        self.assertEqual(out['proposals'], 0)                                            # an empty answer is not a proposal

    def test_loose_part_gets_the_overview_and_no_picture_means_not_asked(self):
        b = dict(parts=[part('S11', 11, asm=None), part('S30', 30, asm=None)])
        gw = FakeGateway({11: Answer('answered', dict(name='KLOS', qty=4, qty_evidence='', material=None, material_evidence='', confidence='medium'))})
        out = PA.propose(b, dict(sheets=[dict(page=1, kind='overview')]), self.tmp, gw)
        self.assertIn('product overview (PDF page 1)', gw.asked[0]['question'])
        self.assertEqual(gw.asked[-1]['images'] if len(gw.asked) > 1 else None, None)    # page 30 has no picture: not sent
        self.assertEqual(b['parts'][1]['pdf']['ai_note'], 'no page picture')
        self.assertEqual(out['not_sent'], 1)


if __name__ == '__main__':
    unittest.main()
