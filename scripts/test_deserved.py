"""Checks Deserved: python -m unittest discover -s scripts -p test_deserved.py"""
import json
from pathlib import Path
import sys
import unittest

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from deserved_data import Expect  # noqa: E402
from deserved_lib import loss, ratings, record  # noqa: E402
import deserved as Q  # noqa: E402

CHECK = json.loads((HERE.parent / 'data' / 'deserved' / 'check.json').read_text(encoding='utf-8'))


def world(n=2400, seed=5, luck=60.):
    """Made-up sides. What they score off the bat follows their strength; their wickets are nearly all luck."""
    g = np.random.default_rng(seed)
    s = g.normal(0, 18, 10)
    a, b = np.array([g.choice(10, 2, replace=False) for _ in range(n)]).T
    x = np.column_stack([s[a] - s[b] + g.normal(0, 15, n), g.normal(0, luck, n), g.normal(0, 5, n)])
    m = pd.DataFrame(dict(a=a, b=b, home=0., year=2000 + np.arange(n) * 10 // n))
    m['season'], m['f'] = m.year, x.sum(1)
    m['won'] = (m.f > 0) * 1.
    return m, x


class Method(unittest.TestCase):
    def test_a_rating_sees_only_earlier_matches(self):
        m, x = world(300)
        a, b, s = (m[c].to_numpy() for c in ('a', 'b', 'season'))
        before = ratings(a, b, x, s, .1, .8), record(a, b, 2 * m.won.to_numpy() - 1, s, .1, .8)
        y, w = x.copy(), 2 * m.won.to_numpy() - 1
        y[200:], w[200:] = 999, 1
        after = ratings(a, b, y, s, .1, .8), record(a, b, w, s, .1, .8)
        for p, q in zip(before, after):
            self.assertTrue((p[:201] == q[:201]).all())
            self.assertFalse((p[201:] == q[201:]).all())

    def test_it_finds_luck_that_is_there(self):
        m, x = world()
        Q.START['toy'] = 2004
        try:
            s = [m[c].to_numpy() for c in ('a', 'b')]
            parts, whole = ratings(*s, x, m.season.to_numpy(), .06, 1.), ratings(*s, m.f, m.season.to_numpy(), .06, 1.)
            P, _, W = Q.walk('toy', m, 2010, parts, False)
            P0, _, _ = Q.walk('toy', m, 2010, whole, True)
        finally:
            del Q.START['toy']
        ev = (m.year >= 2004).to_numpy()
        y = m.won.to_numpy()[ev]
        self.assertLess(loss(P[ev], y).mean(), loss(P0[ev], y).mean() - .005)
        self.assertGreater(W[2009][0], 3 * max(W[2009][1], .05))                 # runs off the bat believed, wickets not

    def test_runs_still_to_come(self):
        g = np.random.default_rng(1)
        n = 40000
        d = pd.DataFrame(dict(over=g.integers(0, 20, n), wkts=g.integers(0, 10, n), isleg=True, total=g.choice([0, 1, 4], n, p=[.4, .45, .15]), isout=g.random(n) < .05))
        t = Expect(d, 120).table
        self.assertEqual(t[0].tolist(), [0] * 11)
        self.assertTrue((t[:, 10] == 0).all())
        self.assertTrue((np.diff(t[:, 0]) > 0).all() and t[60, 0] > t[60, 6] > t[60, 8] > t[60, 9])
        self.assertAlmostEqual(t[120, 0], 120 * 1.05, delta=4)                    # hardly ever all out: balls times runs a ball


class WrittenUp(unittest.TestCase):
    def test_every_format_failed_and_the_readme_says_so(self):
        text = (HERE.parent / 'README.md').read_text(encoding='utf-8')
        self.assertEqual(list(CHECK['formats']), ['TEST', 'ODI', 'T20I', 'IPL', 'LEAGUES'])
        self.assertFalse((HERE.parent / 'deserved').exists())
        for v in CHECK['formats'].values():
            self.assertEqual(v['passed'], all(v['rules']))
            self.assertFalse(v['passed'])
            self.assertIn(' | '.join(f"{v['loss'][k]:.3f}" for k in ('deserved', 'margin', 'elo', 'record')), text)


if __name__ == '__main__':
    unittest.main()
