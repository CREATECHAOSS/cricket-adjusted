"""Away From Home: the sums on made-up tours, the files against their own rule, then the page's words.  python scripts/test_away.py"""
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
import away_model as M  # noqa: E402

read = lambda f: json.loads((ROOT / f'data/away/{f}.json').read_text(encoding='utf-8'))


def made_up(effect=0., seed=0, men=60):
    """Sixty batters of different worth, home and away in turn, where one country takes a share off every average."""
    r, rows = np.random.default_rng(seed), []
    lands = ['A', 'B', 'C', 'D']
    good = np.exp(r.normal(0, .25, men))
    tour = 0
    for y in range(1940, 2000):
        for i, land in enumerate(lands):
            tour += 1
            side = lands[(i + 1 + y % 3) % 4]
            for p in range(men):
                if lands[p % 4] != side: continue
                for wh, at, to in ((0, side, 0), (1, land, tour)):
                    for k in range(4):
                        mu = 35 * good[p] * (.9 if wh else 1) * (np.exp(effect) if wh and land == 'A' else 1)
                        rows.append((f'{y}-0{1 + 5 * wh}-{10 + k}', f'p{p}', side, at, to, wh, int(r.exponential(mu)), 1, y, 0, 0))
    d = pd.DataFrame(rows, columns='date pid team at tour wh R K y pl balls'.split())
    return d.sort_values('date', kind='stable').reset_index(drop=True)


def run(d, o):
    t, recs = M.table(d, 'TEST', 'bat')
    t = M.first_tours(t, d)
    t.attrs.update(fmt='TEST', role='bat')
    return t, M.bases(t, recs, o)


O = dict(a=[40, 40], b=[40, 40], how=0, years=10, country=.12, origin=.06, own=320, tours=.015)


class Sums(unittest.TestCase):
    def test_a_hard_country_is_found(self):
        t, B = run(made_up(-.4), O)
        b = M.fitted(t, B['b2'], ['country'], O, upto=2000)
        self.assertLess(b[1], -.2)
        self.assertTrue((b[2:5] > b[1] + .2).all())

    def test_and_not_when_there_is_none(self):
        t, B = run(made_up(0.), O)
        self.assertLess(abs(M.fitted(t, B['b2'], ['country'], O, upto=2000)[1:]).max(), .12)

    def test_nothing_later_is_known(self):
        d = made_up(-.2)
        e = d.copy()
        late = e.date >= '1990-01-01'
        e.loc[late, 'R'] = 500
        (t, B), (u, C) = run(d, O), run(e, O)
        f, g = M.forecast(t, B['b2'], M.PARTS, O), M.forecast(u, C['b2'], M.PARTS, O)
        old = (t.start < '1990-01-01').to_numpy()
        np.testing.assert_allclose(f[old], g[old])
        first = (t.start.str[:4] == '1990').to_numpy()                          # they had home matches before it, so these move
        self.assertFalse(np.allclose(f[first], g[first]))

    def test_own_record_is_pulled(self):
        t = pd.DataFrame(dict(pid=['x'] * 3, at=['A'] * 3, start=['1', '2', '3'], R=[200., 40., 10.], K=[4, 4, 1]))
        np.testing.assert_allclose(M.own(t, np.full(3, 40.), 4), [1, (5 + 4) / 8, (6 + 4) / 12])


class Files(unittest.TestCase):
    def test_verdicts_follow_the_rule(self):
        for k, v in read('check').items():
            left, kept = read('choices')[k]['left'], []
            for p in M.PARTS:
                x = v['parts'][p]
                ok = min(x['tours'][0], x['men'][0]) > 0 and x['late'] > 0 and p not in left
                self.assertEqual(ok, x['pass'], (k, p))
                kept += [p] if ok else []
            self.assertEqual(kept, v['kept'])
            h = v['honest']
            fair = .75 <= h['inside'] <= .85 and all(abs(r / f - 1) <= .1 for f, r in h['fives'])
            ahead = all(min(x['tours'][0], x['men'][0]) > 0 and x['late'] > 0 for x in v['beats'].values())
            self.assertEqual(v['pass'], fair and ahead and 'country' in kept)
            self.assertTrue(v['pass'], k)                                      # the page offers all four

    def test_men(self):
        men, K = read('men'), read('page')['kinds']
        self.assertGreater(len(men), 200)
        for m in men:
            for k, v in m['k'].items():
                self.assertNotIn(m['t'], v['to'])
                self.assertEqual(set(v['to']) | {m['t']}, set(K[k]['now']) | {m['t']}, m['n'])
                self.assertTrue(all(5 < x < 400 for x in v['to'].values()), m['n'])

    def test_no_betting_words(self):
        words = re.compile(r'\b(bets?|betting|wagers?|stakes?|gambl\w*|bookies?|bookmakers?|punt\w*|payouts?|jackpots?)\b', re.I)
        for f in ('away/index.html', 'assets/away.js'):
            self.assertIsNone(words.search((ROOT / f).read_text(encoding='utf-8')), f)
        self.assertNotIn('{{', (ROOT / 'away/index.html').read_text(encoding='utf-8'))

    @unittest.skipUnless(shutil.which('node'), 'needs Node')
    def test_the_words(self):
        r = subprocess.run(['node', str(ROOT / 'scripts/test_away.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])


if __name__ == '__main__':
    unittest.main()
