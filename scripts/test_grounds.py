"""Checks data/grounds and the model of grounds.py, and runs test_grounds.js: python -m unittest discover -s scripts -p test_grounds.py"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import grounds as G  # noqa: E402
from grounds_data import names, place  # noqa: E402

read = lambda name: json.loads((G.DATA / f'{name}.json').read_text(encoding='utf-8'))  # noqa: E731
FLAT = {'country': .02, 'ground': .1, 'drift': .02, 'luck': .1, 'match': .02}
H = {'years': 5.0, 'share': .8, 'TEST': FLAT, 'ODI': FLAT, 'T20': FLAT}


def made_up(n=600, seed=2):
    """Four grounds in two countries, one of them 15% quicker than the others."""
    rng = np.random.default_rng(seed)
    g = rng.integers(0, 4, n)
    x = pd.DataFrame({'ground': np.array(list('abcd'))[g], 'country': np.array(['P', 'P', 'Q', 'Q'])[g], 'group': rng.choice(['TEST', 'ODI', 'T20'], n),
                      'day': np.arange(n) * 9, 'v': np.ones(n)})
    x['z'] = np.where(x.ground == 'a', .15, 0.) + rng.normal(0, .1, n)
    return x


class Model(unittest.TestCase):
    def test_a_quick_ground_is_found(self):
        x = made_up()
        mean = G.ahead(G.same(x), H, len(x))[0]
        late = x.index > 400
        self.assertAlmostEqual(mean[late & (x.ground == 'a')].mean(), .15, delta=.03)
        self.assertAlmostEqual(mean[late & (x.ground == 'c')].mean(), 0, delta=.03)

    def test_a_forecast_knows_nothing_of_later_matches(self):
        x = made_up()
        y = x.assign(z=np.where(x.index >= 300, 9., x.z))
        a, b = (G.ahead(G.same(q), H, len(q))[0] for q in (x, y))
        np.testing.assert_allclose(a[:300], b[:300], atol=1e-6)
        self.assertGreater(np.abs(a[301:] - b[301:]).max(), 1)

    def test_simple_averages_look_back_only(self):
        x = made_up(50)
        r = G.running(x, 'ground', 0)
        i = x.index[x.ground == 'b'][3]
        self.assertAlmostEqual(r[i], x.z[(x.ground == 'b') & (x.index < i)].mean(), places=6)

    def test_the_rule(self):
        good, bad = {r: [1, .5, 2] for r in G.RIVALS}, {r: [1, .5, 2] for r in G.RIVALS} | {'country': [-.1, -1, 1]}
        self.assertTrue(G.passed(good, good))
        self.assertFalse(G.passed(bad, good))
        self.assertFalse(G.passed(good, good | {'nothing': [1, -.1, 2]}))

    def test_form_is_taken_out_of_a_result(self):
        m = pd.DataFrame([('ODI', 'ODI', str(i), f'20{10 + i // 12}-{i % 12 + 1:02d}-01', 'x', 'India', 'Australia', 'Australia', 'India', 'bat', 'India', '', 'India') for i in range(60)],
                         columns='group comp mid date ground t0 t1 toss_ toss chose winner result country'.split())
        r = G.results(m)
        self.assertTrue((r.home == 'India').all() and (r['first'] == 'India').all())
        self.assertLess(r.home_e[0], .65)
        self.assertGreater(r.home_e.iloc[-1], .85)


class Names(unittest.TestCase):
    def test_one_ground_under_all_its_names(self):
        look, about = names()
        for a, b in ((('Westpac Stadium', 'Wellington'), ('Sky Stadium', 'Wellington')), (('Feroz Shah Kotla, Delhi', 'Delhi'), ('Arun Jaitley Stadium', '')), (('Marvel Stadium', 'Melbourne'), ('Etihad Stadium', 'Melbourne'))):
            self.assertEqual(place(*a, 'T20I', look, about), place(*b, 'T20I', look, about))
        county = {place('The County Ground', t, 'NTB', look, about) for t in ('Hove', 'Taunton', 'Derby', 'Chelmsford')}
        self.assertEqual(len(county), 4)


class Data(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d, cls.check = read('grounds'), read('check')

    def test_verdicts_follow_the_rule(self):
        for k, c in self.check['leanings'].items():
            self.assertEqual(c['passed'], G.passed(c['new'], c['long']), k)
        shown = {f'{t}.{f}' for g in self.d['grounds'] for f, x in g['f'].items() for t in x['v']}
        self.assertTrue(all(self.check['leanings'][k]['passed'] for k in shown))
        self.assertFalse(any(self.check['leanings'][f'{t}.{f}']['passed'] for t in ('first', 'home') for f in G.GROUP))
        self.assertEqual([f for f in G.GROUP if self.check['totals'][f]['passed']], ['T20'], 'the page gives totals for T20s only')

    def test_every_ground_adds_up(self):
        for g in self.d['grounds']:
            for f, x in g['f'].items():
                self.assertGreaterEqual(x['n'], 5)
                for t in ('runs', 'fours'):
                    self.assertEqual(len(x['v'][t]['path']), x['y'][1] - x['y'][0] + 1, g['id'])
                    self.assertTrue(all(h > 0 for _, h in x['v'][t]['path']))

    def test_the_page_script(self):
        if not shutil.which('node'):
            self.skipTest('node is not installed')
        r = subprocess.run([shutil.which('node'), str(Path(__file__).with_name('test_grounds.js'))], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
