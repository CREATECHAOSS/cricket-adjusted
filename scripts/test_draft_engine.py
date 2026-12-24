"""Runs test_draft_engine.js, test_draft_season.js, test_draft_career.js and test_draft_online.js: python -m unittest discover -s scripts -p test_draft_engine.py (needs Node; skipped without it)"""

from pathlib import Path
import shutil
import subprocess
import unittest


class DraftEngine(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'Node is not installed')
    def test_engine(self):
        self.run_node('test_draft_engine.js')

    @unittest.skipUnless(shutil.which('node'), 'Node is not installed')
    def test_season(self):
        self.run_node('test_draft_season.js')

    @unittest.skipUnless(shutil.which('node'), 'Node is not installed')
    def test_career(self):
        self.run_node('test_draft_career.js')

    @unittest.skipUnless(shutil.which('node'), 'Node is not installed')
    def test_online(self):
        self.run_node('test_draft_online.js')

    def run_node(self, name):
        r = subprocess.run([shutil.which('node'), str(Path(__file__).with_name(name))], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
