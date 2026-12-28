"""Checks The Long Game: python -m unittest discover -s scripts -p test_long_game.py"""
import base64
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import long_game as L  # noqa: E402
import long_model as Q  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / 'data' / 'long-game'
read = lambda f: json.loads((DATA / f'{f}.json').read_text(encoding='utf-8'))
INDEX, CHECK = read('index'), read('check')
YEARS = {y: read(y) for y in sorted({t[1][:4] for t in INDEX['tests']})}


class WorkingBackwards(unittest.TestCase):
    """A made-up game: three runs an over and a wicket every ten, whatever the position, and nobody declares."""
    @classmethod
    def setUpClass(cls):
        cls.keep, Q.LAST = Q.LAST, 130
        flat = lambda f, v: {p: np.r_[np.log(v), np.zeros(f(p, 0, 0, 1).shape[-1] - 1)] for p in range(4)}
        never = {p: np.r_[-15, np.zeros(Q.calls(p, 0, 0, 1).shape[-1] - 1)] for p in range(3)}
        cls.V = Q.backwards(SimpleNamespace(wk=flat(Q.features, .1), rn=flat(Q.features, 3.), dec=never, enforce=0.), 0.)

    @classmethod
    def tearDownClass(cls):
        Q.LAST = cls.keep

    def at(self, p, T, w, lead, edge=1):
        return self.V[p][T, edge, w, np.argmin(np.abs(Q.G - lead))]

    def test_odds_are_odds(self):
        for V in self.V:
            self.assertTrue((V > -1e-4).all() and (V.sum(-1) < 1 + 1e-4).all())

    def test_no_time_is_a_draw(self):
        self.assertEqual(self.at(3, 0, 3, -100).tolist(), [0, 1])

    def test_a_chase(self):
        self.assertGreater(self.at(3, 120, 0, -40)[0], .97)                     # 40 with ten wickets and all day
        self.assertGreater(self.at(3, 20, 0, -400)[1], .97)                     # 400 in 20 overs, none down: a draw
        win = [self.at(3, 100, 2, -x)[0] for x in (40, 120, 200, 280, 360)]
        self.assertEqual(win, sorted(win, reverse=True))
        down = [self.at(3, 100, w, -160)[0] for w in range(10)]
        self.assertEqual(down, sorted(down, reverse=True))

    def test_an_innings_defeat(self):
        self.assertLess(self.at(2, 120, 9, -400)[0], .001)
        self.assertGreater(1 - self.at(2, 120, 9, -400).sum(), .97)

    def test_the_better_side_does_better(self):
        self.assertGreater(self.at(0, 129, 0, 0, 2)[0], self.at(0, 129, 0, 0, 0)[0])


class Judging(unittest.TestCase):
    def sample(self, twist):
        r = np.random.default_rng(4)
        x = r.normal(0, 1.5, 4000)
        p = 1 / (1 + np.exp(-x))
        return 1 / (1 + np.exp(-twist * x)), (r.random(4000) < p) * 1.

    def test_honest_odds_pass_and_boastful_ones_do_not(self):
        p, y = self.sample(1.)
        s = L.slope(p, y, np.arange(4000), n=200)
        self.assertTrue(s['slope'][1] <= 1 <= s['slope'][2] and s['gap'][1] <= 0 <= s['gap'][2])
        p, y = self.sample(2.)
        self.assertLess(L.slope(p, y, np.arange(4000), n=200)['slope'][2], .7)

    def test_a_test_counts_once_in_the_lookup(self):
        # one long drawn Test and three short ones won by the side batting: the share is 3 in 4, not swamped by the long one's overs
        f = pd.DataFrame([(m, '2001-01-01', 0, 0, i, 10, 0, e) for m, n, e in (('a', 80, 1), ('b', 10, 0), ('c', 10, 0), ('d', 10, 0)) for i in range(n)], columns='mid date inn side t lead wkts end'.split())
        P = L.lookup(f, f.iloc[:1], [['inn']], k=0.)
        self.assertAlmostEqual(P[0, 0], .75)


class Published(unittest.TestCase):
    def test_it_passed_by_its_own_rules(self):
        c = CHECK['final']
        self.assertTrue(c['passed'] and all(c['rules'].values()))
        self.assertTrue(all(v[1] > 0 for v in c['ahead'].values()) and c['draws'][1] > 0)
        for v in c['calibration'].values():
            self.assertTrue(v['slope'][1] <= 1 <= v['slope'][2] and v['gap'][1] <= 0 <= v['gap'][2] and abs(v['gap'][0]) <= 5)

    def test_the_new_end_of_a_chase_earned_its_place(self):
        c = CHECK['chase']['final']
        self.assertTrue(c['passed'] and all(c['rules'].values()))
        self.assertEqual(c['new'], CHECK['before_clock']['final']['loss']['model'])
        self.assertTrue(c['new'] <= c['old'] and c['100']['ahead'][1] > 0 and c['50']['ahead'][0] > 0)

    def test_one_clock_earned_its_place(self):
        c = read('clock')['final']
        self.assertTrue(c['passed'] and all(c['rules'].values()))
        self.assertAlmostEqual(c['long']['new'], CHECK['final']['loss']['model'], places=4)
        self.assertEqual(c['long']['old'], CHECK['before_clock']['final']['loss']['model'])
        self.assertTrue(c['long']['ahead'][0] >= 0 and c['declared']['ahead']['captain'][0] >= 0 and c['declared']['ahead'][c['declared']['worse']][1] > 0)

    def test_the_last_steps_of_the_odds(self):
        import one_clock as K
        P = np.array([[.5, .3, .2], [.5, .3, .2]])
        s = pd.DataFrame(dict(t=[0, 5000], side=1, said=np.nan, gone=0.))
        pre = np.array([[.3, .3, .4]] * 2)
        np.testing.assert_allclose(K.start(np.log([100., 100.]), P, s, P, pre), [pre[0], P[1]], atol=1e-6)            # The Ledger's word at the first ball, gone at the end
        np.testing.assert_allclose(K.start(np.log([100., 100.]), P, s, P, pre * np.nan), P, atol=1e-6)
        np.testing.assert_allclose(K.bend(np.array([1., 1., 1.]), P, s), P)                                          # nobody declared: nothing to put right

    def test_every_test_adds_up(self):
        n = 0
        for t in INDEX['tests']:
            d = YEARS[t[1][:4]][t[0]]
            b = np.frombuffer(base64.b64decode(d['odds']), 'u1').reshape(-1, 4)
            self.assertEqual(len(b), sum(i[1] for i in d['inns']))
            self.assertLessEqual(int((b[:, 0].astype(int) + b[:, 1]).max()), 251)
            at, made = 0, [0, 0]
            for side, overs, runs, wkts, _ in d['inns']:
                self.assertEqual((int(b[at:at + overs, 2].sum()), int(b[at:at + overs, 3].sum())), (runs, wkts))
                at, made[side] = at + overs, made[side] + runs
            if t[6] != 1:
                self.assertGreater(made[t[6] // 2], made[1 - t[6] // 2], t)
            self.assertEqual(t[5] == 'Drawn', t[6] == 1)
            n += 1
        self.assertEqual(n, sum(len(y) for y in YEARS.values()))

    def test_the_lists(self):
        tests = {t[0]: t for t in INDEX['tests']}
        low = [r[2] for r in INDEX['back']]
        self.assertEqual(low, sorted(low))
        for i, over, p in INDEX['back']:
            t = tests[i]
            b = np.frombuffer(base64.b64decode(YEARS[t[1][:4]][i]['odds']), 'u1').reshape(-1, 4)[over]
            self.assertNotEqual(t[6], 1)
            self.assertAlmostEqual((b[0] if t[6] == 0 else 250 - int(b[0]) - b[1]) / 250, p, delta=.009)
        self.assertTrue(all(tests[r[0]][6] == 1 for r in INDEX['drawn']))
        for i, who, side, u in [r[:4] for r in INDEX['swings']]:
            self.assertIn([who, side, u], [s[:3] for s in YEARS[tests[i][1][:4]][i]['stars']])

    def test_any_position(self):
        d = read('table')
        b = np.frombuffer(base64.b64decode(d['odds']), 'u1').reshape(4, len(d['lead']), 10, len(d['left']), 2) / 250
        self.assertTrue((b.sum(-1) <= 1.005).all())
        L0, W, T = (lambda x: d['lead'].index(x)), (lambda x: x), (lambda x: d['left'].index(x))
        chase = [b[3, L0(-x), 3, T(90), 0] for x in (50, 150, 250, 350, 450)]
        self.assertEqual(chase, sorted(chase, reverse=True))
        self.assertGreater(b[3, L0(-400), 0, T(30), 1], .9)
        self.assertGreater(b[2, L0(300), 5, T(210), 0], .75)
        few = [b[3, L0(1 - n), 9, T(90), 0] for n in (2, 6, 11, 20, 40, 70, 100)]                     # the last pair
        self.assertEqual(few, sorted(few, reverse=True))
        self.assertTrue(.7 < few[0] < .95 and few[3] < .35, few)
        start = b[0, L0(0), 0, T(450)]                                            # before a ball: near what level sides really do
        self.assertTrue(.3 < start[0] < .6 and .05 < start[1] < .25, start)

    def test_the_page(self):
        page = (DATA.parent.parent / 'long-game' / 'index.html').read_text(encoding='utf-8')
        self.assertNotIn('{{LG_', page)
        self.assertIn(f'every over of {len(INDEX["tests"])} Tests', page)
        self.assertIn(f'{INDEX["fell"][0]} sides fell to 5% or lower and {INDEX["fell"][1]} of them won', page)
        self.assertIn(f'>{CHECK["final"]["loss"]["model"]:.3f}<', page)
        miss = CHECK['build']['calibration']['first late']                        # the failure is on the page too
        self.assertIn(f'won {miss["was"]}% of the later positions and it had said {miss["said"]}%', page)
        now = CHECK['chase']['final']['100']                                       # and so is the change
        self.assertIn(f'an error of {now["new"]:.2f}, down from {now["old"]:.2f}', page)
        for y in YEARS:
            self.assertIn(f'"{y}":"../data/long-game/{y}.json?v=', page)


if __name__ == '__main__':
    unittest.main()
