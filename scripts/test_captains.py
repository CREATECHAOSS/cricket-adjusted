"""Checks for The Captain's Call: python -m unittest discover -s scripts -p test_captains.py"""
import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

import captain_judge as J
import captain_model as C
import long_model as Q

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data/captains-call'
read = lambda f: json.loads((DATA / f).read_text(encoding='utf-8'))


class Flat:
    """Overs that always bring the same."""
    def __init__(self, wickets=.1, runs=3.):
        n = {p: Q.features(p, 0., 0, 100.).shape[-1] for p in range(4)}
        self.wk, self.rn = ({p: np.r_[np.log(x), np.zeros(n[p] - 1)] for p in n} for x in (wickets, runs))


class Model(unittest.TestCase):
    def test_batting_on_loses_nobody(self):
        alive, gone = C.ahead(Flat(), 2, 300, 7, 100., (0., 0.), (0., 0.))
        self.assertEqual(alive.shape, (len(C.WAIT), len(C.LEADS)))
        np.testing.assert_allclose(alive.sum(1) + gone.sum(1).cumsum(), 1, atol=1e-6)
        self.assertAlmostEqual(float((alive[3] + gone[:4].sum(0)) @ C.LEADS), 15, delta=.5)       # five overs at three

    def test_a_chase_with_no_time_is_drawn_and_a_long_one_lost(self):
        V, far = C.chases(Flat(.12, 3.), 0.), int(np.flatnonzero(Q.G == -400)[0])
        self.assertGreater(V[3, 1, 0, far, 1], .99)
        self.assertLess(V[400, 1, 0, far].sum(), .1)

    def test_the_correction(self):
        w, d = J.bend(np.zeros(3), np.array([.5]), np.array([.3]), 300)
        self.assertAlmostEqual(w[0], .5), self.assertAlmostEqual(d[0], .3)
        w, d = J.bend(np.array([0, -.7, -.5]), np.array([.5, .5]), np.array([.3, .3]), np.array([200, 500]))
        self.assertTrue(.5 < w[0] < w[1])

    def test_cost(self):
        """Closing at 70 when batting on was worth 74 cost four; four overs before it, a point an over was lost by waiting."""
        k = pd.DataFrame(dict(mid='m', inn=2, end_row=[False, True], like=20, D=[60., 70.], O=[59., 74.]))
        c = J.calls(k)
        self.assertEqual((c.early.item(), c.late.item(), c.net.item()), (4, C.STEP, 0))
        self.assertEqual(J.calls(k.assign(like=3)).late.item(), 0)


class Page(unittest.TestCase):
    def test_the_file(self):
        d = read('calls.json')
        r = pd.DataFrame(d['rows'], columns=d['keys'])
        self.assertTrue(r.id.is_unique and r.date.is_monotonic_increasing and r.date.max() <= d['last'])
        self.assertTrue((r[r.date < '2024-03'].captain.notna()).all())
        self.assertTrue(r['lead'].between(0, 800).all() and r.down.between(0, 9).all())
        clarke = r[(r.date == '2013-08-21') & (r.side == 'Australia')].iloc[0]                     # The Oval: 227 to win
        self.assertEqual((clarke.captain, clarke['lead'], clarke.won), ('Michael Clarke', 226, 50))

    def test_what_is_said_follows_the_verdicts(self):
        c, t = read('check.json'), re.sub(r'\s+', ' ', (ROOT / 'captains-call/index.html').read_text(encoding='utf-8'))
        self.assertTrue(c['right']['third']['passed'])
        self.assertEqual(c['caution']['third']['says'], "can't tell")
        self.assertTrue(c['now']['right']['passed'] and not c['now']['captains']['passed'])
        self.assertIn('So we don’t call it', t)                                        # the odds as they are now lean to caution, the first ones didn't
        self.assertFalse(c['captains']['passed'] or c['toss']['passed'])
        self.assertTrue(c['follow']['gap'][1] < 0 < c['follow']['gap'][2])
        self.assertLess(c['caution']['first']['withdrawn']['close_better'], .01)
        for x in ('They aren’t shown to be too cautious', 'No captain is shown to be better at it', 'too close to call', f"of the {c['captains']['captains']} captains"):
            self.assertIn(x, t)
        self.assertNotIn('{{', t)

    @unittest.skipUnless(shutil.which('node'), 'needs node')
    def test_the_sums_on_the_page(self):
        r = subprocess.run(['node', str(ROOT / 'scripts/test_captains.js')], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
