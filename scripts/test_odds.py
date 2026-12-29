"""Against All Odds: the sums on made-up innings, the files against their own rule, then the page's words.  python scripts/test_odds.py"""
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import odds_model as O  # noqa: E402

read = lambda f: json.loads((ROOT / f'data/odds/{f}.json').read_text(encoding='utf-8'))


class Sums(unittest.TestCase):
    def test_the_spread_finds_a_spread(self):
        r = np.random.default_rng(0)
        mu = np.exp(r.uniform(np.log(5), np.log(50), 60000))
        v, nil = r.geometric(1 / (1 + mu)) - 1, np.zeros(60000, int)
        s = O.Spread(O.RUNS, 4, 20., 1.).fit(v, mu, nil, nil, np.ones(60000))
        S = O.below(s.pmf(np.array([10., 40.]), nil[:2], nil[:2], 400))
        for row, m in zip(S, (10, 40)):
            self.assertAlmostEqual(row[0], 1, places=5)
            for k in (1, 10, 50):
                self.assertAlmostEqual(np.log(row[k]), k * np.log(m / (1 + m)), delta=.12 + .05 * k / m)

    def test_nothing_later_is_known(self):
        n = 400
        r = np.random.default_rng(1)
        d = pd.DataFrame(dict(date=[f'{1950 + i // 40}-01-{1 + i % 28:02d}' for i in range(n)], comp='TEST', pid=r.choice(list('abcdef'), n), opp=r.choice(['X', 'Y'], n), place=r.integers(1, 12, n), runs=r.integers(0, 90, n)))
        d = d.sort_values('date', kind='stable').reset_index(drop=True)
        a = O.features(d, 'bat', O.OPT)
        cut = int(np.flatnonzero(d.date != d.date.shift())[-20])
        e = d.copy()
        e.loc[cut:, 'runs'] = 300                                              # that day and after
        b = O.features(e, 'bat', O.OPT)
        same = (d.date <= d.date[cut]).to_numpy()
        np.testing.assert_allclose(a[same].to_numpy(float), b[same].to_numpy(float))
        self.assertFalse(np.allclose(a[~same].own, b[~same].own))

    def test_two_halves_together(self):
        S = np.array([[1, .5, .2, .1, .01]])                                    # chance of 0, 1, 2, ... or more
        p = S - np.c_[S[:, 1:], 0]
        # both 1 in 5 or rarer and the two multiplied at most .02: (.2, .1), (.2, .01), (.1, .2) and rarer
        want = sum(p[0, i] * p[0, j] for i in range(2, 5) for j in range(2, 5) if S[0, i] * S[0, j] <= .02 + 1e-12)
        self.assertAlmostEqual(O.together(S, p, S, np.array([.02]))[0], want, places=9)

    def test_the_cap(self):
        h = {N: dict(due=100000 / N, ratio=1.) for N in O.STEPS}
        self.assertEqual(O.cap(h), 5000)
        h[1000]['ratio'] = 2.1                                                 # a step that fails stops the climb
        self.assertEqual(O.cap(h), 500)


class Files(unittest.TestCase):
    def test_verdicts_follow_the_rule(self):
        c, p = read('check'), read('page')
        for k, m in c['res'].items():
            h = {int(n): x for n, x in m['honest'].items()}
            self.assertEqual(O.cap(h), m['cap'])
            ok = all(.8 <= h[n]['ratio'] <= 1.25 for n in (10, 100)) and (h[1000]['due'] < 5 or .5 <= h[1000]['ratio'] <= 2)
            if 'own' in m:
                ok &= m['own'][1] > 0 and m['shape'][1] > 0 and all(g['ok'] for g in m['groups'].values())
            self.assertEqual(ok, k not in c['out'], k)
            self.assertEqual(ok, k.replace(' ', '_') in p['lists'], k)

    def test_nothing_beyond_the_cap(self):
        p = read('page')
        for k, v in p['lists'].items():
            self.assertEqual(v['cap'], read('check')['res'][k.replace('_', ' ')]['cap'])
            self.assertTrue(all(r[-1] <= v['cap'] for r in v['rows']))
            by = [r[-1] or 10 ** 9 for r in v['rows']]
            self.assertEqual(by, sorted(by, reverse=True))
        names = [r[0] for r in p['lists']['TEST_bat']['rows'][:20]]
        self.assertTrue({'Ashton Agar', 'Tino Best', 'VVS Laxman'} <= set(names))

    def test_no_betting_words(self):
        words = re.compile(r'\b(bets?|betting|wagers?|stakes?|gambl\w*|bookies?|bookmakers?|punt\w*|payouts?|jackpots?|long ?shots?)\b', re.I)
        for f in ('against-all-odds/index.html', 'assets/odds.js'):
            self.assertIsNone(words.search((ROOT / f).read_text(encoding='utf-8')), f)

    @unittest.skipUnless(shutil.which('node'), 'needs Node')
    def test_the_words(self):
        r = subprocess.run(['node', str(ROOT / 'scripts/test_odds.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])


if __name__ == '__main__':
    unittest.main()
