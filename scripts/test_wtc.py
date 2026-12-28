"""The Road to the Final: our table is the published one, the simulator is right where the answer is known, and the page has the tested odds."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger_model as M  # noqa: E402
import wtc_model as W  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
read = lambda f: json.loads((ROOT / 'data' / f).read_text(encoding='utf-8'))
CARDS = (ROOT / '.refresh' / 'sides' / 'TEST_match.parquet').exists()
ODDS = dict(scale=[2.6, -1., 0., 0.], home=0., draw=0., land={}, K=.08, hot=False)


def world(tests, n=3, r=None, **o):
    """Tests as (home, away, result)."""
    return dict(sides=[f'S{i}' for i in range(n)], r=r or [0.] * n, final='', tests=[dict(h=h, a=a, worth=12, docked=[], res=v) for h, a, v in tests], odds=dict(ODDS, **o))


class Table(unittest.TestCase):
    @unittest.skipUnless(CARDS, 'needs the scorecards of a refresh')
    def test_every_published_table_comes_out(self):
        cards, jobs = W.scorecards(), {}
        F = dict(sides={}, elo_home=0, draw=0, draw_land={})
        for name, C in W.cycles().items():
            tests = W.joined(name, C, cards)
            for t in tests:                                                           # as it was on the day the table was published
                if name == '2025-27' and t['date'] >= C['published_on']:
                    t['res'] = None
            jobs[name] = dict(C=W.state(tests, sorted(C['published']), F, [1, 0, 0, 0], r=0.))
        for name, got in W.run(jobs, 'tables').items():
            want = W.cycles()[name]['published']
            for t in got['table']:
                p = want[t['side']]
                self.assertEqual([t['won'], t['lost'], t['drawn'], t['docked'], t['contested'], t['points']], [p[k] for k in ('won', 'lost', 'drawn', 'docked', 'contested', 'points')], (name, t['side']))
            self.assertEqual([t['side'] for t in got['table'][:2]], list(sorted(want, key=lambda s: -want[s]['pct']))[:2], name)

    def test_level_sides_are_split_by_series_won(self):
        C = world([(0, 1, 1), (0, 1, 1), (2, 1, 1), (2, 1, 1), (0, 2, .5)], 3)
        C['tests'] += [dict(h=2, a=1, worth=12, docked=[], res=1), dict(h=1, a=0, worth=12, docked=[], res=0)]
        T = W.run(dict(x=dict(C=C)), 'ties')['x']['table']
        self.assertAlmostEqual(T[0]['pct'], T[1]['pct'])
        self.assertEqual((T[0]['side'], T[0]['series'], T[1]['series']), ('S0', 2, 1))


class Play(unittest.TestCase):
    def test_one_test_left(self):
        """0 is through. 1 has 12 of 24 and 2 has 4 of 24: 2 must win at home to 1 to pass it."""
        C = world([(0, 1, 1), (0, 1, 0), (0, 2, 1), (0, 2, .5), (0, 2, 1), (2, 1, None)], 3, r=[1., 0., .1])
        got = W.run(dict(x=dict(n=40000, C=C)), 'one')['x']
        F = dict(scale=ODDS['scale'])
        p = M.chance(F['scale'], .1, (0., 0.))
        self.assertAlmostEqual(got['each'][0]['p'][0], p[0], delta=.01)
        self.assertAlmostEqual(got['each'][0]['p'][1], p[1], delta=.01)
        self.assertAlmostEqual(sum(got['final']), 2, places=6)
        self.assertAlmostEqual(sum(got['title']) + sum(got['shared']) / 2, 1, places=6)
        for g, v in enumerate(got['each'][0]['go']):
            self.assertAlmostEqual(sum(v), 2, places=6)

    def test_equal_sides_are_equal(self):
        C = world([(a, b, None) for a in range(4) for b in range(4) if a != b] * 2, 4)
        got = W.run(dict(x=dict(n=40000, C=C)), 'even')['x']
        for v in got['final']:
            self.assertAlmostEqual(v, .5, delta=.012)

    def test_the_odds_are_the_ledgers(self):
        F = read('ledger/frozen/2027Q1-matches.json')['groups']['TEST']
        ask = [(a, b) for a in ('India', 'England', 'New Zealand') for b in ('Australia', 'Pakistan')]
        js = ("const W=require('./assets/wtc-core.js'),q=JSON.parse(require('fs').readFileSync(0,'utf8'));"
              "console.log(JSON.stringify(q.ask.map(([a,b])=>W.chance(q.O,q.r[a]-q.r[b]+q.O.home,W.size(q.O,a)))))")
        O = dict(scale=F['scale'], home=F['elo_home'], draw=F['draw'], land=F['draw_land'])
        got = json.loads(subprocess.run(['node', '-e', js], input=json.dumps(dict(ask=ask, O=O, r={k: v['r'] for k, v in F['sides'].items()})), capture_output=True, text=True, cwd=ROOT, check=True).stdout)
        for (a, b), g in zip(ask, got):
            d, _, draw = M.leads('TEST', F, a, b, a)
            np.testing.assert_allclose(g, M.chance(F['scale'], d, draw), atol=1e-9)


class Page(unittest.TestCase):
    def setUp(self):
        self.d = read('wtc/live.json')

    def test_it_adds_up(self):
        d = self.d
        self.assertAlmostEqual(sum(d['say']['final']), 2, delta=.002)
        self.assertAlmostEqual(sum(d['say']['title']) + sum(d['say']['shared']) / 2, 1, delta=.002)
        self.assertEqual([t['k'] for t in d['tests']], [i for i, t in enumerate(d['C']['tests']) if t['res'] is None])
        for t in d['tests']:                                                          # the chances after each result average out to the chance now
            for i, f in enumerate(d['say']['final']):
                self.assertAlmostEqual(sum(p * g[i] for p, g in zip(t['p'], t['go']) if g), f, delta=.001)
        for t in d['table']:
            lo, hi = d['range'][t['i']]
            self.assertLessEqual(lo, hi)
        self.assertEqual(d['last'], d['story'][-1][0])

    def test_it_passed_its_rule(self):
        c = read('wtc/check.json')
        self.assertTrue(c['passed'])
        for k in ('table', 'equal'):
            self.assertLess(c['all']['ours'], c['all'][k])
            self.assertGreaterEqual(sum(b['ours'] < b[k] for b in c['by'].values()), 2)

    def test_the_browser_gets_the_same_chances(self):
        r = subprocess.run(['node', str(ROOT / 'scripts' / 'test_wtc.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_the_frozen_copy_is_marked_right(self):
        import ledger as L
        F = L.read(L.FROZEN / 'wtc-2027.json')
        self.assertEqual(L.championship(F, None), [])
        rows = L.championship(F, dict(date='2027-06-09', teams=['Australia', 'South Africa'], winner='Australia'))
        self.assertEqual(len(rows), F['count'])
        by = {r['what']: r for r in rows}
        a = F['sides']['Australia']
        self.assertEqual((by['Australia to reach the Test Championship final']['said'], by['Australia to win the Test Championship']['guess']), (a[0], a[3]))
        self.assertAlmostEqual(by['South Africa to win the Test Championship']['said'], 1 - F['sides']['South Africa'][1], places=4)
        self.assertEqual(sum(r['result'] == 'Yes' for r in L.championship(F, dict(date='2027-06-09', teams=['Australia', 'South Africa'], winner=None))), 2)          # drawn: nobody wins it


if __name__ == '__main__':
    unittest.main()
