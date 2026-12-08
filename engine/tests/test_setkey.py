"""Tests for python -m ladder.setkey (the API key goes only into .env, hidden, owner-only, never printed).
Run from engine/:  python -m unittest discover -s tests -v"""
import io, os, stat, subprocess, tempfile, unittest
from contextlib import redirect_stdout
from unittest import mock

from ladder import setkey

FAKE = 'sk-ant-test-' + 'x' * 30      # made-up key, never a real one


class SetKeyTest(unittest.TestCase):
    def setUp(self):
        self.repo = tempfile.mkdtemp()
        subprocess.run(['git', 'init', '-q', self.repo], check=True)
        open(os.path.join(self.repo, '.gitignore'), 'w').write('.env\n')
        open(os.path.join(self.repo, '.env.example'), 'w').write('# names only\nANTHROPIC_API_KEY=\nLIBREDWG_HOME=\n')
        self.env = os.path.join(self.repo, '.env')

    def run_main(self, argv, typed=FAKE):
        buf = io.StringIO()
        with redirect_stdout(buf), mock.patch.dict(os.environ, {}, clear=False):
            code = setkey.main(argv, ask=lambda _prompt: typed, repo=self.repo)
        return code, buf.getvalue()

    def test_saves_key_owner_only_and_never_prints_it(self):
        code, out = self.run_main(['--no-ping'])
        self.assertEqual(code, 0)
        self.assertNotIn(FAKE, out)
        text = open(self.env).read()
        self.assertIn(f'ANTHROPIC_API_KEY={FAKE}', text)
        self.assertIn('LIBREDWG_HOME=', text)                 # other lines from .env.example kept
        self.assertEqual(stat.S_IMODE(os.stat(self.env).st_mode), 0o600)

    def test_replaces_old_key_and_keeps_other_lines(self):
        open(self.env, 'w').write('LIBREDWG_HOME=/opt/x\nANTHROPIC_API_KEY=old-old-old-old-old-old\n')
        self.run_main(['--no-ping'])
        text = open(self.env).read()
        self.assertEqual(text.count('ANTHROPIC_API_KEY='), 1)
        self.assertIn('LIBREDWG_HOME=/opt/x', text)
        self.assertNotIn('old-old', text)

    def test_remove(self):
        self.run_main(['--no-ping'])
        code, _ = self.run_main(['--remove'])
        self.assertEqual(code, 0)
        self.assertNotIn('ANTHROPIC_API_KEY', open(self.env).read())

    def test_rejects_bad_input_without_writing(self):
        for typed in ('', 'has space in it xxxxxxxxxxxxxxx', 'short', '"sk-ant-quoted-xxxxxxxxxxxxxxx"'):
            code, out = self.run_main(['--no-ping'], typed=typed)
            self.assertEqual(code, 1, typed)
            self.assertIn('Not saved', out)
        self.assertFalse(os.path.exists(self.env))

    def test_refuses_when_env_not_ignored(self):
        open(os.path.join(self.repo, '.gitignore'), 'w').write('')
        code, out = self.run_main(['--no-ping'])
        self.assertEqual(code, 1)
        self.assertIn('STOP', out)
        self.assertFalse(os.path.exists(self.env))

    def test_ping_runs_after_save_and_output_has_no_key(self):
        with mock.patch('ladder.llm.ping', return_value={'ok': True, 'model': 'm', 'reply': 'OK'}) as p:
            code, out = self.run_main([])
        self.assertEqual(code, 0)
        p.assert_called_once()
        self.assertNotIn(FAKE, out)


if __name__ == '__main__':
    unittest.main()
