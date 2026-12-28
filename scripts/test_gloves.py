"""Checks The Gloves: python -m unittest discover -s scripts -p test_gloves.py"""
import json
from pathlib import Path
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gloves_model as G  # noqa: E402
from gloves_data import phase  # noqa: E402
from gloves_who import chances, features, fit  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CHECK, AFTER, WHO = (json.loads((ROOT / f'data/gloves/{k}.json').read_text(encoding='utf-8')) for k in ('check', 'after', 'who'))


class Who(unittest.TestCase):
    def test_a_match_never_says_who_kept_in_it(self):
        X = pd.DataFrame([(f'm{i}', 100 + 7 * i, 'T', p, 2 * (p == 'a'), int(p == 'a' and i % 2)) for i in range(6) for p in 'abc'], columns='mk day team pid ct st'.split())
        F = features(X)
        Y = X.copy()
        Y.loc[Y.mk == 'm3', ['ct', 'st']] = [[0, 0], [5, 3], [0, 0]]
        on = (X.mk == 'm3').to_numpy()
        self.assertTrue(np.allclose(F[on], features(Y)[on]))
        self.assertFalse(np.allclose(F[~on], features(Y)[~on]))

    def test_it_finds_the_keeper(self):
        r = np.random.default_rng(0)
        F, sheet, y = r.normal(size=(1100, 2)), np.repeat(np.arange(100), 11), np.tile(np.arange(11) == 4, 100)
        F[y, 0] += 4
        p = chances(F, sheet, fit(F, sheet, y))
        self.assertTrue(np.allclose(pd.Series(p).groupby(sheet).sum(), 1))
        self.assertGreater((p.reshape(100, 11).argmax(1) == 4).mean(), .8)

    def test_stages(self):
        self.assertEqual([phase('TEST', x) for x in (0, 19, 20, 79, 80, 100)], [0, 0, 1, 1, 0, 1])
        self.assertEqual([phase('ODI', x) for x in (9, 10, 39, 40)] + [phase('T20', x) for x in (5, 6, 14, 15)], [0, 1, 1, 2, 0, 1, 1, 2])


class Model(unittest.TestCase):
    def made_up(self):
        """Two keepers, one of whom takes twice as many, to the same bowlers."""
        r = np.random.default_rng(1)
        C = pd.DataFrame([(f'{y}{m}', y, 'TEST', k, b, f'x{r.integers(20)}', 0, 0, 'Pace', 'g', 120) for y in range(2005, 2012) for m in range(24) for k in 'AB' for b in 'pqrs'],
                         columns='mk year comp keeper bowl bat phase inn kind venue balls'.split())
        C['catches'] = r.poisson(np.where(C.keeper == 'A', 1.2, .6)).astype(float)
        return C.assign(side=C.keeper)

    def test_a_real_gap_is_found_and_only_the_past_is_used(self):
        C, pulls = self.made_up(), dict(bowl=.2, bat=.1, venue=.1, keeper=.5)
        man, equal = (G.forecast(C, 'catches', G.MEN + k, pulls, [2011]) for k in (['keeper'], []))
        on = (C.year == 2011).to_numpy()
        self.assertTrue(np.isnan(man[~on]).all())
        self.assertAlmostEqual(man[on].sum(), C.catches[on].sum(), 3)
        self.assertGreater(G.gain(C.catches.to_numpy(), man, equal)[on].sum(), 0)
        ratio = man[on & (C.keeper == 'A')].sum() / man[on & (C.keeper == 'B')].sum()
        self.assertTrue(1.6 < ratio < 2.4, ratio)

    def test_who_is_marked(self):
        C = self.made_up()
        C.loc[(C.keeper == 'B') & (C.year < 2011), 'mk'] = 'same'
        on, new = G.marked(C, [2011])
        self.assertEqual(set(C.keeper[on]), {'A'})
        self.assertFalse(new[on].any())


class Told(unittest.TestCase):
    def test_the_verdicts_follow_the_rule(self):
        for k, r in CHECK.items():
            self.assertEqual(r['passed'], r['later'][1] > 0 and r['new'][1] > 0 and r['side'][0] > 0, k)
        self.assertEqual({k for k, r in CHECK.items() if r['passed']}, set(AFTER['men']))

    def test_why_there_is_no_page(self):
        self.assertTrue(all(v['clear'] == 0 for v in AFTER['men'].values()))
        self.assertFalse((ROOT / 'gloves').exists())

    def test_the_write_up_quotes_the_files(self):
        text = (ROOT / 'README.md').read_text(encoding='utf-8').replace('−', '-')
        names = dict(TEST='Tests', ODI='ODIs', T20='T20s')
        for k, r in CHECK.items():
            f, s = k.split()
            g = [1000 * v for v in r['later']]
            self.assertIn(f"| {names[f]}, {s} | {r['matches']:,} | {g[0]:+.2f} | {g[1]:+.2f} to {g[2]:+.2f} |", text, k)
        for f in ('TEST', 'ODI'):
            for d, _, _, a, b, share, lo, hi, _ in AFTER['bat'][f]['rows']:
                if d >= 1980:
                    self.assertIn(f'| {names[f]}, {d}s | {a} | {b} | {100 * share:.0f}% ({100 * lo:.0f} to {100 * hi:.0f}) |', text)


if __name__ == '__main__':
    unittest.main()
