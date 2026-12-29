"""Checks Without Him: python -m unittest discover -s scripts -p test_without.py"""
import json
from pathlib import Path
from types import SimpleNamespace
import unittest

import numpy as np
import pandas as pd

import without as O

ROOT = Path(__file__).resolve().parent.parent
D = json.loads((ROOT / 'data/without/check.json').read_text(encoding='utf-8'))


def made_up(drop, n=6000, seed=3):
    """Matches of six level sides, where a side with men missing really loses `drop` of what is promised."""
    r = np.random.default_rng(seed)
    lost = r.choice([0, .1, .2], (n, 2))
    p = 1 / (1 + np.exp(4 * drop * (lost[:, 0] - lost[:, 1])))
    a = r.integers(0, 6, n)
    b = (a + r.integers(1, 6, n)) % 6
    m = pd.DataFrame(dict(t0=a.astype(str), t1=b.astype(str), res=(r.random(n) < p) * 1., comp='ODI', year=1976 + np.arange(n) * 50 // n, country='x'))
    return SimpleNamespace(m=m, M=n, fmt='ODI', order=np.arange(n)), lost, (lost > 0).astype(int)


class Without(unittest.TestCase):
    def test_verdicts_follow_the_rule(self):
        for look in ('practice', 'final'):
            for f, r in D[look].items():
                a, d = r['ahead'], r['drop']
                self.assertEqual(r['passed'], a['same'][1] > 0 and a['elo'][0] > 0 and 0 < d[1] <= 1 <= d[2], f)

    def test_nothing_passed_so_nothing_is_published(self):
        self.assertFalse(any(r['passed'] for r in D['final'].values()))
        self.assertFalse((ROOT / 'without').exists())
        self.assertEqual([f.name for f in (ROOT / 'data/without').iterdir()], ['check.json'])

    def test_a_real_drop_is_found_and_an_empty_one_is_not(self):
        T, lost, n = made_up(1)
        r = O.mark(T, lost, n, np.ones(T.M, bool), reps=400)
        self.assertTrue(r['passed'])
        T, lost, n = made_up(0)
        r = O.mark(T, lost, n, np.ones(T.M, bool), reps=400)
        self.assertFalse(r['passed'])
        self.assertLess(r['drop'][2], .5)


if __name__ == '__main__':
    unittest.main()
