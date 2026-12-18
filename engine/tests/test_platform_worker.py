"""Tests for the platform worker (ladder.platform_worker) against a real PostgreSQL test database.
Skipped unless TEST_DATABASE_URL points at a database whose name ends in _test (the tests wipe it).
Run from engine/:  TEST_DATABASE_URL=postgres://.../mbf_test python -m unittest tests.test_platform_worker -v"""
import glob, hashlib, io, json, os, shutil, sys, unittest
from contextlib import redirect_stdout

URL = os.environ.get('TEST_DATABASE_URL', '')
HERE = os.path.dirname(os.path.abspath(__file__))
MIGRATIONS = os.path.join(HERE, '..', '..', 'db', 'migrations')
ENGINE = os.path.dirname(HERE)
SYN = os.path.join(HERE, '..', 'products', '_example_synthetic')
PART = 3 * 1024 * 1024

try:
    import psycopg
except ImportError:
    psycopg = None


def usable():
    if not psycopg or not URL or not URL.split('?')[0].endswith('_test'): return False
    try:
        psycopg.connect(URL, connect_timeout=3).close(); return True
    except Exception:
        return False


@unittest.skipUnless(usable(), 'needs TEST_DATABASE_URL (a PostgreSQL database whose name ends in _test)')
class WorkerTest(unittest.TestCase):
    def setUp(self):
        from ladder import platform_worker as W
        self.W = W
        self.c = psycopg.connect(URL, autocommit=True)
        self.c.execute('DROP SCHEMA public CASCADE; CREATE SCHEMA public;')
        for f in sorted(glob.glob(os.path.join(MIGRATIONS, '*.sql'))):
            self.c.execute(open(f).read())
        self.uid = self.c.execute("INSERT INTO app_user (email, name, role) VALUES ('a@example.com', 'A', 'admin') RETURNING id").fetchone()[0]
        self.pid = self.c.execute("""INSERT INTO product (code, name, buyer_table, price_book) VALUES ('SYN-1', 'Synthetic',
            'buyer_BJS.json', 'price_books/april_2025_bjs.json') RETURNING id""").fetchone()[0]

    def tearDown(self):
        self.c.close()

    def add_file(self, kind, path=None, data=None, name=None):
        data = data if data is not None else open(path, 'rb').read()
        n = max(1, -(-len(data) // PART))
        fid = self.c.execute("""INSERT INTO product_file (product_id, kind, file_name, size_bytes, sha256, part_size, part_count, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, 'ready') RETURNING id""",
            (self.pid, kind, name or os.path.basename(path), len(data), hashlib.sha256(data).hexdigest(), PART, n)).fetchone()[0]
        for i in range(n):
            self.c.execute('INSERT INTO file_part (file_id, idx, content) VALUES (%s, %s, %s)', (fid, i, data[i * PART:(i + 1) * PART]))
        return fid

    def queue(self, files, until=5):
        return self.c.execute('INSERT INTO run (product_id, until_stage, input_files, created_by) VALUES (%s, %s, %s, %s) RETURNING id',
                              (self.pid, until, json.dumps(files), self.uid)).fetchone()[0]

    def row(self, rid):
        r = self.c.execute('SELECT status, blocked_reason, error, summary, log FROM run WHERE id = %s', (rid,)).fetchone()
        return dict(zip(('status', 'blocked', 'error', 'summary', 'log'), r))

    def synthetic_files(self):
        return dict(dwg=self.add_file('dwg', os.path.join(SYN, 'synthetic_NI1.dwg')), parts=self.add_file('parts', os.path.join(SYN, 'bom_reader_p3.json')),
                    views=self.add_file('views', os.path.join(SYN, 'views.json')), resolutions=self.add_file('resolutions', os.path.join(SYN, 'resolutions.json')))

    def test_pause_stops_after_the_current_step_and_resume_queues_it_again(self):
        run = self.W.claim(self.c, self.queue({}), 't')

        def eng(j, u, gateway=None):
            self.W.write_progress(self.c, run['id'], [dict(step='1 extract', status='done', at='x')])
            self.c.execute("UPDATE run SET stop_requested = 'pause' WHERE id = %s", (run['id'],))     # a person presses Pause
            self.W.write_progress(self.c, run['id'], [dict(step='2 readers (Claude)', status='running', at='x')])
            raise AssertionError('the engine must stop at the step boundary')
        self.assertEqual(self.W.execute(self.c, run, engine=eng), 'paused')
        st, req = self.c.execute('SELECT status, stop_requested FROM run WHERE id = %s', (run['id'],)).fetchone()
        self.assertEqual((st, req), ('paused', None))
        self.assertIsNone(self.W.claim(self.c, run['id'], 't'))                 # a paused run is not taken
        self.c.execute("UPDATE run SET status = 'queued' WHERE id = %s", (run['id'],))                # Resume
        self.assertEqual(self.W.claim(self.c, run['id'], 't')['id'], run['id'])

    def test_a_cancelled_run_stops_spending_and_stays_cancelled(self):
        run = self.W.claim(self.c, self.queue({}), 't')

        def eng(j, u, gateway=None):
            self.c.execute("UPDATE run SET status = 'failed', stop_requested = 'cancel', error = 'Cancelled by A.' WHERE id = %s", (run['id'],))
            self.W.write_progress(self.c, run['id'], [])
            raise AssertionError('must stop')
        self.assertEqual(self.W.execute(self.c, run, engine=eng), 'cancelled')
        self.assertEqual(self.row(run['id'])['error'], 'Cancelled by A.')

    def test_earlier_live_trials_are_recorded_once(self):
        n1 = self.W.record_trial_spend(self.c)
        self.assertGreater(n1, 0)
        self.assertEqual(self.W.record_trial_spend(self.c), 0)                   # once only
        usd = self.c.execute("SELECT sum(cost_usd) FROM llm_call WHERE run_id IS NULL").fetchone()[0]
        self.assertAlmostEqual(float(usd), json.load(open(os.path.join(HERE, '..', '..', 'db', 'seed', 'trial_spend_2026-12.json')))['total_usd'], 2)

    def test_requeue_is_run_again_with_the_same_files(self):
        old = self.queue({'dwg': 1}); self.c.execute("UPDATE run SET status = 'blocked' WHERE id = %s", (old,))
        new = self.W.requeue(self.c, old)
        st, files = self.c.execute('SELECT status, input_files FROM run WHERE id = %s', (new,)).fetchone()
        self.assertEqual((st, files), ('queued', {'dwg': 1}))
        with self.assertRaises(SystemExit): self.W.requeue(self.c, old)       # one waiting run per product

    def test_claim_is_atomic_and_only_queued_runs(self):
        rid = self.queue({})
        self.assertEqual(self.W.claim(self.c, rid, 't')['id'], rid)
        self.assertIsNone(self.W.claim(self.c, rid, 't'))           # already running
        self.assertIsNone(self.W.claim(self.c, None, 't'))          # nothing else queued

    def test_folder_has_the_recorded_files_and_product_settings(self):
        files = self.synthetic_files()
        run = self.W.claim(self.c, self.queue(files), 't')
        seen = {}

        def fake_engine(job, until, gateway=None):
            j = json.load(open(job)); base = os.path.dirname(job)
            seen.update(j, until=until, dwg_ok=open(os.path.join(base, j['dwg']), 'rb').read() == open(os.path.join(SYN, 'synthetic_NI1.dwg'), 'rb').read())
            os.makedirs(os.path.join(base, 'out', 'work'))
            open(os.path.join(base, 'out', 'run_summary.md'), 'w').write('ok')
            open(os.path.join(base, 'out', 'work', 'drawing.json'), 'w').write('{}')     # cache: not kept
            print('engine message with a product name')
            return dict(product=j['name'], stages={})

        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(self.W.execute(self.c, run, engine=fake_engine), 'done')
        self.assertEqual(out.getvalue(), '')                       # nothing printed to the (public) log
        self.assertEqual(seen['buyer_table'], 'buyer_BJS.json')
        self.assertEqual((seen['bom'], seen['views'], seen['resolutions'], seen['until']), ('parts.json', 'views.json', 'resolutions.json', 5))
        self.assertTrue(seen['dwg_ok'])
        r = self.row(run['id'])
        self.assertIn('engine message with a product name', r['log'])
        names = [x[0] for x in self.c.execute("SELECT file_name FROM product_file WHERE run_id = %s", (run['id'],))]
        self.assertEqual(names, [])                                # run_summary.md is not kept (D-24: summary is in the run row)

    def test_blocked_failed_and_damaged_input(self):
        rid = self.queue({}); run = self.W.claim(self.c, rid, 't')
        self.assertEqual(self.W.execute(self.c, run, engine=lambda j, u, gateway=None: dict(blocked='stage 4: 2 unexplained items')), 'blocked')
        self.assertEqual(self.row(rid)['blocked'], 'stage 4: 2 unexplained items')
        rid = self.queue({}); run = self.W.claim(self.c, rid, 't')
        def boom(j, u, gateway=None): raise SystemExit('product.json has no "bom"')
        self.assertEqual(self.W.execute(self.c, run, engine=boom), 'failed')
        self.assertIn('no "bom"', self.row(rid)['error'])
        fid = self.add_file('dwg', data=b'abc', name='x.dwg')
        self.c.execute("UPDATE file_part SET content = 'abd' WHERE file_id = %s", (fid,))
        rid = self.queue({'dwg': fid}); run = self.W.claim(self.c, rid, 't')
        self.assertEqual(self.W.execute(self.c, run, engine=lambda j, u, gateway=None: {}), 'failed')
        self.assertIn('damaged', self.row(rid)['error'])

    def test_only_the_newest_3_runs_keep_output_files(self):
        def eng(job, until, gateway=None):
            os.makedirs(os.path.join(os.path.dirname(job), 'out')); open(os.path.join(os.path.dirname(job), 'out', 'MBF_costing.xlsx'), 'wb').write(b'x' * 10)
            return {}
        ids = []
        for _ in range(5):
            run = self.W.claim(self.c, self.queue({}), 't'); self.W.execute(self.c, run, engine=eng); ids.append(run['id'])
        kept = [r[0] for r in self.c.execute("SELECT run_id FROM product_file WHERE kind = 'output' AND status = 'ready' ORDER BY run_id")]
        self.assertEqual(kept, ids[-3:])
        self.assertEqual(self.c.execute("SELECT count(*) FROM run WHERE summary IS NOT NULL").fetchone()[0], 5)   # summaries stay

    def test_first_scored_run_is_blind_then_the_product_is_in_sample(self):
        self.c.execute("INSERT INTO prediction (product_id, identified, mat, size, part, price_pct, locked_at) VALUES (%s, 90, 90, 70, 75, 10, now())", (self.pid,))
        self.c.execute("UPDATE product SET rnd_sheet = 'Tgl - Ket' WHERE id = %s", (self.pid,))
        wb = self.add_file('rnd_workbook', os.path.join(SYN, 'fake_RnD_NI1.xlsx'))
        seen = {}
        def eng(job, until, gateway=None):
            j = json.load(open(job)); seen.update(j)
            return dict(score=dict(agg={}), stages={})
        run = self.W.claim(self.c, self.queue({'rnd_workbook': wb}), 't'); self.W.execute(self.c, run, engine=eng)
        self.assertEqual(seen['rnd'], {'file': 'rnd/fake_RnD_NI1.xlsx', 'sheet': 'Tgl - Ket'})
        self.assertEqual(seen['prediction']['size'], 70.0)
        self.assertFalse(seen['in_sample'])
        self.assertTrue(self.c.execute('SELECT blind FROM run WHERE id = %s', (run['id'],)).fetchone()[0])
        self.assertTrue(self.c.execute('SELECT in_sample FROM product WHERE id = %s', (self.pid,)).fetchone()[0])
        run2 = self.W.claim(self.c, self.queue({'rnd_workbook': wb}), 't'); self.W.execute(self.c, run2, engine=eng)
        self.assertFalse(self.c.execute('SELECT blind FROM run WHERE id = %s', (run2['id'],)).fetchone()[0])     # a rerun is in-sample

    def test_ask_claude_run_uses_the_database_cache_and_usage_log(self):
        sys.path.insert(0, HERE)
        from fake_claude import FakeClaude, message
        from ladder import gateway as G
        fake = FakeClaude(message({'changes': [], 'questions': ['which back panel?']}))
        def eng(job, until, gateway=None):
            gateway.client = fake
            a = gateway.ask('reviser', 'q', key_inputs={'x': 1}, stage='5 reviser')
            b = gateway.ask('reviser', 'q', key_inputs={'x': 1}, stage='5 reviser')
            return dict(stages={}, llm_usage=gateway.summary(), statuses=[a.status, b.status])
        rid = self.queue({})
        self.c.execute('UPDATE run SET use_llm = true WHERE id = %s', (rid,))
        run = self.W.claim(self.c, rid, 't')
        self.assertTrue(run['use_llm'])
        self.assertEqual(self.W.execute(self.c, run, engine=eng), 'done')
        self.assertEqual(self.row(rid)['summary']['statuses'], ['answered', 'cached'])
        self.assertEqual(self.c.execute('SELECT count(*) FROM llm_answer').fetchone()[0], 1)
        calls = self.c.execute('SELECT status, cache_hit, run_id, cost_usd FROM llm_call ORDER BY id').fetchall()
        self.assertEqual([(c[0], c[1], c[2]) for c in calls], [('answered', False, rid), ('cached', True, rid)])
        self.assertGreater(float(calls[0][3]), 0)
        rid2 = self.queue({}); run2 = self.W.claim(self.c, rid2, 't')
        self.W.execute(self.c, run2, engine=lambda j, u, gateway=None: dict(stages={}, gw=gateway is None))
        self.assertTrue(self.row(rid2)['summary']['gw'])                       # no Claude unless the run asked for it

    @unittest.skipUnless(shutil.which('dwgread') or os.environ.get('LIBREDWG_HOME'), 'needs LibreDWG (dwgread) for a real engine run')
    def test_real_engine_scores_against_the_fake_rnd_sheet(self):
        files = self.synthetic_files()
        files['rnd_workbook'] = self.add_file('rnd_workbook', os.path.join(SYN, 'fake_RnD_NI1.xlsx'))
        self.c.execute("UPDATE product SET rnd_sheet = 'Tgl - Ket', in_sample = true WHERE id = %s", (self.pid,))
        run = self.W.claim(self.c, self.queue(files), 't')
        self.assertEqual(self.W.execute(self.c, run), 'done', self.row(run['id'])['error'])
        sc = self.row(run['id'])['summary']['score']
        self.assertGreater(sc['agg']['part'], 0.8)
        self.assertAlmostEqual(sc['price']['selling']['diff_pct'], -6.5, places=1)
        self.assertFalse(self.c.execute('SELECT blind FROM run WHERE id = %s', (run['id'],)).fetchone()[0])

    @unittest.skipUnless(shutil.which('dwgread') or os.environ.get('LIBREDWG_HOME'), 'needs LibreDWG (dwgread) for a real engine run')
    def test_real_engine_on_the_synthetic_product(self):
        run = self.W.claim(self.c, self.queue(self.synthetic_files()), 't')
        self.assertEqual(self.W.execute(self.c, run), 'done', self.row(run['id'])['error'])
        s = self.row(run['id'])['summary']
        self.assertEqual(s['stages']['5 cost']['formula_errors'], 0)
        self.assertAlmostEqual(s['stages']['5 cost']['totals']['selling'], 88.0761, places=3)
        names = {x[0] for x in self.c.execute("SELECT file_name FROM product_file WHERE run_id = %s", (run['id'],))}
        self.assertTrue({'MBF_costing.xlsx', 'redraw.dwg', 'redraw_vs_dwg.png', 'work/inventory.json', 'work/stage4.json',
                         'breakdown.json', 'redraw.json', 'costing.json'} <= names, names)   # + the Costing studio files


    def test_pdfs_dropped_together_go_to_the_engine_as_one_drawing(self):
        """D-68: a run with pdf_set writes every PDF, in order, and product.json lists them all"""
        import tempfile
        a, b = self.add_file('pdf', data=b'%PDF-1.4 a', name='page 1.pdf'), self.add_file('pdf', data=b'%PDF-1.4 b', name='page 2.pdf')
        run = self.W.claim(self.c, self.queue(dict(pdf=b, pdf_set=[a, b])), 't')
        folder = tempfile.mkdtemp()
        job = json.load(open(self.W.build_folder(self.c, run, folder)))
        self.assertEqual(job['pdf'], ['pdf/01_page 1.pdf', 'pdf/02_page 2.pdf'])
        self.assertEqual(open(os.path.join(folder, job['pdf'][1]), 'rb').read(), b'%PDF-1.4 b')

    def test_real_engine_on_a_pdf_drawing_set(self):
        """D-67: a made-up working-drawing PDF alone runs to the MBF by code, with its page pictures kept"""
        import tempfile
        sys.path.insert(0, os.path.dirname(__file__))
        import synthetic_pdf as SP
        path = SP.write(os.path.join(tempfile.mkdtemp(), 'set.pdf'), [SP.component('PANEL LACI', '2', 'MDF', 15, 300, 708, 1),
                                                                      SP.component('KAKI', '4', 'MAHONI', 40, 40, 700, 2)])
        run = self.W.claim(self.c, self.queue(dict(pdf=self.add_file('pdf', path))), 't')
        self.assertEqual(self.W.execute(self.c, run), 'done', self.row(run['id'])['error'])
        s = self.row(run['id'])['summary']
        self.assertEqual(s['pdf']['pieces'], 6)
        self.assertNotIn('llm_usage', s)
        names = {x[0] for x in self.c.execute("SELECT file_name FROM product_file WHERE run_id = %s", (run['id'],))}
        self.assertTrue({'MBF_costing.xlsx', 'pdf_read.xlsx', 'breakdown.json', 'pdf_pages/page_01.png', 'pdf_pages/page_02.png'} <= names, names)


if __name__ == '__main__':
    unittest.main()


@unittest.skipUnless(usable(), 'needs TEST_DATABASE_URL (a PostgreSQL database whose name ends in _test)')
class SettingsRegressionTest(unittest.TestCase):
    setUp, tearDown = WorkerTest.setUp, WorkerTest.tearDown      # the same fresh database, not the same tests
    """S4 (16 Dec 2026): a settings save on the platform queues the regression check; the worker runs the newest one with the
    saved file written into engine/standards, records the result, and marks older waiting saves as superseded."""
    def test_the_newest_save_is_checked_with_its_settings_and_older_ones_superseded(self):
        from unittest import mock
        add = lambda: self.c.execute("""INSERT INTO tuning_proposal (changes, reason, status, file_text, regress_status, created_by, updated_by)
                                        VALUES ('{}', 'x', 'applied', '{}', 'queued', %s, %s) RETURNING id""", (self.uid, self.uid)).fetchone()[0]
        old, new = add(), add()
        live = json.dumps({'habits': {'min_products': 3}}).encode()
        self.c.execute("""INSERT INTO standard_file (kind, file_name, target_path, meta, content, size_bytes, sha256, created_by, updated_by)
                          VALUES ('settings', 'engine_settings.json', 'engine_settings.json', '{}', %s, %s, 'x', %s, %s)""", (live, len(live), self.uid, self.uid))
        seen = {}
        def fake_run(cmd, cwd=None, **kw):                 # the real check takes minutes: record what it would read instead
            seen['settings'] = json.load(open(os.path.join(cwd, 'standards', 'engine_settings.json')))
            seen['key'] = 'ANTHROPIC_API_KEY' in kw.get('env', {})
            return mock.Mock(returncode=0, stdout='NI1\n   - selling 88.1 -> 90.2\n\n1 difference(s) in total.\n', stderr='')
        repo_file = open(os.path.join(ENGINE, 'standards', 'engine_settings.json')).read()
        with mock.patch.object(self.W.subprocess, 'run', side_effect=fake_run):
            pid = self.W.claim_regress(self.c)
            self.assertEqual(pid, new)
            st, res = self.W.run_regress(self.c, pid)
        self.assertEqual((st, res['differences'], seen['settings'], seen['key']), ('done', 1, {'habits': {'min_products': 3}}, False))
        self.assertEqual(open(os.path.join(ENGINE, 'standards', 'engine_settings.json')).read(), repo_file)   # the repository file is put back
        rows = dict(self.c.execute('SELECT id, regress_status FROM tuning_proposal').fetchall())
        self.assertEqual(rows, {old: 'done', new: 'done'})
        self.assertIn('superseded', json.dumps(self.c.execute('SELECT regress_result FROM tuning_proposal WHERE id = %s', (old,)).fetchone()[0]))
        self.assertIsNone(self.W.claim_regress(self.c))
