"""The Rivalry Engine's method on made-up cricket: it must find a pair effect that is there, and none that isn't."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import rivalry_model as R                                                                      # noqa: E402

S = dict(bat=8, bowl=20, memory=1000, family=100, side=100, pair=20)


def world(spread, table=0., seed=1, men=120, years=6):
    """men batters and men bowlers; every pair meets now and then. spread: how widely pairs truly differ."""
    g = np.random.default_rng(seed)
    n = 2 * men
    hand, kind = np.r_[g.integers(1, 3, men), np.zeros(men)].astype('int8'), np.r_[np.zeros(men), g.integers(1, 6, men)].astype('int8')
    u, v, h = g.normal(0, .3, n), g.normal(0, .2, n), g.normal(0, spread, (men, men))
    def meet(size, m0):
        i, j = g.integers(0, men, size), g.integers(0, men, size)
        e = g.uniform(.2, 1.5, size)
        turn = table * np.where((hand[i] == 1) == (kind[j + men] <= 2), 1, -1)
        return dict(i=i, j=j + men, m=m0 + g.integers(0, size // 40, size), n=(e * 60).astype(int), e=e, o=g.poisson(e * np.exp(u[i] + v[j + men] + h[i, j] + turn)).astype(float))
    past = meet(40000, 0)
    past['age'] = g.uniform(.5, years, 40000)
    return past, meet(20000, 10**6), hand, kind


def run(**k):
    past, now, hand, kind = world(**k)
    return dict(now, **R.forecast(past, now, S, hand, kind)), hand


class Method(unittest.TestCase):
    def test_two_men_beat_one_and_no_pair_effect_is_invented(self):
        x, _ = run(spread=0.)
        for alone in ('batter', 'bowler'):
            self.assertGreater(R.lead(x, alone, 'both')['low'], 0)
        self.assertLess(R.lead(x, 'both', 'pair')['low'], 0)
        self.assertLess(R.lead(x, 'both', 'kind')['low'], 0)

    def test_a_real_pair_effect_is_found(self):
        x, _ = run(spread=.4)
        self.assertGreater(R.lead(x, 'kind', 'pair')['low'], 0)

    def test_a_real_kind_effect_is_found(self):
        x, _ = run(spread=0., table=.15)
        self.assertGreater(R.lead(x, 'both', 'kind')['low'], 0)

    def test_every_forecast_gets_the_same_total(self):
        x, _ = run(spread=0.)
        for k in R.STEPS:
            self.assertAlmostEqual(x[k].sum() / x['o'].sum(), 1, 6)

    def test_ranges_hold_what_they_say(self):
        g = np.random.default_rng(3)
        mu, v = g.uniform(.5, 30, 20000), np.full(20000, .05)
        for scatter in (1.0, 2.5):
            shape = 1 / (v * scatter + (scatter - 1) / mu)
            o = g.poisson(mu * g.gamma(shape, 1 / shape))
            self.assertAlmostEqual(R.inside(np.stack([mu, o, mu, v], 1), 'runs', scatter, 1.), .8, 1)
            self.assertLess(R.inside(np.stack([mu, o, mu, v], 1), 'runs', scatter, .5), .78)

    def test_kinds_and_hands(self):
        hand, kind = R.men(['nobody'])
        self.assertEqual((hand[0], kind[0]), (0, 0))


class Page(unittest.TestCase):
    def test_sums_and_words(self):
        r = subprocess.run(['node', str(Path(__file__).with_name('test_rivalry.js'))], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])

    def test_nothing_the_test_failed_is_used(self):
        check = json.loads((R.DEST / 'check.json').read_text(encoding='utf-8'))
        for f in R.FMT:
            d = json.loads((R.DEST / f'{f}.json').read_text(encoding='utf-8'))
            for k, what in enumerate(R.WHAT):
                ok = check[f'{f} {what}']['passed']
                if not ok['kind']:
                    self.assertFalse(any(map(any, d['table'][what])))
                    self.assertFalse(any(m[p] and (m[p][4 * k + 2] or m[p][4 * k + 3]) for m in d['men'] for p in (7, 8)))
                if not ok['both']:
                    self.assertFalse(any(m[8] and m[8][4 * k] for m in d['men']))


if __name__ == '__main__':
    unittest.main()
