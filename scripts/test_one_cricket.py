"""Checks One Cricket's model on made-up players, its saved test results, and the page's logic: python -m unittest discover -s scripts -p test_one_cricket.py"""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from one_cricket import Skills, par  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / 'data' / 'one-cricket' / 'tests'


class Model(unittest.TestCase):
    def test_finds_a_skill_that_travels(self):
        """Two skills behind six kinds of count: with one kind hidden, the forecast must be close, and honest about how close."""
        rng = np.random.default_rng(3)
        n, c = 1200, 6
        L = np.array([[.3, 0], [.25, .1], [.2, .2], [0, .3], [.1, .25], [.3, .1]])
        truth = rng.normal(size=(n, 2)) @ L.T + rng.normal(0, .08, (n, c))
        e = rng.uniform(20, 400, (n, c)) * (rng.random((n, c)) < .7)
        o = rng.poisson(e * np.exp(truth)).astype(float)
        x, phi = np.ones((n, 1)), np.ones(c)
        m = Skills(k=2, rounds=60, ridge=5).fit(o[:900], e[:900], phi, x[:900])
        o2, e2 = o[900:].copy(), e[900:].copy()
        o2[:, 0] = e2[:, 0] = 0
        eta, var, *_ = m.predict(o2, e2, phi, x[900:])
        known = (e2 > 0).sum(1) >= 4
        miss = eta[known, 0] - truth[900:][known, 0]
        self.assertGreater(np.corrcoef(eta[known, 0], truth[900:][known, 0])[0, 1], .75)
        self.assertLess(abs(miss.mean()), .05)
        inside = np.mean(np.abs(miss) < 1.2816 * np.sqrt(var[known, 0]))
        self.assertTrue(.68 < inside < .92, inside)

    def test_nothing_known_gives_the_average(self):
        rng = np.random.default_rng(1)
        e = np.full((400, 3), 80.)
        o = rng.poisson(e * np.exp(rng.normal(size=(400, 1)) * .2)).astype(float)
        m = Skills(k=1, rounds=30).fit(o, e, np.ones(3), np.ones((400, 1)))
        eta, var, *_ = m.predict(np.zeros((1, 3)), np.zeros((1, 3)), np.ones(3), np.ones((1, 1)))
        self.assertTrue(np.all(np.abs(eta) < .08))
        self.assertTrue(np.all(np.abs(np.sqrt(var) - .2) < .06))

    def test_par_adds_up_and_leaves_the_man_out(self):
        """Over everybody par matches what happened, and a batter who scores twice as fast is well above his own par."""
        rng = np.random.default_rng(2)
        n = 60000
        bat = rng.integers(0, 40, n)
        d = dict(task=np.full(n, 2, 'int8'), match=(np.arange(n) // 240).astype('int32'), venue=rng.integers(0, 5, n), day=(np.arange(n) // 240).astype('int16'), inn=np.zeros(n, 'int8'),
                 over=((np.arange(n) % 120) // 6).astype('int16'), down=np.zeros(n, 'int8'), bf=np.zeros(n, 'int16'), bat=bat.astype('int32'), bowl=rng.integers(40, 80, n).astype('int32'),
                 runs=rng.poisson(np.where(bat == 0, 1.6, .8)).clip(0, 3).astype('int8'), wide=np.zeros(n, bool), wkt=rng.random(n) < .05)
        b, w = par(d)
        self.assertAlmostEqual(d['runs'].sum() / b[1].sum(), 1, delta=.03)
        self.assertAlmostEqual(d['wkt'].sum() / w[0].sum(), 1, delta=.03)
        him = bat == 0
        self.assertGreater(d['runs'][him].sum() / b[1][him].sum(), 1.6)


class Published(unittest.TestCase):
    def test_only_what_passed_is_published(self):
        """How bowlers are scored off beat both baselines, range above nothing, on both sets of years; batting and wickets did not."""
        read = lambda f: json.loads((TESTS / f'{f}.json').read_text(encoding='utf-8'))
        for f in ('bowl-comp-early', 'bowl-comp-final', 'bowl-phase-early', 'bowl-phase-final'):
            for base in ('newcomer', 'regression'):
                self.assertGreater(read(f)['lead']['scoring'][base][1], 0, (f, base))
        self.assertGreater(read('bowl-comp-final')['lead']['runs']['newcomer'][1], 0)
        self.assertLess(read('bat-comp-final')['lead']['all four']['regression'][1], 0)
        self.assertLess(read('bowl-comp-final')['lead']['out']['newcomer'][1], 0)
        page = (ROOT / 'one-cricket' / 'index.html').read_text(encoding='utf-8')
        self.assertFalse('{{' in page)
        self.assertTrue('nothing we tried' in page)

    @unittest.skipUnless(shutil.which('node'), 'Node.js is not installed')
    def test_page_logic(self):
        r = subprocess.run(['node', str(ROOT / 'scripts' / 'test_one_cricket.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
