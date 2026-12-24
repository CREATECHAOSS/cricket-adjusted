"""Checks The Timeless Test's data against its source, and runs test_timeless.js: python -m unittest discover -s scripts -p test_timeless.py"""

import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import timeless  # noqa: E402


class Timeless(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.box, cls.people, cls.ridge = timeless.read()
        cls.page = json.loads((timeless.OUT / 'players.json').read_text(encoding='utf-8'))
        cls.at = {c: i for i, c in enumerate(cls.page['cols'])}

    def test_every_player_and_test(self):
        self.assertEqual([p[self.at['pid']] for p in self.page['players']], self.box['player_ids'])
        self.assertEqual(self.page['meta']['through'], max(m[0] for m in self.box['matches']))
        sides = [x for g in self.page['games'] for x in g[5:]]
        self.assertTrue(all(x is None or len(set(x)) == 11 for x in sides))
        self.assertGreater(sum(x is not None for x in sides) / (2 * len(self.box['matches'])), .97)

    def test_average_man_is_one(self):
        """The typical (geometric mean) batter by outs, and bowler by balls, is 1 in every long period."""
        b, w = {k: i for i, k in enumerate(self.box['bat_cols'])}, {k: i for i, k in enumerate(self.box['bowl_cols'])}
        for lo, hi in ((1877, 1914), (1920, 1945), (1946, 1970), (1971, 2000), (2001, 2030)):
            for rows, col, n in ((self.box['bat'], 'bat', b['outs']), (self.box['bowl'], 'bowl', w['balls'])):
                got = [(self.page['players'][r[0]][self.at[col]], r[n]) for r in rows if lo <= self.box['matches'][r[1]][1] <= hi]
                self.assertAlmostEqual(sum(math.log(x) * k for x, k in got if k) / sum(k for _, k in got if k), 0, delta=.04, msg=f'{col} {lo}-{hi}')

    def test_page_quotes_the_check(self):
        c = json.loads((timeless.OUT / 'check.json').read_text(encoding='utf-8'))
        html = (timeless.ROOT / 'timeless' / 'index.html').read_text(encoding='utf-8')
        self.assertIn(f"{c['tests']:,} real Tests", html)
        self.assertIn(f"won {c['favourite']}% of them", html)

    @unittest.skipUnless(shutil.which('node'), 'Node is not installed')
    def test_rules(self):
        r = subprocess.run([shutil.which('node'), str(Path(__file__).with_name('test_timeless.js'))], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
