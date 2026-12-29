"""Checks The Record Book: python -m unittest discover -s scripts -p test_records.py"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import records as Q  # noqa: E402
from records_gen import KEYS, Fit, data, draw, forward, nth, real, spread  # noqa: E402

CHECK = json.loads((HERE.parent / 'data' / 'records' / 'check.json').read_text(encoding='utf-8'))
PAGE = json.loads((HERE.parent / 'data' / 'records' / 'records.json').read_text(encoding='utf-8'))


class Generator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f = Fit(data('ipl'), 2016)

    def test_known_records(self):
        r, d = real(data('test')), data('test')
        self.assertEqual([r[k][0] for k in ('score', 'mwickets', 'wickets', 'mruns', 'hundreds')], [400, 19, 800, 456, 51])
        self.assertAlmostEqual(r['average'][0], 99.94, 2)
        self.assertEqual(d.show[r['average'][1]], 'Donald Bradman')

    def test_a_fit_sees_nothing_after_its_date(self):
        d = data('ipl')
        later = d.year[d.I[:, 1]] > 2016
        kept = d.I
        try:
            d.I = d.I.copy()
            d.I[later, 3] = 500
            g = Fit(d, 2016)
        finally:
            d.I = kept
        for a, b in ((self.f.par, g.par), (self.f.Go, g.Go), (self.f.pools, g.pools), (self.f.levels[0].mean, g.levels[0].mean), (self.f.even, g.even)):
            self.assertTrue(np.array_equal(a, b))

    def test_a_record_never_goes_down_and_longer_is_further(self):
        now, near, _ = forward(self.f, 2, 40, 3)
        _, far, who = forward(self.f, 6, 40, 3)
        for k in KEYS:
            self.assertTrue((near[k] >= now[k]).all(), k)
            self.assertTrue(k in ('average', 'nohundred') or (far[k] >= near[k]).all(), k)                         # the same futures, played on
            self.assertTrue(((far[k] > now[k]) == (who[k] != -1)).all(), k)

    def test_an_innings_averages_what_his_level_says(self):
        r, out = self.f.innings(np.random.default_rng(1), np.full(200000, 30.), np.full(200000, 2))
        self.assertAlmostEqual(r.sum() / out.sum(), 30, delta=1.5)

    def test_the_spread_of_levels_is_found_again(self):
        g = np.random.default_rng(2)
        v = np.full(4000, .02)
        mu, lo, up = spread(draw(g, np.full(4000, .1), .4, .15) + g.normal(0, .02 ** .5, 4000), v)
        self.assertAlmostEqual(mu, .1, delta=.07)
        self.assertAlmostEqual(lo, .4, delta=.07)
        self.assertAlmostEqual(up, .15, delta=.05)

    def test_nth_counts_men_not_rows(self):
        x = np.array([[0, 5, 9, 0], [0, 5, 8, 1], [0, 6, 7, 0], [1, 5, 3, 0]], float)
        self.assertEqual(nth(x, 2, 1).tolist(), [9, 3])
        self.assertEqual(nth(x, 2, 2)[0], 7)
        self.assertTrue(np.isnan(nth(x, 2, 2)[1]))


class Published(unittest.TestCase):
    def test_the_verdict_follows_from_the_saved_forecasts(self):
        rows = CHECK['rows']
        blocks = [[r for r in rows if (r['fmt'], r['cut']) == k] for k in Q.LATER]
        again = Q.judge(blocks)
        for k in ('n', 'fell', 'said', 'inside', 'loss', 'far', 'lead', 'rules', 'passed'):
            self.assertEqual(json.loads(json.dumps(again[k])), CHECK[k], k)
        self.assertTrue(CHECK['passed'])

    def test_what_happened_is_what_the_scorecards_say(self):
        for fmt, cut in Q.LATER[::3]:
            now, then = real(data(fmt), cut), real(data(fmt), cut + Q.YEARS)
            for r in (r for r in CHECK['rows'] if (r['fmt'], r['cut']) == (fmt, cut)):
                self.assertAlmostEqual(r['now'], now[r['key']][0], 1)
                self.assertEqual(r['fell'], int(then[r['key']][0] > now[r['key']][0] + 1e-9), r)

    def test_the_page_wears_the_sites_colours(self):
        self.assertIn('id="records-app" data-theme="editorial"', (HERE.parent / 'records' / 'index.html').read_text(encoding='utf-8'))

    def test_the_page_file(self):
        for f, v in PAGE['formats'].items():
            for r in v['records']:
                self.assertEqual(r['steps'][-1][1], r['value'])
                self.assertNotEqual('freak' in r, 'off' in r)                     # judged, or it says why not
                p = [n['p'] for n in r.get('next', [])]
                self.assertEqual(p, sorted(p), (f, r['key']))
            self.assertTrue(all(len(b) == len(v['booked']) for b in v['books']))
        for f, gone in Q.UNSURE.items():                                    # what our files can't settle isn't shown
            self.assertFalse(set(gone) & ({r['key'] for r in PAGE['formats'][f]['records']} | set(PAGE['formats'][f]['booked'])))
        test = {r['key']: r for r in PAGE['formats']['test']['records']}
        self.assertNotIn('freak', test['average'])                                # Bradman: the replays can't judge it
        self.assertNotIn('next', test['spell'])
        theirs = json.loads((HERE.parent / 'data' / 'careers' / 'records.json').read_text(encoding='utf-8'))['records']
        root = next(m[1] for r in theirs if r[:2] == ['test', 'World'] for m in r[6] if m[0] == 'Joe Root')
        self.assertEqual(test['runs']['theirs']['Joe Root'], root)

    @unittest.skipUnless(shutil.which('node'), 'node is not here')
    def test_the_page_script(self):
        r = subprocess.run(['node', str(HERE / 'test_records.js')], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
