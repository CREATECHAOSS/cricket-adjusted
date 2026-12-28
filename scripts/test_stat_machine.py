"""Checks The Stat Machine on made-up cricketers and on the published files: python -m unittest discover -s scripts -p test_stat_machine.py"""
import json
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stat_machine as sm  # noqa: E402
import stat_machine_page as pages  # noqa: E402

read = lambda name: json.loads((sm.DATA / name).read_text(encoding='utf-8'))


class MadeUp(unittest.TestCase):
    """400 batters, 24 matches each of 25 balls. A: his own trait. B: pure luck. C: nothing but what is already known, twice over, plus luck."""
    @classmethod
    def setUpClass(cls):
        rng = np.random.default_rng(1)
        men, games, balls = 400, 24, 25
        n = men * games * balls
        who = np.repeat(np.arange(men), games * balls)
        match = np.repeat(np.arange(men * games), balls)
        year = 2000 + match % games // 6
        b = dict(bat=who, match=match, faced=np.ones(n), pos=np.full(n, 3), date=match % games, year=year, ids=np.array([f'p{i}' for i in range(men)]))
        cls.T = T = sm.Table(b, 'bat', 'T20')
        skill, known = rng.normal(0, .1, men), rng.normal(0, .1, men)
        noise = lambda: rng.normal(0, 1, n)
        y = np.column_stack([skill[who] + noise(), noise(), 2 * known[who] + noise(), known[who] + noise(), np.ones(n)])[T.rows]
        S = T.sums(y)
        h, yr = T.halves(S), T.years(S)
        d, i = sm.rate(h[..., :3], h[..., 4:5])
        dy, iy = sm.rate(yr[:, :3], yr[:, 4:5])
        i, iy = np.broadcast_to(i, d.shape).copy(), np.broadcast_to(iy, dy.shape).copy()
        K, KY = h[..., 3:4] / h[..., 4:5], yr[:, 3:4] / yr[:, 4:5]
        cls.r = sm.assess(T, d, i, dy, iy, (K, KY, np.arange(1)), 1, tiers=('avsr_',), sets=(('A', np.ones(T.np, bool)),))

    def test_a_trait_repeats_and_luck_does_not(self):
        r = self.r
        self.assertGreater(r['A_t'][0], 6)
        self.assertGreater(r['A_next'][0], 4)
        self.assertLess(abs(r['A_t'][1]), 3)
        self.assertLess(abs(r['A_next'][1]), 3)

    def test_it_measures_how_big_and_how_long(self):
        self.assertAlmostEqual(self.r['A_tau2'][0], .01, delta=.0025)                    # the spread put in was .1
        self.assertAlmostEqual(self.r['A_sig2'][0], 1, delta=.05)
        self.assertAlmostEqual(self.r['A_sig2'][0] / self.r['A_tau2'][0], 100, delta=30)  # half skill after 100 balls

    def test_what_is_known_already_is_not_news(self):
        r = self.r
        self.assertGreater(r['A_t'][2], 6, 'C is a real trait')
        self.assertLess(abs(r['A_avsr_tau2'][2] / r['A_tau2'][2]), .12, 'but nothing new')
        self.assertGreater(r['A_avsr_tau2'][0] / r['A_tau2'][0], .85, 'and A is all news')

    def test_swapped_halves_find_nothing(self):
        for f in ('fake0', 'fake1'):
            self.assertLess(np.abs(self.r[f'A_{f}']).max(), 3.5)

    def test_half_the_men_are_kept_back(self):
        self.assertAlmostEqual(self.T.held.mean(), .5, delta=.08)
        self.assertEqual(sm.held_out('p1'), sm.held_out('p1'))


class Published(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page, cls.map, cls.frozen, cls.held = read('page.json'), read('map.json'), read('ladders.json'), read('ladders-held-out.json')

    def test_the_list_is_the_one_written_down_first(self):
        name = lambda f: [(g['group'], g['who'], *(r[k] for k in sm.KEY), json.dumps(r['D'])) for g in f['groups'] for r in g['rungs']]
        self.assertEqual(name(self.frozen), name(self.held))

    def test_verdicts_follow_from_their_numbers(self):
        for g in self.held['groups']:
            shown = [r['name'] for r in self.page['groups'][f"{g['group']}-{g['who']}"]['rungs']]
            passed = [pages.NAMES[tuple(r[k] for k in sm.KEY[1:])][0] for r in g['rungs'] if r['verdict'] == 'confirmed']
            self.assertEqual(shown, passed)
            for r in g['rungs']:
                if r['verdict'] == 'confirmed':
                    c = r['C']
                    self.assertTrue(c['t'] > 1.64 and c['next'] > 1.64 and c['add'] > 1.64 and .2 <= c['left'] <= 1.5 and c['check'] <= .1, r)

    def test_counts_add_up(self):
        t, g = self.page['total'], self.page['groups'].values()
        self.assertEqual(t['tried'], sum(x['tried'] for x in g))
        self.assertEqual(t['repeat'], sum(x['repeat'] for x in g))
        self.assertEqual(t['repeat'], sum(map(len, self.map.values())))
        self.assertEqual(t['confirmed'], sum(len(x['rungs']) for x in g))
        self.assertEqual(t['confirmed'], sum(r[3] for v in self.map.values() for r in v))
        self.assertEqual(t['pairs'], sum(x[r]['n'] for x in self.page['law'] for r in pages.ROLES))
        self.assertTrue(all(len(x[r]['lit']) <= x[r]['n'] and all(0 <= i < x[r]['n'] for i in x[r]['lit']) for x in self.page['law'] for r in pages.ROLES))

    def test_what_the_page_says_about_wickets(self):
        out = [x for x in self.page['law'] if x['name'].startswith(('Getting out', 'How he'))]
        self.assertEqual(len(out), 2)
        self.assertEqual(sum(len(x[r]['lit']) for x in out for r in pages.ROLES), 0, 'the page says not one held up')
        self.assertEqual(self.page['total']['coins']['t3'], 0, 'the page says no coin toss passed')

    def test_what_the_page_says_about_pairs(self):
        p = self.page['pairs']
        for g in pages.FORMATS:
            for row in p['rows'][:2]:
                self.assertGreaterEqual(row['cells'][g]['runs']['t'], 3)
            for row in p['rows'][2:]:
                self.assertLess(row['cells'][g]['runs']['most'], 6)
            self.assertGreater(min(p['planted'][g]), 3, 'a made-up difference is found')

    def test_leaders_are_in_order_and_inside_their_ranges(self):
        for k, g in self.page['groups'].items():
            men = read(f'men-{k}.json')
            self.assertEqual(len(men['e']), len(g['rungs']))
            self.assertTrue(all(len(x) == len(men['names']) for x in (*men['e'], *men['s'], men['ids'], men['balls'], men['first'], men['last'])))
            for j, r in enumerate(g['rungs']):
                top, low = [q['v'] for q in r['most']], [q['v'] for q in r['least']]
                self.assertEqual(top, sorted(top, reverse=True))
                self.assertEqual(low, sorted(low))
                self.assertGreater(top[-1], low[-1])
                for q in r['most'] + r['least']:
                    self.assertLessEqual(q['lo'], max(0, q['v']) + .011 if r['rate'] else q['v'] + .011)
                    self.assertGreaterEqual(q['hi'], q['v'] - .011)
                    self.assertGreaterEqual(men['balls'][q['p']], g['least'])
                    self.assertAlmostEqual(q['v'], r['usual'] + men['e'][j][q['p']] / 100 * r['sd'], delta=.012 + .006 * r['sd'], msg=f"{k} {r['name']} {q['name']}")

    def test_names_are_plain_words(self):
        for rows in self.map.values():
            for r in rows:
                self.assertNotIn('_', r[2])
        self.assertEqual(len({v[0] for v in pages.NAMES.values()}), len(pages.NAMES))


class Page(unittest.TestCase):
    def test_the_sums_and_wording(self):
        r = subprocess.run(['node', str(sm.ROOT / 'scripts' / 'test_stat_machine.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
