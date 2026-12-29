"""Checks Higher or Lower: every figure against the page it came from, read here a second way; the gaps; the dailies. python -m unittest discover -s scripts -p test_higher.py"""

from collections import Counter, defaultdict
import datetime
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import higher  # noqa: E402
from player_links import read  # noqa: E402

FILES = sorted(higher.OUT.glob('pool-*.json'))
load = lambda p: json.loads(p.read_text(encoding='utf-8'))
DAYS, LOG = load(higher.OUT / 'days.json'), load(higher.OUT / 'log.json')
date = datetime.date.fromisoformat
number = lambda s: float(re.search(r'\d[\d,]*\.?\d*', s)[0].replace(',', ''))


class Lacking(unittest.TestCase):
    def test_no_afghan_internationals(self):
        """Our files lack many of Afghanistan's matches, so its men are asked about in the IPL only."""
        men = {m['name'] for m in higher.men().values() if 'Afghanistan' in m['sides']}
        self.assertTrue(men)
        for q in everything():
            if q[1] == 'men' and 'IPL' not in q[0]:
                self.assertFalse(men & {q[6], q[9]}, q)


def everything():
    """Every question drawn from today's files: the endless ones, and the days nobody could have started when they were drawn."""
    out = [q for f in FILES for q in higher.unpack(load(f)['q'])]
    return out + [q for d, r in DAYS['days'].items() if date(d) > date(DAYS['drawn']) + datetime.timedelta(1) for q in higher.unpack(r)]


ALL = everything()
SIDES = [(q, *q[6 + 3 * i:9 + 3 * i]) for q in ALL for i in (0, 1)]


class Figures(unittest.TestCase):
    """Each figure looked up again by the name and the years on the card, not by the generator's own tables."""

    def men(self, ask, source, tell):
        """source: {(name, year he began or None): figure}"""
        n = 0
        for q, name, sub, shown in SIDES:
            if q[0] == ask:
                self.assertEqual(shown, tell(source[name]), (ask, name))
                n += 1
        self.assertGreater(n, 20, ask)

    def by_name(self, rows, name, value, weight):
        """The man of that name with the most matches, as the generator asks only about men who are known."""
        out = {}
        for r in sorted(rows, key=weight):
            out[r[name]] = value(r)
        return out

    def test_tests_and_odis(self):
        t = read('tests/hist_tests_careers')['rows']['all']
        rows = [dict(zip(t['cols'], r)) for r in t['data']]
        T = lambda k: self.by_name(rows, 'name', lambda r: r[k], lambda r: r['tests'])
        O = lambda k: self.by_name(read('white-ball/hist_odi_careers')['rows'], 'name', lambda r: r.get(k), lambda r: r['matches'])
        for ask, src, tell in (('Who made more Test runs?', T('runs'), lambda v: f'{v:,.0f} runs'), ('Who has the higher Test batting average?', T('avg'), lambda v: f'{v:.2f}'), ('Who made more Test hundreds?', T('c100'), lambda v: f'{v} hundreds'),
                               ('Whose highest Test score is bigger?', T('hs'), lambda v: f'{v:.0f}'), ('Who took more Test wickets?', T('wkts'), lambda v: f'{v:.0f} wickets'), ('Who has the better (lower) Test bowling average?', T('bowl_avg'), lambda v: f'{v:.2f}'),
                               ('Who took five wickets in a Test innings more often?', T('w5'), lambda v: f'{v} times'), ('Who made more ODI runs?', O('runs'), lambda v: f'{v:,.0f} runs'), ('Who has the higher ODI batting average?', O('avg'), lambda v: f'{v:.2f}'),
                               ('Who scored faster in ODIs?', O('sr'), lambda v: f'{v:.1f} runs per 100 balls'), ('Who took more ODI wickets?', O('wkts'), lambda v: f'{v:.0f} wickets'), ('Who has the better (lower) ODI bowling average?', O('bowl_avg'), lambda v: f'{v:.2f}'),
                               ('Who went for fewer runs an over in ODIs?', O('econ'), lambda v: f'{v:.2f} an over')):
            self.men(ask, src, tell)

    def test_t20(self):
        """The link carries the winner's name in the Player Lab, so his figure is added up again under it."""
        for fmt in ('T20I', 'IPL'):
            d, n = read(f'white-ball/wb_ml_{fmt}'), 0
            got = {}
            for job, cols in (('bat', ('runs', 'balls', 'f6')), ('bowl', ('conc', 'balls', 'wkts'))):
                k = [d[f'{job}_cols'].index(c) for c in cols]
                who = d[f'{job}_cols'].index('p')
                got[job] = defaultdict(lambda: [0, 0, 0])
                for r in d[job]:
                    x = got[job][d['players'][r[who]]]
                    for i, c in enumerate(k):
                        x[i] += r[c] or 0
            for q in ALL:
                if q[4].startswith('white-ball/') and f'format={fmt}#' in q[4]:
                    name, job = re.search(r'player=(.*?)&role=(\w+)', q[4]).groups()
                    a, b, c = got[job][name.replace('%20', ' ')]
                    shown = q[8 + 3 * q[12]]
                    self.assertEqual(shown, f'{a:,.0f} runs' if 'made more' in q[0] else f'{100 * a / b:.1f} runs per 100 balls' if 'scored faster' in q[0] else f'{c:.0f} sixes' if 'sixes' in q[0] else f'{c:.0f} wickets' if 'wickets' in q[0] else f'{6 * a / b:.2f} an over', q)
                    n += 1
            self.assertGreater(n, 40)

    def test_wins(self):
        w, n = read('wins/players'), 0
        c = w['cols'].index
        men = {}
        for p in sorted(w['players'], key=lambda p: sum(f[c('n')] for f in p[3].values())):
            men[p[1]] = p[3]
        for q, name, _, shown in SIDES:
            m = re.search(r'extra wins to his side in (Tests|ODIs|T20 int)|won more of the (Tests|ODIs)', q[0])
            if not m or name not in men:
                continue
            fmts = men[name]
            f = next(v for k, v in fmts.items() if k.upper() == {'Tests': 'TEST', 'ODIs': 'ODI', 'T20 int': 'T20I'}[m[1] or m[2]])
            v = f[c('bat')] + f[c('bowl')]
            self.assertEqual(shown, f"{100 * f[c('won')] / f[c('n')]:.0f}%" if m[2] else f"{abs(v):.1f} {'extra' if v >= 0 else 'fewer'} wins, give or take {f[c('half')]:.1f}", (q[0], name))
            n += 1
        self.assertGreater(n, 200)

    def test_the_rest(self):
        n = Counter()
        g = {x['id']: x for x in read('grounds/grounds')['grounds']}
        rec = {f"{r['who']}’s {r['value']:,.0f}": r for f in read('records/records')['formats'].values() for r in f['records'] if r.get('next')}
        seasons = {(r[1], r[2]): r[3] for r in read('arms-race/seasons')['rows'] if r[0] == 'rr'}
        names = {'The IPL': 'IPL', 'The Big Bash': 'BBL', 'The Pakistan Super League': 'PSL', 'England’s T20 Blast': 'NTB', 'T20 internationals': 'T20I', 'The Caribbean Premier League': 'CPL', 'SA20': 'SAT'}
        sides = {(r[0], r[1]): r for r in read('collapse/page')['sides']}
        claims = {c['id']: c for c in read('myths/results')['claims']}
        met, men = read('rivalry/met-TEST'), read('rivalry/TEST')['men']
        for q in ALL:
            right = q[6 + 3 * q[12]:9 + 3 * q[12]]
            if q[1] == 'grounds':
                k, fmt = re.match(r'grounds/#(.*)\+(\w+)$', q[4]).groups()
                key = {'runs': 'runs', 'four': 'fours', 'spin': 'spinw'}[re.search(r'runs|four|spin', q[0])[0]]
                v = g[k]['f'][fmt]['v'][key]['now'][0]
                self.assertEqual(right[0], g[k]['name'])
                self.assertTrue(right[2].startswith(f"{abs(v) / 10:.0f}% {'more' if v > 0 else 'fewer'}") or abs(v) < 5 and right[2] == 'About usual', q)
            elif q[1] == 'records':
                self.assertIn(right[0], rec)
            elif q[1] == 'met':
                bat, bowl = q[4].split('+')[1:]
                i, j = (next(k for k, m in enumerate(men) if m[1] == s) for s in (bat, bowl))
                r = next(r for r in met[str(i)] if r[0] == j)
                self.assertTrue(right[2].endswith(f', for {r[2]} runs') and (right[2].startswith(f'{r[3]} times') or r[3] < 3), q)
            for i in (0, 1):
                name, sub, shown = q[6 + 3 * i:9 + 3 * i]
                if q[1] == 'seasons':
                    comp, year = name.rsplit(' in ', 1)
                    self.assertEqual(shown, f'{seasons[names[comp], int(year)]:.2f} an over')
                elif q[1] == 'records':
                    p = 100 * rec[name]['next'][1]['p']
                    self.assertTrue(shown.startswith(f'{p:.0f}%') or shown[:4] in ('Unde', 'Over') and not 1 <= p <= 99, (name, p, shown))
                elif q[1] == 'collapses':
                    side, dec = re.match(r'(.*) in the (\d+)s$', name).groups()
                    r = sides[side, int(dec)]
                    self.assertEqual(shown, f'{r[3]} collapses, {100 * r[3] / r[2]:.0f}% of innings')
                elif q[1] == 'myths':
                    est = [t['est'] for c in claims.values() for t in c['trials'] if sub.split()[-1] == {'TEST': 'Tests', 'ODI': 'ODIs', 'T20': 'T20s'}[t['fmt']]]
                    self.assertTrue(shown == 'No different' or any(f'{abs(e):.0f}%' == shown.split()[0] or f'{abs(e):.1f}' == shown.split()[0] for e in est), (name, shown))
            n[q[1]] += 1
        for k in ('grounds', 'records', 'met', 'seasons', 'collapses', 'myths'):
            self.assertGreater(n[k], 20, k)

    @unittest.skipUnless(shutil.which('node'), 'Node.js is not installed')
    def test_chances(self):
        """Read back from the words on the card, then asked of Echoes."""
        texts, shown = [], []
        for q, name, sub, fig in SIDES:
            if q[1] != 'chances':
                continue
            fmt, m = 'ODI' if 'ODI' in sub else 'T20', re.match(r'(\d+) needed from the last (?:(\d+) overs|over)$', name)
            if m:
                target, over, left = int(re.search(r'chasing (\d+)', sub)[1]), (50 if fmt == 'ODI' else 20) - int(m[2] or 1), int(re.match(r'(\d+) wickets', sub)[1])
                texts.append(f'{target - int(m[1])}/{10 - left} after {over} chasing {target} {fmt}')
            else:
                texts.append(name.replace(' overs', '') + f' {fmt}')
            shown.append(fig)
        r = subprocess.run(['node', str(higher.ROOT / 'scripts/higher_echoes.js')], input=json.dumps(texts), capture_output=True, text=True, encoding='utf-8', check=True)
        for t, s, (won, of, *_) in zip(texts, shown, json.loads(r.stdout)):
            self.assertEqual(s, f'{won} of {of} won', t)
        self.assertGreater(len(texts), 300)


class Fair(unittest.TestCase):
    def test_no_pair_closer_than_its_doubt(self):
        for q in ALL:
            a, b = q[8 + 3 * q[12]], q[11 - 3 * q[12]]
            if 'extra wins to his side' in q[0]:
                lo, hi = [], []
                for s in (a, b):
                    v, h = (float(x) for x in re.findall(r'\d+\.\d', s))
                    v = -v if 'fewer' in s else v
                    lo.append(v - h), hi.append(v + h)
                self.assertGreater(lo[0], hi[1] - .16, q)            # .16: three figures rounded to one place
            elif q[1] == 'chances' or q[1] == 'collapses':
                r = [(int(x[0]), int(x[1])) if q[1] == 'chances' else (int(x[0]), int(re.match(r'\d+', y)[0])) for x, y in ((re.findall(r'\d+', a), q[7 + 3 * q[12]]), (re.findall(r'\d+', b), q[10 - 3 * q[12]]))]
                self.assertGreater(higher.wilson(*r[0])[0], higher.wilson(*r[1])[1], q)
            elif q[1] == 'men':
                x, y = sorted((number(a), number(b)))
                self.assertGreaterEqual(y, 1.05 * x, q)              # the rule is 6% before rounding
                self.assertEqual(number(a) < number(b), 'lower' in q[0] or 'fewer runs an over' in q[0], q)

    def test_no_measure_mixed_and_nobody_against_himself(self):
        for q in ALL:
            self.assertNotEqual((q[6], q[7]), (q[9], q[10]))
            self.assertNotEqual(q[8], q[11])
            self.assertTrue(q[5] and q[0].endswith('?') and (higher.ROOT / q[4].split('/')[0]).is_dir(), q)
            self.assertFalse(re.search(r'\b(odds|bet|bookmaker|xR|WPA|SD)\b', ' '.join([q[0], q[5], *q[6:12]])), q)

    def test_not_dull(self):
        for q in ALL:
            self.assertTrue(q[2] >= .12 or q[1] == 'myths', q)
        hard = sum(q[2] >= .55 for q in ALL) / len(ALL)
        self.assertTrue(.3 < hard < .65, hard)
        self.assertTrue(.42 < sum(q[12] for q in ALL) / len(ALL) < .58)          # neither side of the page is the place to tap
        chase = [('needed' in q[6 + 3 * q[12]]) for q in ALL if q[1] == 'chances' and ('needed' in q[6]) != ('needed' in q[9])]
        self.assertTrue(.35 < sum(chase) / len(chase) < .65)


class Dailies(unittest.TestCase):
    def test_nothing_again_within_60_days(self):
        rows = [(date(d), frozenset(r[1:]), r[0]) for d, x in LOG.items() for r in x]
        for i, (d, pair, _) in enumerate(rows):
            for e, other, _ in rows[:i]:
                self.assertFalse(pair == other and abs((d - e).days) <= higher.APART, pair)
        for d, x in LOG.items():
            who = [k for r in x for k in r[1:]]
            self.assertEqual((len(x), len(who)), (10, len(set(who))), d)

    def test_each_day(self):
        self.assertGreaterEqual(len(DAYS['days']), higher.AHEAD)
        for d, r in DAYS['days'].items():
            q = higher.unpack(r)
            self.assertEqual(len(q), 10)
            self.assertGreaterEqual(sum(x[1] != 'men' for x in q), 3, d)
            self.assertTrue(2 <= sum(x[2] >= .55 for x in q) <= 7, d)
            self.assertLessEqual(max(x[3] for x in q[:3]), 2, d)

    def test_a_day_that_has_begun_stays_after_a_refresh(self):
        """Five days on, with other questions to draw from: today and tomorrow are the same letters, the days after are new, and nothing comes back."""
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)
            for f in ('days', 'log'):
                shutil.copy(higher.OUT / f'{f}.json', out)
            now = date(DAYS['drawn']) + datetime.timedelta(5)
            full = higher.questions
            with mock.patch.object(higher, 'OUT', out), mock.patch.object(sys, 'argv', ['higher.py', '--today', str(now)]), mock.patch('builtins.print'), mock.patch.object(higher, 'questions', lambda m: [g[::2] for g in full(m)]):
                higher.main()
            new, log = load(out / 'days.json'), load(out / 'log.json')
        for i in range(-2, 2):
            d = str(now + datetime.timedelta(i))
            self.assertEqual(new['days'][d], DAYS['days'][d])
        later = str(now + datetime.timedelta(3))
        self.assertNotEqual(new['days'][later], DAYS['days'][later])
        self.assertEqual({d: r for d, r in log.items() if d in LOG and date(d) <= now + datetime.timedelta(1)}, {d: r for d, r in LOG.items() if date(d) <= now + datetime.timedelta(1)})
        seen = {}
        for d, x in log.items():
            for r in x:
                self.assertGreater((date(d) - seen.get(frozenset(r[1:]), datetime.date(2020, 1, 1))).days, higher.APART)
                seen[frozenset(r[1:])] = date(d)

    def test_answers_are_not_in_plain_sight(self):
        text = ''.join(p.read_text(encoding='utf-8') for p in (higher.OUT / 'days.json', *FILES))
        for q in ALL[::50]:
            self.assertNotIn(q[6], text)
        page = higher.ROOT / 'higher/index.html'
        if page.exists():
            today = higher.unpack(next(iter(DAYS['days'].values())))
            for x in today:
                self.assertNotIn(x[6 + 3 * x[12]], page.read_text(encoding='utf-8'))
                self.assertNotIn(x[8 + 3 * x[12]] if len(x[8]) > 5 else '~', page.read_text(encoding='utf-8'))

    @unittest.skipUnless(shutil.which('node'), 'Node.js is not installed')
    def test_rules(self):
        r = subprocess.run(['node', str(higher.ROOT / 'scripts/test_higher.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
