"""Runs test_replay_engine.js: python -m unittest discover -s scripts -p test_replay_engine.py (needs Node; skipped without it)"""

from pathlib import Path
import shutil
import subprocess
import unittest


class ReplayEngine(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'Node is not installed')
    def test_engine(self):
        r = subprocess.run([shutil.which('node'), str(Path(__file__).with_name('test_replay_engine.js'))], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
