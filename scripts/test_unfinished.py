"""Unfinished Business: the model on made-up scores, the files against their own rule, then the page's words.  python scripts/test_unfinished.py"""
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
import unfinished as U  # noqa: E402

read = lambda f: json.loads((ROOT / f'data/unfinished/{f}.json').read_text(encoding='utf-8'))


class Model(unittest.TestCase):
    def setUp(self):
        m = read('model')
        self.fit = m['model'], np.array(m['wickets']), np.array(m['innings']), np.array(m['last'])

    def ask(self, inn, lead, wkts, edge=0.):
        """The side batting's chance: 300 all out has been usual."""
        done = {0: (0, 0), 1: (300, 10), 2: (600, 20), 3: (900, 30)}[inn]
        d = pd.DataFrame(dict(r0=[done[0] // 2], k0=done[1] // 2, r1=done[0] - done[0] // 2, k1=done[1] - done[1] // 2, inn=inn, side=0, wkts=wkts, usual=32., edge=edge))
        d['lead'] = lead
        return float(U.say(self.fit, d)[0])

    def test_sense(self):
        self.assertGreater(self.ask(3, -5, 2), .95)
        self.assertLess(self.ask(3, -150, 9), .05)
        for inn, lead in ((1, -100), (2, 100), (3, -150)):
            p = [self.ask(inn, lead, w) for w in range(10)]
            self.assertEqual(p, sorted(p, reverse=True))                              # a wicket never helps
        p = [self.ask(3, -n, 5) for n in range(1, 300, 20)]
        self.assertEqual(p, sorted(p, reverse=True))
        self.assertGreater(self.ask(2, 50, 3, 1.), self.ask(2, 50, 3, -1.))
        self.assertTrue(.35 < self.ask(0, 0, 0) < .65)

    def test_weights_make_stops_look_like_draws(self):
        r = np.random.default_rng(0)
        d = pd.DataFrame(dict(inn=r.integers(0, 4, 4000), wkts=r.integers(0, 10, 4000), lead=0))
        e = pd.DataFrame(dict(inn=[3] * 80 + [2] * 20, wkts=8, lead=0))
        w, miss = U.like(d, e)
        self.assertEqual(miss, 0)
        self.assertEqual(w[(d.inn < 2).to_numpy()].sum(), 0)
        self.assertGreater(w[(d.inn == 3).to_numpy()].sum(), 0)

    def test_series_are_reckoned_by_hand(self):
        h = pd.DataFrame(dict(date=['2000-01-01', '2000-01-10', '2000-06-01'], t1=['A', 'B', 'A'], t2=['B', 'A', 'B'], country='A', winner=['A', '', '']))
        e = pd.DataFrame(dict(test=[1, 2], first=['B', 'A'], p=[.75, .5]))
        a, b = U.reckon(h, e)
        self.assertEqual((a['won'], a['now'], a['drawn']), ([1, 0], 0, 1))
        self.assertEqual([round(v, 6) for v in a['P']], [.25, .75, 0])                # B wins the draw three times in four: level
        self.assertEqual(b['P'], [.5, 0, .5])


class Files(unittest.TestCase):
    def test_verdicts_follow_the_rule(self):
        c = read('check')
        for g in 'AB':
            v = c[g]
            self.assertTrue(all(v['ahead'][k][1] > 0 for k in ('50-50', 'leader', v['strength'])))
            self.assertTrue(v['slope'][1] <= 1 <= v['slope'][2] and all(f['was'][1] <= f['said'] <= f['was'][2] for f in v['fifths']))
            self.assertTrue(all(v['rules'].values()))
        self.assertFalse(c['day']['who'][1] <= 1 <= c['day']['who'][2])                   # one more day failed, and stays off the page
        self.assertFalse(all(c['day']['rules'].values()))

    def test_the_page_file(self):
        p = read('page')
        h = json.loads((ROOT / 'data/tests/hist_tests_box.json').read_text(encoding='utf-8'))
        at = {k: i for i, k in enumerate(h['match_cols'])}
        drawn = {m[at['test_no']] for m in h['matches'] if 'drawn' in str(m[at['result']]).lower() and m[at['date']] <= p['last']}
        mine = [r[5] for r in p['rows']]
        self.assertEqual(len(mine), len(set(mine)))
        self.assertTrue(set(mine) <= drawn)
        self.assertEqual(len(drawn - set(mine)), p['missing'])
        for r in p['rows']:
            self.assertTrue(0 < r[11] <= r[10] <= r[12] < 100, r)
        for s in p['series']:
            self.assertAlmostEqual(sum(s[7:]), 100, delta=.3)
        self.assertEqual(sum(e[1] for e in p['eras']), len(mine))
        for e in p['eras']:
            self.assertEqual(e[1], sum(e[2:]))
        self.assertEqual(sum(s[1] for s in p['sides']), 2 * len(mine))

    def test_no_betting_words(self):
        words = re.compile(r'\b(bets?|betting|wagers?|stakes?|gambl\w*|bookies?|bookmakers?|punt\w*|payouts?|jackpots?)\b', re.I)
        for f in ('unfinished/index.html', 'assets/unfinished.js'):
            self.assertIsNone(words.search((ROOT / f).read_text(encoding='utf-8')), f)

    @unittest.skipUnless(shutil.which('node'), 'needs Node')
    def test_the_words(self):
        r = subprocess.run(['node', str(ROOT / 'scripts/test_unfinished.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])


if __name__ == '__main__':
    unittest.main()
