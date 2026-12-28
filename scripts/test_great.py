"""The Greatest Matches: the end of a chase, the race in a fourth innings, and the two tests on made-up matches."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import great_nerve as nerve  # noqa: E402
from great_model import OUTCOMES, RATES, STAGES, play_out  # noqa: E402
from great_test import slope, span  # noqa: E402
from great_tests import race  # noqa: E402


class End(unittest.TestCase):
    def setUp(self):
        f = np.zeros((len(STAGES) - 1, 4, len(RATES) - 1, len(OUTCOMES)))
        f[..., OUTCOMES.index((0, 0, 1))], f[..., OUTCOMES.index((1, 0, 1))], f[..., OUTCOMES.index((4, 0, 1))], f[..., OUTCOMES.index((0, 1, 1))] = .4, .3, .2, .1
        self.P = play_out(f, 12, 60)

    def test_last_ball(self):
        P = self.P
        self.assertAlmostEqual(P[1, 5, 1], .5 + .5 * .5)          # one wanted off the last ball: a single wins, a dot or a wicket ties
        self.assertAlmostEqual(P[1, 5, 2], .2 + .3 * .5)          # two wanted: a single ties
        self.assertAlmostEqual(P[1, 5, 4], .2)
        self.assertAlmostEqual(P[1, 5, 5], .2 * .5)
        self.assertEqual(P[1, 5, 6], 0)

    def test_order(self):
        P = self.P
        self.assertTrue((np.diff(P[1:, :10], axis=2) <= 1e-12).all())      # more to get is never better
        self.assertTrue((np.diff(P[1:, :10], axis=1) <= 1e-12).all())      # nor one more wicket down
        self.assertTrue((np.diff(P[:, :10], axis=0) >= -1e-12).all())      # nor one ball fewer

    def test_race(self):
        r = np.random.default_rng(0)
        n = 40000
        c = pd.DataFrame(dict(wkts=r.integers(0, 10, n), runs=r.choice([0, 1, 2, 4], n, p=[.7, .18, .05, .07]), extras=0, gone=False))
        c['gone'] = (c.runs == 0) & (r.random(n) < .03)
        P = race(c, 30)
        self.assertTrue((P[10, 1], P[10, 2]) == (.5, 0) and (P[:, 0] == 1).all())
        self.assertTrue((np.diff(P, axis=1) <= 1e-12).all() and (np.diff(P[:, 1:], axis=0) <= 1e-12).all())


class Test(unittest.TestCase):
    def test_every_ball_counts_the_same(self):
        """A walk that stops when it wins, read by a perfect model: honest ball by ball, not when each match counts the same."""
        r, rows = np.random.default_rng(1), []
        for m in range(3000):
            p, k = .5, []
            while .02 < p < .98:
                if .2 <= p <= .8:
                    k.append(p)
                p += r.choice([-.06, .06])
            rows += [(m, q, p > .5) for q in k]
        m, p, y = map(np.array, zip(*rows))
        miss, lo, hi = span(y - p, m, 99)
        self.assertTrue(lo < 0 < hi)
        s, lo, hi = slope(p, y, m, n=60)
        self.assertTrue(lo < 1 < hi, (s, lo, hi))


def men(spread, seed, n=150, good_late=0.):
    """Made-up records: n men, 60 matches of 20 balls, one in five of them big."""
    r = np.random.default_rng(seed)
    who = np.repeat(np.arange(n), 1200)
    mid = np.tile(np.repeat(np.arange(60), 20), n)
    weight, part = np.where(r.random(len(who)) < .2, 5., 1.), r.integers(0, 3, len(who))
    weight = np.where(part == 2, weight, np.where(r.random(len(who)) < .5, 1., weight))
    skill, late = r.normal(0, .3, n), r.normal(0, good_late, n) if good_late else np.zeros(n)
    did = r.normal(0, 1.5, len(who)) + skill[who] + late[who] * (part == 2) + r.normal(0, spread, n)[who] * (weight > 3)
    return pd.DataFrame(dict(who=who, mid=mid.astype(str), date=mid, part=part, weight=weight, did=did))


class Nerve(unittest.TestCase):
    def test_nothing_there(self):
        """Better men, and men who are better late in an innings, are not men with nerve."""
        p = [nerve.trial(nerve.edges(men(0, s, good_late=.5), 3), 300)['p'] for s in range(8)]
        self.assertGreater(np.mean(p), .25)
        self.assertLessEqual(sum(q < .05 for q in p), 2)

    def test_found_at_its_size(self):
        t = nerve.trial(nerve.edges(men(.3, 5), 3), 300)
        self.assertLess(t['p'], .01)
        self.assertAlmostEqual(t['spread'], .3, delta=.08)


class Page(unittest.TestCase):
    ROOT = Path(__file__).resolve().parents[1]

    def test_the_files_and_the_page_agree(self):
        r = subprocess.run(['node', 'scripts/test_great.js'], cwd=self.ROOT, capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.stdout.strip(), 'ok', r.stderr[-1500:])

    def test_the_verdicts_follow_the_rules(self):
        t, n = (json.loads((self.ROOT / f'data/greatest-matches/{f}.json').read_text(encoding='utf-8')) for f in ('test', 'nerve'))
        fair = lambda z: all(v['miss'][1] <= 0 <= v['miss'][2] and (k == 'tight' or abs(v['miss'][0]) < 5) and v['slope'][1] <= 1 <= v['slope'][2] for k, v in z.items())
        for g in ('T20', 'ODI'):
            self.assertFalse(fair(t['first'][g]['zones']))                       # the first try failed, and the page says so
            s = t['second'][g]
            self.assertTrue(all(fair(s[k]['zones']) for k in ('fresh', 'page', 'final')))
            self.assertTrue(all(v['lead'][0] > 0 for v in s['fresh']['zones'].values()))
            self.assertTrue(all(s['page']['zones'][z]['lead'][1] > 0 for z in ('all', 'late')))
        self.assertTrue(t['first']['TEST']['passed'])
        self.assertEqual(len(n), 6)
        self.assertGreater(min(x['p'] for x in n.values()), .05 / 6)             # Holm's first step: none passes


if __name__ == '__main__':
    unittest.main()
