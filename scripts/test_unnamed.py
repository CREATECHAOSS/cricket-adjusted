"""Checks on the men the scorecards left unnamed (unnamed.py, data/players/who_is_who.json)."""
import json
import sys
import unittest
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
read = lambda f: json.loads((ROOT / 'data' / f'{f}.json').read_text(encoding='utf-8'))
BOXES = ('tests/hist_tests_box', 'white-ball/hist_odi_box')


class Named(unittest.TestCase):
    def test_nobody_left(self):
        for f in (*BOXES, 'tests/hist_tests_careers', 'white-ball/hist_odi_careers', 'player/index', 'ask/who', 'selectors/players', 'timeless/players', 'museum/walls'):
            self.assertNotIn('Unnamed (', (ROOT / 'data' / f'{f}.json').read_text(encoding='utf-8'), f)

    def test_each_has_his_sources(self):
        for i, m in read('players/who_is_who')['named'].items():
            self.assertTrue(m['cards'] and all(u.startswith('https://') for u in m['cards']), i)
            self.assertTrue(m['wikipedia'].startswith('https://en.wikipedia.org/wiki/'), i)
            self.assertEqual(m['name'].removesuffix(' senior').split()[-1], m['printed'].split()[-1], i)

    def test_shown_under_his_name_and_once(self):
        """The scorecards show each man by the name found, and no second man of that name and side is about unless the pages know the two are one."""
        from selectors_data import SAME
        named, seen, sides = read('players/who_is_who')['named'], defaultdict(set), defaultdict(set)
        for f in BOXES:
            d = read(f)
            for k in ('bat', 'bowl'):
                for r in d[k]:
                    p = d['player_ids'][r[0]]
                    seen[p].add(d['players'][r[0]])
                    sides[d['players'][r[0]], d['teams'][r[2]]].add(SAME.get(p.removeprefix('c:'), p))
        for i, m in named.items():
            self.assertEqual(seen[f'k:{i}'], {m['name']})
            self.assertEqual(sides[m['name'], m['side']], {f'k:{i}'}, m['name'])

    def test_one_line_each_in_ask(self):
        who = [(w[0], w[3]) for w in read('ask/who')]
        self.assertFalse([n for n, _ in who if n.startswith(('k:', 'c:'))])
        self.assertFalse({n for n, _ in who} & {'AG Puttick', 'GR Breese', 'P Dharmani'})          # the league files' names for three of them
        for m in read('players/who_is_who')['named'].values():
            self.assertEqual(sum(n == m['name'] and s in (m['side'], '') for n, s in who), 1, m['name'])


if __name__ == '__main__':
    unittest.main()
