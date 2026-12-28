"""Checks How Soon Can You Tell: python -m unittest discover -s scripts -p test_how_soon.py"""
import importlib.util
import json
from pathlib import Path
import sys
import unittest

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
CHECK = json.loads((HERE.parent / 'data' / 'how-soon' / 'check.json').read_text(encoding='utf-8'))
if importlib.util.find_spec('scipy'):
    import how_soon as H


def careers(men=1500, seed=3):
    """Made-up Test batters. True averages are known, runs come by chance, and a man averaging under 0.8 of the usual may be dropped after any innings from the fifth."""
    g, rows = np.random.default_rng(seed), []
    for p in range(men):
        true, x = np.exp(g.normal(-.06, .3)), []
        for j in range(80):
            if j >= 5 and np.mean(x) < .8 and g.random() < .35:
                break
            x.append(g.exponential(true))
        rows += [(f'p{p}', j, v, 1., true) for j, v in enumerate(x)]
    d = pd.DataFrame(rows, columns='pid j x d true'.split())
    d['cx'], d['cd'] = d.groupby('pid').x.cumsum() - d.x, d.j * 1.
    d['crole'], d['role'], d['age'], d['ts'], d['fmt'] = 4., 4., 24., 0., 'TEST'
    d['date'] = d['first'] = '2000-01-01'
    return d


@unittest.skipUnless(importlib.util.find_spec('scipy'), 'needs scipy')
class TheTrap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = careers()
        cls.n = H.Number(cls.d, 'TEST', 'bat', 'average')

    def test_the_kept_were_lucky(self):
        r = H.at(self.d, 20)
        self.assertGreater((r.cx / r.cd).mean(), 1.05 * r.true.mean())           # their record flatters those who are kept

    def test_the_estimate_is_not_fooled(self):
        for k in (5, 10, 20, 50):
            r = H.at(self.d, k)
            self.assertAlmostEqual(self.n.say(r).mean() / r.true.mean(), 1, delta=.05)

    def test_belief_grows(self):
        b = [float(self.n.belief(H.at(self.d, k)).mean()) for k in (5, 10, 20, 50)]
        self.assertEqual(b, sorted(b))
        self.assertTrue(.15 < b[0] < .5 and .6 < b[-1] < .97, b)                  # the truth in this world is about .3 and .8

    def test_it_only_reads_what_came_before(self):
        r = H.at(self.d, 10)
        for c in ('x', 'd', 'fx', 'fd', 'more', 'true'):
            r[c] = np.nan
        self.assertFalse(np.isnan(self.n.say(r)).any())


@unittest.skipUnless(importlib.util.find_spec('scipy'), 'needs scipy')
class Usual(unittest.TestCase):
    def test_only_earlier_matches(self):
        m = pd.DataFrame(index=[f'm{i}' for i in range(10)])
        d = pd.DataFrame(dict(mk=m.index, x=np.arange(10.), d=1.))
        a = H.usual(m, d, 'x', 'd', 3)
        self.assertEqual(a.iloc[3:].tolist(), [1, 2, 3, 4, 5, 6, 7])              # the mean of the three before
        d.loc[9, 'x'] = 999
        self.assertEqual(a.tolist(), H.usual(m, d, 'x', 'd', 3).tolist())


class WrittenUp(unittest.TestCase):
    def test_it_failed_and_we_say_so(self):
        n = CHECK['numbers']
        self.assertEqual(len(n), 15)
        self.assertFalse(CHECK['passed'])
        self.assertFalse(n['TEST bat average']['passed'])
        self.assertFalse((HERE.parent / 'how-soon').exists())                    # so there is no page
        text = (HERE.parent / 'README.md').read_text(encoding='utf-8')
        self.assertIn(f'{sum(v["passed"] for v in n.values())} of the 15 numbers passed', text)
        for v in n.values():
            self.assertEqual(v['passed'], all(v['rules']))
            row = ' | '.join(f'{100 * x:.1f}%' for x in v['miss'][:3])
            self.assertIn(row, text)

    def test_the_average_so_far_always_loses(self):
        self.assertTrue(all(v['lead'][0][1] > 0 for v in CHECK['numbers'].values()))


if __name__ == '__main__':
    unittest.main()
