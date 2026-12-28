"""World Cup 2027: python -m unittest discover -s scripts -p test_worldcup.py"""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import worldcup as w  # noqa: E402
import worldcup_build as b  # noqa: E402

read = lambda n: json.loads((w.OUT / f'{n}.json').read_text(encoding='utf-8'))


class Model(unittest.TestCase):
    def test_weights_are_found(self):
        r = np.random.default_rng(1)
        X = r.normal(size=(20000, 2))
        y = (r.random(20000) < 1 / (1 + np.exp(-X @ [1.5, -.5]))).astype(float)
        self.assertTrue(np.allclose(w.fit(X, y), [1.5, -.5], atol=.08))

    def test_no_forecast_sees_its_own_half_year(self):
        for o, a, z in w.origins(2000, 2003):
            self.assertLess(o, a)
            self.assertLess(a, z)
            self.assertGreaterEqual((np.datetime64(a) - np.datetime64(o)).astype(int), 181)

    def test_ratings_move_the_right_way(self):
        W = w.World(read('settings'))
        men = [[(f'{s}{i}', .01 - .02 * s, .005 - .01 * s) for i in range(11)] for s in (0, 1)]
        for d in range(12):
            W.add(d * 30, ('India', 'England'), 1., .33, 0, men)
        self.assertGreater(W.see('India')[0], W.see('England')[0])
        self.assertGreater(W.see('India')[1], W.see('England')[1])
        self.assertAlmostEqual(sum(W.eleven('India').values()), 11, delta=.6)


class Published(unittest.TestCase):
    def test_it_passed_its_own_rule(self):
        c = read('check')
        a = c['ahead']
        self.assertTrue(c['passed'] and all(c['rule'].values()))
        self.assertTrue(a['vs_elo'][3] >= .9 and a['vs_even'][3] >= .9 and a['men'][3] >= .9 and .8 <= a['slope'] <= 1.25)
        self.assertLess(a['early']['all'], a['early']['elo'])
        self.assertLess(a['late']['all'], a['late']['elo'])

    def test_the_frozen_copy_is_what_the_page_shows(self):
        f, c = json.loads(b.FROZEN.read_text(encoding='utf-8')), read('cup')
        self.assertEqual({k: f[k] for k in c}, c)

    def test_the_sides(self):
        c = read('cup')
        self.assertEqual(len(c['cup']['sides']), 20)
        self.assertEqual([len(g) for g in c['cup']['groups']], [6, 6])
        self.assertAlmostEqual(sum(v[5] for v in c['odds'].values()), 1, delta=.002)
        self.assertAlmostEqual(sum(v[3] for v in c['odds'].values()), 4, delta=.004)
        for t, v in c['odds'].items():
            self.assertTrue(all(x >= y for x, y in zip(v, v[1:])), t)
            lo, hi = c['ranges'][t][2]
            self.assertTrue(lo <= v[5] <= hi + .001, t)

    def test_the_readme_has_these_numbers(self):
        c, t = read('cup'), (w.ROOT / 'README.md').read_text(encoding='utf-8')
        pc = lambda v: f'{100 * v:.0f}%'
        for s in ('South Africa', 'India', 'England', 'New Zealand', 'Australia', 'Pakistan'):
            lo, hi = c['ranges'][s][2]
            self.assertIn(f'| {s} | {pc(c["odds"][s][3])} | {pc(c["odds"][s][5])} | {pc(lo)} and {pc(hi)} |', t)
        a = read('check')['ahead']
        for v in (a['loss']['all'], a['loss']['elo'], a['vs_elo'][0]):
            self.assertIn(f'{v:.4f}', t)

    def test_no_betting_words(self):
        t = (w.ROOT / 'world-cup' / 'index.html').read_text(encoding='utf-8') + (w.ROOT / 'assets' / 'worldcup.js').read_text(encoding='utf-8')
        self.assertIsNone(re.search(r'\b(bet|bets|betting|bookmakers?|stake|punters?|tipsters?|wager)\b', t, re.I))

    def test_the_page_script(self):
        if not shutil.which('node'):
            self.skipTest('node is not installed')
        r = subprocess.run([shutil.which('node'), str(Path(__file__).with_name('test_worldcup.js'))], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
