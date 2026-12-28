"""Career Stories:  python -m unittest discover -s scripts -p test_stories.py"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import story_form as F  # noqa: E402
import story_rule as R  # noqa: E402

read = lambda f: json.loads((ROOT / f'data/stories/{f}.json').read_text(encoding='utf-8'))


class Rule(unittest.TestCase):
    def test_it_passed_its_bars_and_the_page_says_the_same(self):
        d = read('form')
        self.assertTrue(d['bat']['ok'] and d['bowl']['ok'] and d['judged']['ok'])
        self.assertLessEqual(d['judged']['flat'][2], .05)
        right, named = d['judged']['true'][:2]
        self.assertGreaterEqual(right / named, .9)
        page = (ROOT / 'src/player_page.html').read_text(encoding='utf-8')
        self.assertIn(f"{round(100 * right / named)} in 100 of those we named were real", page)
        self.assertIn(f"{round(100 * d['judged']['sure'])}% sure", page)

    def test_the_two_rules_that_failed_are_kept(self):
        d = read('check')
        self.assertFalse(d['first']['finds']['ok'])
        self.assertTrue(d['shuffled']['ok'])

    def test_a_flat_career_gets_nothing_and_a_planted_peak_is_found(self):
        rng, n = np.random.default_rng(1), 150
        day = lambda i: str(np.datetime64('2000-01-01') + i * 40)
        rows = lambda lift: [('TEST', dict(date=day(i), o=str(i // 3 % 7), x=float(rng.normal(20 + lift * (50 <= i < 100), 55)))) for i in range(n)]
        how, unit, sure = tuple(read('form')['bat']['how']), {0: 55.}, read('form')['judged']['sure']
        flat = [max(c[0] for c in F.claims(F.bins(rows(0), unit), how)) >= sure for _ in range(60)]
        self.assertLessEqual(sum(flat), 5)
        b = F.bins(rows(70), unit)
        c, i, j, gap = F.claims(b, how)[0]
        self.assertGreater(c, sure)
        self.assertTrue(abs(R.day(b['first'][i]) - R.day(day(50))).days < 700 and abs(R.day(b['last'][j - 1]) - R.day(day(99))).days < 700)


class Words(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'needs Node')
    def test_every_story_can_be_told(self):
        r = subprocess.run(['node', str(ROOT / 'scripts/test_stories.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr[-3000:])


if __name__ == '__main__':
    unittest.main()
