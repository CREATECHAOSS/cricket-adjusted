"""The Grid: the facts agree, the days stand, and the page holds together, played in a stand-in for the browser's page. Run: python scripts/test_grid.py"""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import grid  # noqa: E402

ROOT = grid.ROOT
read = lambda f: json.loads((ROOT / 'data/grid' / f).read_text(encoding='utf-8'))
MEN, DAYS, CHECK, FINALS = read('men.json'), read('days.json'), read('twice.json'), read('finals.json')


class Tests(unittest.TestCase):
    def test_second_program(self):
        self.assertEqual(CHECK['disagree'], 0)
        self.assertEqual((CHECK['men'], CHECK['facts']), (len(MEN['names']), len(MEN['facts'])))
        self.assertLess(len(CHECK['other_surname']), 30)              # men our sources call by another surname; each was looked at

    def test_finals(self):
        self.assertEqual(list(FINALS), grid.CUPS['ODI'])
        facts = [f[0] for f in MEN['facts']]
        size = lambda k: sum(bin(b).count('1') for b in __import__('base64').b64decode(MEN['has'][facts.index(k)]))
        self.assertTrue(size('cupwon') < size('cup') <= 22 * len(FINALS))
        self.assertEqual(size('iwon') >= 11 * 5, True)

    def test_columns(self):
        for k in ('side', 'first', 'last', 'played', 'page'):
            self.assertEqual(len(MEN[k]), len(MEN['names']), k)
        self.assertTrue(all(a <= b for a, b in zip(MEN['first'], MEN['last'])))
        self.assertFalse([n for n in MEN['names'] if re.search(r'\d', n)])
        self.assertLess((ROOT / 'data/grid/men.json').stat().st_size, 320_000)

    def test_begun_days_stand(self):
        self.assertEqual(DAYS['first'], '2026-12-30')
        old = subprocess.run(['git', 'show', 'HEAD:data/grid/days.json'], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
        if old.returncode == 0:
            was = json.loads(old.stdout)
            day = lambda d, i: [d['keys'][k] for k in d['grids'][i]]
            from datetime import date
            for i in range(min(len(was['grids']), max(0, (date.fromisoformat(MEN['through']) - date.fromisoformat(was['first'])).days + 1))):
                self.assertEqual(day(was, i), day(DAYS, i), i)

    def test_page(self):
        html = (ROOT / 'grid/index.html').read_text(encoding='utf-8')
        self.assertNotIn('{{', html)
        script = (ROOT / 'assets/grid.js').read_text(encoding='utf-8')
        for x in set(re.findall(r"\$\('([\w-]+)'\)", script)):
            self.assertIn(f'id="{x}"', html)
        text = re.sub(r'<[^>]+>', ' ', html + script).lower()
        for word in ('% of players', 'percent of players', 'bet ', 'odds'):
            self.assertNotIn(word, text.split('how rarity')[-1])

    @unittest.skipUnless(shutil.which('node'), 'Node.js is not installed')
    def test_rules(self):
        for f in ('test_grid.js', 'test_grid_page.js'):
            r = subprocess.run(['node', str(ROOT / 'scripts' / f)], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(r.returncode, 0, r.stderr[-2500:])


if __name__ == '__main__':
    unittest.main()
