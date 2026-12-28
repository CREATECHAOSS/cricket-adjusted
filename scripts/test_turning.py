"""The Turning Points: the tournament engine on made-up cups, and the files against their own rule. Then the page's sums.  python scripts/test_turning.py"""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import turning_model as M  # noqa: E402
from turning_data import bracket, points, table  # noqa: E402

read = lambda f: json.loads((ROOT / f).read_text(encoding='utf-8'))


def made_up(strong=0., done=True):
    """Four sides who all meet once, first against fourth and second against third, then a final. A is better than the rest by `strong` log odds."""
    t, fx = list('ABCD'), []
    pairs = [(a, b) for i, a in enumerate(t) for b in t[i + 1:]]
    row = lambda i, a, b, stage, name: dict(id=str(i), comp='IPL', date=f'2020-01-{i + 1:02d}', num=i, stage=stage, name=name, a=a, b=b, won=a, tie=False, none=False, venue='x', rates=[a, 160, 20, 150, 20], ten=[], extra=[], fours=[])
    for i, (a, b) in enumerate(pairs):
        fx.append(row(i, a, b, 1, None))
    fx += [row(6, 'A', 'D', 3, 'Semi Final'), row(7, 'B', 'C', 3, 'Semi Final'), row(8, 'A', 'B', 3, 'Final')]
    c = bracket(dict(name='Made up 2020', comp='IPL', teams=t, one={'A': t}, two={}, seeded=False, rules=dict(win=2, wins=1), fixtures=fx))
    c['s'] = [np.tile(np.array([strong, 0, 0, 0.]), (len(fx), 1)) for _ in fx]
    return c


class Engine(unittest.TestCase):
    def test_the_bracket_is_read_off_what_happened(self):
        c = made_up()
        self.assertEqual([f['from'] for f in c['fixtures'][6:]], [['A1', 'A4'], ['A2', 'A3'], ['W0', 'W1']])
        self.assertEqual(c['champion'], 'A')
        self.assertEqual(table(c, 1)[0]['A'], list('ABCD'))

    def test_even_sides_have_even_chances(self):
        a, b, f = M.Play(made_up(), 40000).title(0)
        self.assertEqual(f, .5)
        for t in (a, b):
            self.assertAlmostEqual(t.sum(), 1, places=6)
            np.testing.assert_allclose(t, .25, atol=.012)                            # all four reach the semi-finals, so a group match moves nothing

    def test_a_final_is_the_title(self):
        a, b, f = M.Play(made_up(1.), 500).title(8)
        np.testing.assert_array_equal([a, b], [[1, 0, 0, 0], [0, 1, 0, 0]])
        self.assertAlmostEqual(f, 1 / (1 + np.exp(-1)), places=6)

    def test_a_semi_final_by_hand(self):
        """A against D, and then the final: A's chance with the semi won is its chance against whoever comes through, all alike."""
        a, b, _ = M.Play(made_up(1.), 60000).title(6)
        self.assertAlmostEqual(a[0], 1 / (1 + np.exp(-1)), delta=.008)
        self.assertEqual(b[0], 0)

    def test_the_chance_before_a_match_is_the_two_after_it(self):
        """Odds before one match are those before the last, shared by its result: nothing leaks in from what came later."""
        c = made_up(.5)
        p = M.Play(c, 60000)
        before = (lambda a, b, f: f * a + (1 - f) * b)(*p.title(5))
        after = p.title(4)[0]                                                        # match 4 was won by its first side
        np.testing.assert_allclose(before, after, atol=.012)

    def test_what_really_happened_later_is_not_used(self):
        """Turning every later result round changes nothing before it, but for places already settled."""
        c, d = made_up(.5), made_up(.5)
        for f in d['fixtures'][3:6]:
            f['won'], f['rates'] = f['b'], [f['a'], 150, 20, 160, 20]
        e = bracket({**d, 'fixtures': [{k: v for k, v in f.items() if k != 'from'} for f in c['fixtures'][:3] + d['fixtures'][3:6] + c['fixtures'][6:]]})
        for f, g in zip(e['fixtures'][6:], c['fixtures'][6:]):
            f['from'] = g['from']                                                    # the draw is the same: first plays fourth
        for x, y in zip(M.Play(c, 4000).title(2)[:2], M.Play(e, 4000).title(2)[:2]):
            np.testing.assert_allclose(x, y, atol=1e-9)

    def test_points(self):
        f = dict(a='A', b='B', won='A', tie=False, rates=['A', 160, 20, 120, 20], ten=[['A', 80], ['B', 90]])
        self.assertEqual(points(f, dict(win=2)), {'A': 2})
        self.assertEqual(points(f, dict(win=4, bonus='rate')), {'A': 5})
        self.assertEqual(points(f, dict(win=3, bonus='ten')), {'A': 3, 'B': 1})
        self.assertEqual(points({**f, 'won': None}, dict(win=2)), {'A': 1, 'B': 1})


class Marks(unittest.TestCase):
    """The marking finds honest odds honest, and timid or bold ones not."""

    def rows(self, power):
        r, out = np.random.default_rng(3), []
        for _ in range(400):
            p = r.dirichlet(np.ones(6))
            w = r.choice(6, p=p)
            q = p ** power
            out.append((np.tile(q / q.sum(), (3, 1)), np.full((3, 6), 1 / 6), w))
        return out

    def test_honest(self):
        v = M.judge(self.rows(1.))
        self.assertTrue(v['passed'] and abs(v['stretch'][0] - 1) < .15)

    def test_too_bold_and_too_timid(self):
        self.assertFalse(M.judge(self.rows(2.))['passed'])
        self.assertFalse(M.judge(self.rows(.5))['passed'])


class Files(unittest.TestCase):
    def setUp(self):
        self.c, self.p, self.d = (read(f'data/turning/{k}.json') for k in ('check', 'page', 'balls'))

    def test_verdicts_follow_the_rule(self):
        for n, v in self.c['stages'].items():
            self.assertEqual(v['passed'], v['lead'][1] > 0 and .8 <= v['stretch'][0] <= 1.25, n)
        for n, v in self.c['kinds'].items():
            honest = v['stretch'][1] <= 1 <= v['stretch'][2] if v['cups'] < 30 else .8 <= v['stretch'][0] <= 1.25
            self.assertEqual(v['passed'], v['lead'][1] > 0 and honest, n)

    def test_only_what_passed_is_shown(self):
        for c in self.p['cups']:
            if c:
                self.assertTrue(self.c['kinds'][self.p['kinds'][c['k']]]['passed'], c['l'])
        knock, groups = self.c['stages']['Knock-outs']['passed'], [self.c['stages'][s]['passed'] for s in M.STAGES[:2]]
        for f in self.d['fx'].values():
            self.assertTrue(knock if f['r'] else any(groups))

    def test_no_betting_words(self):
        words = re.compile(r'\b(bets?|betting|wagers?|stakes?|gambl\w*|bookies?|bookmakers?|punt\w*|payouts?|jackpots?)\b', re.I)
        for f in ('src/turning_page.html', 'assets/turning.js', 'assets/turning-core.js'):
            self.assertIsNone(words.search((ROOT / f).read_text(encoding='utf-8')), f)

    @unittest.skipUnless(shutil.which('node'), 'needs Node')
    def test_the_page(self):
        r = subprocess.run(['node', str(ROOT / 'scripts/test_turning.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])


if __name__ == '__main__':
    unittest.main()
