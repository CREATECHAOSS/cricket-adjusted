"""Name That Match: the rule still picks these matches, the clues were checked, and the page holds together. Run: python scripts/test_name_match.py"""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import name_match  # noqa: E402

ROOT = name_match.ROOT
read = lambda f: json.loads((ROOT / 'data' / f).read_text(encoding='utf-8'))
D, CHECK, G = read('name-match/matches.json'), read('name-match/checked.json'), read('greatest-matches/index.json')


class Tests(unittest.TestCase):
    def test_every_clue_was_checked(self):
        self.assertEqual((CHECK['matches'], CHECK['wrong'], CHECK['early'], CHECK['by_runs_differs']), (len(D['matches']), 0, 0, []))

    def test_the_rule_picks_them(self):
        rows = {r[1]: r for r in G['rows']}
        for k, m in D['matches'].items():
            r = rows[k]
            self.assertEqual((r[2], [G['names']['team'][i] for i in r[3:5]], r[5]), (m['date'], m['sides'], m['won']), k)
            self.assertEqual(name_match.why(r, G['names']), m['rule'], k)
        known = ['ODI-1144530', 'TEST-1152848', 'TEST-215010', 'ODI-433606', 'T20I-951373', 'T20I-1415755', 'IPL-1181768', 'IPL-1359487', 'TEST-1322356', 'ODI-238200']
        self.assertGreaterEqual(sum(k in D['matches'] for k in known), 9)

    def test_page(self):
        html = (ROOT / 'name-match/index.html').read_text(encoding='utf-8')
        self.assertNotIn('{{', html)
        for x in set(re.findall(r"\$\('(nm-(?:stage|live|today|endless))'\)", (ROOT / 'assets/name-match.js').read_text(encoding='utf-8'))):
            self.assertIn(f'id="{x}"', html)
        self.assertLess((ROOT / 'data/name-match/matches.json').stat().st_size, 200_000)
        v = lambda p: re.search(r'greatest-matches/", "v": "(\w+)"|NAME_MATCH = \[.*"\?v=(\w+)"\]', (ROOT / p).read_text(encoding='utf-8'))
        self.assertEqual(v('name-match/index.html')[2], v('greatest-matches/index.html')[1])                  # the same addresses, so loaded once

    @unittest.skipUnless(shutil.which('node'), 'Node.js is not installed')
    def test_rules(self):
        for f in ('test_name_match.js', 'test_name_match_page.js'):
            r = subprocess.run(['node', str(ROOT / 'scripts' / f)], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(r.returncode, 0, r.stderr[-2500:])


if __name__ == '__main__':
    unittest.main()
