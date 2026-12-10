"""LibreDWG sometimes writes values that are not JSON (owner's failed run, 10 Dec 2026: "Expecting value" deep in the file).
tools/dwg/jfix.py repairs them so one damaged entity does not stop the whole drawing."""
import json, os, sys, tempfile, unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'dwg'))
import jfix  # noqa: E402


class RepairTest(unittest.TestCase):
    def test_broken_numbers_empty_values_and_bad_escapes_are_repaired_and_counted(self):
        t = '{"OBJECTS": [{"a": nan, "b": [ -nan(ind), 1.0 ], "c": , "d": "C:\\qx", "e": -inf, "f": [1, , 2], "g": "ok\x01"}]}'
        d, fixes = jfix.load(t)
        o = d['OBJECTS'][0]
        self.assertEqual((o['a'], o['b'], o['c'], o['e'], o['f']), (None, [None, 1.0], None, None, [1, None, 2]))
        self.assertEqual(o['d'], 'C:\\qx')
        self.assertEqual(fixes[0], '3 broken numbers (nan / inf)')
        self.assertEqual(o['g'], 'ok')                    # the control character is dropped
        self.assertEqual(len(fixes), 5)

    def test_control_characters_in_texts_are_removed_raw_or_escaped(self):
        d, fixes = jfix.load('{"OBJECTS": [{"text": "a\x01b", "t2": "c\\u000bd", "ok": "tab\\tnew\\nline"}]}')
        o = d['OBJECTS'][0]
        self.assertEqual((o['text'], o['t2'], o['ok']), ('ab', 'cd', 'tab\tnew\nline'))
        self.assertEqual(fixes, ['2 texts with control characters cleaned'])

    def test_valid_json_and_words_inside_texts_are_left_alone(self):
        t = '{"OBJECTS": [{"text": "nan, inf", "name": "infill", "v": 1e-5}]}'
        self.assertEqual(jfix.load(t), (json.loads(t), []))

    def test_main_writes_the_cache_and_a_repairs_file(self):
        d = tempfile.mkdtemp(); p = os.path.join(d, 'drawing.json')
        open(p, 'w').write('{"OBJECTS": [{"entity": "LINE", "type": 19, "handle": [0, 1, 5], "ownerhandle": [0, 1, 2], "start": [nan, 0.0], "end": [1.0, 2.0]}]}')
        jfix.main(p)
        self.assertTrue(os.path.exists(p + '.pkl'))
        self.assertIn('broken numbers', open(p + '.repairs').read())


if __name__ == '__main__':
    unittest.main()


class HatchAfterRepairTest(unittest.TestCase):
    """The hatch step (drawing check in the AI flow, step 5a) failed on the raw reader output (owner, 10 Dec 2026):
    it now reads the repaired copy, and a value the repair left empty is skipped or defaulted."""
    def test_hatches_with_damaged_values_are_read(self):
        from ladder import conventions as CV
        seg = lambda a, b: '{"first_endpoint": [%s], "second_endpoint": [%s]}' % (a, b)
        good = '{"entity": "HATCH", "type": 78, "handle": [0, 1, 10], "name": "ANSI31", "angle": nan, "scale_spacing": , "paths": [{"segs": [%s, %s]}]}' % (seg('0, 0', '100, 0'), seg('100, 0', '100, 50'))
        bad = '{"entity": "HATCH", "type": 78, "handle": [0, 1, 11], "name": "ANSI31", "angle": 0, "scale_spacing": 1, "paths": [{"segs": [%s]}]}' % seg('nan, nan', '-nan, nan')
        d = tempfile.mkdtemp(); p = os.path.join(d, 'drawing.json')
        open(p, 'w').write('{"OBJECTS": [%s, %s]}' % (good, bad))
        for prepared in (False, True):                       # without and with the prepared copy (.pkl)
            if prepared: jfix.main(p)
            h = CV.hatches(p)
            self.assertEqual(len(h), 1)                       # the hatch with only damaged corners is skipped
            self.assertEqual((h[0]['angle'], h[0]['scale'], h[0]['box']), (0, 1, (0, 0, 100, 50)))
