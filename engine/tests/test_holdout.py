"""Tests for the holdout merge gate (ladder/holdout.py, D-14).
Verdict rules always run; database runs need TEST_DATABASE_URL (a database ending in _test); real engine runs need dwgread."""
import glob, hashlib, json, os, shutil, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from ladder import holdout as H, settings as ST                 # noqa: E402

GATE = dict(max_mean_drop_points=2, max_product_drop_points=5, max_cost_usd_per_run=0)
URL = os.environ.get('TEST_DATABASE_URL', '')
SYN = os.path.join(HERE, '..', 'products', '_example_synthetic')
MIG = os.path.join(HERE, '..', '..', 'db', 'migrations')
PART = 3 * 1024 * 1024


def r(pid, part, size, cost=0.0):
    return dict(product_id=pid, code=f'P{pid}', part=part, size=size, cost_usd=cost)


class VerdictTest(unittest.TestCase):
    def test_first_run_becomes_the_baseline(self):
        self.assertEqual(H.verdict([r(1, 80, 70)], None, GATE)[0], 'baseline')

    def test_small_changes_pass(self):
        st, lines = H.verdict([r(1, 79, 69), r(2, 80, 71)], [r(1, 80, 70), r(2, 80, 70)], GATE)
        self.assertEqual(st, 'passed', lines)

    def test_mean_fall_over_two_points_fails(self):
        st, lines = H.verdict([r(1, 77, 70), r(2, 77, 70)], [r(1, 80, 70), r(2, 80, 70)], GATE)
        self.assertEqual(st, 'failed')
        self.assertTrue(any(l.startswith('FAIL mean part') for l in lines), lines)

    def test_one_product_falling_over_five_points_fails_even_if_the_mean_holds(self):
        st, lines = H.verdict([r(1, 74, 70), r(2, 86, 70)], [r(1, 80, 70), r(2, 80, 70)], GATE)
        self.assertEqual(st, 'failed')
        self.assertTrue(any(l.startswith('FAIL largest fall') for l in lines), lines)

    def test_cost_is_gated_only_when_a_limit_is_set(self):
        res, base = [r(1, 80, 70, cost=0.5)], [r(1, 80, 70)]
        self.assertEqual(H.verdict(res, base, GATE)[0], 'passed')
        self.assertEqual(H.verdict(res, base, dict(GATE, max_cost_usd_per_run=0.2))[0], 'failed')

    def test_an_unscored_product_makes_the_gate_unable_to_judge(self):
        st, lines = H.verdict([r(1, 80, 70), dict(product_id=2, code='P2', error='missing: rnd_workbook')], [r(1, 80, 70)], GATE)
        self.assertEqual(st, 'error')


def usable():
    try:
        import psycopg
        if not URL.split('?')[0].endswith('_test'): return False
        psycopg.connect(URL, connect_timeout=3).close(); return True
    except Exception:
        return False


@unittest.skipUnless(usable(), 'needs TEST_DATABASE_URL')
class GateDbTest(unittest.TestCase):
    def setUp(self):
        import psycopg
        self.c = psycopg.connect(URL, autocommit=True)
        self.c.execute('DROP SCHEMA public CASCADE; CREATE SCHEMA public;')
        for f in sorted(glob.glob(os.path.join(MIG, '*.sql'))): self.c.execute(open(f).read())

    def tearDown(self):
        self.c.close(); ST.use(ST.DEFAULT_PATH)

    def product(self, holdout='development', with_rnd=True):
        pid = self.c.execute("""INSERT INTO product (code, name, buyer_table, price_book, rnd_sheet, holdout) VALUES (%s, 'x', 'buyer_BJS.json',
            'price_books/april_2025_bjs.json', %s, %s) RETURNING id""", (f'H-{os.urandom(3).hex()}', 'Tgl - Ket' if with_rnd else '', holdout)).fetchone()[0]
        files = [('dwg', 'synthetic_NI1.dwg'), ('parts', 'bom_reader_p3.json'), ('views', 'views.json'), ('resolutions', 'resolutions.json')]
        if with_rnd: files.append(('rnd_workbook', 'fake_RnD_NI1.xlsx'))
        for kind, name in files:
            data = open(os.path.join(SYN, name), 'rb').read(); n = max(1, -(-len(data) // PART))
            fid = self.c.execute("""INSERT INTO product_file (product_id, kind, file_name, size_bytes, sha256, part_size, part_count, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'ready') RETURNING id""", (pid, kind, name, len(data), hashlib.sha256(data).hexdigest(), PART, n)).fetchone()[0]
            for i in range(n): self.c.execute('INSERT INTO file_part (file_id, idx, content) VALUES (%s, %s, %s)', (fid, i, data[i * PART:(i + 1) * PART]))
        return pid

    def test_missing_rnd_workbook_is_an_error_not_a_pass(self):
        self.product(with_rnd=False)
        res = H.run_gate(self.c, 'development', 'test')
        self.assertEqual(res['status'], 'error')
        self.assertIn('missing: rnd_workbook, R&D sheet name', json.dumps(self.c.execute('SELECT results FROM gate_run').fetchone()[0]))

    def test_sealed_set_needs_a_milestone(self):
        os.environ['DATABASE_URL'] = URL
        self.assertEqual(H.main(['run', '--set', 'sealed']), 2)
        self.assertEqual(self.c.execute('SELECT count(*) FROM gate_run').fetchone()[0], 0)

    @unittest.skipUnless(shutil.which('dwgread') or os.environ.get('LIBREDWG_HOME'), 'needs LibreDWG')
    def test_baseline_then_identical_run_passes_and_products_are_untouched(self):
        pid = self.product()
        a = H.run_gate(self.c, 'development', 'first')
        self.assertEqual(a['status'], 'baseline', a['lines'])
        self.assertAlmostEqual(a['summary']['mean_part'], 93, delta=1)
        b = H.run_gate(self.c, 'development', 'pull request 1')
        self.assertEqual(b['status'], 'passed', b['lines'])
        base = self.c.execute('SELECT baseline_id FROM gate_run WHERE id = %s', (b['id'],)).fetchone()[0]
        self.assertEqual(base, a['id'])
        self.assertFalse(self.c.execute('SELECT in_sample FROM product WHERE id = %s', (pid,)).fetchone()[0])     # gate runs are not product runs
        self.assertEqual(self.c.execute('SELECT count(*) FROM run').fetchone()[0], 0)

    @unittest.skipUnless(shutil.which('dwgread') or os.environ.get('LIBREDWG_HOME'), 'needs LibreDWG')
    def test_batch_mode_sends_one_batch_then_reads_answers_from_the_cache(self):
        from fake_claude import FakeClaude, message
        self.product()
        fake = FakeClaude(message({'changes': [], 'questions': ['which back panel?']}))
        res = H.run_gate(self.c, 'development', 'batch', use_llm=True, batch=True, client=fake, poll_s=0)
        self.assertEqual(res['status'], 'baseline', res['lines'])
        self.assertEqual([q['_endpoint'] for q in fake.requests], ['batch'])            # one batch, no live call
        calls = self.c.execute('SELECT status, batch, cache_hit, gate_run_id FROM llm_call ORDER BY id').fetchall()
        self.assertEqual(calls, [('answered', True, False, res['id']), ('cached', False, True, res['id'])])
        self.assertGreater(res['summary']['median_cost_usd'], 0)


if __name__ == '__main__':
    unittest.main()
