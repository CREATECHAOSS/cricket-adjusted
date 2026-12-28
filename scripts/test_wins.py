"""Checks data/wins and the sums of wins.py, and runs test_wins.js: python -m unittest discover -s scripts -p test_wins.py

The model itself needs the match tables that wins_data.py makes from raw/, which GitHub doesn't have; those tests are skipped there.
"""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import wins  # noqa: E402
import packed  # noqa: E402
import wins_data  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
read = lambda name: packed.loads((ROOT / 'data' / 'wins' / f'{name}.json').read_text(encoding='utf-8'))
HERE = (wins_data.OUT / 'TEST_match.parquet').exists()


class Data(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d, cls.y, cls.check = read('players'), read('years'), read('check')
        cls.c = {k: i for i, k in enumerate(cls.d['cols'])}

    def man(self, name, fmt):
        rows = [dict(zip(self.d['cols'], p[3][fmt])) for p in self.d['players'] if p[1] == name and fmt in p[3]]
        self.assertEqual(len(rows), 1, name)
        return rows[0]

    def test_the_records_are_the_known_ones(self):
        for name, fmt, want in (('Donald Bradman', 'TEST', dict(n=52, runs=6996, outs=70, first=1928, last=1948)), ('Muthiah Muralidaran', 'TEST', dict(wkts=795)),
                                ('Sachin Tendulkar', 'TEST', dict(n=200, runs=15921, last=2013)), ('Shane Warne', 'TEST', dict(wkts=702))):
            m = self.man(name, fmt)
            for k, v in want.items():
                self.assertEqual(m[k], v, f'{name} {k}')                       # Murali took five more, and Warne six more, for or against World XIs

    def test_every_row_makes_sense(self):
        c = self.c
        self.assertEqual(len({p[0] for p in self.d['players']}), len(self.d['players']))
        for pid, name, teams, f in self.d['players']:
            self.assertTrue(name and name[0] not in 'ck' or ':' not in name, name)
            self.assertTrue(teams and all(0 <= t < len(self.d['teams']) for t in teams))
            for fmt, r in f.items():
                self.assertEqual(len(r), len(self.d['cols']))
                self.assertGreaterEqual(r[c['n']], self.d['meta']['least'], name)
                self.assertLessEqual(r[c['won']] + r[c['drew']], r[c['n']], name)
                self.assertLessEqual(r[c['first']], r[c['last']])
                self.assertGreater(r[c['half']], 0, name)
                self.assertLess(abs(r[c['bat']] + r[c['bowl']]), .12 * r[c['n']], f'{name} {fmt}: nobody is worth more than this')

    def test_years_go_with_players(self):
        self.assertEqual(len(self.y['players']), len(self.d['players']))
        for p, f in zip(self.d['players'], self.y['players']):
            self.assertEqual(set(p[3]), set(f), p[1])

    def test_only_formats_that_passed_are_published(self):
        published = {f for p in self.d['players'] for f in p[3]}
        self.assertEqual(published, set(self.d['meta']['formats']))
        self.assertEqual(published, {f for f, v in self.check.items() if v.get('passed')})
        self.assertFalse(self.check['leagues']['passed'])

    def test_the_verdicts_follow_from_the_figures(self):
        for fmt in ('TEST', 'ODI', 'T20I', 'leagues'):
            v = self.check[fmt]
            beats = lambda f: f['wins'] < min(f['results'], f['averages'])
            ok = min(v['adds']['r'], v['adds_last']['r']) >= .75 and beats(v['forecast']) and beats(v.get('second', v['last'])) and 0 < v['missing']['lo'] <= 1 <= v['missing']['hi']
            self.assertEqual(ok, v['passed'], fmt)

    def test_what_the_page_says_in_words(self):
        k = self.check
        self.assertGreater(k['TEST']['last']['wins'], max(k['TEST']['last'][x] for x in ('results', 'averages')), 'Tests did worse at first')
        for f in ('ODI', 'T20I'):
            self.assertLess(k[f]['last']['wins'], min(k[f]['last'][x] for x in ('results', 'averages')))
        self.assertLess(k['ODI']['last']['coin'], min(k['ODI']['last'][x] for x in ('results', 'averages', 'wins')), 'backing the home side was better')
        looks = [v[w] for v in k.values() for w in ('forecast', 'last', 'second') if w in v]
        self.assertTrue(all(x['elo'] < x['wins'] for x in looks), 'every past result beats player wins everywhere')
        self.assertTrue(all(k['leagues']['last'][x] >= k['leagues']['last']['coin'] - .05 for x in ('results', 'averages', 'wins')))
        self.assertLess(self.man('Sachin Tendulkar', 'ODI')['bowl'], 0)
        pitch = self.d['meta']['formats']['TEST']['by_pitch']
        self.assertTrue(pitch['20'] > pitch['30'] > pitch['45'])
        self.assertTrue(all(.35 < f['stand_ins'] < .5 for f in self.d['meta']['formats'].values()))

    @unittest.skipUnless(shutil.which('node'), 'needs Node')
    def test_page_sums(self):
        r = subprocess.run([shutil.which('node'), str(Path(__file__).with_name('test_wins.js'))], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


@unittest.skipUnless(HERE, 'needs scripts/wins_data.py')
class Model(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.T = wins.Table('TEST')
        cls.V = wins.value(cls.T)
        cls.x = wins.per_match(cls.T, cls.V)

    def test_both_sides_are_there(self):
        n = self.x.groupby(['m', 'side']).size()
        self.assertEqual(len(n), 2 * self.T.M)
        self.assertTrue(n.between(9, 13).all())

    def test_the_file_is_what_the_model_says(self):
        d = read('players')
        by = self.x.groupby('pid').wins.sum()
        c = {k: i for i, k in enumerate(d['cols'])}
        for p in d['players'][:200]:
            if 'TEST' in p[3]:
                self.assertAlmostEqual(by[p[0]], p[3]['TEST'][c['bat']] + p[3]['TEST'][c['bowl']], delta=.02, msg=p[1])

    def test_a_side_with_the_better_men_wins(self):
        side = self.x.groupby(['m', 'side']).wins.sum().unstack()
        lead, res = side[0] - side[1], self.T.m.res.to_numpy()
        on = np.isin(res, (0, 1))
        self.assertGreater(np.mean((lead.to_numpy()[on] > 0) == (res[on] == 1)), .9)


if __name__ == '__main__':
    unittest.main()
