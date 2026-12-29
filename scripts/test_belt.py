"""The Belt: the rule on made-up matches, the page's file, and the second program."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import belt  # noqa: E402

P = json.loads((ROOT / 'data/belt/page.json').read_text(encoding='utf-8'))['formats']


def match(no, end, a, b, won=None, through=None):
    return dict(no=no, id=str(no), start=end, end=end, sides=(a, b), won=won, by='', through=through, at='')


class Belt(unittest.TestCase):
    def path(self, M, **k):
        return [(r[0], r[1]['no'], r[2]) for r in belt.follow(M, **k)]

    def test_the_rule(self):
        M = [match(1, '01', 'A', 'B', 'A'), match(2, '02', 'B', 'C', 'C'), match(3, '03', 'A', 'C'), match(4, '04', 'A', 'World XI', 'World XI'),
             match(5, '05', 'B', 'A', None, 'B'), match(6, '06', 'C', 'A', 'C'), match(7, '07', 'A', 'B', 'B'), match(8, '08', 'C', 'B', 'C')]
        self.assertEqual(self.path(M), [('A', 1, 2), ('C', 6, 1)])                          # a draw, a World XI and a tie leave it; it isn't B's to win from A
        self.assertEqual(self.path(M, ties=True)[1], ('B', 5, 1))

    def test_gap(self):
        M = [match(1, '2001-01-01', 'A', 'B', 'A'), match(2, '2001-01-05', 'A', 'B', 'B'), match(4, '2001-01-09', 'C', 'B')]
        g = belt.gaps(M, [3], belt.follow(M))
        self.assertEqual((g[0]['no'], g[0]['b'], g[0]['held'][-1]), (3, '2001-01-09', 'B'))

    def test_known_reigns(self):
        T = P['TEST']['teams']
        long = max(range(len(P['TEST']['reigns']) - 1), key=lambda i: belt.day(P['TEST']['reigns'][i + 1][1]) - belt.day(P['TEST']['reigns'][i][1]))
        r = P['TEST']['reigns'][long]
        self.assertEqual((T[r[0]], r[1][:4], P['TEST']['reigns'][long + 1][1][:4]), ('South Africa', '1967', '1992'))        # the page says so in words
        for k, first in (('TEST', ('Australia', '1877-03-19')), ('ODI', ('Australia', '1971-01-05')), ('T20I', ('Australia', '2005-02-17'))):
            f = P[k]
            self.assertEqual((f['teams'][f['reigns'][0][0]], f['reigns'][0][1]), first)
            for a, b in zip(f['reigns'], f['reigns'][1:]):
                self.assertEqual(a[0], b[3])                                               # it was taken from whoever had it
                self.assertLessEqual(a[1], b[1])

    def test_words(self):
        r = subprocess.run(['node', str(ROOT / 'scripts/test_belt.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr[-800:])

    def test_second_program(self):
        try:
            there = (belt.root() / 'tests_json.zip').exists()
        except (subprocess.CalledProcessError, OSError):
            there = False
        if not there or os.environ.get('GITHUB_EVENT_NAME') == 'pull_request':
            return                                                                         # it needs the scorecards; the weekly refresh always runs it
        r = subprocess.run([sys.executable, str(ROOT / 'scripts/belt_check.py')], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_page(self):
        t = (ROOT / 'belt/index.html').read_text(encoding='utf-8')
        self.assertIn("window.BELT = '../data/belt/page.json", t)


if __name__ == '__main__':
    unittest.main()
