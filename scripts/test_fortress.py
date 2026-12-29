"""The Fortress: the rules on made-up matches, records everybody knows, the second program's word, and the page played through."""
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import fortress  # noqa: E402

read = lambda k: json.loads((ROOT / f'data/fortress/{k}.json').read_text(encoding='utf-8'))


def seq(word, odds=.5):
    """A side's matches as letters, against B."""
    rows = [dict(id=str(i), day=f'2000-01-{i + 1:02}', res='W' if x in 'WL' else x, won={'W': 'A', 'L': 'B'}.get(x), a='A', b='B') for i, x in enumerate(word)]
    return rows, {r['id']: ('A', odds) for r in rows}


class Fortress(unittest.TestCase):
    def runs(self, word, kind):
        rows, odds = seq(word)
        return [(r['n'], r['w'], r['how']) for r in fortress.runs(rows, 'A', odds, kind)]

    def test_rules(self):
        self.assertEqual(self.runs('WWDWTWNWL', 'won'), [(2, 2, 'D'), (1, 1, 'T'), (2, 2, 'L')])       # a draw and a tie end a run of wins; no result doesn't
        self.assertEqual(self.runs('WWDWTWNWLD', 'unbeaten'), [(7, 5, 'L'), (1, 0, None)])
        self.assertEqual(self.runs('NNWNN', 'won'), [(1, 1, None)])

    def test_chance(self):
        rows, odds = seq('WWNWL', .8)
        run = next(fortress.runs(rows, 'A', odds, 'won'))
        self.assertAlmostEqual(run['p'], .8 ** 3)
        self.assertIsNone(next(fortress.runs(rows, 'A', {'0': ('A', .8)}, 'won'))['p'])                # one match without odds: no chance for the run
        other = [dict(r, won='B') for r in rows]
        self.assertAlmostEqual(next(fortress.runs(other[:2], 'B', odds, 'won'))['p'], .2 ** 2)

    def test_known(self):
        d = read('TEST')
        T, G = d['teams'], [g[0] for g in d['grounds']]
        top = lambda at, unbeaten: [(T[r[0]], r[3], r[8][:4], r[9][:4]) for r in d['runs'] if r[2] == unbeaten and (r[1] == at or isinstance(r[1], int) and G[r[1]] == at)]
        for x in (('Australia', 16, '1999', '2001'), ('Australia', 16, '2005', '2008')):               # in the list, not at the top of it: records fall
            self.assertIn(x, top('all', False))
        self.assertIn(('West Indies', 27, '1982', '1984'), top('all', True))
        self.assertIn(('Australia', 31, '1989', '2019'), top('The Gabba', True))                  # the page's first lines say these two
        self.assertIn(('Pakistan', 34, '1955', '2000'), top('National Stadium', True))
        d = read('ODI')
        self.assertIn(('Australia', 21, '2003-05-25'), [(d['teams'][r[0]], r[3], r[10] and r[10][1]) for r in d['runs'] if r[1] == 'all' and not r[2]])

    def test_odds_only_where_they_passed(self):
        P = read('page')['formats']
        c = json.loads((ROOT / 'data/sides/check.json').read_text(encoding='utf-8'))
        self.assertEqual({k for k, f in P.items() if 'odds' in f}, {'ODI', 'LEAGUES'} & set(c))
        for k in ('TEST', 'T20I'):
            self.assertTrue(all(r[11] is None for r in read(k)['runs']))

    def test_counted_twice(self):
        for k, x in read('twice').items():
            self.assertEqual((x['wrong'], x['runs'], x['records']), (0, len(read(k)['runs']), len(read(k)['record'])))

    def test_grounds_have_sources(self):
        """A ground we placed by hand has a page behind it, and one only."""
        P = read('places')
        for k in ('TEST', 'ODI', 'T20I'):
            said = [str(n) for u, ns in P['sources'][k].items() if u.startswith('https://') for n in ns]
            self.assertEqual(sorted(said), sorted(P[k]), k)

    def test_page(self):
        r = subprocess.run(['node', str(ROOT / 'scripts/test_fortress.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr[-900:])


if __name__ == '__main__':
    unittest.main()
