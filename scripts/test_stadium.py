"""Runs test_stadium.mjs: python -m unittest discover -s scripts -p test_stadium.py (needs Node; skipped without it)"""

from pathlib import Path
import shutil
import subprocess
import unittest


class Stadium(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'Node is not installed')
    def test_plan_and_figures(self):
        r = subprocess.run([shutil.which('node'), str(Path(__file__).with_name('test_stadium.mjs'))], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
