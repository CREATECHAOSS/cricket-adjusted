"""Checks The Auction Brain's sums on made-up signings: python -m unittest discover -s scripts -p test_auction.py"""
import unittest

import numpy as np
import pandas as pd

from auction_data import rate, iv_ipl
from auction_model import forecast, walk
from auction_test import both, gain, redraw
from auction_why import fifths

NUM = 'rb2 rw2 rb5 rw5 nb2 nw2 nb5 nw5 bf1 bb1 bf1o bb1o bfs bbs ibf1 ibb1 ibf2 ibb2 ever worth1 worth2 worth3 in1 in2 abroad idle first'.split()


def signings(n=600, seed=0):
    r = np.random.default_rng(seed)
    t = pd.DataFrame({c: r.random(n) for c in NUM})
    t['season'], t['cid'], t['new'], t['seen'], t['age'] = 2010 + np.arange(n) % 6, np.arange(n) % 200, 1, 1, 27.
    t['pct'], t['kept'] = r.random(n) * .2, 0
    t['bf'], t['bb'] = 200 * t.bf1, 200 * t.bb1
    t['worth'], t['played'] = 60 * t.rb5 * t.bf1 + r.normal(0, 5, n), 1
    return t


class Forecasts(unittest.TestCase):
    def test_only_earlier_seasons_are_used(self):
        t = signings()
        a = walk(t, 2013, 2013, ('brain', 'price', 'last'))
        u = t.copy()
        u.loc[u.season >= 2013, ['worth', 'bf', 'bb', 'played']] = 999.          # what happened that year and later
        b = walk(u, 2013, 2013, ('brain', 'price', 'last'))
        for h in ('f_brain', 'f_price', 'f_last'):
            np.testing.assert_allclose(a[h], b[h])

    def test_brain_never_sees_the_price_or_who_was_kept(self):
        t = signings()
        u = t.assign(pct=t.pct.to_numpy()[::-1], kept=1)
        f = lambda v: forecast(v[v.season < 2014], v[v.season == 2014], 'brain')
        np.testing.assert_allclose(f(t), f(u))

    def test_brain_finds_what_is_there(self):
        q = walk(signings(), 2013, 2015, ('brain', 'price'))
        self.assertGreater(np.corrcoef(q.f_brain, q.worth)[0, 1], .8)
        self.assertGreater(gain(q.worth.to_numpy(), q.f_brain, q.f_price, redraw(q.cid, 300))[1], 0)


class Scores(unittest.TestCase):
    def test_same_forecast_gains_nothing_and_a_perfect_one_everything(self):
        y, D = np.random.default_rng(0).normal(size=200), redraw(np.arange(200), 300)
        self.assertEqual(gain(y, y * 0, y * 0, D), (0, 0, 0))
        self.assertEqual(gain(y, y, y * 0, D), (1, 1, 1))

    def test_a_mans_signings_are_drawn_together(self):
        k, W = redraw(np.array(['a', 'b', 'a']), 50)
        self.assertEqual(k.tolist(), [0, 1, 0])
        self.assertTrue((W.sum(1) == 2).all())

    def test_weights_find_the_mix(self):
        r = np.random.default_rng(0)
        a, b, s = r.normal(size=900), r.normal(size=900), np.arange(900) % 3
        w = both(.7 * a + .2 * b + 5 * s + r.normal(0, .1, 900), [a, b], redraw(np.arange(900), 300), s)
        self.assertAlmostEqual(w[0][0], .7, 1)
        self.assertAlmostEqual(w[1][0], .2, 1)

    def test_fifths_are_even(self):
        self.assertEqual(fifths(signings(), 'pct').n.tolist(), [120] * 5)


class Ratings(unittest.TestCase):
    def test_later_balls_change_nothing_and_the_better_man_is_rated_higher(self):
        r, n = np.random.default_rng(0), 24000
        iv_ipl(['IPL'])
        a = dict(over=np.arange(n) // 6 % 20, down=np.zeros(n, int), inn=np.zeros(n, int), fell=(r.random(n) < .05) * 1., bat=r.integers(0, 4, n), bowl=r.integers(4, 8, n),
                 comp=np.zeros(n, int), day=np.sort(r.integers(5000, 6000, n)), year=np.full(n, 2015))
        a['tot'] = r.poisson(1.2 + .5 * (a['bat'] == 0) - .5 * (a['bowl'] == 4)) * 1.
        b, w, nb, _ = rate(a, 5800, 8, 1)
        self.assertEqual(b[:4].argmax(), 0)
        self.assertEqual(w[4:].argmax(), 0)
        later = dict(a, tot=np.where(a['day'] >= 5800, 6., a['tot']))
        np.testing.assert_allclose(rate(later, 5800, 8, 1)[0], b)


if __name__ == '__main__':
    unittest.main()
