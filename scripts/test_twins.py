"""Checks data/twins and the fingerprint sums of twins.py, and runs test_twins.js: python -m unittest discover -s scripts -p test_twins.py"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import twins as W  # noqa: E402

DATA = W.ROOT / 'data' / 'twins'
read = lambda n: json.loads((DATA / f'{n}.json').read_text(encoding='utf-8'))  # noqa: E731


def made_up(P=300, games=60, seed=3):
    """Men with two real traits and one that is only luck. The last two men are true twins, and unlike the rest."""
    rng = np.random.default_rng(seed)
    p = W.Prints.__new__(W.Prints)
    true = rng.normal(0, 1, (3, P))
    true[2] = 0
    true[:2, -2:] = [[3.2, 3.2], [-3.2, -3.2]]
    p.fmt, p.job, p.men, p.traits = 'test', 'bat', np.arange(P).astype(str), ['a', 'b', 'luck']
    p.who, p.nth = np.repeat(np.arange(P), games), np.tile(np.arange(games), P)
    n = len(p.who)
    p.size, p.pos, p.date = np.ones(n), np.full(n, 4.), np.array(['2000-01-01'] * n)
    p.X = np.zeros((3, 4, n))
    p.X[:, 0], p.X[:, 1] = true[:, p.who] + rng.normal(0, 3, (3, n)), 1
    p.card, p.held, p.keep = np.ones(3, bool), np.zeros(P, bool), np.ones(3, bool)
    return p, true


class Sums(unittest.TestCase):
    def test_luck_is_dropped_and_twins_found(self):
        p, true = made_up()
        p.fit()
        self.assertEqual(p.keep.tolist(), [True, True, False])
        self.assertLess(abs(p.sd[0] - true[0].std()), .15)
        s = p.shape(np.ones(len(p.who), bool))
        D = p.gap(s, s)
        np.fill_diagonal(D, np.inf)
        self.assertEqual(D[-1].argmin(), len(D) - 2)
        self.assertLess(abs(np.mean(D[np.isfinite(D)]) - 1), .2)                 # two men at random are one unit apart

    def test_unsure_men_are_nobodys_twin(self):
        p, _ = made_up()
        p.fit()
        few = (p.who != 5) | (p.nth < 2)
        s = p.shape(few)
        self.assertGreater(s[1][5].trace(), 3 * s[1][6].trace())
        D = p.gap(s, s)
        np.fill_diagonal(D, np.inf)
        self.assertGreater(D[:, 5].min(), np.median(D.min(1)))

    def test_yardstick_never_looks_ahead(self):
        year = np.repeat(np.arange(1990, 2000), 50)
        num = np.where(year >= 1998, 100., 1.)
        a, b = W.usual(num, np.ones(500), year, np.zeros(500, int)), W.usual(np.where(year >= 1998, 50., 1.), np.ones(500), year, np.zeros(500, int))
        self.assertLess(np.ptp(a[(year == 1995)]), 1e-9)
        self.assertGreater(a[-1], a[250])
        self.assertLess(abs(a[250] / b[250] - 1), 1.)                            # only the faint pull to the all-time rate is shared


class Published(unittest.TestCase):
    def test_only_what_passed(self):
        like, nxt = {r['group'].replace(' ', '-'): r for r in read('test_like_final')}, read('test_next_final')
        self.assertFalse(any(r['passed'] for r in nxt))                          # if this ever changes, the page's words must too
        page = read('page')
        for g in page['groups']:
            r, d = like[g], read(g)
            self.assertTrue(r['card']['passed'])
            self.assertEqual('ball' in d['twins'], r['ball']['passed'])
            for k in ('card', 'ball'):
                x = r[k]
                self.assertEqual(x['passed'], x['closer_than_plain'][1] > 0 and x['closer_than_anyone'][1] > 0 and x['twin'][0] < x['anyone'][0] / 2)
            self.assertEqual(page['groups'][g]['card']['twin'], r['card']['twin'])

    def test_files_hold_together(self):
        for g in ('test-bat', 'test-bowl', 'odi-bat', 'odi-bowl'):
            d = read(g)
            n, k = len(d['men']), len(d['traits'])
            self.assertEqual(len({m[0] for m in d['men']}), n)
            for i, m in enumerate(d['men']):
                self.assertEqual((len(m[9]), len(m[10])), (k, k))
                for layer in d['twins'].values():
                    self.assertTrue(all(0 <= j < n and j != i and 0 <= s <= 1 for j, s in layer[i]))
                    self.assertEqual([s for _, s in layer[i]], sorted((s for _, s in layer[i]), reverse=True))
            for y in d['young']:
                self.assertLess(y['age'], 27)
                self.assertTrue(all(0 <= j < n for j, _, _ in y['like']))

    def test_page_script(self):
        node = shutil.which('node')
        if not node:
            self.skipTest('no node')
        r = subprocess.run([node, str(W.ROOT / 'scripts' / 'test_twins.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
