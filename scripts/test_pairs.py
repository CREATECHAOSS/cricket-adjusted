"""Tests for Better Together: python -m unittest discover -s scripts -p test_pairs.py"""
import unittest

import numpy as np
import pandas as pd

import pairs


def toy(seed, own=.1, partner=.05, pair=0., teams=4, matches=130):
    """Made-up stands. Every man bats a little better or worse than his record says, does something for his partner, and is in form for a while."""
    r = np.random.default_rng(seed)
    rows = []
    for team in range(teams):
        A, B, P = r.normal(0, own, 40), r.normal(0, partner, 40), r.normal(0, pair, (40, 40))
        P = np.triu(P) + np.triu(P, 1).T
        form = np.cumsum(r.normal(0, .03, (matches // 10 + 1, 40)), 0)
        for m in range(matches):
            lo = m * 25 // matches
            men = np.r_[lo:lo + 11]
            day = f'{2005 + m // 12}-{m % 12 + 1:02d}-10'
            i, j = 0, 1
            for w in range(9):
                n = r.geometric(1 / 25, 2)
                for x, y, k in ((men[i], men[j], n[0]), (men[j], men[i], n[1])):
                    s = k * (A[x] + B[y] + P[x, y] + form[m // 10, x]) + r.normal(0, 1.5 * np.sqrt(k))
                    rows.append((f'{team}-{m}', 'X', str(team), f'{team}.{x}', f'{team}.{y}', w, day, 'here' if m % 2 else 'away', 'look' if r.random() < .5 else 'confirm', k, s))
                i, j = (j, w + 2) if r.random() < .5 else (i, w + 2)
                if j > 10:
                    break
    x = pd.DataFrame(rows, columns='mid comp team a b down date country half n value'.split())
    x['half'] = x.mid.map(x.groupby('mid').half.first())
    return x


class Spread(unittest.TestCase):
    def test_nothing_comes_out_as_nothing_and_a_real_spread_at_its_size(self):
        for pair in (0., .15):
            z, got = [], []
            for seed in range(6):
                T = pairs.table(toy(seed, pair=pair), ('value',)).sum(0)
                e, se = pairs.spread(T, 1, 'pair')
                z.append((e - pair ** 2) / se)
                got.append(e)
            self.assertLess(abs(np.mean(z)), 1.3, z)              # six tries: the mean of six z's strays past 1.3 once in 700
            self.assertLess(np.max(np.abs(z)), 4.5, z)
            if pair:
                self.assertGreater(np.mean(got), .5 * pair ** 2)

    def test_what_a_man_does_for_his_partner(self):
        z = []
        for seed in range(6):
            e, se = pairs.spread(pairs.table(toy(seed, partner=.12), ('value',)).sum(0), 1, 'partner')
            z.append((e - .12 ** 2) / se)
        self.assertLess(abs(np.mean(z)), 2., z)

    def test_every_two_parts_are_counted_once(self):
        x = toy(1, teams=1, matches=12)
        T = pairs.table(x, ('value',))
        n = x.n.to_numpy(float)
        same = np.array([(n[(x.mid == m).to_numpy()].sum()) ** 2 for m in x.mid.unique()]).sum()
        self.assertAlmostEqual(T[..., 0].sum(), (n.sum() ** 2 - same) / 2, delta=1)
        self.assertGreater(T[..., 3, :, :, 0].sum(), 0)
        self.assertGreater(T[..., 6, :, :, 0].sum(), 0)


class Famous(unittest.TestCase):
    def test_two_men_with_nothing_special_make_what_they_are_due(self):
        r, rows = np.random.default_rng(3), []
        for m in range(1500):                                     # A and B are both better than their records say, whoever they bat with
            for a, b in ((('A', 'B') if m % 3 else ('A', 'C')), ('B', 'D')):
                n = r.geometric(1 / 40)
                lift = .1 * (a in 'AB')
                got, lost = r.poisson((.5 + lift) * n), r.random() < .6
                rows.append((str(m), a, b, n, got, lost, got - .5 * n, lost - .6 / 40 * n))
        t = pd.DataFrame(rows, columns='mid a b n got lost runs wickets'.split())
        did, due = pairs.stand_average(t, 'A', 'B', np.ones((1, len(t))))
        self.assertAlmostEqual(did[0] / due[0], 1, delta=.12)
        self.assertGreater(due[0], 1.08 * 20 / .6)                 # it knows A and B do better than their records with others


if __name__ == '__main__':
    unittest.main()
