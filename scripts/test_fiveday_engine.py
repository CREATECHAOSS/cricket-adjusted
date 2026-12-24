"""Runs test_fiveday_engine.js, and checks the sums that fiveday_profiles.py and the engine both do:
python -m unittest discover -s scripts -p test_fiveday_engine.py (the first needs Node; skipped without it)"""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fiveday_profiles as fp  # noqa: E402


class FiveDayEngine(unittest.TestCase):
    @unittest.skipUnless(shutil.which('node'), 'Node is not installed')
    def test_engine(self):
        r = subprocess.run([shutil.which('node'), str(Path(__file__).with_name('test_fiveday_engine.js'))], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    @unittest.skipUnless(shutil.which('node'), 'Node is not installed')
    def test_python_and_engine_do_the_same_sums(self):
        r = subprocess.run([shutil.which('node'), str(Path(__file__).with_name('test_fiveday_engine.js')), 'states'], capture_output=True, text=True, encoding='utf-8')
        d = json.loads(r.stdout)
        cap, q = d['T']['captain'], {k: np.array([p[k] for p in d['players']], float) for k in ('share', 'opens', 'spin', 'bowl')}
        self.assertGreater(len(d['states']), 1000)
        self.assertGreater(sum(x['declare'] > .05 for x in d['states']), 20)
        for x in d['states']:
            one = lambda k: np.array([x[k]])
            self.assertEqual(fp.state_index(one('inn'), one('lead'), one('left'), one('down'))[0], x['state'])
            if x['declare']:
                z = fp.declare_features(x['inn'], *(one(k) for k in ('runs', 'lead', 'left', 'down')))[0] @ cap['declare'][x['inn']]
                self.assertAlmostEqual(1 / (1 + np.exp(-z)), x['declare'], places=9)
            f = fp.choice_features(q['share'], q['opens'], q['spin'], q['bowl'], x['over'] % 80, x['spent'], x['asia'], x['over'],
                                   *(np.array(x[k]) for k in ('last', 'spell', 'load', 'took')))
            w = np.exp(f @ cap['bowl'])[x['men']]
            np.testing.assert_allclose(w / w.sum(), x['odds'], atol=1e-9)

    def test_clock_of_a_dry_country(self):
        """Draws show the overs there were; quick wins, which only bound them, must not pull the figure down."""
        side = lambda o: dict(overs=o)
        wet = [dict(innings=[side(280)], result=2, days=5, host='Wet')] * 30
        dry = [dict(innings=[side(440)], result=2, days=5, host='Dry')] * 30 + [dict(innings=[side(230)], result=0, days=3, host='Dry')] * 60
        avail, _, by = fp.overs_available(wet + dry)
        mid = np.arange(fp.FULL // 10) * 10 + 5
        self.assertGreater(by['Dry'] @ mid, 400)
        self.assertLess(by['Wet'] @ mid, 340)
        self.assertTrue((avail[-60:] >= 230).all())

    def test_a_player_gets_his_rating(self):
        base = np.array([.729, .145, .036, .009, .061, .004, .016])
        f = fp.to_talent(base, np.array([[1, 1.2, 1, 1, .8, 1.5, 1], [1.1, 1, 1, .5, 1, .3, 1]]), np.array([1.15, .7]), np.array([.7, 1.9]))
        p = base * f
        np.testing.assert_allclose(p.sum(1), 1, atol=1e-6)
        np.testing.assert_allclose(p @ fp.RUNS / (base @ fp.RUNS), [1.15, .7], atol=1e-3)
        np.testing.assert_allclose(p[:, -1] / base[-1], [.7, 1.9], atol=1e-6)

    def test_every_match_state_has_a_place(self):
        rng = np.random.default_rng(1)
        n = 20000
        inn, lead, left, down = rng.integers(0, 4, n), rng.integers(-600, 600, n), rng.integers(1, 450, n), rng.integers(0, 10, n)
        lead = np.where(inn == 3, -np.abs(lead), lead)
        s = fp.state_index(inn, lead, left, down)
        self.assertEqual((s.min(), s.max()), (0, fp.STATES - 1))
        for a, b, i in ((0, 3, 0), (3, 12, 1), (12, 33, 2), (33, 57, 3)):
            self.assertTrue(((s[inn == i] >= a) & (s[inn == i] < b)).all())


if __name__ == '__main__':
    unittest.main()
