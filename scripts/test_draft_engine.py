"""Runs test_draft_engine.js, test_draft_season.js, test_draft_career.js, test_draft_blood.js, test_draft_online.js and test_clubhouse.mjs: python -m unittest discover -s scripts -p test_draft_engine.py (needs Node; skipped without it)"""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import subprocess
import unittest


NODE = shutil.which('node')
SCRIPTS = {'engine': [], 'season': [], 'blood': [], 'online': [], 'clubhouse': [], **{f'career {i}': ['part', str(i), '3'] for i in range(3)}}


@unittest.skipUnless(NODE, 'Node is not installed')
class DraftEngine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """They don't share anything, so they run side by side; the career tests take longest and run in three parts."""
        run = lambda name: subprocess.run([NODE, str(Path(__file__).with_name('test_clubhouse.mjs' if name == 'clubhouse' else f'test_draft_{name.split()[0]}.js')), *SCRIPTS[name]], capture_output=True, text=True, encoding='utf-8')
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
        for i in range(3):
            self.check(f'career {i}')
        listed = [line for i in range(3) for line in self.done[f'career {i}'].stdout.splitlines() if line.startswith('ok  ')]
        self.assertEqual(len(listed), len(set(listed)))
        self.assertGreaterEqual(len(listed), 15)

    def test_blood(self):
        self.check('blood')

    def test_online(self):
        self.check('online')

    def test_clubhouse(self):
        self.check('clubhouse')


if __name__ == '__main__':
    unittest.main()
