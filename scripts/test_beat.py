"""Beat the Model: the files keep the rules written in beat_data.py. Then the page's own tests.  python scripts/test_beat.py"""
import json
import re
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parent.parent
read = lambda f: json.loads((ROOT / f).read_text(encoding='utf-8'))
KINDS = ('tests', 't20is', 'mid-tests', 'mid-odis', 'mid-t20s')
FULL = {'Afghanistan', 'Australia', 'Bangladesh', 'England', 'India', 'Ireland', 'New Zealand', 'Pakistan', 'South Africa', 'Sri Lanka', 'West Indies', 'Zimbabwe'}


class Files(unittest.TestCase):
    def setUp(self):
        self.q = {k: read(f'data/beat/{k}.json') for k in KINDS}
        self.a = {k: read(f'data/beat/{k}-answers.json') for k in KINDS}

    def test_only_odds_that_passed(self):
        check, ledger = read('data/beat/check.json'), read('data/ledger/check.json')['matches']
        self.assertEqual([k for k, v in check.items() if v['offered']], list(KINDS))
        for k, v in check.items():
            self.assertEqual(v['offered'], v['lead'][1] > 0, k)                      # rule 5: the leagues before a match missed it
        self.assertEqual({p.stem for p in (ROOT / 'data/beat').glob('*.json')}, {'check', *KINDS, *(f'{k}-answers' for k in KINDS)})
        self.assertTrue(ledger['TEST']['passed'] and ledger['T20I']['passed'] and not ledger['ODI']['passed'])
        for k, first in (('tests', '2021'), ('t20is', '2023'), ('mid-tests', '2009'), ('mid-odis', '2009'), ('mid-t20s', '2009')):
            self.assertGreaterEqual(min(a[2] for a in self.a[k]), first)

    def test_no_match_is_in_two_kinds(self):
        seen = [(a[2], frozenset((q['a'], q['b']))) for k in KINDS for q, a in zip(self.q[k], self.a[k])]
        self.assertEqual(len(seen), len(set(seen)))

    def test_who_and_when(self):
        self.assertTrue(all({q['a'], q['b']} <= FULL for q in self.q['t20is']))
        self.assertFalse(any(q['comp'] == 'SMA' for k in KINDS for q in self.q[k]))
        for q in self.q['mid-odis']:
            self.assertFalse(len(q['inns']) == 2 and q['overs'] >= 45)
        for k in KINDS:
            for q, (out, p, *_) in zip(self.q[k], self.a[k]):
                self.assertAlmostEqual(sum(p), 1, delta=.004)
                self.assertGreater(p[out], 0)
                if k.startswith('mid'):
                    self.assertLessEqual(max(p), .99 if k == 'mid-tests' else .951)          # drawn at 95% or less; the Tests' odds were changed since (beat_tests.py)
                if 'tests' not in k:
                    self.assertNotEqual(out, 1)

    def test_answers_and_words_agree(self):
        for k in KINDS:
            for q, (out, p, date, text) in zip(self.q[k], self.a[k]):
                if ' won by ' in text:
                    self.assertTrue(text.startswith((q['a'], None, q['b'])[out] + ' won'), (q, text))
                elif text == 'Drawn':
                    self.assertEqual(out, 1)

    def test_form_is_from_before_the_quarter(self):
        """No form line may end with matches of the quarter itself: two questions of one side and quarter show the same form."""
        for k in ('tests', 't20is'):
            seen = {}
            for q, a in zip(self.q[k], self.a[k]):
                quarter = a[2][:4], (int(a[2][5:7]) + 2) // 3
                for side, form in ((q['a'], q['fa']), (q['b'], q['fb'])):
                    self.assertEqual(seen.setdefault((quarter, side), form), form)

    def test_full_members_as_everywhere_else(self):
        from every_ball import FULL_MEMBERS
        self.assertEqual(FULL, set(FULL_MEMBERS))
        self.assertIn(repr(sorted(FULL)), (ROOT / 'build.py').read_text(encoding='utf-8'))

    def test_no_betting_words(self):
        words = re.compile(r'\b(bets?|betting|wagers?|stakes?|gambl\w*|bookies?|bookmakers?|punt\w*|payouts?|jackpots?)\b', re.I)
        for f in ('src/beat_page.html', 'assets/beat.js'):
            self.assertIsNone(words.search((ROOT / f).read_text(encoding='utf-8')), f)

    @unittest.skipUnless(shutil.which('node'), 'needs Node')
    def test_the_page(self):
        r = subprocess.run(['node', str(ROOT / 'scripts/test_beat.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])


if __name__ == '__main__':
    unittest.main()
