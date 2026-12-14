"""Checks for the box-score historical ODI layer (hist_odi.py) on small made-up matches: no data files needed."""
import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hist_odi as h  # noqa: E402


def match(mk, bat_rows, bowl_rows):
    b = pd.DataFrame([dict(mk=mk, pid=p, team=t, runs=r, balls=bl, outs=o, f4=0, f6=0) for p, t, r, bl, o in bat_rows])
    w = pd.DataFrame([dict(mk=mk, pid=p, team=t, balls=bl, conc=c, wkts=k) for p, t, bl, c, k in bowl_rows])
    return b, w


class Metrics(unittest.TestCase):
    def setUp(self):
        # a flat match: every batter 30 off 40, out; every bowler 60 balls, 50 runs, 2 wickets
        bats = [(f'b{i}', 'A' if i < 10 else 'B', 30, 40, 1) for i in range(20)]
        bowls = [(f'w{i}', 'B' if i < 5 else 'A', 60, 50, 2) for i in range(10)]
        self.bat, self.bowl = match('m1', bats, bowls)

    def test_par_innings_scores_zero(self):
        bat, bowl, Lb, Lw = h.metrics(self.bat.copy(), self.bowl.copy(), {'m1': 2000})
        self.assertAlmostEqual(bat.imp.abs().max(), 0, places=9)
        self.assertAlmostEqual(bowl.imp.abs().max(), 0, places=9)
        self.assertAlmostEqual(Lb, 30)
        self.assertAlmostEqual(Lw, 25)

    def test_century_beats_par_and_low_scoring_pitch_counts_more(self):
        # the same 80 off 80 in a high- and a low-scoring match of the same year
        hi_b, hi_w = match('hi', [('x', 'A', 80, 80, 1)] + [(f'h{i}', 'B', 40, 40, 1) for i in range(19)], [])
        lo_b, lo_w = match('lo', [('x', 'A', 80, 80, 1)] + [(f'l{i}', 'B', 15, 30, 1) for i in range(19)], [])
        bat = pd.concat([hi_b, lo_b], ignore_index=True)
        bowl = pd.concat([self.bowl.assign(mk='hi'), self.bowl.assign(mk='lo')], ignore_index=True)
        bat, _, _, _ = h.metrics(bat, bowl, {'hi': 2000, 'lo': 2000})
        x = bat[bat.pid == 'x'].set_index('mk')
        self.assertGreater(x.imp['lo'], 0)
        self.assertGreater(x.pni['lo'], x.pni['hi'])
        self.assertGreater(x.pni['lo'], x.imp['lo'])        # scaled up on a low-scoring pitch

    def test_match_factor_is_ratio_of_sums(self):
        bat, bowl, _, _ = h.metrics(self.bat.copy(), self.bowl.copy(), {'m1': 2000})
        car = h.careers(bat, bowl, {}, {'m1': 'K'})
        self.assertAlmostEqual(car['b0']['mf_avg'], 1.0)
        self.assertAlmostEqual(car['w0']['bmf_avg'], 1.0)


class Linking(unittest.TestCase):
    def test_unique_lines_link_ids_and_ambiguous_ones_do_not(self):
        kb = pd.DataFrame([dict(mk='k:1', pid='k:10', runs=55, balls=60, outs=1), dict(mk='k:1', pid='k:11', runs=0, balls=1, outs=1),
                           dict(mk='k:1', pid='k:12', runs=0, balls=1, outs=1)])
        cb = pd.DataFrame([dict(mk='c:a', pid='c:A', runs=55, balls=60, outs=1), dict(mk='c:a', pid='c:B', runs=0, balls=1, outs=1),
                           dict(mk='c:a', pid='c:C', runs=0, balls=1, outs=1)])
        empty = pd.DataFrame(columns=['mk', 'pid', 'balls', 'conc', 'wkts'])
        link, agree = h.link_ids({'c:a': 'k:1'}, kb, empty, cb, empty)
        self.assertEqual(link, {'c:A': 'k:10'})
        self.assertEqual(agree['bat'], 1.0)


if __name__ == '__main__':
    unittest.main()
