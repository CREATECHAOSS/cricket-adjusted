"""Checks The Time Machine: python -m unittest discover -s scripts -p test_time_machine.py"""
import json
from pathlib import Path
import sys
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from time_machine import BEST, bridge, change, fit, world  # noqa: E402

ROOT = HERE.parent
CHECK = json.loads((ROOT / 'data' / 'time-machine' / 'check.json').read_text(encoding='utf-8'))


class Method(unittest.TestCase):
    def test_no_bridge_can_tell_one_best_age_from_another(self):
        D, _ = world(np.random.default_rng(1), .2, 29, y0=1960)
        a, b = (bridge(D, 10, x, True)[2][0] for x in BEST)
        self.assertLess(np.abs(a - b).max(), 1e-6)                                # the same forecast to the last decimal
        c, s, K = fit(D)
        gap = change(c, s, K, BEST[0], [50], 2026) - change(c, s, K, BEST[1], [50], 2026)
        self.assertGreater(abs(gap[0]), 5)                                        # and yet a different history

    def test_a_planted_rise_is_found_when_the_best_age_is_told(self):
        got = []
        for i in range(12):
            D, S = world(np.random.default_rng(i), .5, 29, strict=.05)
            got.append(change(*fit(D), 29, [60], 2016)[0] - (S[-71] - S[-11]))
        self.assertLess(abs(np.mean(got)), 6)                                     # of a true change of about 30


class WrittenUp(unittest.TestCase):
    def test_it_failed_and_there_is_no_page(self):
        self.assertFalse((ROOT / 'time-machine').exists())
        w = CHECK['worlds']
        self.assertEqual(w['rules'], [all(a < b for a, b in zip(w['miss'], w['never'])), all(.7 <= x <= .9 for x in w['inside']), all(abs(x) < .5 for x in w['invented'])])
        self.assertFalse(all(w['rules']))
        for side in ('bat', 'bowl'):
            self.assertFalse(any(CHECK['real'][side]['rules']))
            self.assertFalse(all(v['lead'][1] > 0 for v in CHECK['bridges'][side].values()))

    def test_the_write_up_quotes_the_file(self):
        text = (ROOT / 'README.md').read_text(encoding='utf-8')
        w = CHECK['worlds']
        for i, b in enumerate(w['back']):
            self.assertIn(f"| {b} years | {w['miss'][i]:.1f} | {w['never'][i]:.1f} | {w['told'][i]:.1f} |", text)


if __name__ == '__main__':
    unittest.main()
