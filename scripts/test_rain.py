"""Checks the rain rule's sums, its published D/L table and its page: python -m unittest discover -s scripts -p test_rain.py"""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import rain_dl  # noqa: E402
import rain_rule  # noqa: E402

D = json.loads((ROOT / 'data/rain/rain.json').read_text(encoding='utf8'))


class Rain(unittest.TestCase):
    def test_published_table_is_redrawn(self):
        for w, row in rain_dl.TABLE.items():
            np.testing.assert_allclose(100 * rain_dl.share(rain_dl.LEFT * 6, w), row, atol=.06)

    def test_standard_target(self):
        # Wikipedia's example: 254 with all resources, 90% left for the chase
        self.assertEqual(rain_dl.standard_target(254, 1., .9, 245), 229)
        self.assertEqual(rain_dl.standard_target(200, .8, .9, 245), 225)

    def test_fit_finds_a_made_up_rule(self):
        r = np.random.default_rng(0)
        true = rain_rule.unpack(rain_rule.start('T20'))
        n = 20000
        u, w, t = r.integers(1, 20, n).astype(float), r.integers(0, 9, n), r.integers(120, 220, n)
        m = rain_rule.to_come(true, u, w, t, 160.)
        need = np.maximum(1, np.round(m + r.normal(0, 1, n) * (5 + .15 * m)))
        won = r.random(n) < rain_rule.chance(true, u, w, need, t, 'T20')
        got = rain_rule.unpack(rain_rule.fit('T20', u, w, need, t, won, np.ones(n))[0])
        a, b = (rain_rule.to_come(p, np.array([15., 10, 5]), np.array([1, 4, 6]), 171, 160.) for p in (true, got))
        np.testing.assert_allclose(a, b, rtol=.08)

    def test_real_matches(self):
        self.assertGreater(len(D['matches']), 100)
        final = next(r for r in D['matches'] if r['date'] == '2023-05-29')
        self.assertEqual((final['s1'], final['target'], final['target_overs'], final['winner']), (214, 171, 15, 'Chennai Super Kings'))
        for r in D['matches']:
            self.assertTrue(0 <= r['chance'] <= 1 and 0 <= r['ours'] <= r['s1'] + 60)

    def test_page_quotes_the_file(self):
        page = (ROOT / 'src/rain_page.html').read_text(encoding='utf8')
        self.assertIn(f"{D['result']['chases']:,}", page)
        self.assertIn('{{rain.chases}} full T20s', page)                 # filled from the file by build.py
        self.assertIn(f"{D['result']['odi']['chases']} chases", page)
        self.assertIn(D['result']['level']['targets'][1], page)
        self.assertFalse(re.search(r'\bbet(s|ting)?\b', page))

    def test_engine_and_page(self):
        r = subprocess.run(['node', str(ROOT / 'scripts/test_rain.js')], capture_output=True, text=True, encoding='utf8')
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])


if __name__ == '__main__':
    unittest.main()
