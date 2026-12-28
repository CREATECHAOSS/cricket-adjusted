"""The Collapse: the count of collapses, the luck-only odds and the verdicts, on small made-up cases and the published files."""
import json
import subprocess
import unittest
from pathlib import Path

import numpy as np

import collapse as C
import collapse_page as P

DATA = Path(__file__).resolve().parent.parent / 'data' / 'collapse'


class Collapse(unittest.TestCase):
    def test_steepest(self):
        f = np.array([[5., 9, 10, 11, 12, 60, np.nan, np.nan, np.nan, np.nan]])
        self.assertEqual(C.worst(f, 4)[0], 3)
        self.assertEqual(P.runs(f)[0, :3].tolist(), [3, 7, 55])
        self.assertGreater(P.runs(f)[0, 3], 1e8)

    def test_odds_allow_for_choosing_the_worst(self):
        """An innings that is itself one of luck's comes out evenly spread, though the steepest of seven readings is taken."""
        r = np.random.default_rng(1)
        luck = r.exponential(20, (1500, 200, 10)).cumsum(-1)
        real = r.exponential(20, (200, 10)).cumsum(-1)
        o, _ = P.odds(P.runs(real), P.runs(luck))
        self.assertAlmostEqual(o.mean(), .5, delta=.08)
        self.assertAlmostEqual((o < .1).mean(), .1, delta=.07)

    def test_verdicts(self):
        def case(p, weight, lo, hi, run=0, other=0):
            return C.verdict({'gain 1': ((.1, 0, 1, p), [weight]), 'near': (0, lo, hi, 9), 'gain cause': ((0, 0, 0, 1), [run, other, other])})
        self.assertEqual(case(.001, .1, 2, 14, .1, .1), 'panic')
        self.assertEqual(case(.001, .1, 2, 14, 0, .1), 'shared cause')
        self.assertEqual(case(.4, .1, -5, 6), 'no such thing')
        self.assertEqual(case(.4, .1, -5, 12), "can't tell")
        self.assertEqual(case(.001, -.1, -8, -2), 'the opposite')

    def test_published(self):
        c = json.loads((DATA / 'check.json').read_text(encoding='utf-8'))
        for g in ('TEST', 'ODI', 'T20'):
            self.assertEqual(C.verdict(c[g]), c[g]['verdict'])

    def test_page(self):
        r = subprocess.run(['node', str(Path(__file__).with_name('test_collapse.js'))], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
