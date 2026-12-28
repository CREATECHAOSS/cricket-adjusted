"""Checks for The Selectors on made-up records and on the page's own files: python -m unittest discover -s scripts -p test_selectors.py"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

import selectors_judge as judge
import selectors_model as model
import selectors_picks as picks

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data/selectors'


def record(rows):
    """[pid, date, format, bat, bowl] as the performance table has it."""
    x = pd.DataFrame(rows, columns=['pid', 'date', 'fmt', 'bat', 'bowl'])
    return x.assign(faced=30., runs=20., balls=np.where(x.bowl.notna(), 120., np.nan))


class Forecast(unittest.TestCase):
    def test_nothing_from_the_day_or_later_is_used(self):
        rng = np.random.default_rng(1)
        rows = [['a', f'20{y:02}-0{m}-01', 'TEST', float(rng.normal()), np.nan] for y in range(1, 9) for m in range(1, 7)]
        people = pd.DataFrame(dict(pid=['a'], born=['1980-01-01']))
        ask = pd.DataFrame(dict(pid=['a'], date=['2005-03-01']))

        def known(rows):
            p = record(rows)
            return model.features(ask, model.states(p, 'bat'), people, model.used(p))
        changed = [[p, d, f, 1000. if d >= '2005-03-01' else b, w] for p, d, f, b, w in rows]
        pd.testing.assert_frame_equal(known(rows), known(changed))
        early = known([r for r in rows if r[1] < '2005-03-01'])
        pd.testing.assert_frame_equal(known(rows), early)
        self.assertEqual(early.TEST_n[0], 26)

    def test_the_memories_are_means_pulled_to_nought(self):
        p = record([['a', f'2001-01-{d:02}', 'TEST', 10., np.nan] for d in range(1, 13)] + [['b', '2001-01-01', 'TEST', -4., np.nan]])
        s = model.states(p, 'bat').set_index(['pid', 'n'])
        self.assertAlmostEqual(s.loc[('a', 12), 'all'], 120 / (12 + model.PULL['TEST']))
        self.assertAlmostEqual(s.loc[('a', 12), 'ten'], 100 / (10 + model.PULL['TEST'] / 3))
        self.assertAlmostEqual(s.loc[('b', 1), 'h15'], -4 / (1 + model.PULL['TEST']))

    def test_a_better_forecast_scores_better_and_an_equal_one_does_not(self):
        rng = np.random.default_rng(2)
        t = rng.normal(0, 1, 4000)
        r = pd.DataFrame(dict(pid=np.arange(4000) % 200, y=t + rng.normal(0, 3, 4000), simple=t * .3, model=t, flat=0., plain=0.))
        self.assertGreater(model.score(r, times=100)['low'], 0)
        same = model.score(r.assign(model=r.simple + rng.normal(0, .5, 4000)), times=100)
        self.assertLess(same['high'], .1)


class Picks(unittest.TestCase):
    def side(self):
        """Forty matches of a side of one kept man and one left out for matches 10 to 19."""
        rows = []
        for i in range(40):
            date = f'20{10 + i // 12}-{i % 12 + 1:02}-01'
            gone = 10 <= i < 20
            for pid, picked, worth, did in (('out', not gone, 5., 8.), ('kept', True, 1., 2.)):
                rows.append(dict(fmt='TEST', team='X', date=date, opp='Y', pid=pid, picked=picked, worth=worth, did=did if picked else 0., role='batter', since=10, until=10, capped=True))
        return pd.DataFrame(rows)

    def test_a_long_absence_is_a_drop_and_is_set_beside_the_man_kept(self):
        s = picks.spells(self.side())
        s = s[s.next.notna()]
        self.assertEqual((len(s), s.pid[0], s.missed[0], s.instead[0]), (1, 'out', 10, 'kept'))
        self.assertEqual((s.margin[0], s.back[0], s.back_n[0], s.stead[0]), (4., 8., 10, 2.))
        a = picks.against(self.side())
        self.assertEqual(len(a), 10)
        self.assertTrue((a.margin == 4).all())

    def test_the_gain_counts_matches_not_men(self):
        q = pd.DataFrame(dict(pid=['a', 'b'], margin=[2., 4.], back=[10., -20.], back_n=[9, 1], stead=[0., 0.], stead_n=[10, 10]))
        self.assertAlmostEqual(judge.made(judge.moments(q).sum(0)[None])[0, 2], 7.)

    def test_countries_that_differ_repeat_and_countries_that_do_not_do_not(self):
        rng = np.random.default_rng(3)
        g = pd.DataFrame([dict(fmt=f, team=t, year=y, a=i + rng.normal(0, 1), b=rng.normal()) for f in ('TEST', 'ODI') for i, t in enumerate('ABCDEFGH') for y in range(2015, 2025) for _ in range(5)])
        self.assertLess(judge.repeats(g, 'a', 200)['chance'], .02)
        self.assertGreater(judge.repeats(g, 'b', 200)['chance'], .02)


class Page(unittest.TestCase):
    def test_every_side_has_its_men_and_the_words_match_the_run(self):
        page, players = (json.loads((DATA / f'{n}.json').read_text(encoding='utf-8')) for n in ('page', 'players'))
        self.assertEqual(page['check'], json.loads((DATA / 'check.json').read_text(encoding='utf-8')))
        sides, thin, seen = 0, 0, set()
        for f in DATA.glob('*-*.json'):
            d = json.loads(f.read_text(encoding='utf-8'))
            for date, opp, n in d['matches']:
                self.assertEqual(len(n) % 4, 0)
                picked = [n[k] for k in range(0, len(n), 4) if n[k + 1] < 5]
                self.assertEqual(len(picked), len(set(picked)))
                self.assertLessEqual(len(picked), 13)
                thin += len(picked) < 11
                sides += 1
            seen |= {m[1] for m in d['men']}
        self.assertEqual(sides, page['total']['matches'])
        self.assertLess(thin / sides, .02)
        self.assertEqual(seen, {p[1] for p in players})
        for f in ('TEST', 'ODI', 'T20I'):
            self.assertIn(page['start'][f], seen)

    def test_the_page_says_no_more_than_the_run_allows(self):
        c, html = json.loads((DATA / 'check.json').read_text(encoding='utf-8')), (ROOT / 'selectors/index.html').read_text(encoding='utf-8')
        self.assertFalse(c['together']['b'], 'the numbers now clearly beat selectors: the page has to be rewritten')
        self.assertFalse(c['league']['passed'])
        self.assertTrue(all(c['projections'][f'{f} bat']['passed'] for f in ('TEST', 'ODI', 'T20I')))
        self.assertLess(c['countries']['order']['chance'], .05)
        self.assertIn('not by enough to rule out luck', html)
        self.assertIsNone(re.search(r'\{\{', html))

    @unittest.skipUnless(shutil.which('node'), 'Node is not installed')
    def test_the_page_script(self):
        r = subprocess.run(['node', str(ROOT / 'scripts/test_selectors.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
