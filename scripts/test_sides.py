"""Checks data/sides and the rating of sides.py, and runs test_sides.js: python -m unittest discover -s scripts -p test_sides.py

The model itself needs the match tables that sides_data.py makes from raw/, which GitHub doesn't have; those tests are skipped there.
"""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from types import SimpleNamespace
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sides  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
read = lambda name: json.loads((ROOT / 'data' / 'sides' / f'{name}.json').read_text(encoding='utf-8'))
HERE = (sides.DATA / 'ODI_match.parquet').exists()


def made_up(n=600, seed=3):
    """Three sides of known strength, meeting every ten days."""
    rng = np.random.default_rng(seed)
    a = rng.integers(0, 3, n)
    b = (a + rng.integers(1, 3, n)) % 3
    power = np.array([.3, 0., -.3])
    z = power[a] - power[b] + rng.normal(0, .35, n)
    return SimpleNamespace(teams=['A', 'B', 'C'], lands=['x'], comps=['T'], M=n, a=a, b=b, land=np.zeros(n, int), comp=np.zeros(n, int), home=np.zeros(n),
                           day=np.arange(n) * 10, res=(z > 0).astype(float), z=z, late=np.zeros(3))


class Data(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.odi, cls.leagues, cls.check = read('odi'), read('leagues'), read('check')

    def test_only_what_passed_is_published(self):
        self.assertEqual({k: v['passed'] for k, v in self.check.items()}, {'TEST': False, 'ODI': True, 'T20I': False, 'LEAGUES': True})
        self.assertEqual({p.stem for p in (ROOT / 'data' / 'sides').glob('*.json')}, {'odi', 'leagues', 'check'})

    def test_the_verdicts_follow_the_rule(self):
        for k, v in self.check.items():
            need = [v[p] for p in ('tuning', 'last', 'tuning_close', 'last_close') if p in v]
            ok = all(p['rating'] < min(p['elo'], p['home']) for p in need) and v['together']['over_elo'][1] > 0 and .8 <= v['stretch'] <= 1.25
            self.assertEqual(ok, v['passed'], k)

    def test_lines_and_peaks_agree(self):
        for t, line in self.odi['line'].items():
            self.assertLessEqual(max(v for _, v, _ in line), self.odi['peak'][t]['v'] + 1e-9, t)
            self.assertTrue(all(e > 0 for _, _, e in line), t)
            self.assertGreaterEqual(self.odi['record'][t][0], 20)
        self.assertNotIn('Asia XI', self.odi['line'])

    def test_upsets_are_in_order_and_known(self):
        p = [u['p'] for u in self.odi['upsets']]
        self.assertEqual(p, sorted(p))
        self.assertEqual((self.odi['upsets'][0]['won'], self.odi['upsets'][0]['d']), ('Bangladesh', '2005-06-18'))
        self.assertIn(('Kenya', '1996-02-29'), {(u['won'], u['d']) for u in self.odi['upsets']})

    def test_series_add_up(self):
        want = [r for r in self.odi['strong'] if r['d'].startswith('2002-03') and {r['a'], r['b']} == {'Australia', 'South Africa'}]
        self.assertEqual([(r['won'], r['lost'], r['tied']) for r in want], [(5, 1, 1)])
        for r in self.odi['strong'] + self.odi['shock']:
            self.assertGreaterEqual(r['won'] + r['lost'] + r['tied'], 3)

    def test_the_page_says_what_the_data_says(self):
        page = (ROOT / 'src' / 'sides_page.html').read_text(encoding='utf-8')
        p = {t: round(100 / (1 + np.exp(-self.odi['c'] * q['v']))) for t, q in self.odi['peak'].items()}
        self.assertIn(f"When West Indies stand at {p['West Indies']}% and India at {p['India']}%", page)
        self.assertTrue(self.odi['peak']['West Indies']['d'].startswith('1986'))
        self.assertEqual(max(p, key=p.get), 'West Indies')
        self.assertIn('Tests from 1901 to 2020', page)
        self.assertEqual((self.check['TEST']['tuning']['first'], self.check['TEST']['tuning']['last']), (1901, 2020))
        self.assertGreater(self.check['T20I']['stretch'], 1.25)                      # 'its odds were too cautious'
        self.assertLess(self.check['LEAGUES']['last_close']['over_elo'][1], 0)       # 'level with Elo' without the Syed Mushtaq Ali Trophy
        self.assertFalse(re.search(r'\bbest bet\b', page))

    @unittest.skipUnless(shutil.which('node'), 'node is not installed')
    def test_sums_in_node(self):
        r = subprocess.run(['node', str(ROOT / 'scripts' / 'test_sides.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)


class Rating(unittest.TestCase):
    def test_finds_the_strong_side(self):
        G = made_up()
        ends = {}
        mu, var = sides.kalman(G, np.zeros(G.M), q=.001, r=.12, p0=.1, w=1, see=lambda i, m, P: ends.update(m=m.copy(), P=P.copy()))
        A, B, C = ends['m'][:3]
        self.assertGreater(A, B)
        self.assertGreater(B, C)
        self.assertAlmostEqual(A - C, .6, delta=.15)
        self.assertLess(np.diag(ends['P'])[:3].max(), .1)
        self.assertLess(sides.loss(sides.odds([6.], mu, None), G.res)[100:].mean(), .6)

    def test_uses_only_earlier_matches(self):
        G, H = made_up(), made_up()
        H.res[300:], H.z[300:] = 1 - H.res[300:], -H.z[300:]
        for rate in (lambda g: sides.kalman(g, np.zeros(g.M))[0], sides.elo):
            a, b = rate(G), rate(H)
            np.testing.assert_allclose(a[:301], b[:301])
            self.assertFalse(np.allclose(a[301:], b[301:]))

    def test_odds_add_to_one(self):
        d, D = np.linspace(-1, 1, 9), np.zeros((9, 2))
        for p in (sides.odds([4.], d, None), sides.odds([4., -.5, .5, .3], d, D)):
            np.testing.assert_allclose(p.sum(1), 1, atol=1e-6)
            self.assertTrue((np.diff(p[:, 0]) > 0).all())

    @unittest.skipUnless(HERE, 'needs the match tables made from raw/')
    def test_published_from_these_matches(self):
        m = sides.pd.read_parquet(sides.DATA / 'ODI_match.parquet', columns=['res'])
        self.assertEqual(int(m.res.notna().sum()), read('odi')['n'])


if __name__ == '__main__':
    unittest.main()
