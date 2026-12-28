"""Checks the careers model on made-up careers, its saved test results, and the page's logic: python -m unittest discover -s scripts -p test_careers.py"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from careers import Model, simulate  # noqa: E402
from careers_records import record_odds  # noqa: E402
from careers_test import crps  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / 'data' / 'careers' / 'tests'
read = lambda f: json.loads((TESTS / f'{f}.json').read_text(encoding='utf-8'))


def made_up(years=50, sides=6, seed=5):
    """Careers from 1970 where the young stay, men past 33 go, and a man's true level of runs lasts."""
    rng = np.random.default_rng(seed)
    n, men = np.full((sides, years), 10.), []
    for t in range(sides):
        squad = [dict(born=1970 - rng.uniform(20, 32), level=rng.gamma(4, .25), rows={}) for _ in range(12)]
        for i in range(years):
            keep = []
            for q in squad:
                age = 1970 + i + .5 - q['born']
                if rng.random() < (.05 if age < 33 else .35):
                    men.append((t, q))
                    q = dict(born=1970 + i - rng.uniform(20, 27), level=rng.gamma(4, .25), rows={})
                m = 1 + rng.binomial(9, .8)
                q['rows'][i] = (m, np.round(rng.gamma(m, 35 * q['level'])))
                keep.append(q)
            squad = keep
        men += [(t, q) for q in squad]
    men = [x for x in men if x[1]['rows']]
    P = len(men)
    y, team = {k: np.zeros((P, years)) for k in ('m', 'runs', 'outs', 'h', 'w', 'f')}, -np.ones((P, years), int)
    for p, (t, q) in enumerate(men):
        for i, (m, r) in q['rows'].items():
            y['m'][p, i], y['runs'][p, i], y['w'][p, i] = m, r, rng.poisson(m)
            y['h'][p, i], y['f'][p, i] = r // 250, y['w'][p, i] // 10
        team[p, min(q['rows']):] = t
    return SimpleNamespace(names=[str(i) for i in range(P)], teams=[str(i) for i in range(sides)], full=np.ones(sides, bool), born=np.array([q['born'] for _, q in men]), style=[''] * P,
                           y=y, n=n, team=team, y0=1970, y1=1969 + years)


class Model_(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = made_up()
        cls.m = Model(cls.c, 2009)
        cls.o = simulate(cls.m, 10, 400)

    def test_ranges_and_totals_are_about_right(self):
        real = self.c.y['runs'][self.o['who'], 40:].sum(1)
        lo, hi = np.quantile(self.o['runs'], [.1, .9], 1)
        self.assertGreater(np.mean((real >= lo) & (real <= hi)), .65)
        self.assertLess(abs(self.o['runs'].mean(1).sum() / real.sum() - 1), .3)

    def test_old_men_have_less_left(self):
        age = 2010 - self.c.born[self.o['who']]
        left = self.o['m'].mean(1)
        self.assertGreater(left[age < 28].mean(), 1.5 * left[age > 35].mean())

    def test_nothing_after_the_cut_off_is_seen(self):
        c = made_up()
        for k in c.y:
            c.y[k][:, 40:] = 0
        c.n[:, 40:], c.team[:, 40:] = 1, -1
        self.assertTrue(np.array_equal(simulate(Model(c, 2009), 10, 400)['runs'], self.o['runs']))

    def test_paths_add_up(self):
        self.assertTrue(np.allclose(self.o['path']['runs'].sum(0), self.o['runs']))
        self.assertTrue(np.all((self.o['last'] == 0) == (self.o['m'] == 0)))


class Sums(unittest.TestCase):
    def test_crps(self):
        self.assertAlmostEqual(crps(np.array([[3., 3., 3.]]), np.array([5.]))[0], 2)
        self.assertAlmostEqual(crps(np.array([[0., 2.]]), np.array([1.]))[0], .5)

    def test_a_holder_still_playing_must_be_passed(self):
        had, team, who = np.array([100., 90.]), np.array([0, 0]), np.array([0, 1])
        self.assertEqual(record_odds(had, team, who, np.array([[0., 50.], [20., 20.]]), 0)[2], .5)


class Published(unittest.TestCase):
    def test_only_what_passed_is_published(self):
        """Runs passed in all three formats and wickets in none, so no wickets, no hundreds, and no odds in T20Is."""
        for f in ('test', 'odi', 't20i'):
            q = read(f'{f}_final')['questions']
            self.assertEqual((q['runs']['passed'], q['w']['passed']), (True, False), f)
        page = (ROOT / 'careers' / 'index.html').read_text(encoding='utf-8')
        self.assertFalse('{{' in page)
        self.assertTrue('no bowlers’ forecasts and no wicket records' in page and 'not promises' in page)

    def test_record_odds_were_honest(self):
        """Tests and ODIs: about as many side records fell as the odds said, and round numbers were passed about as often."""
        rows = [r for f in ('test', 'odi') for r in read('records')[f]['records']['rows'] if r[1] != 'all']
        self.assertLess(abs(sum(r[4] for r in rows) - sum(r[5] for r in rows)), .15 * len(rows))

    @unittest.skipUnless(shutil.which('node'), 'Node.js is not installed')
    def test_page_logic(self):
        r = subprocess.run(['node', str(ROOT / 'scripts' / 'test_careers.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
