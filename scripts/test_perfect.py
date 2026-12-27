"""Perfect Innings: the solver and the past-only records. python -m unittest discover -s scripts -p test_perfect.py"""
import json
import unittest

import numpy as np
import pandas as pd

from perfect_data import before
from perfect_plan import EASE, RUNS, SHIFT, Plan, easier, partner, tilt
from perfect_test import FROZEN, verdict
from perfect_trade import pool

ENDS, POWER = [-.43, -.27, .61, .31, 1.13, .94], .39


def side(slog=0.):
    """Every ball alike, a little better for a settled batter and worse lower down: 20 overs, 10 wickets, 4 steps."""
    P = np.zeros((20, 10, 4, 6))
    for s in range(4):
        for w in range(10):
            out, six = .05 + .004 * w, .03 + .01 * s - .002 * w + slog
            P[:, w, s] = [.36, .40, .06, .10, six, out] / np.sum([.36, .40, .06, .10, six, out])
    return dict(P=P, extra=.06, runout=.004, balls=120, over=20)


class Solver(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.u = side()
        cls.p = Plan('T20', cls.u, ENDS, POWER, cap=np.full((10, 4), .11))

    def test_tilt_keeps_the_trade(self):
        T = tilt(self.u['P'], ENDS, POWER)
        np.testing.assert_allclose(T.sum(-1), 1, atol=1e-6)
        r, q = T @ RUNS, T[..., 5]
        z = int(np.flatnonzero(SHIFT == 0)[0])
        np.testing.assert_allclose(T[..., z, :], self.u['P'], atol=1e-6)
        for j in (z - 4, z + 7):
            np.testing.assert_allclose(np.log(r[..., j] / r[..., z]), POWER * SHIFT[j], atol=1e-4)
            np.testing.assert_allclose(np.log(q / (1 - q))[..., j] - np.log(q / (1 - q))[..., z], SHIFT[j], atol=1e-6)

    def test_easy_day(self):
        e = easier(self.u, .1)['P']
        self.assertTrue((e @ RUNS > self.u['P'] @ RUNS).all() and (e[..., 5] < self.u['P'][..., 5]).all())
        self.assertEqual(len(EASE), 6)

    def test_first_innings(self):
        best, usual = self.p.first(), self.p.first('usual')
        self.assertTrue((best['V'] >= usual['V'] - 1e-9).all())
        self.assertGreater(best['V'][120, 0, 0, 0], usual['V'][120, 0, 0, 0] + 1)
        self.assertTrue((np.diff(usual['V'][:, :, 2, 2], axis=0) > -.001).all(), 'more balls, more runs')   # where the over ends matters a hair
        self.assertTrue((np.diff(usual['V'][1:, :, 2, 2], axis=1) < 0).all(), 'more wickets down, fewer runs')
        self.assertTrue((usual['price'][:110, :, 2, 2] > 0).all())
        one = usual['V'][1, 0, 0, 0]                                  # a last ball is worth its runs, extras, and nothing for the wicket
        self.assertAlmostEqual(one, self.u['P'][19, 0, 0] @ RUNS + .06, places=6)

    def test_simulation_agrees(self):
        rng, u, V = np.random.default_rng(3), self.u, self.p.first('usual')['V']
        steps, up = 4000, 1 / np.array([3, 7, 10, np.inf])
        w, a, b, runs = np.zeros(steps, int), np.zeros(steps, int), np.zeros(steps, int), np.zeros(steps)
        for t in range(120):
            on = w < 10
            P = u['P'][t // 6, np.minimum(w, 9), a]
            k = np.minimum((rng.random((steps, 1)) > P.cumsum(1)).sum(1), 5)
            ro = rng.random(steps) < u['runout']
            runs += on * (RUNS[k] + u['extra'])
            grown = np.minimum(a + (rng.random(steps) < up[a]), 3)
            out = (k == 5) | ro
            na, nb = np.where(k == 1, b, grown), np.where(k == 1, grown, b)
            na, nb = np.where(out, 0, na), np.where(out, b, nb)
            if t % 6 == 5:
                na, nb = nb, na
            a, b, w = na, nb, w + out * on
        self.assertLess(abs(runs.mean() - V[120, 0, 0, 0]), 4 * runs.std() / steps**.5 + .5)

    def test_chase(self):
        best, usual = self.p.chase(60, balls=30), self.p.chase(60, 'usual', balls=30)
        V = usual['V']
        self.assertTrue((best['V'] >= V - .004).all())
        self.assertTrue((np.diff(V, axis=-1) <= 1e-6).all(), 'more needed, less chance')
        self.assertTrue((V[..., 0] == 1).all() and (V[0, ..., 1:] == 0).all())
        self.assertGreater(V[30, 0, 2, 30], V[30, 8, 2, 30])
        self.assertAlmostEqual(float(V[1, 0, 2, 6]), self.u['P'][19, 0, 2, 4], delta=.02)


class Records(unittest.TestCase):
    def test_only_earlier_matches(self):
        key, m, x = np.array([1, 1, 2, 1, 2, 1]), np.array([0, 0, 0, 1, 1, 2]), np.array([1., 2, 5, 10, 7, 100])
        np.testing.assert_allclose(before(key, m, x), [0, 0, 0, 3, 5, 13])

    def test_partner(self):
        d = pd.DataFrame({'i': [0, 0, 0, 0, 1], 'faced': [1, 1, 0, 1, 1]})
        self.assertEqual(partner(d, {'s': np.array([1, 1, 2, 2, 2]), 'o': np.array([2, 2, 1, 1, 1])}).tolist(), [0, 0, 2, 2, 0])


class Rule(unittest.TestCase):
    def test_pool(self):
        row = lambda p, s, where='overs 1-6': dict(why='target', where=where, power=p, se=s, strong=9, ends=[p] * 6)
        x = pool([row(.4, .1), row(.4, .1), row(9., .01, 'overs 7-16 all')], ['target'])
        self.assertEqual((x['power'], x['n']), (.4, 2))
        self.assertAlmostEqual(x['se'], .071, places=3)
        self.assertIsNone(pool([], ['target'])['power'])

    def test_one_failure_is_enough(self):
        good, bad = dict(low=.1), dict(low=-.1)
        r = dict(trade=dict(clean=dict(power=.4, se=.05)), curve_runs=good, curve_wickets=good, plan=good, tail=good, total=good, winner=good)
        self.assertTrue(verdict(r)['chases'] and verdict(r)['first_innings'])
        self.assertFalse(verdict(dict(r, curve_wickets=bad))['chases'])
        self.assertFalse(verdict(dict(r, tail=bad))['first_innings'])
        self.assertTrue(verdict(dict(r, tail=bad))['chases'])

    def test_frozen(self):
        x = json.loads(FROZEN.read_text(encoding='utf-8'))
        self.assertEqual((x['power'], len(x['ends']), len(x['ks'])), (.391, 6, 4))


if __name__ == '__main__':
    unittest.main()
