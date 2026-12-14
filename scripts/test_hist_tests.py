"""Checks for the box-score historical Test layer (hist_tests.py). Most run on small made-up Tests and need no data files;
the legend check runs only where the Kaggle scorecard ZIP is found."""
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hist_tests as h  # noqa: E402


def innings(mk, bat_rows, bowl_rows):
    """bat_rows: (pid, team, inn, runs, outs); bowl_rows: (pid, team, inn, balls, conc, wkts)"""
    b = pd.DataFrame([dict(mk=mk, pid=p, team=t, inn=i, runs=r, balls=np.nan, outs=o) for p, t, i, r, o in bat_rows])
    w = pd.DataFrame([dict(mk=mk, pid=p, team=t, inn=i, balls=float(bl), conc=c, wkts=k)
                      for p, t, i, bl, c, k in bowl_rows])
    return b, w


def flat(mk, avg):
    """A Test where every batter scores `avg` and is out twice, and every bowler concedes `avg` a wicket."""
    bats = [(f'{mk}b{j}', 'A' if j < 11 else 'B', i, avg, 1) for j in range(22) for i in ((1, 3) if j < 11 else (2, 4))]
    bowls = [(f'{mk}w{j}', 'B' if j < 5 else 'A', i, 120, 4 * avg, 4) for j in range(10) for i in ((1, 3) if j < 5 else (2, 4))]
    return innings(mk, bats, bowls)


class PerMatch(unittest.TestCase):
    def test_innings_fold_into_one_row_with_scorecard_strings(self):
        b, w = innings('m', [('x', 'A', 1, 281, 1), ('x', 'A', 3, 59, 0)], [('y', 'B', 1, 60, 95, 6), ('y', 'B', 3, 30, 14, 1)])
        bat, bowl = h.per_match(b, w)
        x, y = bat.iloc[0], bowl.iloc[0]
        self.assertEqual((x.runs, x.outs, x.inns, x.hs, x.c100, x.c50), (340, 1, 2, 281, 1, 1))
        self.assertEqual(x.sc, '281 & 59*')
        self.assertTrue(np.isnan(x.balls))                  # balls unknown in any innings -> unknown for the Test
        self.assertEqual((y.wkts, y.conc, y.w5, y.fig), (7, 109, 1, '6/95 & 1/14'))


class Metrics(unittest.TestCase):
    def run_metrics(self, *tests, years=None):
        bi = pd.concat([t[0] for t in tests], ignore_index=True)
        wi = pd.concat([t[1] for t in tests], ignore_index=True)
        bat, bowl = h.per_match(bi, wi)
        years = years or {mk: 2000 for mk in bat.mk.unique()}
        return h.metrics(bat, bowl, years)

    def test_par_performances_score_zero_and_match_factor_is_one(self):
        bat, bowl, Lb, Lw = self.run_metrics(flat('m', 30))
        self.assertAlmostEqual(Lb, 30)
        self.assertAlmostEqual(Lw, 30)
        self.assertAlmostEqual(bat.imp.abs().max(), 0, places=9)
        self.assertAlmostEqual(bowl.pni.abs().max(), 0, places=9)
        self.assertTrue(np.allclose(bat.mf, 1) and np.allclose(bowl.mf, 1))

    def test_out_costs_31_and_wicket_earns_31_at_any_par_above_the_floor(self):
        for avg in (20, 31, 45, 80):
            b, w = flat('m', avg)
            b = pd.concat([b, pd.DataFrame([dict(mk='m', pid='x', team='A', inn=1, runs=0, balls=np.nan, outs=1)])])
            w = pd.concat([w, pd.DataFrame([dict(mk='m', pid='z', team='A', inn=2, balls=6.0, conc=0, wkts=1)])])
            bat, bowl, _, _ = self.run_metrics((b, w))
            A = bat.set_index('pid').A['x']
            self.assertAlmostEqual(bat.set_index('pid').pni['x'], -31, places=6, msg=f'par {avg}')
            self.assertAlmostEqual(bowl.set_index('pid').pni['z'], 31, places=6, msg=f'par {avg}')
            self.assertAlmostEqual(A, avg, delta=1.5)        # the par is the rest-of-match average, lightly shrunk

    def test_same_score_counts_for_more_on_a_low_scoring_pitch(self):
        lo_b, lo_w = flat('lo', 20)
        hi_b, hi_w = flat('hi', 45)
        star = pd.DataFrame([dict(mk=m, pid='x', team='A', inn=1, runs=100, balls=np.nan, outs=1) for m in ('lo', 'hi')])
        bat, _, _, _ = self.run_metrics((pd.concat([lo_b, hi_b, star]), pd.concat([lo_w, hi_w])))
        x = bat[bat.pid == 'x'].set_index('mk')
        self.assertGreater(x.pni['lo'], x.pni['hi'])
        self.assertGreater(x.pni['lo'], x.imp['lo'])         # scaled up on a 20-par pitch
        self.assertLess(x.pni['hi'], x.imp['hi'])            # and down on a 45-par road
        self.assertAlmostEqual(x.mf['lo'], 100 / 20, delta=0.01)   # leave-one-out: x's own runs are not in the par

    def test_freak_short_test_is_held_by_the_par_floor(self):
        b, w = flat('m', 6)                                  # a 6-par sticky wicket
        b = pd.concat([b, pd.DataFrame([dict(mk='m', pid='x', team='A', inn=1, runs=60, balls=np.nan, outs=1)])])
        bat, _, _, _ = self.run_metrics((b, w), years={'m': 1888})
        x = bat.set_index('pid').loc['x']
        self.assertLess(x.A, h.PAR_LO)
        self.assertAlmostEqual(x.pni, x.imp * h.PAR / h.PAR_LO)     # multiplier capped at 31/16, not 31/6
        self.assertLess(x.pni, 2 * x.imp)

    def test_career_match_factor_is_ratio_of_sums_and_tests_come_from_the_xi(self):
        t1, t2 = flat('m1', 30), flat('m2', 30)
        bat, bowl, _, _ = self.run_metrics(t1, t2)
        apps = pd.DataFrame([dict(mk='m2', pid='m1b0', team='A')])  # m1b0 also played m2 without batting or bowling
        car = h.careers(bat, bowl, apps, {}, {'m1': 'K', 'm2': 'C'})
        self.assertAlmostEqual(car['m1b0']['mf_avg'], 1.0)
        self.assertAlmostEqual(car['m1w0']['bmf_avg'], 1.0)
        self.assertEqual(car['m1b0']['tests'], 2)
        self.assertEqual(car['m1b0']['bat_tests'], 1)
        self.assertEqual(car['m1b0']['share_cricsheet'], 0.5)


class Sources(unittest.TestCase):
    def test_pairing_by_test_number_checks_teams_and_date(self):
        km = pd.DataFrame([dict(key='k:1', test_no=1600, t1='India', t2='England', date='2002-08-22'),
                           dict(key='k:2', test_no=1601, t1='India', t2='England', date='2002-09-05')])
        cm = pd.DataFrame([dict(key='c:a', test_no=1600, t1='England', t2='India', date='2002-08-23'),
                           dict(key='c:b', test_no=1601, t1='England', t2='Australia', date='2002-09-05'),
                           dict(key='c:c', test_no=2600, t1='India', t2='England', date='2025-01-01')])
        pairs, bad = h.pair_matches(km, cm)
        self.assertEqual(pairs, {'c:a': 'k:1'})
        self.assertEqual(bad, [1601])

    def test_unique_innings_lines_link_ids_and_ambiguous_ones_do_not(self):
        kb = pd.DataFrame([dict(mk='k:1', pid='k:10', runs=281, balls=452.0, outs=1),
                           dict(mk='k:1', pid='k:11', runs=0, balls=1.0, outs=1),
                           dict(mk='k:1', pid='k:12', runs=0, balls=1.0, outs=1)])
        cb = pd.DataFrame([dict(mk='c:a', pid='c:A', runs=281, balls=452.0, outs=1),
                           dict(mk='c:a', pid='c:B', runs=0, balls=1.0, outs=1),
                           dict(mk='c:a', pid='c:C', runs=0, balls=1.0, outs=1)])
        empty = pd.DataFrame(columns=['mk', 'pid', 'balls', 'conc', 'wkts'])
        link, agree = h.link_ids({'c:a': 'k:1'}, kb, empty, cb, empty)
        self.assertEqual(link, {'c:A': 'k:10'})
        self.assertEqual(agree['bat'], 1.0)

    def test_result_text(self):
        self.assertEqual(h.result_text({'winner': 'India', 'by': {'runs': 171}}), 'India won by 171 runs')
        self.assertEqual(h.result_text({'result': 'draw'}), 'Match drawn')


KAGGLE = next((p / 'historical' / 'archive (2).zip' for p in [Path(__file__).resolve().parent.parent / 'raw',
               *[q / 'raw' for q in Path(__file__).resolve().parents]] if (p / 'historical' / 'archive (2).zip').exists()), None)


@unittest.skipUnless(KAGGLE, 'Kaggle Test scorecard ZIP not found')
class Legends(unittest.TestCase):
    def test_kaggle_careers_match_statsguru(self):
        km, kb, kw, ka, kn, rep = h.load_kaggle(KAGGLE)
        self.assertEqual(rep['kaggle_test_numbers_missing'], [])
        chk = h.legend_check(kb, kw, ka, kn)
        self.assertTrue(chk.ok.all(), '\n' + chk.to_string())


if __name__ == '__main__':
    unittest.main()
