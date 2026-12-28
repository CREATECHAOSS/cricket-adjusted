"""Checks data/scout and the sums of scout.py on made-up men, and runs test_scout.js: python -m unittest discover -s scripts -p test_scout.py"""
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scout as S  # noqa: E402
import scout_data as D  # noqa: E402

read = lambda n: json.loads((D.ROOT / f'data/scout/{n}.json').read_text(encoding='utf-8'))  # noqa: E731


def made_up():
    """One man who plays on, one who stops, one capped too long ago, and one league man."""
    rows = [(f, f, y, t, p) for p, t, f, ys in (('a', 'India', 'TEST', np.arange(2008.1, 2016, .2)), ('b', 'India', 'ODI', np.arange(2008.1, 2010, .2)), ('c', 'India', 'TEST', np.arange(2000.1, 2012, .2)))
            for y in ys] + [('LEAGUE', 'IPL', y, 'Mumbai', 'd') for y in (2008.3, 2009.3, 2010.3)] + [('LEAGUE', 'IPL', 2009.4, 'Mumbai', 'e'), ('T20I', 'T20I', 2011.4, 'India', 'e')]
    a = pd.DataFrame(rows, columns=['fmt', 'comp', 'day', 'team', 'pid'])
    a['date'] = a.day.map(str)
    p = a.assign(bat=10., bowl=np.nan, runs=30., wkts=0., faced=40., balls=0.)
    who = pd.DataFrame({'name': list('ABCDE'), 'b': [1988., 1980., 1975., np.nan, np.nan]}, index=pd.Index(list('abcde'), name='pid'))
    return a, p, who


class Stands(unittest.TestCase):
    def test_only_the_past_is_seen(self):
        a, p, who = made_up()
        d = D.stand(a, p, who, 2010, 'capped', 2016).set_index('pid')
        self.assertEqual(sorted(d.index), ['a', 'b'])
        self.assertEqual(d.ints.to_dict(), {'a': 10, 'b': 10})
        self.assertEqual(int(d.next['a']), int(((a.pid == 'a') & (a.day >= 2010) & (a.day < 2015)).sum()))
        self.assertEqual(int(d.next['b']), 0)
        later = a.day >= 2010                                                # what happens later must not change the row
        p2 = p.copy()
        p2.loc[later, 'bat'] = -99.
        x, y = S.shape(D.stand(a, p, who, 2010, 'capped', 0), 'capped'), S.shape(D.stand(a[~later], p2, who, 2010, 'capped', 0), 'capped')
        pd.testing.assert_frame_equal(x, y)

    def test_league_men(self):
        d = D.stand(*made_up(), 2010, 'league', 0)
        self.assertEqual(d.pid.tolist(), ['e'])                              # d was there in the league's first season: he may not be new
        self.assertNotIn('age', S.shape(d, 'league'))

    def test_an_unknown_age_says_nothing(self):
        d = D.stand(*made_up(), 2010, 'capped', 0)
        x = S.shape(d.assign(age=np.nan), 'capped')
        self.assertTrue((x.age == 26).all())


class Sums(unittest.TestCase):
    def test_fit_auc_and_loss(self):
        rng = np.random.default_rng(1)
        x = pd.DataFrame({'a': rng.normal(size=4000), 'b': rng.normal(size=4000)})
        t = 1 / (1 + np.exp(-(x.a - 1)))
        y = (rng.random(4000) < t).astype(float).to_numpy()
        q = S.fit(x, y, np.ones(4000), 10)(x)
        self.assertLess(abs(q - t).max(), .08)
        w = np.ones(4000)
        self.assertGreater(S.auc(q, y, w), .7)
        self.assertAlmostEqual(S.auc(np.ones(4000), y, w), .5)
        self.assertAlmostEqual(S.auc(np.array([1., 2, 3, 4]), np.array([0., 1, 0, 1]), np.ones(4)), .75)


class Published(unittest.TestCase):
    def test_only_what_passed(self):
        r = {(t['group'], t['target']): t for t in read('test_final')}
        self.assertEqual({k for k, t in r.items() if t['passed']}, {('young', 'est'), ('late', 'est'), ('late', 'star')})
        self.assertEqual({k: t['passed'] for k, t in r.items()}, {(t['group'], t['target']): t['passed'] for t in read('test_final_first')})
        self.assertEqual((r['league', 'star']['men'], r['league', 'star']['made']), (1508, 16))                  # said on the page
        d = read('scout')
        for name, team, rows in d['men'].values():
            for q in rows:
                self.assertTrue(q[4] <= q[3] + 3 and q[3] <= q[5] + 3 and 0 <= q[3] <= 100, (name, q))
                self.assertEqual(bool(q[6]), q[1] >= 24, (name, q))                                              # no star chance for the young

    def test_frozen_copy_is_kept(self):
        f = sorted((D.ROOT / 'data/scout').glob('frozen_*.json'))
        self.assertTrue(f)
        d = json.loads(f[0].read_text(encoding='utf-8'))
        self.assertGreater(len(d['men']) + len(d['without_age']['men']), 100)

    def test_page_script(self):
        node = shutil.which('node')
        if not node:
            self.skipTest('no node')
        r = subprocess.run([node, str(D.ROOT / 'scripts/test_scout.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
