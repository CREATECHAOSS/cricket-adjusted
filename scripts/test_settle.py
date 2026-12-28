"""Checks Getting In's sums, its page and its engine: python -m unittest discover -s scripts -p test_settle.py"""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import settle_fake  # noqa: E402
import settle_model as sm  # noqa: E402

D = json.loads((ROOT / 'data/settle/settle.json').read_text(encoding='utf8'))
PAGE = (ROOT / 'src/settle_page.html').read_text(encoding='utf8')


class Settle(unittest.TestCase):
    def test_batters_who_differ_are_found(self):
        r = np.random.default_rng(0)
        n, each = 150, 1500
        bat, a = np.repeat(np.arange(n), each), r.normal(0, .3, n)
        off = np.full(n * each, np.log(.05), 'float32')
        y = (r.random(n * each) < np.exp(off + a[bat])).astype('float32')
        w, e = np.ones(n * each, 'float32'), np.zeros(n * each, 'float32')
        S, A, V, _ = sm.spread(bat, y, w, off, e, n, shape=False)
        self.assertGreaterEqual(np.sqrt(S[0, 0]), .21)
        self.assertGreater(np.corrcoef(A[:, 0], a)[0, 1], .85)
        same = (r.random(n * each) < .05).astype('float32')
        self.assertLessEqual(np.sqrt(sm.spread(bat, same, w, off, e, n, shape=False)[0][0, 0]), .08)

    def test_a_shared_day_is_found(self):
        r = np.random.default_rng(1)
        n = 30000
        def pairs(v):
            z = r.gamma(1 / v, v, n) if v else np.ones(n)
            out = []
            for _ in range(2):
                true, stop = r.exponential(1, n) / z, r.uniform(.2, 2.5, n)
                H = np.minimum(true, stop)
                out += [np.log1p(v * H) / v if v else H, (true <= stop).astype(float)]      # danger lived through as it looks from outside
            return settle_fake.variance(*out, np.arange(n), draws=50)
        self.assertAlmostEqual(pairs(.2)[0], .2, delta=.04)
        self.assertLess(pairs(0)[0], .03)

    def test_hinges_join_up(self):
        h = sm.hinges(np.arange(60), 'T20')
        self.assertTrue((h[0] == 0).all() and (np.diff(h, axis=0) >= 0).all() and np.allclose(h[-1], 1))

    def test_page_quotes_the_file(self):
        mid, lo, hi = D['curve']
        self.assertIn(f'{round(100 * (mid[10] - 1), -1):.0f}% likelier to be out', PAGE)
        self.assertGreater(min(lo[10:]), 1.4)
        self.assertGreater(min(mid[10:]), mid[10] - .01)                # "never drops back"
        self.assertNotIn('worst starters</', PAGE)
        self.assertFalse(re.search(r'\bbet(s|ting)?\b', PAGE))
        self.assertEqual(D['meta']['men'], len(D['players']))
        self.assertEqual(len({p[0] for p in D['players']}), len(D['players']), 'two men share a name: the page finds them by name')

    def test_engine(self):
        r = subprocess.run(['node', str(ROOT / 'scripts/test_settle.js')], capture_output=True, text=True, encoding='utf8')
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])


if __name__ == '__main__':
    unittest.main()
