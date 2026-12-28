"""Checks for The Arms Race: the sums, the frozen forecast, and that the page says only what passed."""
import datetime
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import arms_data as D  # noqa: E402
import arms_model as M  # noqa: E402
import arms_why as W  # noqa: E402

read = lambda p: json.loads((ROOT / p).read_text(encoding='utf-8'))


def made_up(rng, n=9000, comps=2):
    """Balls where each man, ground and season adds a known amount."""
    d = pd.DataFrame(dict(comp=rng.choice(['A', 'B'][:comps], n), season=rng.choice([2016, 2025], n), striker_id=rng.integers(0, 12, n).astype(str), bowler_id=rng.integers(0, 12, n).astype(str),
                          venue=rng.integers(0, 4, n).astype(str), over=rng.integers(0, 20, n), inn=rng.integers(0, 2, n), down=rng.integers(0, 5, n)))
    d['y'] = 1. + .4 * (d.season == 2025) + .05 * d.striker_id.astype(int) + rng.normal(0, .1, n)
    return d


class Sums(unittest.TestCase):
    def test_a_rate_and_its_error(self):
        v, se, n = D.ratio(np.array([10., 20.]), np.array([10., 10.]), 6)
        self.assertEqual((v, n), (9, 2))
        self.assertAlmostEqual(se, 6 * np.sqrt(100) / 20)

    def test_the_breakdown_finds_what_was_put_in(self):
        d = made_up(np.random.default_rng(1))
        v = W.fit(W.design(d), d.y.to_numpy(), np.ones(len(d), bool))
        self.assertAlmostEqual(sum(v.values())[0] + d.y.mean(), d.y[0], delta=.5)
        s = pd.Series(v['season']).groupby(d.season).mean()
        self.assertAlmostEqual(s[2025] - s[2016], .4, delta=.02)

    def test_a_forecast_reads_nothing_later(self):
        r = pd.DataFrame([dict(comp=c, season=y, value=5 + .2 * (y - 2010) + k, se=.1) for k, c in enumerate('AB') for y in range(2010, 2020)])
        a, _ = M.forecast(r, 2016, 2, draws=300)
        b, _ = M.forecast(r[r.season <= 2016], 2016, 2, draws=300)
        self.assertTrue(np.array_equal(a['A'], b['A']))
        self.assertTrue(6 < np.median(a['A'][:, 0]) < 6.8)

    def test_the_fate_of_an_idea(self):
        t = lambda f: pd.DataFrame([dict(comp=c, season=y, mean=f(y), se=.005) for c in 'AB' for y in range(2008, 2027)])
        self.assertEqual(W.fate(t(lambda y: .1 + .01 * (y - 2008)))['word'], 'spread')
        self.assertEqual(W.fate(t(lambda y: .3 - .01 * (y - 2008)))['word'], 'went away')
        self.assertEqual(W.fate(t(lambda y: .3 - .02 * abs(y - 2017)))['word'], 'died out')
        self.assertEqual(W.fate(t(lambda y: .3))['word'], 'no clear change')


class Files(unittest.TestCase):
    def test_only_what_passed_is_forecast(self):
        c, F = read('data/arms-race/check.json')['forecast'], read('data/ledger/frozen/t20-pace-2026.json')
        self.assertEqual({r[0] for r in F['rows']}, {k for k, v in c.items() if v['passed']})
        self.assertEqual(set(F['measures']), {r[0] for r in F['rows']})
        self.assertTrue(all(0 < lo < mid < hi and 2027 <= y <= 2029 for _, _, y, lo, mid, hi, _ in F['rows']))
        self.assertEqual(len(F['rows']), F['count'])
        for v in c.values():
            self.assertEqual(v['passed'], v['error'] < min(v['same'], v['line']) and min(v['sure']) >= .9 and .7 <= v['held'] <= .9)

    def test_the_seasons(self):
        d = read('data/arms-race/seasons.json')
        s = {tuple(r[:3]): r[3] for r in d['rows']}
        self.assertEqual(len(s), len(d['rows']))
        self.assertAlmostEqual(s['par', 'IPL', 2008], 163, delta=1)
        self.assertAlmostEqual(s['rr', 'IPL', 2026], 9.8, delta=.6)
        for r in read('data/ledger/frozen/t20-pace-2026.json')['rows']:
            self.assertAlmostEqual(s[r[0], r[1], 2026], r[6], delta=.15)                # a corrected scorecard may move it a little

    def test_ahead_of_their_time(self):
        a = read('data/arms-race/race.json')['ahead']
        for k in ('six', 'power'):
            level = {int(y): v for y, v in a[k]['level'].items()}
            for n, y, rate, then, c in a[k]['caught']:
                self.assertTrue(rate > then and c >= y + 3 and level[c] >= rate - .06 * (1 if k == 'six' else 10), n)
            for n, y, rate, then, c in a[k]['waiting']:
                self.assertTrue(c is None and rate > max(v for q, v in level.items() if q > y) - .06 * (1 if k == 'six' else 10), n)

    def test_the_ledger_marks_it(self):
        import ledger as L
        F = read('data/ledger/frozen/t20-pace-2026.json')
        self.assertEqual(L.mark_pace(F, datetime.date(2028, 1, 5)), {})
        F['rows'] = [['rr_mid', 'IPL', 2026, 8., 9., 10., 9.1]]
        got = L.mark_pace(F, datetime.date(2028, 1, 20))['ranges'][0]
        self.assertEqual(got['of'], 'rr_mid')
        self.assertTrue(5 < got['real'] < 12)

    def test_what_the_page_says(self):
        t = re.sub(r'\s+', ' ', (ROOT / 'arms-race/index.html').read_text(encoding='utf-8'))
        self.assertNotIn('{{', t)
        for x in ('We can’t put a date on it', 'The impact sub: can’t tell', 'can’t find that they took more risk', 'Sides aren’t listed', 'we name nobody'):
            self.assertIn(x, t)
        c = read('data/arms-race/check.json')['ahead']
        self.assertEqual({k for k, v in c.items() if v['passed']}, {'striker_id:six', 'striker_id:power'})

    @unittest.skipUnless(shutil.which('node'), 'needs node')
    def test_the_sums_on_the_page(self):
        r = subprocess.run(['node', str(ROOT / 'scripts/test_arms.js')], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
