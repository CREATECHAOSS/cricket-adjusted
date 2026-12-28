"""The Monday Paper: its sentences on odd matches, its back issues left alone, hindsight always marked, and a week that breaks leaves the last issue up."""
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import paper as P  # noqa: E402

ROOT = P.ROOT
FIRST = '2026-12-21'
ISSUES = P.issues()
NOBODY = pd.DataFrame(dict(id=[], pid=[], g=[], runs=[], wkts=[], date=[]))


def info(outcome, teams=('Perth Scorchers', 'MI New York')):
    return dict(teams=list(teams), outcome=outcome)


def match(kind='win', comp='BBL', how='1 wicket', **more):
    t = ['Perth Scorchers', 'Hobart Hurricanes']
    win = kind == 'win'
    return dict(dict(id=f'{comp}-1', comp=comp, mid='1', start='2027-01-05', end='2027-01-05', teams=t, won=t[0] if win else None, lost=t[1] if win else None, how=how if win else '', kind=kind, rain=False, ground='WACA Ground'), **more)


class Words(unittest.TestCase):
    def test_results(self):
        self.assertEqual(P.result(info(dict(winner='MI New York', by=dict(wickets=1)))), ('MI New York', 'Perth Scorchers', '1 wicket', 'win'))
        self.assertEqual(P.result(info(dict(winner='MI New York', by=dict(innings=1, runs=1))))[2], 'an innings and 1 run')
        self.assertEqual(P.result(info(dict(result='tie', eliminator='MI New York')))[2:], ('MI New York', 'tie'))
        self.assertEqual(P.result(info(dict(result='draw')))[3], 'draw')
        self.assertEqual(P.result(info(dict(result='no result')))[3], 'none')

    def test_dates_and_chances(self):
        self.assertEqual(P.span('2026-12-15', '2026-12-21'), '15 to 21 December 2026')
        self.assertEqual(P.span('2026-11-30', '2026-12-06'), '30 November to 6 December 2026')
        self.assertEqual(P.span('2026-12-28', '2027-01-03'), '28 December 2026 to 3 January 2027')
        self.assertEqual([P.pc(v) for v in (.0004, .5, .9999)], ['under 1%', '50%', 'over 99%'])
        self.assertEqual([P.a_an(w) for w in ('82%', '8%', '18%', '11%', '71%', '110', 'ODI', 'Test', 'IPL')], ['an 82%', 'an 8%', 'an 18%', 'an 11%', 'a 71%', 'a 110', 'an ODI', 'a Test', 'an IPL'])

    def lead(self, m, row):
        """The lead for one match, with the page's own files swapped for a made-up match."""
        r = ['T20', m['id'], m['start'], 0, 1, 0, '', 0, 0, 0, *row]
        files = {'data/greatest-matches/index.json': dict(rows=[r]), 'data/greatest-matches/BBL-2027.json': {'1': dict(big=[[3, 'A', 'B', 0, 1, '', '', 40., 60.]])}}
        was, P.read = P.read, lambda f: files[f]
        try:
            return P.lead(dict(matches=[m]))
        finally:
            P.read = was

    def test_lead(self):
        s = self.lead(match(), (180, 40, 300, 30))
        self.assertEqual(s['label'], 'The only match with odds')
        self.assertEqual(s['head'], 'Perth Scorchers win by 1 wicket')
        self.assertIn('It went for 1 run,', ' '.join(s['text']))
        self.assertEqual(self.lead(match(how='6 wickets'), (180, 40, 0, 30))['head'], 'Perth Scorchers come back from 4%')
        s = self.lead(match('tie', how=''), (180, 200, 500, 30))
        self.assertEqual((s['head'], s['text'][0]), ('Perth Scorchers and Hobart Hurricanes tie', 'They met in the Big Bash at WACA Ground, 5 January.'))
        self.assertIn('Hobart Hurricanes won the tie-break.', self.lead(match('tie', how='Hobart Hurricanes') | dict(how='Hobart Hurricanes'), (180, 200, 500, 30))['text'][0])
        self.assertTrue(self.lead(match('draw'), (60, 450, 500, 30))['head'].endswith('draw'))
        self.assertIsNone(P.lead(dict(matches=[match(id='BBL-none')])))

    def test_odds_words(self):
        """No upset, one match, no odds at all, and as many misses as hits."""
        row = lambda p, ok, w='Perth Scorchers': dict(what='Perth Scorchers v Hobart Hurricanes', when='2027-01-05', said=p, result=f'{w} won', chances=[[p, ok], [round(1 - p, 2), 1 - ok]])
        was, X = P.odds, dict(matches=[match()], lead=None, last=None, after=False)
        try:
            P.odds = lambda X: [(match(), row(.7, 1), False)]
            self.assertEqual(P.upset(X)['head'], 'No upsets')
            self.assertIn('the only match', P.upset(X)['text'][0])
            m = P.marks(X)
            self.assertEqual((m['head'], len(m['rows'])), ('Right 1, wrong 0', 1))
            P.odds = lambda X: [(match(), row(.7, 1), False)] * 8 + [(match(), row(.3, 1), False)] * 5
            m = P.marks(X)
            self.assertEqual((m['head'], [r[0] for r in m['rows']]), ('Right 8, wrong 5', [1, 1, 1, 0, 0, 0]))
            P.odds = lambda X: [(match('tie'), row(.3, 1), False)]
            self.assertIsNone(P.upset(X))
            P.odds = lambda X: []
            self.assertIsNone(P.upset(X))
        finally:
            P.odds = was

    def test_two_matches_alike_are_not_guessed(self):
        q = P.quarter('2027-01-05')
        self.assertEqual(q, '2027Q1')
        for d, want in (('2026-12-31', '2026Q4'), ('2027-04-01', '2027Q2'), ('2027-09-30', '2027Q3')):
            self.assertEqual(P.quarter(d), want)

    def test_quiet_week(self):
        """One match nobody has figures for: a short paper, no padding, no crash."""
        class Name:
            key, link = staticmethod(lambda p: p), staticmethod(lambda p: '')

            def __call__(self, pid, short):
                return short
        m = match('none', 'T20I', id='T20I-none', teams=['Ireland', 'Zimbabwe'], start='2031-02-03', end='2031-02-03')
        d = P.make([m], NOBODY, NOBODY, Name(), '2031-02-03', '2031-02-03', [], '2031-02-04', after=True)
        self.assertEqual(d['notes'], ['1 T20 international ended that day.', 'One had no result.'])
        self.assertLessEqual({s['key'] for s in d['stories']}, {'odd', 'marks'})
        self.assertIsNone(P.make([m], NOBODY, NOBODY, Name(), '2031-03-03', '2031-02-25', [], '2031-03-04'))


class Issues(unittest.TestCase):
    def test_back_issues_never_change(self):
        rows = P.read('data/paper/index.json')['issues']
        self.assertEqual([e['id'] for e in rows], sorted((e['id'] for e in rows), reverse=True))
        self.assertEqual({e['id'] for e in rows}, {f.stem for f in P.OUT.glob('20*.json')})
        for e, d in zip(rows, ISSUES):
            self.assertEqual(e['print'], P.stamp(d), f'{e["id"]} was changed after it came out')

    def test_no_day_twice_and_no_match_twice(self):
        for new, old in zip(ISSUES, ISSUES[1:]):
            self.assertEqual(new['from'], P.plus(old['to'], 1))
            self.assertFalse({*new['matches']} & {*old['matches']})

    def test_hindsight_is_marked(self):
        """Odds that weren't frozen before the matches say so in the paper, every time."""
        for d in ISSUES:
            self.assertEqual(bool(d.get('after')), d['id'] < FIRST)
            for s in d['stories']:
                if d['id'] <= FIRST and s['key'] in ('upset', 'marks', 'final'):
                    self.assertTrue(s.get('after'), (d['id'], s['key']))
                    self.assertTrue(s['head'] == 'No upsets' or 'afterwards' in ' '.join(s['text']), (d['id'], s['key']))
                if d['id'] > FIRST:
                    self.assertFalse(s.get('after'), (d['id'], s['key']))

    def test_words(self):
        for d in ISSUES:
            for s in d['stories']:
                t = ' '.join([s['head'], *s['text']])
                self.assertNotRegex(t, r'nan|None|\{|\}|  |\b1 (runs|wickets|matches|innings on|balls|internationals)\b|\b(bet|wager|bookmak|punt|stake)', (d['id'], s['key']))
                self.assertTrue(all(re.search(r'[.]$', x) for x in s['text']), s['text'])
                self.assertTrue((ROOT / s['href'].split('#')[0].split('?')[0] / 'index.html').exists(), s['href'])
            marks = next((s for s in d['stories'] if s['key'] == 'marks'), None)
            if marks and marks['rows']:
                right, wrong = map(int, re.findall(r'\d+', marks['head']))
                shown = [sum(r[0] == k for r in marks['rows']) for k in (0, 1)]
                self.assertGreaterEqual(shown[0], min(shown[1], wrong))

    def test_no_repeats(self):
        for key, of, n in (('odd', lambda s: tuple(s['fact'][:3]), 12), ('newcomer', lambda s: s['man'], 8), ('records', lambda s: tuple(s['record']), 4)):
            told = [of(s) for d in ISSUES for s in d['stories'] if s['key'] == key and not s['head'].endswith('takes a record')]
            for i, x in enumerate(told):
                self.assertNotIn(x, told[i + 1:i + n], key)


class Page(unittest.TestCase):
    def test_script(self):
        r = subprocess.run(['node', str(ROOT / 'scripts/test_paper.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_home_has_the_newest(self):
        page = (ROOT / 'index.html').read_text(encoding='utf-8')
        self.assertIn(ISSUES[0]['title'], page)
        self.assertEqual(page.count('odds worked out afterwards'), sum(bool(s.get('after')) for s in ISSUES[0]['stories'][:4]))
        self.assertIn(P.stamp(ISSUES[0]), (ROOT / 'paper/index.html').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
