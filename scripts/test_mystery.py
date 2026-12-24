"""Checks Mystery Cricketer's order of answers, and runs test_mystery.js: python -m unittest discover -s scripts -p test_mystery.py"""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mystery  # noqa: E402


class Mystery(unittest.TestCase):
    def test_every_answer_can_be_played(self):
        d, (tests, _) = json.loads(mystery.FILE.read_text(encoding='utf-8')), mystery.tests_by_pid()
        self.assertEqual(len(set(d['order'])), len(d['order']))
        self.assertEqual([p for p in d['order'] if tests.get(p, 0) < d['tests']], [])

    @unittest.skipUnless(shutil.which('node'), 'Node.js is not installed')
    def test_rules(self):
        r = subprocess.run(['node', str(mystery.ROOT / 'scripts' / 'test_mystery.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
