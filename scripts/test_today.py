"""Reads every sentence of On This Day back and looks its facts up: python -m unittest discover -s scripts -p test_today.py

It shares no code with today.py. Scorecards come straight from the Kaggle tables in data/baselines where they reach (to March 2024), and from the
site's own tables after that. A sentence it can't read is a failure."""
from collections import defaultdict
import csv
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest
import zipfile

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
import packed  # noqa: E402

D = ROOT / 'data'
BEGAN, ON = 'that began on this day', 'on this day'
straight = lambda s: s.replace('’', "'")


def rows(z, name):
    with zipfile.ZipFile(D / 'baselines' / z) as f:
        return list(csv.DictReader(io.TextIOWrapper(f.open(name), encoding='utf-8')))


def plain(s):
    return re.sub(r'\s*\(.*?\)', '', s).replace('Match tied', 'Tied').replace('1 innings', 'an innings').strip()


class Cards:
    """Matches by format, day and sides, with every man's figures."""

    def __init__(self):
        self.m, self.did, self.played = {}, defaultdict(list), defaultdict(set)
        for fmt, z, day in (('Test', 'tests', 'Match Start Date'), ('ODI', 'odis', 'Match Date')):
            z, f = f'kaggle_{z}.zip', 'test' if fmt == 'Test' else 'odi'
            who = {r['player_id']: r['player_name'] for r in rows(z, 'players_info.csv')}
            ids = {}
            for r in rows(z, f'{f}_Matches_Data.csv'):
                if not r[day]:
                    continue
                k = (fmt, r[day], frozenset((r['Team1 Name'], r['Team2 Name'])))
                ids[r['Match ID']] = k
                self.m[k] = dict(ground=r['Match Venue (Stadium)'], city=r.get('Match Venue (City)', ''), end=plain(r['Match Result Text']), teams=(r['Team1 Name'], r['Team2 Name']))
            for r in sorted(rows(z, f'{f}_Batting_Card.csv'), key=lambda r: int(r['innings'])):
                if r['Match ID'] in ids and r['runs'] and r['batsman']:
                    self.did[ids[r['Match ID']], who.get(str(int(float(r['batsman']))), ''), 'made'].append((r['team'], f'{int(float(r["runs"]))}{"" if r["isOut"] == "True" else "*"}'))
            for r in sorted(rows(z, f'{f}_Bowling_Card.csv'), key=lambda r: int(r['innings'])):
                if r['Match ID'] in ids and r['wickets'] and r['bowler id'] and float(r['balls'] or 0):
                    self.did[ids[r['Match ID']], who.get(str(int(float(r['bowler id']))), ''), 'took'].append((r['team'], f'{int(float(r["wickets"]))}/{int(float(r["conceded"]))}'))
            for r in rows('wins_field.zip', 'wins_field.csv'):
                if r['fmt'] == f[0] and r['match'] in ids:
                    k = ids[r['match']]
                    self.played[fmt, who.get(r['player'], ''), f'k:{r["player"]}'].add((k[1], self.m[k]['teams'][int(r['side']) - 1], k))
        self.kaggle = set(self.m)
        self.imp = {}
        for fmt, name in (('Test', 'tests/hist_tests_box.json'), ('ODI', 'white-ball/hist_odi_box.json')):
            b = packed.load(D / name)
            M = [dict(zip(b['match_cols'], m)) for m in b['matches']]
            for m in M:
                k = (fmt, m['date'], frozenset((b['teams'][m['t1']], b['teams'][m['t2']])))
                m['k'] = k
                if k not in self.m:
                    self.m[k] = dict(ground=m['ground'], city=m.get('city', ''), end=plain(m['result']) if 'result' in m else None)
            for kind, verb in (('bat', 'made'), ('bowl', 'took')):
                for r in b[kind]:
                    r = dict(zip(b[f'{kind}_cols'], r))
                    k, who = M[r['m']]['k'], b['players'][r['p']]
                    self.imp[k, who, verb] = r['imp']
                    self.played[fmt, who, b['player_ids'][r['p']]].add((k[1], b['teams'][r['t']], k))
                    if k not in self.kaggle:
                        said = r['sc'] if 'sc' in r else r['fig'] if 'fig' in r else f'{r["runs"]}{"" if r["outs"] else "*"}' if kind == 'bat' else f'{r["wkts"]}/{r["conc"]}'
                        self.did[k, who, verb] = [(b['teams'][r['t']], x) for x in said.split(' & ')]


def lists_one_day():
    """ODIs that Cricsheet lists as over in a day, where its files are at hand."""
    git = subprocess.run(['git', 'rev-parse', '--path-format=absolute', '--git-common-dir'], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    f = Path(os.environ.get('CRICKET_RAW') or Path(git).parent / 'raw') / 'odis_json.zip'
    if not f.exists():
        return None
    out = {}
    with zipfile.ZipFile(f) as z:
        for n in z.namelist():
            if n.endswith('.json'):
                with z.open(n) as g:
                    t = g.read(60000).decode('utf-8', 'ignore')
                dates = re.findall(r'\d{4}-\d\d-\d\d', re.search(r'"dates":\s*\[(.*?)\]', t, re.S)[1])
                teams = re.findall(r'"([^"]+)"', re.search(r'"teams":\s*\[(.*?)\]', t, re.S)[1])
                out[dates[0], frozenset(teams)] = len(dates)
    return out


class Today(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.C = Cards()
        cls.days, cls.n, cls.all = {}, {}, {}
        for i in range(1, 13):
            d = json.loads((D / f'today/{i:02d}.json').read_text(encoding='utf-8'))
            cls.days.update({f'{i:02d}-{k}': v for k, v in d['days'].items()})
            cls.n.update({f'{i:02d}-{k}': v for k, v in d['n'].items()})
            cls.all.update({f'{i:02d}-{k}': v for k, v in json.loads((D / f'today/all-{i:02d}.json').read_text(encoding='utf-8')).items()})
        cls.stories = [(d, *s) for d, v in sorted(cls.days.items()) for s in v]
        cls.great = packed.load(D / 'greatest-matches/index.json')
        cls.one = lists_one_day()

    def game(self, fmt, date, a, b, ground, end=None, when=None):
        k = (fmt, date, frozenset((a, b)))
        m = self.C.m.get(k)
        self.assertIsNotNone(m, k)
        self.assertIn(ground, {straight(m['ground']), straight(f'{m["ground"]}, {m["city"]}')}, k)
        if end and m['end'] is not None:
            self.assertEqual(end, straight(m['end']), k)
        if when == ON:
            self.assertNotEqual(fmt, 'Test', 'a Test takes days')
            if self.one is not None:
                self.assertEqual(self.one.get((date, frozenset((a, b)))), 1, f'{k} is not shown to have been over in a day')
        return k

    def test_every_sentence(self):
        ways = {'bat': self.innings, 'bowl': self.innings, 'record': self.record, 'match': self.match, 'final': self.final, 'first': self.career, 'last': self.career,
                'collapse': self.collapse, 'ball': self.ball, 'start': self.start}
        for day, year, kind, head, say, page, words in self.stories:
            with self.subTest(day=day, year=year, say=say):
                self.assertTrue(head and words and say.endswith('.') and '  ' not in say and '..' not in say)
                ways[kind](f'{year}-{day}', straight(head), straight(say), page)

    INNINGS = r'(?P<who>.+?) (?P<did>made|took) (?P<fig>[\d/* and]+?) for (?P<t>.+?) against (?P<o>.+?) at (?P<ground>.+) in an? (?P<fmt>Test|ODI) (?P<when>that began on this day|on this day)'

    def played(self, date, m):
        k = self.game(m['fmt'], date, m['t'], m['o'], m['ground'], m['end'], m['when'])
        real = self.C.did[k, next((w for w in [m['who']] if (k, w, m['did']) in self.C.did), next((w for x, w, v in self.C.did if x == k and v == m['did'] and straight(w) == m['who']), '')), m['did']]
        self.assertEqual({t for t, _ in real}, {m['t']})
        self.assertEqual(m['fig'], ' and '.join(x for _, x in real))
        return k

    def innings(self, date, head, say, page):
        m = re.fullmatch(self.INNINGS + r'(?:, about (?P<imp>[\d,]+) runs better than par for that match)?\.(?: (?P<end>.+)\.)?', say)
        self.assertIsNotNone(m, say)
        k = self.played(date, m)
        imp = next(v for (x, w, d), v in self.C.imp.items() if x == k and d == m['did'] and straight(w) == m['who'])
        self.assertEqual(int(m['imp'].replace(',', '')), round(imp))
        self.assertEqual(head, f'{m["who"]} {"makes" if m["did"] == "made" else "takes"} {m["fig"]}' + (' in an ODI' if m['fmt'] == 'ODI' and m['did'] == 'made' else ''))

    def record(self, date, head, say, page):
        m = re.fullmatch(self.INNINGS + r"\. The (?P<rec>[\d/]+) (?P<was>is still|was then) the (?P<what>highest score|best bowling in an innings) in men's (?P=fmt)s\.(?: (?P<end>.+)\.)?", say)
        self.assertIsNotNone(m, say)
        self.played(date, m)
        size = (lambda s: (int(s.strip('*')),)) if m['did'] == 'made' else (lambda s: (int(s.split('/')[0]), -int(s.split('/')[1])))
        top = size(m['rec'])
        self.assertIn(top, [size(x) for x in m['fig'].split(' and ')])
        for (k, _, did), v in self.C.did.items():
            if k[0] == m['fmt'] and did == m['did'] and (m['was'] == 'is still' or k[1] < date):
                for _, x in v:
                    self.assertLessEqual(size(x), top, k)

    def row(self, page):
        r = next(r for r in self.great['rows'] if r[1] == page.split('?m=')[1])
        N = self.great['names']
        a, b = N['team'][r[3]], N['team'][r[4]]
        return r, a, b, straight(N['ground'][r[7]]), N['event'][r[8]], N['round'][r[9]]

    def match(self, date, head, say, page):
        old = re.fullmatch(r'(.+?) (?:beat|and) (.+?) (?:by (1 run|1 wicket)|tied) at (.+) in a Test that began on this day\.( Only two Tests have ever been tied\.)?', say)
        if old:
            end = self.C.m[self.game('Test', date, old[1], old[2], old[4])]['end']
            self.assertEqual(end, f'{old[1]} won by {old[3]}' if old[3] else 'Tied')
            self.assertEqual(sum(m['end'] == 'Tied' for k, m in self.C.m.items() if k[0] == 'Test'), 2)
            return
        m = re.fullmatch(r'(?P<a>.+?) (?:beat (?P<b>.+?) by (?P<how>\d+ (?:runs?|wickets?)|an innings and \d+ runs?)|and (?P<c>.+?) (?P<even>tied|drew)) at (?P<ground>.+) in an? (?P<fmt>Test|ODI|T20I|IPL match) (?P<when>that began on this day|on this day)\.'
                         r"(?: (?P<so>.+) won the tie-break\.)?(?: (?P<low>.+?) had been down to (?:an? (?P<pct>\d+)%|less than a (?P<under>1)%) chance\.)? The chances swung (?P<x>[\d.]+) times as much as in an average (?P=fmt): No\. (?P<no>[\d,]+) of (?P<of>[\d,]+)\.", say)
        self.assertIsNotNone(m, say)
        r, a, b, ground, _, _ = self.row(page)
        self.assertEqual((r[2], {a, b}, ground), (date, {m['a'], m['b'] or m['c']}, m['ground']))
        if m['how']:
            self.assertEqual((r[6], (a, b)[r[5]]), (f'{r[5]} won by {m["how"]}', m['a']))
        else:
            self.assertEqual((r[5], 'Tied' in r[6]), (2, m['even'] == 'tied'))
            self.assertEqual('tie-break' in r[6], bool(m['so']))
            if m['so']:
                self.assertIn(f'{m["so"]} won the tie-break', r[6])
        same = [x for x in self.great['rows'] if x[1].split('-')[0] == r[1].split('-')[0]]
        self.assertEqual(int(m['of'].replace(',', '')), len(same))
        self.assertTrue(1 + sum(x[10] > r[10] for x in same) <= int(m['no'].replace(',', '')) <= sum(x[10] >= r[10] for x in same))
        self.assertAlmostEqual(float(m['x']), r[10] / 100, delta=.0501)
        if m['pct']:
            self.assertEqual(m['low'], m['a'])
            self.assertAlmostEqual(int(m['pct']), r[11] / 10, delta=.501)
        if m['under']:
            self.assertLess(r[11], 10)
        fmt = m['fmt'].split()[0]
        if fmt in ('Test', 'ODI'):
            self.assertTrue((fmt, date, frozenset((a, b))) in self.C.m)
        self.assertEqual(m['when'] == BEGAN, True if fmt == 'Test' else m['when'] == BEGAN)
        if fmt == 'ODI' and m['when'] == ON and self.one is not None:
            self.assertEqual(self.one[date, frozenset((a, b))], 1)

    def final(self, date, head, say, page):
        m = re.fullmatch(r'(?P<w>.+?) beat (?P<l>.+?) by (?P<how>.+?) at (?P<ground>.+) in the (?P<cup>\d{4}.*? .+?) final(?P<tail>|, which began on this day|, a Test that began on this day)\.', say)
        if not m:
            m = re.fullmatch(r'(?P<a>.+?) and (?P<b>.+?) finished level at (?P<ground>.+) in the (?P<cup>\d{4} .+?) final\. (?P<w>.+) won the tie-break\.', say)
            self.assertIsNotNone(m, say)
            r, a, b, ground, cup, rnd = self.row(page)
            self.assertEqual((r[2], a, b, ground, rnd), (date, m['a'], m['b'], m['ground'], 'final'))
            self.assertIn(f'{m["w"]} won the tie-break', r[6])
        elif '?m=' in page:
            r, a, b, ground, cup, rnd = self.row(page)
            self.assertEqual((r[2], (a, b)[r[5]], (b, a)[r[5]], ground, r[6], rnd), (date, m['w'], m['l'], m['ground'], f'{r[5]} won by {m["how"]}', 'final'))
            self.assertEqual(m['tail'].endswith(', a Test that began on this day'), r[1].startswith('TEST'))
            if r[1].startswith('ODI') and not m['tail'] and self.one is not None:
                self.assertEqual(self.one[date, frozenset((a, b))], 1)
        else:
            self.assertRegex(m['cup'], r'^\d{4} World Cup$')
            k = self.game('ODI', date, m['w'], m['l'], m['ground'], f'{m["w"]} won by {m["how"]}', None if m['tail'] else ON)
            self.assertIn((date, m['w']), WORLD_CUPS)                             # the full scorecard table calls each of these the final
            self.assertTrue(k)
            cup = m['cup']
        cup = re.sub(r'\d{4}–\d\d', date[:4], cup)                               # the IPL of 2009–10 was in 2010
        self.assertEqual(sorted(cup.split()), sorted(m['cup'].split()))
        self.assertTrue(head.startswith(f'{m["w"]} win the ') and re.sub(r'^\d{4} ', '', m['cup']) in f'{head} ', head)

    def career(self, date, head, say, page):
        m = re.fullmatch(r"(?P<who>.+)'s (?P<what>first|last) (?P<fmt>Test|ODI) (?P<when>began|was) on this day, for (?P<t>.+?) against (?P<o>.+?) at (?P<ground>.+)\. He is No\. (?P<no>\d+) in Match Winners for (?P=fmt)s\.", say)
        self.assertIsNotNone(m, say)
        self.assertEqual(head, f"{m['who']}'s {m['what']} {m['fmt']}")
        k = self.game(m['fmt'], date, m['t'], m['o'], m['ground'], when=ON if m['when'] == 'was' else None)
        men = [v for (f, w, _), v in self.C.played.items() if f == m['fmt'] and straight(w) == m['who']]             # there were two Imran Khans
        self.assertIn((date, m['t']), [(min(v) if m['what'] == 'first' else max(v))[:2] for v in men], k)
        if m['what'] == 'last':
            self.assertLess(int(date[:4]), int(max(self.great['last'], max(d for _, d, _ in self.C.m))[:4]) - 3)
        W = packed.load(D / 'wins/players.json')
        c = W['cols']
        worth = lambda p: p[3][m['fmt'].upper()][c.index('bat')] + p[3][m['fmt'].upper()][c.index('bowl')]
        men = [p for p in W['players'] if m['fmt'].upper() in p[3]]
        his = max((worth(p) for p in men if straight(p[1]) == m['who']))
        self.assertTrue(1 + sum(worth(p) > his for p in men) <= int(m['no']) <= sum(worth(p) >= his for p in men), say)

    def collapse(self, date, head, say, page):
        m = re.fullmatch(r'(?P<s>.+?) lost (?P<n>\d+) wickets for (?P<r>\d+) runs? in (?P<b>\d+) balls against (?P<o>.+?) at (?P<ground>.+), in an? (?P<fmt>\w+)(?: match)? (?P<when>that began on this day|on this day)\. They were all out for (?P<total>\d+)\.', say)
        if m:
            c = next(c for c in json.loads((D / 'collapse/innings.json').read_text(encoding='utf-8')) if c['date'] == date and c['side'] == m['s'] and c['opp'] == m['o'])
            self.assertEqual((c['n'], c['runs'], c['balls'], straight(c['venue']), c['comp'], c['total'], len(c['falls'])),
                             (int(m['n']), int(m['r']), int(m['b']), m['ground'], m['fmt'].upper(), int(m['total']), 10))
            f = c['falls'][c['first']:c['first'] + c['n']]
            self.assertEqual(f[-1][1] - f[0][1], int(m['r']))
            if m['when'] == ON:
                self.assertNotEqual(m['fmt'], 'Test')
                if m['fmt'] == 'ODI' and self.one is not None:
                    self.assertEqual(self.one[date, frozenset((m['s'], m['o']))], 1)
            self.assertIn(f'lose {m["n"]} wickets for {m["r"]} run', head)
            return
        m = re.fullmatch(r'(.+?) went from (\d+) for (\d+) to (\d+) (?:for (\d+)|all out) against (.+?) in a Test that began on this day\.', say)
        self.assertIsNotNone(m, say)
        c = next(c for c in packed.load(D / 'collapse/page.json')['worst'] if c[0] == date and c[1] == m[1])
        self.assertEqual((c[2], *c[7:11]), (m[6], int(m[2]), int(m[3]), int(m[4]), int(m[5] or 10)))
        self.assertIn(('Test', date, frozenset((m[1], m[6]))), self.C.m)
        self.assertIn(f'lose {int(m[5] or 10) - int(m[3])} wickets for {int(m[4]) - int(m[2])} run', head)

    def ball(self, date, head, say, page):
        m = re.fullmatch(r'(.+?) v (.+?), the (T20 )?World Cup (final|semi-final)\. (.+)', say)
        self.assertIsNotNone(m, say)
        T, B = packed.load(D / 'turning/page.json'), packed.load(D / 'turning/balls.json')
        f = next(f for f in T['famous'] if straight(f['t']) == head)
        r = B['rows'][f['i']]
        x = B['fx'][r[0]]
        self.assertEqual((straight(f['s']), x['d'], B['teams'][x['a']], B['teams'][x['b']], x['r'].lower().replace(' ', '-')), (m[5], date, m[1], m[2], m[4]))
        self.assertEqual(page, f'turning/#{r[0]}-{r[2]}-{r[3]}-' + re.sub(r'\s+', '_', r[5]))
        g = next(g for g in self.great['rows'] if g[2] == date and {self.great['names']['team'][g[3]], self.great['names']['team'][g[4]]} == {m[1], m[2]})
        self.assertEqual(g[1].startswith('T20I'), bool(m[3]))

    def start(self, date, head, say, page):
        m = re.fullmatch(r"The first men's (Test|ODI), (.+?) against (.+?), began on this day at (.+?)\. (.+)\.", say)
        if m:
            self.game(m[1], date, m[2], m[3], m[4], m[5])
            self.assertEqual(date, min(d for f, d, _ in self.C.m if f == m[1]))
            return
        m = re.fullmatch(r"The first men's (T20I|IPL)(?: match)? was on this day: (.+?) against (.+?) at (.+?)\. (.+)\.", say)
        self.assertIsNotNone(m, say)
        self.assertEqual([date[:4], m[1], m[2], m[3], m[5]], min([str(x[0]), *map(straight, x[1:])] for x in self.all[date[5:]] if x[1] == m[1]))
        self.assertEqual(date[:4], min(str(x[0]) for v in self.all.values() for x in v if x[1] == m[1]))
        self.assertEqual(date, {'T20I': '2005-02-17', 'IPL': '2008-04-18'}[m[1]])

    def test_the_page(self):
        done = subprocess.run(['node', str(ROOT / 'scripts/test_today.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(done.returncode, 0, done.stderr[-1500:])
        t = (ROOT / 'today/index.html').read_text(encoding='utf-8')
        self.assertIn('Jim Laker took 19 wickets, still the most anyone has', t)
        self.assertEqual(max(sum(int(x.split('/')[0]) for _, x in v) for (k, _, did), v in self.C.did.items() if k[0] == 'Test' and did == 'took'), 19)

    def test_days(self):
        self.assertIn('02-29', self.n)
        for d, v in self.all.items():
            self.assertEqual(self.n[d], [len(v), min(x[0] for x in v)], d)
        for d, v in self.days.items():
            self.assertTrue(1 <= len(v) <= 5 and d in self.n, d)
        tests = sorted((int(k[1][:4]), k[1][5:]) for k in self.C.m if k[0] == 'Test')
        self.assertEqual(tests, sorted((x[0], d) for d, v in self.all.items() for x in v if x[1] == 'Test'))

    def test_every_man_linked_has_a_file(self):
        slugs = {r[1]: r for r in json.loads((D / 'player/index.json').read_text(encoding='utf-8'))}
        for day, year, kind, head, say, page, words in self.stories:
            if page.startswith('player/#'):
                r = slugs[page[8:]]
                self.assertTrue(straight(head).startswith(straight(r[0])) and r[3] <= year <= r[4], (head, r))
            else:
                self.assertTrue((ROOT / page.split('?')[0].split('#')[0] / 'index.html').exists(), page)


WORLD_CUPS = {('1975-06-21', 'West Indies'), ('1979-06-23', 'West Indies'), ('1983-06-25', 'India'), ('1987-11-08', 'Australia'), ('1992-03-25', 'Pakistan'), ('1996-03-17', 'Sri Lanka'),
              ('1999-06-20', 'Australia'), ('2007-04-28', 'Australia')}

if __name__ == '__main__':
    unittest.main()
