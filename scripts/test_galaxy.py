"""Checks data/galaxy/players.json and runs test_galaxy_core.js: python -m unittest discover -s scripts -p test_galaxy.py (the second needs Node)"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import galaxy_data as gd  # noqa: E402
import packed  # noqa: E402


class Galaxy(unittest.TestCase):
    def test_data(self):
        """The file is what galaxy_data.py makes from today's careers, so a refresh can't leave it behind."""
        read = lambda name: packed.loads((gd.TESTS / name).read_text(encoding='utf-8'))
        want = gd.build(read('hist_tests_careers.json'), read('hist_tests_box.json'), set(read('tests_matchlevel.json')['players']))
        self.assertEqual(json.loads(gd.OUT.read_text(encoding='utf-8')), json.loads(json.dumps(want)))

    @unittest.skipUnless(shutil.which('node'), 'Node is not installed')
    def test_core(self):
        r = subprocess.run([shutil.which('node'), str(Path(__file__).with_name('test_galaxy_core.js'))], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
