"""Checks The Next Ten Years: python -m unittest discover -s scripts -p test_dynasties.py"""
import json
from pathlib import Path
import sys
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dynasty_model as G  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CHECK, AFTER = (json.loads((ROOT / f'data/dynasties/{k}.json').read_text(encoding='utf-8')) for k in ('check', 'after'))
NAMES = dict(TEST='Tests', ODI='ODIs', T20I='T20Is')


def made_up(h=5, pull=.5, left=0., seed=0):
    """Twelve sides that lose `pull` of their lead in h years, and gain `left` for each step more in their men."""
    r, rows = np.random.default_rng(seed), []
    for y in range(1970, 2020):
        for s in range(12):
            v, z = r.normal(0, .15), r.normal()
            rows.append(('ODI', y, f's{s}', v, -v * .3, z, y + h, v * (1 - pull) + left * z + r.normal(0, .05), 20, 1.))
    P = pd.DataFrame(rows, columns='fmt year side v gap left then o n one'.split())
    return P.assign(w=P.n / (P.n + 6), age=0.)


class Model(unittest.TestCase):
    def test_only_years_already_played_are_used(self):
        P = made_up()
        Q = P.copy()
        Q.loc[Q.then > 2000, 'o'] = 9.
        on = (P.year <= 2000).to_numpy()
        a, b = (G.forecast(x, G.MODELS['pack']) for x in (P, Q))
        np.testing.assert_allclose(a[on], b[on])
        self.assertFalse(np.allclose(a[~on], b[~on]))

    def test_it_finds_the_pull_and_the_men(self):
        P = made_up(left=.05)
        self.assertAlmostEqual(G.learn(P, G.MODELS['pack'])[1], -.5, delta=.08)
        q = {k: G.forecast(P, c) for k, c in G.MODELS.items()}
        on = np.isfinite(q['pack'])
        self.assertGreater(G.lead(P, q['pack'], q['same'], on)[1], 0)
        self.assertGreater(G.lead(P, q['men'], q['pack'], on)[1], 0)

    def test_men_who_do_not_matter_do_not_pass(self):
        P = made_up()
        q = {k: G.forecast(P, G.MODELS[k]) for k in ('men', 'pack')}
        self.assertLessEqual(G.lead(P, q['men'], q['pack'], np.isfinite(q['pack']))[1], 0)

    def test_chances_of_being_strongest(self):
        p = G.firsts(np.array([.3, 0, 0]), .1)
        self.assertAlmostEqual(p.sum(), 1)
        self.assertGreater(p[0], .9)


class Told(unittest.TestCase):
    def test_the_verdicts_follow_the_rule(self):
        for k, r in CHECK['trials'].items():
            better = all(e is None or e[r['use']] < min(e['same'], e['country']) for e in (r['error'], r['error_before']))
            self.assertEqual(r['passed'], better and min(r['same'][1], r['country'][1]) > 0 and .7 <= r['held'] <= .9, k)
        for k in CHECK['key'].values():
            self.assertFalse(k['men']['look'][0] > 0 and k['men']['all'][1] > 0)

    def test_nothing_passed_and_there_is_no_page(self):
        self.assertEqual(len(CHECK['trials']), 12)
        self.assertFalse(any(r['passed'] or r['show_odds'] for r in CHECK['trials'].values()))
        self.assertFalse((ROOT / 'dynasties').exists())

    def test_the_write_up_quotes_the_files(self):
        text = (ROOT / 'README.md').read_text(encoding='utf-8').replace('−', '-')
        for k, r in CHECK['trials'].items():
            f, h = k.split()
            e, a, b = r['error'], r['same'], r['country']
            self.assertIn(f"| {NAMES[f]}, {h} | {e['same']:.1f} | {e['country']:.1f} | {e['pack']:.1f} | {a[0]:+.1f} ({a[1]:+.1f} to {a[2]:+.1f}) | {b[0]:+.1f} ({b[1]:+.1f} to {b[2]:+.1f}) | {100 * r['held']:.0f}% |", text, k)
        for h, k in CHECK['key'].items():
            a, b = k['men']['look'], k['men']['all']
            self.assertIn(f'| {h} | {a[0]:+.2f} | {b[0]:+.2f} ({b[1]:+.2f} to {b[2]:+.2f}) |', text)


if __name__ == '__main__':
    unittest.main()
