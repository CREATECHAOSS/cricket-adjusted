"""Runs test_draft_engine.js, test_draft_season.js, test_draft_career.js and test_draft_online.js: python -m unittest discover -s scripts -p test_draft_engine.py (needs Node; skipped without it)"""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import subprocess
import unittest


NODE = shutil.which('node')
SCRIPTS = ('engine', 'season', 'career', 'online')


@unittest.skipUnless(NODE, 'Node is not installed')
class DraftEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """The four don't share anything, so they run side by side."""
        run = lambda name: subprocess.run([NODE, str(Path(__file__).with_name(f'test_draft_{name}.js'))], capture_output=True, text=True, encoding='utf-8')
        with ThreadPoolExecutor(len(SCRIPTS)) as pool:
            cls.done = dict(zip(SCRIPTS, pool.map(run, SCRIPTS)))

    def check(self, name):
        r = self.done[name]
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_engine(self):
        self.check('engine')

    def test_season(self):
        self.check('season')

    def test_career(self):
        self.check('career')

    def test_online(self):
        self.check('online')


if __name__ == '__main__':
    unittest.main()
