"""The Umpires: the model finds an effect that is there and none that isn't, and the published check follows its own rule."""
import json
from pathlib import Path
import unittest

import numpy as np
import pandas as pd

import umpires as U
from umpires_data import COUNTRY

read = lambda f: json.loads((U.DATA / f'{f}.json').read_text(encoding='utf-8'))  # noqa: E731


def made_up(effect, seed=1, matches=500):
    """Wickets where home umpires multiply the visitors' odds of lbw by exp(effect), on grounds and days that differ."""
    r = np.random.default_rng(seed)
    n = matches * 34
    mid = np.repeat(np.arange(matches), 34)
    homes, day, year = r.integers(0, 3, matches), r.normal(0, .25, matches), 1980 + np.arange(matches) // 25
    w = pd.DataFrame(dict(mid=mid.astype(str), inn=r.integers(1, 5, n), pos=r.integers(1, 12, n), pid=r.integers(0, 300, n).astype(str), year=year[mid], fmt='TEST',
                          host=np.array(['A', 'B', 'C'])[mid % 3], spin=.4, n_home=homes[mid], drs=False, a=r.random(n) < .5))
    w['t'], w['field'], w['bat'] = (w.year - 1998) / 10, np.where(w.a, 'H', 'V'), np.where(w.a, 'V', 'H')
    w['cell'] = pd.Categorical(w.host + (w.year // 10).astype(str))
    p = 1 / (1 + np.exp(1.5 - day[mid] - effect * w.a * w.n_home / 2))
    return w, (r.random(n) < p).astype(float)


class Model(unittest.TestCase):
    def test_finds_what_is_there_and_nothing_else(self):
        for effect in (0, .5):
            r = U.fit(*made_up(effect), ['away', 'trend', 'home'])
            self.assertLess(abs(r['b']['home'] - effect), 2.6 * r['se']['home'], effect)
            self.assertLess(r['se']['home'], .13)

    def test_average_by_precision(self):
        self.assertEqual(U.together([(.2, .1), (.2, .1)])[0], .2)
        self.assertAlmostEqual(U.together([(0, .1), (.3, .2)])[0], .06, 3)


class Rule(unittest.TestCase):
    def test_the_check_follows_the_rule(self):
        c = read('check')
        e = {k: v['both'] for k, v in c['parts'].items()}
        self.assertEqual(c['holds']['lbw'], e['lbw'][1] > 0 and e['lbw'][0] >= np.log(1.05))
        self.assertEqual(c['holds']['fade'], c['foretell'][0] > 0)
        self.assertEqual(c['holds']['control'], min(e['bowled'][0], e['caught'][0]) >= e['lbw'][0] / 2 and abs(e['control'][0]) < e['lbw'][0] / 2)
        self.assertFalse(set(c['kept']) & set(U.DEVELOP))

    def test_no_page_unless_it_held(self):
        self.assertTrue(all(read('check')['holds'].values()) or not (U.ROOT / 'umpires' / 'index.html').exists())

    def test_no_umpire_is_named_in_the_results(self):
        text = (U.DATA / 'check.json').read_text(encoding='utf-8') + (U.DATA / 'after.json').read_text(encoding='utf-8')
        self.assertFalse([n for n in COUNTRY if n in text])


if __name__ == '__main__':
    unittest.main()
