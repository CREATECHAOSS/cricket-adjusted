"""Checks Burnout: python -m unittest discover -s scripts -p test_burnout.py"""
import json
from pathlib import Path
import sys
import unittest

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from burnout import per_man, within  # noqa: E402

ROOT = HERE.parent
CHECK = json.loads((ROOT / 'data' / 'burnout' / 'check.json').read_text(encoding='utf-8'))


def matches(days, bowled=60):
    d = pd.to_datetime(days)
    return pd.DataFrame(dict(mid=[str(i) for i in range(len(d))], pid='x', day=d, start=d, bowled=bowled, faced=0, made=0, side='India', comp='ODI', fmt='ODI', c=50., w=1., par_c=50., par_w=1.))


class Loads(unittest.TestCase):
    def test_a_load_counts_the_days_before_and_never_the_match_itself(self):
        m = per_man(matches(['2015-01-01', '2015-01-05', '2015-01-20', '2015-06-01']), {}, 1990.)
        self.assertEqual(m.b7.tolist(), [0, 60, 0, 0])
        self.assertEqual(m.b28.tolist(), [0, 60, 120, 0])
        self.assertEqual(m.career.tolist(), [0, 60, 120, 180])
        self.assertEqual(m.e_b28.tolist(), [60, 120, 180, 60])

    def test_his_record_holds_only_earlier_matches(self):
        g = matches(['2015-01-01', '2015-02-01', '2015-03-01'])
        g.loc[2, 'c'] = 500.
        self.assertTrue((per_man(g, {}, 1990.).lvl == 0).all())

    def test_an_absence_needs_his_side_to_be_playing(self):
        st = pd.to_datetime(['2015-01-01', '2015-02-01', '2015-02-05', '2015-02-09', '2015-02-13', '2015-12-01']).to_numpy('datetime64[D]').astype(int)
        for fixtures, away in ((st, 1), (st[[0, 5]], 0)):
            m = per_man(matches(['2015-01-01', '2015-12-01']), {'India': (fixtures, np.array(['ODI'] * len(fixtures)))}, 1990.)
            self.assertEqual(m.away.iloc[0], away)


class OwnFigures(unittest.TestCase):
    def test_good_men_bowling_more_is_not_mistaken_for_a_benefit(self):
        rng = np.random.default_rng(0)
        man = np.repeat(np.arange(200), 40)
        good = rng.normal(0, 5, 200)[man]
        load = 3 + .3 * good + rng.normal(0, 1, len(man))
        d = pd.DataFrame(dict(pid=man, grp=man, load=load, z=rng.normal(size=len(man))))
        got = within(d, pd.Series(good - 2 * load + rng.normal(0, 5, len(man))), np.ones(len(d)), ['load'], 200, ['z'])['load']
        self.assertTrue(got[1] < -2 < got[2], got)


class WrittenUp(unittest.TestCase):
    def test_nothing_passed_and_there_is_no_page(self):
        P = CHECK['men']['Pace']
        for x in (P['form']['load'], P['absence']['load'], P['decline']['still there']['load'], P['decline']['level']['load']):
            self.assertGreater(x[3], .025)
        self.assertFalse(any(CHECK['verdict'].values()) or CHECK['page'])
        self.assertFalse((ROOT / 'burnout').exists())

    def test_the_write_up_quotes_the_file(self):
        text, P = (ROOT / 'README.md').read_text(encoding='utf-8'), CHECK['men']['Pace']
        for x in (P['form']['load'], P['absence']['load'], P['decline']['still there']['load'], P['decline']['level']['load']):
            self.assertIn(f'| {x[0]:+.2f}% | {x[1]:+.2f}% to {x[2]:+.2f}% |', text)


if __name__ == '__main__':
    unittest.main()
