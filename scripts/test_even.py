"""How Much Is Luck?: the sums find widths that were put in, the frozen IPL odds are The Selection Room's made less bold, and they mark rightly."""
import json
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import even_ipl as I  # noqa: E402
import even_model as M  # noqa: E402
import ledger as L  # noqa: E402

DATA = M.ROOT / 'data' / 'even'


def made_up(width, rng, sides=10):
    """A season of 90 matches among sides whose strengths have this width, with chance of size .37."""
    s, p = rng.normal(0, .37 * width, sides), [(a, b) for a in range(sides) for b in range(sides) if a != b]
    a, b = np.array(p).T
    y = s[a] - s[b] + .1 + rng.normal(0, .37, len(a))
    return dict(teams=[str(i) for i in range(sides)], a=a, b=b, home=np.ones(len(a)), y=y, res=(y > 0) * 1., stage=np.array([''] * 89 + ['Final']), won=np.array([str(v) for v in np.where(y > 0, a, b)]))


class Sums(unittest.TestCase):
    def test_finds_the_width_put_in(self):
        rng = np.random.default_rng(1)
        for w in (0, .2, .7):
            got, lo, hi = M.middle(M.fit([M.pieces(made_up(w, rng)) for _ in range(25)])[0])
            self.assertLessEqual(lo - .02, w)
            self.assertGreaterEqual(hi + .02, w)
            self.assertAlmostEqual(got, w, delta=.1)

    def test_no_skill_means_a_coin(self):
        loss, better = M.hope(0, np.zeros(5))
        self.assertAlmostEqual(loss, np.log(2), 6)
        self.assertAlmostEqual(better, .5, 6)

    def test_champion_of_lopsided_sides_is_usually_the_best(self):
        rng = np.random.default_rng(2)
        S = made_up(1.5, rng)
        w, h, s = M.fit([M.pieces(S)])
        t = M.title(S, w, h, s, rng)
        self.assertGreater(t['chance'], .5)


class Frozen(unittest.TestCase):
    def setUp(self):
        self.F = L.read(L.FROZEN / 'ipl-2027.json')

    def test_the_rule_was_kept(self):
        c, s = json.loads((DATA / 'check.json').read_text()), json.loads((DATA / 'ipl.json').read_text())
        self.assertEqual((c['rank'], c['ten'], c['ipl']), (c['every']['chance'] < .05, c['without_sma']['chance'] < .05, c['smallest']['IPL'] >= .9))
        self.assertEqual(self.F['bold'], s['bold'])
        self.assertTrue(0 <= s['bold'] <= 1.5)
        self.assertLess(self.F['made'], self.F['first'])

    def test_odds_add_up_and_are_pulled_towards_even(self):
        for a, b, g in I.fixtures(self.F):
            p, was = I.odds(self.F, a, b, g), I.odds(self.F, a, b, g, 'as_it_was')
            self.assertAlmostEqual(p + I.odds(self.F, b, a, g), 1, 9)
            self.assertLessEqual(abs(p - .5), abs(was - .5) * max(self.F['bold'], 1) + 1e-9)

    def test_marks(self):
        r = lambda d, a, b, res, comp='IPL': dict(mk=d, date=d, venue='Wankhede Stadium, Mumbai', country='India', t0=a, t1=b, res=res, comp=comp)
        m = pd.DataFrame([r('2027-04-01', 'Mumbai Indians', 'Chennai Super Kings', 1.), r('2027-04-02', 'Royal Challengers Bengaluru', 'Mumbai Indians', 0.), r('2027-04-03', 'Mumbai Indians', 'Punjab Kings', .5),
                          r('2027-04-04', 'Nobody', 'Punjab Kings', 1.), r('2026-04-04', 'Mumbai Indians', 'Punjab Kings', 1.), r('2027-04-05', 'Mumbai Indians', 'Punjab Kings', 1., 'BBL')])
        out = L.mark_ipl(self.F, L.day('2027-04-10'), lambda: dict(LEAGUES=m))
        self.assertEqual((len(out['yes_no']), out['unknown'], out['void']), (2, 1, 1))
        self.assertAlmostEqual(out['yes_no'][0]['said'], I.odds(self.F, 'Mumbai Indians', 'Chennai Super Kings', 'Wankhede Stadium'), 4)
        self.assertEqual(out['yes_no'][1]['result'], 'Mumbai Indians won')
        self.assertTrue(all(x['guess'] == .5 for x in out['yes_no']))


if __name__ == '__main__':
    unittest.main()
