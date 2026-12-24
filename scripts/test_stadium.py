"""Runs test_stadium.mjs and test_famous_balls.js: python -m unittest discover -s scripts -p test_stadium.py (needs Node; skipped without it)"""

from pathlib import Path
import shutil
import subprocess
import unittest


class Stadium(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'Node is not installed')
    def test_plan_and_figures(self):
        r = subprocess.run([shutil.which('node'), str(Path(__file__).with_name('test_stadium.mjs'))], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    @unittest.skipUnless(shutil.which('node'), 'Node is not installed')
    def test_trophy(self):
        r = subprocess.run([shutil.which('node'), str(Path(__file__).with_name('test_trophy.mjs'))], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    @unittest.skipUnless(shutil.which('node'), 'Node is not installed')
    def test_famous_balls(self):
        r = subprocess.run([shutil.which('node'), str(Path(__file__).with_name('test_famous_balls.js'))], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
