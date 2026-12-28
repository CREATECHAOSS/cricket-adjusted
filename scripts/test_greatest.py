"""The Greatest, Your Way: its wins are Match Winners' own, the words are true, and the page's sums (test_greatest.js).  python scripts/test_greatest.py"""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import packed  # noqa: E402
from greatest_data import CUPS, CUPS20  # noqa: E402

read = lambda f: json.loads((ROOT / f).read_text(encoding='utf-8'))


class Greatest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.men, cls.page, cls.check = (read(f'data/greatest/{f}.json') for f in ('men', 'page', 'check'))

    def test_the_wins_are_match_winners(self):
        pub = {p[0]: p[3] for p in packed.load(ROOT / 'data/wins/players.json')['players']}
        for pid, name, _, fs in self.men['men']:
            for f, (cells, var) in fs.items():
                rows = [[int(v) for v in c.split(',')] for c in cells.split(';')]
                self.assertTrue(all(0 <= r[1] < 8 and r[2] > 0 for r in rows), name)
                if f in pub[pid]:
                    self.assertAlmostEqual(sum(r[3] + r[4] for r in rows) / 1e4, pub[pid][f][5] + pub[pid][f][6], delta=.45, msg=f'{name} {f}')
                    self.assertLessEqual(abs(sum(r[2] for r in rows) - pub[pid][f][0]), 7, f'{name} {f}')          # the first build, by hand, lacked seven ODIs the weekly refresh has
                self.assertGreater(var[0] + var[1] + 2 * var[2], 0)

    def test_big_matches_are_dated_in_order(self):
        for cups in (CUPS, CUPS20):
            self.assertTrue(all(a <= b for a, b in cups) and all(cups[i][1] < cups[i + 1][0] for i in range(len(cups) - 1)))

    def test_other_scales_agree_mostly(self):
        self.assertTrue(all(s['first'] > .6 and s['ten'] > 8 for s in self.page['same'].values()), self.page['same'])

    def test_plain_words(self):
        for f in ('src/greatest_page.html', 'assets/greatest.js', 'assets/greatest-core.js'):
            t = re.sub(r'<style>.*?</style>', '', (ROOT / f).read_text(encoding='utf-8'), flags=re.S)
            self.assertNotRegex(t.lower(), r'\b(bet|bets|betting|gamble|clutch)\b', f)
        t = (ROOT / 'greatest/index.html').read_text(encoding='utf-8')
        self.assertNotIn('{{', t)
        self.assertIn('This is a choice, not a forecast', t)

    @unittest.skipUnless(shutil.which('node'), 'node is not here')
    def test_sums(self):
        r = subprocess.run(['node', str(ROOT / 'scripts/test_greatest.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])


if __name__ == '__main__':
    unittest.main()
