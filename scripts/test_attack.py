"""Checks The Bowling Plan's sums on made-up sides: python -m unittest discover -s scripts -p test_attack.py"""
import unittest

import numpy as np

from attack_model import apart, newton, pulled
from attack_plan import best, share
from attack_test import called, centre, draws, slope

ORDER = np.array([0, 1] * 4 + [2, 3] * 4 + [4, 2 + 3] * 2)           # 20 overs, six men


def costs(seed=0, men=6):
    return np.random.default_rng(seed).normal(0, .5, (men, 20))


def legal(o, most=4):
    return np.bincount(o).max() <= most and (o[1:] != o[:-1]).all()


class Plans(unittest.TestCase):
    def test_best_order_keeps_every_mans_overs(self):
        x = np.arange(20)
        for s in range(20):
            C = costs(s)
            o = best(C, ORDER)
            self.assertTrue(legal(o))
            self.assertEqual(np.bincount(o, minlength=6).tolist(), np.bincount(ORDER, minlength=6).tolist())
            self.assertLess(C[o, x].sum(), C[ORDER, x].sum())
            self.assertGreater(C[best(C, ORDER, -1), x].sum(), C[ORDER, x].sum())

    def test_free_shares_do_better_still_and_stay_legal(self):
        x, gain = np.arange(20), []
        for s in range(20):
            C = costs(s)
            o = share(C, ORDER)
            self.assertTrue(legal(o))
            gain.append(C[best(C, ORDER), x].sum() - C[o, x].sum())
        self.assertGreater(np.mean(gain), 0)

    def test_nothing_to_gain_when_overs_are_alike(self):
        C = np.repeat(np.arange(6.)[:, None], 20, 1)
        self.assertEqual(best(C, ORDER).tolist(), ORDER.tolist())


class Sums(unittest.TestCase):
    def test_a_man_with_no_balls_is_average_and_one_with_many_is_himself(self):
        S = np.full((3, 3), .8 * .01) + .2 * .01 * np.eye(3)
        E = np.array([[0, 0, 0], [9000., 9000, 9000]])
        A, _, _ = pulled(E * 1.1, E, S)
        self.assertAlmostEqual(np.abs(A[0]).max(), 0)
        self.assertTrue(np.allclose(A[1], np.log(1.1), atol=.005))

    def test_pace_and_spin_numbers_cancel(self):
        A, _, _ = pulled(np.array([[300., 200.]]), np.array([[250., 250.]]), apart(.1))
        self.assertGreater(A[0, 0], .01)
        self.assertAlmostEqual(A[0].sum(), 0, places=2)

    def test_rates_are_recovered(self):
        r = np.random.default_rng(1)
        X = np.column_stack([np.ones(60000), r.integers(0, 2, 60000)]).astype('float32')
        b = newton(X, r.poisson(np.exp(.2 + .3 * X[:, 1])).astype('float32'), np.ones(60000, 'float32'), np.zeros(60000, 'float32'))
        self.assertTrue(np.allclose(b, [.2, .3], atol=.03))

    def test_slope_finds_what_was_planted(self):
        r = np.random.default_rng(2)
        m = np.repeat(np.arange(2000), 20)
        x = centre(r.normal(0, 1, 40000), m)
        s, lo, hi = slope(centre(.5 * x + r.normal(0, 3, 40000), m), x, draws(m, 400))
        self.assertTrue(lo < .5 < hi and hi - lo < .2 and lo > 0)


class Toss(unittest.TestCase):
    def test_only_men_named_and_first_innings_that_ran_their_course(self):
        B = dict(i=np.repeat([0, 1, 2], 6), usual=np.tile([[1.5, 1, .5]], (18, 1)), C=np.tile(np.arange(20.), (18, 1)))
        Z = dict(i=np.array([0, 1, 2]), done=np.array([True, True, False]), tot=np.array([150, 140, 60]))
        H = called(B, Z)
        self.assertEqual(H['tot'].tolist(), [150])
        self.assertAlmostEqual(H['real'][0], 190)                    # one man an over, costs 0 to 19
        self.assertAlmostEqual(H['own'][0], 190)


if __name__ == '__main__':
    unittest.main()
