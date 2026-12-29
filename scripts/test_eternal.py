"""The Eternal Cup: who is in it, the chances, the test's verdict and the page's words."""
import datetime
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import eternal_check  # noqa: E402

read = lambda f: json.loads((ROOT / f'data/eternal/{f}.json').read_text(encoding='utf-8'))
words = lambda: re.sub(r'\s+', ' ', re.sub('<[^>]+>', ' ', re.sub(r'(?s)<(script|style).*?</\1>', ' ', (ROOT / 'eternal/index.html').read_text(encoding='utf-8'))))


class Eternal(unittest.TestCase):
    def test_who_is_in(self):
        d = read('cup')
        s, r = d['sides'], d['rule']
        self.assertEqual(len({x['id'] for x in s}), 32)
        self.assertEqual([x['v'] for x in s], sorted((x['v'] for x in s), reverse=True))
        for a in s:
            self.assertEqual(len(set(a['xi'])), 11, a['id'])
            self.assertLessEqual(sum(b['team'] == a['team'] for b in s), r['country'])
            for b in s:
                if a is not b and a['team'] == b['team']:
                    self.assertGreaterEqual(abs((datetime.date.fromisoformat(a['on']) - datetime.date.fromisoformat(b['on'])).days), r['apart'] * 365)
                    self.assertLessEqual(len(set(a['xi']) & set(b['xi'])), r['shared'], (a['id'], b['id']))

    def test_ratings_are_greatest_sides_own(self):
        """No side is rated above the peak Greatest Sides gives its country, and its best is that peak (unless a newer refresh has moved it)."""
        d, o = read('cup'), json.loads((ROOT / 'data/sides/odi.json').read_text(encoding='utf-8'))
        if o['last'] != d['through']:
            self.skipTest('Greatest Sides has moved on; the cup is a fixed edition')
        for t in {s['team'] for s in d['sides']}:
            self.assertAlmostEqual(max(s['v'] for s in d['sides'] if s['team'] == t), o['peak'][t]['v'], delta=.0015)          # both are rounded

    def test_chances(self):
        for q in read('cup')['chances'].values():
            self.assertAlmostEqual(sum(q['win']), 1, places=2)
            self.assertAlmostEqual(sum(q['final']), 2, places=2)
            for w, m, f, s, lo, hi in zip(*(q[k] for k in ('win', 'mean', 'final', 'semi', 'lo', 'hi'))):
                self.assertTrue(w <= f <= s and lo <= w <= hi)
                self.assertLess(abs(w - m), .012)                                # 20,000 cups played, and the same worked out exactly

    def test_verdict(self):
        """The rule as committed gives the verdict on file, and the page keeps to it: no scorecards."""
        c = read('check')
        self.assertEqual({k: bool(v) for k, v in eternal_check.judge(c).items()}, c['passed'])
        self.assertEqual(c['passed'], dict(A=True, B=True, C=False, D=False, E=False))
        page = (ROOT / 'eternal/index.html').read_text(encoding='utf-8')
        self.assertNotIn('engine.json', page)
        t = words()
        self.assertIn(f"{c['loss']['engine']:.3f} against {c['loss']['sides']:.3f}", t)
        self.assertIn(f"on {c['matches']} real ODIs", t)

    def test_words(self):
        t, q = words(), read('cup')['chances']['0']
        self.assertIn(f"won {100 * max(q['win']):.0f}% of them", t)
        self.assertNotIn('{{', t)
        for bad in (r'\bbets?\b', r'\bbetting\b', r'\btips?\b', r'\bstake', r'\bwager'):
            self.assertNotRegex(t.lower() + (ROOT / 'assets/eternal.js').read_text(encoding='utf-8').lower(), bad)

    def test_rules_and_page(self):
        r = subprocess.run(['node', str(ROOT / 'scripts/test_eternal.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr[-1500:])


if __name__ == '__main__':
    unittest.main()
