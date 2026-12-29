"""The Unluckiest Cricketers: the maths on made-up men, the lists, the words, and the second program where the tables are."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import unlucky as U  # noqa: E402

P = json.loads((ROOT / 'data/unlucky/page.json').read_text(encoding='utf-8'))
M = {p: v for p, _, v in json.loads((ROOT / 'data/unlucky/men.json').read_text(encoding='utf-8'))['men']}


class Maths(unittest.TestCase):
    def test_line(self):
        c = pd.DataFrame(dict(n=[50, 60, 70, 5], worth=[0, .01, .02, .9], share=[.4, .45, .5, 0]))
        a, b = U.line(c, 40)                                        # the man with five matches has no say
        self.assertAlmostEqual(a, .4)
        self.assertAlmostEqual(b, 5)

    def test_chance_finds_no_luck_where_there_is_none(self):
        """Men whose results are coin tosses: as many fall short as we say would."""
        rng = np.random.default_rng(1)
        d = pd.DataFrame(dict(n=np.full(400, 60), drew=np.zeros(400), usual=np.full(400, .55)))
        fell = np.mean([(rng.binomial(60, .55, 400) / 60 - .55 <= -.1).sum() for _ in range(200)])
        mean, most = U.by_chance(d, .1, -1)
        self.assertAlmostEqual(mean, fell, delta=1)
        self.assertGreater(most, mean)

    def test_champions(self):
        x = pd.DataFrame([('a', 'ODI', 'India', '1983-06-10'), ('b', 'ODI', 'India', '1985-01-01'), ('c', 'ODI', 'India', '1983-01-01'), ('d', 'ODI', 'India', '1988-01-01'),
                          ('e', 'TEST', 'India', '1985-01-01')], columns=['who', 'f', 'team', 'date'])
        self.assertEqual(U.champions(x), {'a', 'b'})


class Page(unittest.TestCase):
    def test_lists(self):
        for f, d in P['formats'].items():
            for p in d['unlucky']:
                self.assertGreaterEqual(M[p][f][0], U.ENOUGH[f])
                self.assertLess(M[p][f][5], 0)
                self.assertGreaterEqual(M[p][f][9], 74)
            for p in d['lucky']:
                self.assertGreater(M[p][f][4], 0)
                self.assertLessEqual(M[p][f][9], 25)
            self.assertEqual(len(d['dots']), d['men'])
        for q in P['never']:
            self.assertGreater(q[6], 0)

    def test_words(self):
        r = subprocess.run(['node', str(ROOT / 'scripts/test_unlucky.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr[-800:])
        page = (ROOT / 'src/unlucky_page.html').read_text(encoding='utf-8')
        for w in ('would have won', 'should have won', 'deserved'):
            self.assertNotIn(w, page)
        for n in ('40 Tests, 80 ODIs or 40 T20Is', 'under 40%'):                          # the page's own numbers are the rule's
            self.assertIn(n, page)
        self.assertEqual((U.ENOUGH, U.WEAK), (dict(TEST=40, ODI=80, T20I=40), .40))

    def test_page(self):
        self.assertIn('data/unlucky/page.json', (ROOT / 'unlucky/index.html').read_text(encoding='utf-8'))

    def test_second_program(self):
        if not (ROOT / '.refresh/wins/T20_match.parquet').exists() or os.environ.get('GITHUB_EVENT_NAME') == 'pull_request':
            return                                                                         # it needs Match Winners' tables; the weekly refresh always runs it
        r = subprocess.run([sys.executable, str(ROOT / 'scripts/unlucky_check.py')], capture_output=True, text=True, encoding='utf-8', env={**os.environ, 'PYTHONUTF8': '1'})
        self.assertEqual(r.returncode, 0, r.stdout[-1500:])


if __name__ == '__main__':
    unittest.main()
