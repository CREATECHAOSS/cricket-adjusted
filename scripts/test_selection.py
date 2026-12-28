"""Checks for The Selection Room: python -m unittest discover -s scripts -p test_selection.py"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

import numpy as np

import front
import sel_model as M

ROOT = Path(__file__).resolve().parent.parent
read = lambda f: json.loads((ROOT / 'data/selection' / f).read_text(encoding='utf-8'))


class Model(unittest.TestCase):
    def test_shares(self):
        faced, bowl = M.shares(np.array([3., 1, 2, 5, 4, 6, 7, 8, 9, 10, 11, 12]), np.array([0., 0, 0, 0, 2, 10, 20, 22, 23, 24, 24, 0]))
        self.assertEqual(faced[1], M.FACED[0])                                   # the opener faces most
        self.assertEqual(faced[11], 0)                                           # the twelfth man doesn't bat
        self.assertAlmostEqual(bowl.sum(), 120, delta=.5)
        self.assertLessEqual(bowl.max(), 24)

    def test_usual(self):
        U = M.Usual(1)
        for _ in range(60):
            U.add(0, 3, 24)
        self.assertAlmostEqual(float(U.place([0])[0]), 3, delta=.1)
        self.assertAlmostEqual(float(U.balls([0])[0]), 24, delta=.5)


class Result(unittest.TestCase):
    """What the rule said, and that nothing beyond it is offered."""
    def test_the_rule(self):
        c = read('check.json')
        for k, passed in (('LEAGUES', True), ('T20I', False)):
            o = c[k]
            self.assertEqual(o['odds'], o['lead_elo'][1] > 0 and o['lead_ledger'][1] > 0 and .8 <= o['stretch'] <= 1.25)
            self.assertEqual(o['change'], o['changes']['slope'][1] > 0)
            self.assertEqual(o['odds'] and o['change'], passed)
        self.assertEqual(set(read('men.json')['comps']), {'IPL', 'SMA'})          # no countries

    def test_the_page_owns_up(self):
        t = (ROOT / 'selection/index.html').read_text(encoding='utf-8')
        self.assertNotIn('{{', t)
        words, warn = front.selection_words(read('check.json'), read('rating.json'), read('men.json'), *(json.loads((ROOT / f'data/even/{f}.json').read_text(encoding='utf-8')) for f in ('suspects', 'ipl')))
        for v in words.values():
            self.assertIn(v, t)
        self.assertIn('no better than 50–50', warn['IPL'])
        self.assertIn(warn['IPL'], t)


@unittest.skipUnless(shutil.which('node'), 'needs Node')
class Browser(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.js = json.loads(subprocess.run(['node', str(ROOT / 'scripts/test_selection.js')], capture_output=True, text=True, encoding='utf-8', check=True).stdout)
        cls.d = read('men.json')

    def test_same_sums_as_the_model_that_was_tested(self):
        k = self.d['keys']
        for c, C in self.d['comps'].items():
            for name, club in C['clubs'].items():
                m, j = [dict(zip(k, club['men'][i])) for i in club['best']], self.js[f'{c}|{name}']
                col = lambda x: np.array([q[x] for q in m], float)
                faced, bowl = M.shares(col('place'), col('balls'))
                np.testing.assert_allclose(faced, j['bat'], err_msg=name)
                np.testing.assert_allclose(bowl, j['bowl'], atol=1e-6, err_msg=name)
                self.assertAlmostEqual(float(faced @ col('bat') + bowl @ col('bowl')) / 1e4, j['worth'], places=9)
                self.assertTrue(j['legal'] and j['kept'], name)
                self.assertAlmostEqual(j['even'], .5)
                self.assertLessEqual(sum(col('overseas')), C['abroad'])
                self.assertGreaterEqual(sum(col('balls') >= 6), 5)

    def test_the_search_finds_the_best_there_is(self):
        self.assertAlmostEqual(*self.js['every'], places=9)

    def test_normal(self):
        np.testing.assert_allclose(self.js['phi'], [.5, .9, .1], atol=1e-3)

    def test_toss_ups_add_up(self):
        for C in self.d['comps'].values():
            g = [x for c in C['clubs'].values() for x in c['gaps']]
            self.assertEqual((len(g), sum(t for _, t in g)), (C['gaps']['men'], C['gaps']['toss']))
            self.assertGreaterEqual(min(v for v, _ in g), -1e-6)                  # nobody left out beats a man in the best side


if __name__ == '__main__':
    unittest.main()
