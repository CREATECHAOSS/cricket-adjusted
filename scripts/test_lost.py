"""Checks The Lost Years: the sums on made-up careers, and the published files: python -m unittest discover -s scripts -p test_lost.py"""
import importlib.util
import json
import subprocess
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

import lost_build
import lost_model as lm
import lost_test as lt

DATA = Path(__file__).resolve().parent.parent / 'data' / 'lost-years'

FOREST = importlib.util.find_spec('sklearn')
forest = unittest.skipUnless(FOREST, 'needs scikit-learn')


def world(men=160, Y=50, seed=0):
    """Two sides playing eight matches a year; careers start and stop at random, better men last longer."""
    r = np.random.default_rng(seed)
    skill, start = r.uniform(20, 80, men), r.integers(0, Y - 8, men)
    m = np.zeros((men, Y))
    for p in range(men):
        n = int(3 + skill[p] / 8 + r.integers(0, 6))
        m[p, start[p]:start[p] + n] = r.binomial(8, .75, len(m[p, start[p]:start[p] + n]))
    runs, w = r.poisson(m * skill[:, None]) * 1., r.poisson(m * 2.) * 1.
    team = np.repeat((np.arange(men) % 2)[:, None], Y, 1)
    age = 22 + np.arange(Y) - start[:, None] + .5
    return SimpleNamespace(names=[str(p) for p in range(men)], ids=list(range(men)), teams=['A', 'B'], y0=1950, y1=1950 + Y - 1, m=m, runs=runs, w=w, n=np.full((2, Y), 8.), team=team,
                           par={'runs': np.full(Y, 45.), 'w': np.full(Y, 2.)}, age=age, ok=np.ones(men, bool))


class Model(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = world()
        cls.f = lm.Filler(cls.c, np.arange(80), trees=30) if FOREST else None
        cls.curve = {k: lm.ageing(cls.c, np.arange(80), k) for k in ('runs', 'w')}

    def test_nothing_from_inside_the_gap_or_hidden_after_it_is_used(self):
        q = lm.windows(self.c, np.arange(80, 160)).iloc[::40]
        for case in lm.CASES:
            d = world()
            for r in (q[q.back] if case == 'back' else q).itertuples():
                one = q.loc[[r.Index]]
                a = lm.facts(self.c, one, case, self.curve)
                for v in (d.m, d.runs, d.w):
                    v[r.p, r.a:r.b if case == 'back' else None] = 77
                b = lm.facts(d, one, case, self.curve)
                np.testing.assert_allclose(a, b)
                for k in ('m', 'runs', 'w'):
                    getattr(d, k)[r.p] = getattr(self.c, k)[r.p]

    @forest
    def test_draws_are_near_the_truth_and_ranges_hold(self):
        q = lm.windows(self.c, np.arange(80, 160)).iloc[::7]
        z = self.f.fill(q, 'blind', 'runs', 500)[:, :, 1]
        lo, hi = np.percentile(z, [10, 90], axis=1)
        self.assertGreater(((q.R >= lo) & (q.R <= hi)).mean(), .65)
        self.assertLess(abs(z.mean() / q.R.mean() - 1), .25)

    @forest
    def test_nobody_is_filled_in_from_his_own_career(self):
        q = lm.windows(self.c, np.arange(80)).iloc[:3]
        for (_, w), p in zip(self.f.like(q, 'blind', 'runs'), q.p):
            self.assertEqual(w[self.f.at['blind', 'runs'].p == p].sum(), 0)

    def test_the_two_halves_share_nobody(self):
        a, b = lt.halves(self.c)
        self.assertEqual((len(a), len(b), len(set(a) & set(b))), (80, 80, 0))

    def test_simple_ways(self):
        c = world()
        c.m[0], c.runs[0] = 0, 0
        c.m[0, 5:20], c.runs[0, 5:20] = 4, 200                            # half his side's matches, 50 a match
        q = lm.pd.DataFrame([dict(p=0, t=0, a=10, b=14, N=32)])
        s = lt.simple(c, q, 'back', 'R')
        self.assertEqual([float(s[h][0]) for h in lt.HOW], [1600, 800, 800])


class Published(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = json.loads((DATA / 'lost.json').read_text(encoding='utf-8'))
        cls.top = json.loads((DATA / 'top.json').read_text(encoding='utf-8'))
        cls.g = cls.d['gaps']

    def test_the_rule_is_kept(self):
        t = {(r['who'], r['matches'], r['what'], r['case']): r for r in self.d['meta']['test']['rows']}
        passed = lambda r: 74 <= r['holds'] <= 86 and r['career'][1] > 0 and r['sides'][1] > 0
        self.assertFalse(passed(t['all', 'known', 'W', 'back']))
        for x in self.g:
            for k in 'RW':
                if k in x:
                    self.assertTrue(passed(t['all', 'known', k, x['case']]), (x['n'], k))
                    self.assertGreaterEqual(x['before'], 3)
                    lo, mid, hi = x[k]['v']
                    self.assertTrue(0 <= lo <= mid <= hi)
                    self.assertTrue(3 <= x['to'] - x['from'] + 1 <= 8)
            self.assertTrue(('no' in x) != ('R' in x or 'W' in x))

    def test_a_reason_always_has_its_source(self):
        for x in self.g:
            self.assertEqual(bool(x['why']), x['src'].startswith('https://'), x['n'])
            self.assertEqual(x['kind'] == 'missing', not x['why'], x['n'])

    def test_nobody_played_in_his_gap(self):
        for x in self.g:
            for y, *_ in x.get('y', []):
                self.assertFalse(x['from'] <= y <= x['to'], x['n'])

    def test_the_headline(self):
        for n in ('Leonard Hutton', 'Wally Hammond', 'Donald Bradman'):
            x = next(x for x in self.g if x['n'] == n and x['kind'] == 'ww2')
            self.assertGreater(x['tot'][1] + x['R']['v'][1], 10000)
        self.assertEqual([x['n'] for x in self.g if x['kind'] in ('ww1', 'ww2', 'sa', 'zim') and 'R' in x and x['tot'][1] < 10000 < x['tot'][1] + x['R']['v'][1]].__len__(), 3)

    def test_the_record_list_is_the_scorecards(self):
        self.assertEqual(self.top, lost_build.top())
        self.assertEqual(self.top['R'][0][1:], ['Sachin Tendulkar', 15921])

    def test_the_page_adds_up(self):
        r = subprocess.run(['node', str(Path(__file__).with_name('test_lost.js'))], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
