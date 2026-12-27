"""Tests for Myth Lab: python -m unittest discover -s scripts -p test_myths.py"""
from importlib.util import find_spec
import unittest

import numpy as np
import pandas as pd

import myths


class Toy:
    """A court over made-up Tests where every batter is the same, days are easy or hard, and nothing else is going on."""
    fmt, cost = 'TEST', 25.

    def __init__(self, seed=1, matches=700, follow=1.):
        r = np.random.default_rng(seed)
        rows = []
        for m in range(matches):
            day = np.exp(r.normal(0, .25))
            for inn in range(3):
                hard = .02 * day * np.exp(r.normal(0, .2))
                bat, faced, score, came, down, last, n, ro, dots, spell = [0, 1], [0, 0], [0, 0], [0, 0], 0, None, 0, False, 0, r.permutation(6)
                k = 0
                u, runs = r.random(1100), r.choice([0, 0, 0, 0, 0, 1, 1, 2, 4, 6], 1100)
                while down < 10 and n < 1080:
                    chance = hard * (follow if last is not None and n - last <= 12 and came[k] <= last else 1)
                    out, x = u[n] < chance, runs[n]
                    x = 0 if out else x
                    rows.append((m, m * 5 + inn, inn, n // 6, n, down, bat[k], (n // 6) % 2 + 2 * (n // 60 % 3), faced[k], score[k], x, out, 9999 if last is None else n - last,
                                 last is not None and came[k] <= last, dots, spell[0]))
                    dots = 0 if out or x else dots + 1
                    faced[k] += 1
                    score[k] += x
                    if out:
                        down += 1
                        last = n
                        bat[k], faced[k], score[k], came[k] = down + 1, 0, 0, n + 1
                    k ^= (x == 1) ^ (n % 6 == 5)
                    n += 1
        c = 'match innings inn over n down bat_code bowl_code bf score runs wkt since there dots _'.split()
        d = pd.DataFrame(rows, columns=c)
        d['p_full'], d['x_full'] = d.wkt.mean(), d.runs.mean()
        for k in ('who', 'any', 'sit'):
            d[f'p_{k}'], d[f'x_{k}'] = d.p_full, d.x_full
        d['wide'] = d.nb = d['nb'] = d.ro = d['ro'] = False
        d['extras'] = d['byes'] = 0
        d['live'], d['pace'] = True, True
        d['wkt'] = d.wkt.astype(int)
        d['kind'] = np.where(d.wkt == 1, 'bowled', '')
        d['tot'], d['year'], d['comp'], d['pos'], d['mid'] = d.groupby('innings').runs.cumsum() - d.runs, 2010, 'Test', d.bat_code + 1, d.match
        d['kw'], d['kr'] = myths.conditions(d, (15, .5), (800, .5))
        self.d = d

    p, y, part = myths.Court.p, myths.Court.y, 'look'

    def card(self, name):
        """The stand for each wicket, as on a scorecard."""
        d = self.d
        t = d.groupby(['match', 'inn', 'down']).runs.sum().reset_index()
        return t.assign(mid=t.match, wkt=t.down + 1, half='look')


class NothingGoingOn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.toy = Toy()

    def nothing(self, r, most):
        self.assertLess(abs(r['est']), 3.3 * r['se'], r)
        self.assertLess(r['se'], most)

    def test_a_partner_does_not_follow(self):
        self.nothing(myths.after_wicket(self.toy, who='set', set=30), 8)

    def test_comparing_inside_an_innings_would_be_fooled(self):
        d = self.toy.d
        on, off = d.over.between(80, 89).to_numpy(), d.over.between(65, 79).to_numpy()
        e, se = myths.ratio(d.wkt, d.p_full, on, off, d.innings, d.match)
        self.assertGreater(e, 1.15)                            # the trap this page fell into on its look part: nothing is going on here
        self.nothing(myths.balls(self.toy, on='80 <= over < 90', off='65 <= over < 80'), 9)

    def test_sequences(self):
        self.nothing(myths.after_wicket(self.toy, who='both'), 5)
        self.nothing(myths.dots(self.toy, run=6), 6)
        self.nothing(myths.after_six(self.toy), 8)
        self.nothing(myths.maiden(self.toy, most=0), 9)
        self.nothing(myths.change(self.toy), 6)

    def test_overs_and_milestones(self):
        for on, off in (('80 <= over < 90', '65 <= over < 80'), ('bf < 10', 'bf >= 30'), ('50 <= score < 58', '36 <= score < 48')):
            self.nothing(myths.balls(self.toy, on=on, off=off), 25)
        self.nothing(myths.spell(self.toy, tired=4), 12)

    @unittest.skipUnless(find_spec('sklearn'), 'scikit-learn is not installed')
    def test_what_a_set_batters_wicket_leads_to(self):
        self.nothing(myths.set_wicket(self.toy, set=60, new=10), 8)

    def test_what_a_slow_start_or_a_wicket_leads_to(self):
        self.nothing(myths.catch_up(self.toy, start=30, last=60), 3)
        self.nothing(myths.hot_bowler(self.toy), 7)
        self.nothing(myths.bad_over(self.toy, bad=9, good=3), 4)
        self.nothing(myths.big_stand(self.toy), 8)

    def test_a_real_effect_is_found_at_its_size(self):
        r = myths.after_wicket(Toy(seed=2, follow=1.5), who='set', set=30)
        self.assertLess(abs(r['est'] - 50), 3.3 * r['se'])
        self.assertGreater(r['est'], 5 * r['se'])


class Estimators(unittest.TestCase):
    def test_gap_and_level_agree_with_plain_means(self):
        r = np.random.default_rng(0)
        m = np.repeat(np.arange(200), 20)
        a = r.random(4000) < .5
        y = r.normal(0, 1, 4000) + .3 * a
        e, se = myths.level(y, a, ~a, m)
        self.assertAlmostEqual(e, y[a].mean() - y[~a].mean(), 6)
        self.assertLess(abs(e - .3), 4 * se)
        self.assertLess(abs(myths.gap(y, a, ~a, m, m)[0] - e), .05)

    def test_margins(self):
        for by, want in (('England won by 208 runs', (208, 'runs')), ('India won by an innings and 50 runs', (50, 'innings')), ('Sri Lanka won by 4 wickets (with 21 balls remaining)', (4, 'wickets')),
                         ('{"runs": 7}', (7, 'runs')), ('{"innings": 1, "runs": 12}', (12, 'innings')), ('{"wickets": 3}', (3, 'wickets'))):
            self.assertEqual(myths.margin({'winner': 'x', 'by': by}), want)


if __name__ == '__main__':
    unittest.main()
