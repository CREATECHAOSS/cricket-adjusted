"""Checks every label in The Long Room against the scorecards, and runs test_museum.js: python -m unittest discover -s scripts -p test_museum.py

The sums here are done again from data/tests/hist_tests_box.json, not with scripts/museum.py's own code, and each label must match its whole sentence, so
a figure or a name that isn't checked can't be in one.
"""
from collections import Counter, defaultdict
from datetime import date
from html import unescape
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))
from museum import MEASURES, build, load, own_measures, split  # noqa: E402

read = lambda f: json.loads((ROOT / 'data' / f).read_text(encoding='utf-8'))
MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
DAY = r'\d{1,2} [A-Z][a-z]+ \d{4}'


def when(s):
    d, m, y = s.split()
    return date(int(y), MONTHS.index(m) + 1, int(d))


def num(s):
    return float(s.replace(',', '')) if '.' in s else int(s.replace(',', ''))


def innings(sc):
    return [(int(s.strip().rstrip('*')), s.strip().endswith('*')) for s in (sc or '').split('&') if s.strip().rstrip('*').isdigit()]


class Museum(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out, cls.walls, box, cls.globe = read('museum/museum.json'), read('museum/walls.json'), read('tests/hist_tests_box.json'), read('globe/globe.json')
        table = lambda cols, rows: [dict(zip(box[cols], r)) for r in box[rows]]
        cls.names, cls.ids, cls.teams, cls.tests, cls.bat, cls.bowl = box['players'], box['player_ids'], box['teams'], table('match_cols', 'matches'), table('bat_cols', 'bat'), table('bowl_cols', 'bowl')
        rows = read('tests/hist_tests_careers.json')['rows']['all']
        cls.careers = {r['id']: r for r in (dict(zip(rows['cols'], x)) for x in rows['data'])}
        cls.missing = len(box['meta']['checks']['added_test_numbers_missing'])
        grounds = {m[1]: m for m in cls.globe['matches']}
        for i, t in enumerate(cls.tests):
            g = grounds.get(t['test_no'])                         # None at a ground not yet in grounds.csv
            t.update(day=date.fromisoformat(t['date']), ground_id=g and cls.globe['grounds'][g[2]]['id'], home=g[6] if g else -1)
        cls.room_of, cls.inside = {}, []
        for n, r in enumerate(cls.out['rooms']):
            last = cls.out['rooms'][n + 1]['start'] if n + 1 < len(cls.out['rooms']) else 9999
            cls.inside.append([i for i, t in enumerate(cls.tests) if r['start'] <= t['day'].year < last])
            cls.room_of.update({i: n for i in cls.inside[-1]})
        cls.first = {}
        for r in sorted(cls.bat + cls.bowl, key=lambda r: r['m']):
            cls.first.setdefault(r['p'], r['m'])
        cls.played = defaultdict(set)
        for r in cls.bat + cls.bowl:
            cls.played[r['p']].add(r['m'])

    # ---- helpers
    def rooms(self, kind):
        for n, r in enumerate(self.out['rooms']):
            for e in r['exhibits']:
                if e['id'] == kind:
                    here = set(self.inside[n])
                    yield n, r, e, dict((a, b) for a, b in e['facts']), here

    def said(self, e, pattern):
        m = re.fullmatch(pattern, e['label'])
        self.assertTrue(m, f"{e['id']}: {e['label']}")
        return m.groupdict()

    def find_test(self, place, day):
        t = [t for t in self.tests if t['day'] == when(day) and place == (t['ground'] if not t['city'] or t['city'] in t['ground'] else f"{t['ground']}, {t['city']}")]
        self.assertEqual(len(t), 1, (place, day))
        return self.tests.index(t[0]), t[0]

    def series(self):
        """{Test: the first Test of its series}, worked out by looking back from each Test"""
        out = {}
        for i, t in enumerate(self.tests):
            back = [j for j in range(max(0, i - 80), i) if {self.tests[j]['t1'], self.tests[j]['t2']} == {t['t1'], t['t2']} and self.tests[j]['home'] == t['home']]
            out[i] = out[back[-1]] if back and (t['day'] - self.tests[back[-1]]['day']).days <= self.out['meta']['series_gap'] else i
        return out

    # ---- the building
    def test_file_is_up_to_date(self):
        museum, walls = build(load())
        self.assertEqual(json.loads(json.dumps(museum)), self.out, 'run scripts/museum.py')
        self.assertEqual(json.loads(json.dumps(walls)), self.walls, 'run scripts/museum.py')

    def test_rooms_follow_the_rule(self):
        m, rooms = self.out['meta'], self.out['rooms']
        self.assertEqual((m['tests'], m['players'], m['first'], m['last'], m['missing']), (len(self.tests), len(self.first), self.tests[0]['date'], self.tests[-1]['date'], self.missing))
        self.assertEqual(sum(len(x) for x in self.inside), len(self.tests), 'a Test is in no room, or two')
        self.assertTrue(6 <= len(rooms) <= 9)
        for n, r in enumerate(rooms):
            mine = [self.tests[i] for i in self.inside[n]]
            self.assertEqual((r['start'], r['tests'], when(r['first']), when(r['last'])), (mine[0]['day'].year, len(mine), mine[0]['day'], mine[-1]['day']))
            self.assertEqual(r['years'], f"{mine[0]['day'].year}–{mine[-1]['day'].year}")
            self.assertEqual(r['sides'], len({t[k] for t in mine for k in ('t1', 't2')}))
            self.assertEqual(r['debuts'], sum(self.room_of[i] == n for i in self.first.values()))
            self.assertLess(mine[-1]['day'].year - mine[0]['day'].year, m['wall'])
            if n:
                before = self.tests[self.inside[n - 1][-1]]['day']
                shut = [g for g in self.out['gaps'] if g['before'] == n]
                self.assertEqual(bool(shut), (mine[0]['day'] - before).days > m['gap'] * 365.25)
                self.assertTrue(shut or mine[0]['day'].year >= rooms[n - 1]['start'] + m['wall'], 'the room before closed early')

    def test_gaps(self):
        for g in self.out['gaps']:
            a, b = self.tests[self.inside[g['before'] - 1][-1]]['day'], self.tests[self.inside[g['before']][0]]['day']
            s = re.fullmatch(rf'No Test began between ({DAY}) and ({DAY})\. There is a lamp here for each of the (\d+) years without one, (\d+) to (\d+)\. None is lit\.', g['label'])
            empty = [y for y in range(a.year, b.year + 1) if y not in {t['day'].year for t in self.tests}]
            self.assertEqual((when(s[1]), when(s[2]), int(s[3]), int(s[4]), int(s[5])), (a, b, len(empty), empty[0], empty[-1]))
            self.assertEqual((g['years'], g['title'], g['days']), (empty, f'{(b - a).days:,} days', (b - a).days))

    # ---- the exhibits, one kind at a time
    def test_every_room_has_every_exhibit(self):
        for r in self.out['rooms']:
            self.assertEqual([e['id'] for e in r['exhibits']], ['bat', 'scales', 'floor', 'balls', 'batter', 'bowler', 'tower', 'own', 'board', 'stars', 'studs'])

    def test_bat(self):
        level = [sum(r['runs'] for r in self.bat if r['m'] in s) / sum(r['outs'] for r in self.bat if r['m'] in s) for s in map(set, self.inside)]
        for n, r, e, facts, here in self.rooms('bat'):
            s = self.said(e, r'Ten centimetres for every run a wicket cost\. In these years it was (?P<x>[\d.]+)\. The marks on the post beside it are the bats in the other rooms\.')
            self.assertAlmostEqual(float(s['x']), level[n], delta=.0501)
            self.assertEqual((e['title'], facts['A wicket cost here']), (f'A bat {level[n] / 10:.2f} metres tall', f"{s['x']} runs"))
            self.assertEqual([round(x, 2) for x in level], e['v']['others'])
            for k, f in (('Shortest bat', min), ('Tallest bat', max)):
                self.assertEqual(facts[k], f"{f(level):.1f}, {self.out['rooms'][level.index(f(level))]['years']}")
            self.assertEqual(facts.get('In the room before'), f'{level[n - 1]:.1f}' if n else None)

    def test_scales(self):
        for n, r, e, facts, here in self.rooms('scales'):
            runs = {i: int(x[1]) for i in here if (x := re.search(r'won by (\d+) runs?$', self.tests[i]['result']))}
            runs.update({i: 0 for i in here if 'tied' in self.tests[i]['result'].lower()})
            low = min(runs.values())
            s = self.said(e, rf"(?P<a>[\w ]+) v (?P<b>[\w ]+), (?P<place>.+), (?P<day>{DAY})(?:: a tie\. The scales are level\.|\. (?P<said>.+)\. The beam drops one degree for each run\.)")
            i, t = self.find_test(s['place'], s['day'])
            self.assertEqual((runs[i], i), (low, min(j for j in runs if runs[j] == low)))
            self.assertEqual({s['a'], s['b']}, {self.teams[t['t1']], self.teams[t['t2']]})
            if t['home'] >= 0:
                self.assertEqual(s['a'], self.globe['teams'][t['home']]['name'], 'the home side comes first')
            self.assertEqual((e['title'], e['v']['gap']), ('Closest finish: ' + ('a tie' if not low else f"{low} run{'' if low == 1 else 's'}"), low))
            self.assertEqual(facts['Result'], t['result'])
            self.assertTrue(s['said'] in (None, t['result']))
            self.assertEqual(facts['Closest by wickets'].split()[0], str(sum(self.tests[j]['result'].endswith('won by 1 wicket') for j in here)))
            self.assertEqual(e['link'][0], f"../globe/#{t['ground_id']}" if t['ground_id'] else '../globe/')

    def test_floor(self):
        seen = set()
        for n, r, e, facts, here in self.rooms('floor'):
            met = Counter(frozenset(self.teams[self.tests[i][k]] for k in ('t1', 't2')) for i in here)
            sides = {t for p in met for t in p}
            s = self.said(e, r'(?P<n>\d+) sides, joined by a line for each pair that met\. A thicker line means more Tests\. (?P<a>[\w ]+) and (?P<b>[\w ]+) met most, (?P<c>\d+) times\.(?: New in this room: (?P<new>.+)\.)?')
            self.assertEqual((int(s['n']), int(s['c']), met[frozenset((s['a'], s['b']))]), (len(sides), max(met.values()), max(met.values())))
            self.assertEqual(set(re.split(', | and ', s['new'])) if s['new'] else set(), sides - seen if n else set())
            seen |= sides
            v = e['v']
            self.assertEqual({frozenset((v['sides'][a][0], v['sides'][b][0])): c for a, b, c in v['pairs']}, met)
            for pair, c in e['facts']:
                self.assertEqual(c, f"{met[frozenset(pair.split(' and '))]} Test{'' if met[frozenset(pair.split(' and '))] == 1 else 's'}")

    def test_balls(self):
        for n, r, e, facts, here in self.rooms('balls'):
            rows = [x for x in self.bowl if x['m'] in here]
            most = max(x['wkts'] for x in rows)
            best = min((x for x in rows if x['wkts'] == most), key=lambda x: (x['conc'], x['m']))
            s = self.said(e, rf'(?P<who>.+) for (?P<a>[\w ]+) against (?P<b>[\w ]+), (?P<place>.+), (?P<day>{DAY})\. Nobody took more in a Test in these years\. A ball hangs for each, (?:a ring to an innings|all in one innings)\.')
            i, t = self.find_test(s['place'], s['day'])
            self.assertEqual((s['who'], s['a'], s['b'], i), (self.names[best['p']], self.teams[best['t']], self.teams[best['o']], best['m']))
            self.assertEqual((e['title'], facts['Figures'].replace(' and ', ' & '), facts['Result']), (f"Best bowling: {most} for {best['conc']}", best['fig'], t['result'].replace('by 1 innings', 'by an innings')))
            self.assertEqual(sum(e['v']['rings']), most)

    def test_statues(self):
        for kind, rows, word in (('batter', self.bat, 'batting'), ('bowler', self.bowl, 'bowling')):
            for n, r, e, facts, here in self.rooms(kind):
                worth, mine = Counter(), defaultdict(list)
                for x in rows:
                    if x['m'] in here:
                        worth[x['p']] += x['pni']
                        mine[x['p']].append(x)
                (p, w), (q, z) = worth.most_common(2)
                s = self.said(e, rf'In (?P<n>\d+) Tests in this room, (?P<who>.+)’s {word} for (?P<side>[\w ]+) was worth (?P<w>[\d,]+) runs more than average, set against everyone else in the same matches on a normal pitch\. Nobody else’s was worth as much\.')
                self.assertEqual((s['who'], e['title'], int(s['n']), num(s['w'])), (self.names[p], f'The {kind}: {self.names[p]}', len(mine[p]), round(w)))
                self.assertIn(s['side'], {self.teams[x['t']] for x in mine[p]})
                self.assertEqual((facts['Tests here'], facts['Next']), (s['n'], f'{self.names[q]}, {round(z):,}'))
                if kind == 'batter':
                    runs, outs = sum(x['runs'] for x in mine[p]), sum(x['outs'] for x in mine[p])
                    self.assertEqual((num(facts['Runs']), facts['Average']), (runs, f'{runs / outs:.2f}'))
                else:
                    conc, wkts = sum(x['conc'] for x in mine[p]), sum(x['wkts'] for x in mine[p])
                    self.assertEqual((num(facts['Wickets']), facts['Average']), (wkts, f'{conc / wkts:.2f}'))

    def test_tower(self):
        of = self.series()
        for n, r, e, facts, here in self.rooms('tower'):
            made = Counter()
            for x in self.bat:
                if x['m'] in here:
                    made[of[x['m']], x['p']] += x['runs']
            s = self.said(e, rf'(?P<who>.+) made (?P<runs>[\d,]+) runs for (?P<a>[\w ]+) against (?P<b>[\w ]+) in the (?P<n>\d+) Tests? that began between (?P<from>{DAY}) and (?P<to>{DAY})\. No one made more in a series in this room\. One brick is one run, and the colour changes with each Test\.')
            self.assertEqual(num(s['runs']), max(made.values()))
            k = [k for k, v in made.items() if v == max(made.values()) and self.names[k[1]] == s['who']]
            self.assertEqual(len(k), 1, s['who'])
            tests = [self.tests[i] for i in sorted(here) if of[i] == k[0][0]]
            self.assertEqual((len(tests), tests[0]['day'], tests[-1]['day']), (int(s['n']), when(s['from']), when(s['to'])))
            self.assertEqual({s['a'], s['b']}, {self.teams[tests[0][x]] for x in ('t1', 't2')})
            rows = [x for x in self.bat if x['p'] == k[0][1] and x['m'] in here and of[x['m']] == k[0][0]]
            self.assertEqual(self.teams[rows[0]['t']], s['a'])
            self.assertEqual({(self.tests[x['m']]['day'], x['sc']) for x in rows}, {(when(d), v.replace(' and ', ' & ')) for d, v in e['facts']})
            self.assertEqual((e['title'], sum(e['v']['tests'])), (f"A tower of {s['runs']} runs", num(s['runs'])))

    def measure(self, k, here):
        bats, balls = [y for x in self.bat if x['m'] in here for y in innings(x['sc'])], [x for x in self.bowl if x['m'] in here and x['balls']]
        n, res = len(here), [self.tests[i]['result'] for i in here]
        home = [i for i in here if self.tests[i]['home'] >= 0]
        return {'ducks': lambda: 100 * bats.count((0, False)) / len(bats), 'draws': lambda: 100 * sum('drawn' in x for x in res) / n,
                'trunks': lambda: 100 * sum(' won ' in self.tests[i]['result'] and not self.tests[i]['result'].startswith(self.globe['teams'][self.tests[i]['home']]['name']) for i in home) / len(home),
                'dial': lambda: 6 * sum(x['conc'] for x in balls) / sum(x['balls'] for x in balls), 'raised': lambda: 10 * sum(x >= 100 for x, _ in bats) / n,
                'dominoes': lambda: 100 * sum('innings and' in x for x in res) / n, 'candle': lambda: sum(x['balls'] for x in balls) / 6 / n,
                'caps': lambda: 10 * sum(m in here for m in self.first.values()) / n}[k]()

    def test_own(self):
        table = [{k: self.measure(k, set(s)) for k in MEASURES} for s in self.inside]
        chosen = own_measures(table)
        self.assertEqual(len(set(chosen.values())), len(self.out['rooms']), 'a measure is used twice')
        for n, r, e, facts, here in self.rooms('own'):
            k = e['v']['what']
            self.assertEqual(chosen[n], k)
            name, unit, says = MEASURES[k]
            s = self.said(e, re.escape(says) + rf' Here it was (?P<x>[\d.]+) ?{re.escape(unit)}; the other rooms average (?P<rest>[\d.]+)%?\.')
            others = [t[k] for i, t in enumerate(table) if i != n]
            slack = .51 if k == 'candle' else .0501
            self.assertAlmostEqual(float(s['x']), table[n][k], delta=slack)
            self.assertAlmostEqual(float(s['rest']), sum(others) / len(others), delta=slack)
            self.assertEqual((e['title'], len(facts)), (name, len(table)))
            for i, (label, v) in enumerate(e['facts']):
                self.assertEqual(label, self.out['rooms'][i]['years'])
                self.assertAlmostEqual(float(re.match(r'[\d.]+', v)[0]), table[i][k], delta=slack)

    def test_board(self):
        for n, r, e, facts, here in self.rooms('board'):
            top = max(y for x in self.bat if x['m'] in here for y in innings(x['sc']))
            s = self.said(e, rf'(?P<who>.+) for (?P<a>[\w ]+) against (?P<b>[\w ]+), (?P<place>.+), (?P<day>{DAY})\. Nobody made more in an innings in these years\.(?P<star> The star means not out\.)?')
            i, t = self.find_test(s['place'], s['day'])
            row = [x for x in self.bat if x['m'] == i and self.names[x['p']] == s['who']]
            self.assertIn(top, innings(row[0]['sc']))
            self.assertEqual((self.teams[row[0]['t']], self.teams[row[0]['o']], bool(s['star'])), (s['a'], s['b'], top[1]))
            self.assertEqual((e['title'], e['v']['score'], e['v']['name'], e['v']['year']), (f"Highest score: {top[0]}{'*' * top[1]}", f"{top[0]}{'*' * top[1]}", s['who'], t['day'].year))
            self.assertEqual(facts['Result'], t['result'].replace('by 1 innings', 'by an innings'))

    def test_walls(self):
        for n, r, e, facts, here in self.rooms('stars'):
            new = [p for p, m in self.first.items() if m in here]
            s = self.said(e, r'One for each player whose first Test was in this room, by year\. A bigger star went on to play more Tests: the biggest is (?P<who>.+), with (?P<n>\d+)\. Tap one to see who it is\.')
            most = max(len(self.played[p]) for p in new)
            self.assertEqual(int(s['n']), most)
            self.assertIn(s['who'], [self.names[p] for p in new if len(self.played[p]) == most])
            self.assertEqual((num(e['title'].split()[0]), num(facts['First Tests']), num(facts['Played only one'])), (len(new), len(new), sum(len(self.played[p]) == 1 for p in new)))
            want = Counter((self.names[p], self.tests[self.first[p]]['day'].year, len(self.played[p]), self.careers[self.ids[p]]['runs'] or 0, self.careers[self.ids[p]]['wkts'] or 0) for p in new)
            self.assertEqual(Counter((x[0], x[1], x[2], x[4], x[5]) for x in self.walls['rooms'][n]['players']), want)
        for n, r, e, facts, here in self.rooms('studs'):
            s = self.said(e, r'One for each Test, a column to a year\. Gold: the home side won\. Blue: the visitors won\. White: a draw\.(?P<tie> Red: a tie\.)?(?P<grey> Grey: won on neutral ground\.)? Tap one to see which Test it is\.')
            self.assertEqual((bool(s['tie']), bool(s['grey'])), ('Ties' in facts, 'Won on neutral ground' in facts))
            self.assertEqual(num(e['title'].split()[0]), len(here))
            self.assertEqual(sum(num(v) for v in facts.values()), len(here))
            self.assertEqual(num(facts.get('Draws', '0')), sum('drawn' in self.tests[i]['result'] for i in here))
            self.assertEqual(num(facts.get('Ties', '0')), sum('tied' in self.tests[i]['result'] for i in here))
            won = [i for i in here if ' won ' in self.tests[i]['result'] and self.tests[i]['home'] >= 0]
            self.assertAlmostEqual(num(facts['Home wins']), sum(self.tests[i]['result'].startswith(self.globe['teams'][self.tests[i]['home']]['name']) for i in won), delta=1)
            self.assertEqual([x[0] for x in self.walls['rooms'][n]['tests']], [self.tests[i]['date'] for i in sorted(here)])
            for x, i in zip(self.walls['rooms'][n]['tests'], sorted(here)):
                self.assertEqual(({self.walls['teams'][x[1]], self.walls['teams'][x[2]]}, x[5].replace('an innings', '1 innings')), ({self.teams[self.tests[i]['t1']], self.teams[self.tests[i]['t2']]}, self.tests[i]['result'].replace('an innings', '1 innings')))

    # ---- the hall
    def records(self):
        """{title: {holder: best}}, less is better only for the bowling average"""
        of, c, out = self.series(), self.careers.values(), {}
        out['Batting average'] = {x['name']: x['runs'] / x['outs'] for x in c if (x['inns'] or 0) >= 20 and x['outs']}
        out['Bowling average'] = {x['name']: x['conceded'] / x['wkts'] for x in c if (x['wkts'] or 0) >= 50}
        for title, k in (('Runs in a career', 'runs'), ('Wickets in a career', 'wkts'), ('Tests played', 'tests'), ('Hundreds in a career', 'c100')):
            out[title] = {x['name']: x[k] or 0 for x in c}
        out['Longest career'] = {self.names[p]: (self.tests[max(ms)]['day'] - self.tests[min(ms)]['day']).days for p, ms in self.played.items()}
        for title, rows, f in (('Runs in a series', self.bat, lambda x: x['runs']), ('Wickets in a series', self.bowl, lambda x: x['wkts']), ('Hundreds in a series', self.bat, lambda x: sum(y >= 100 for y, _ in innings(x['sc'])))):
            tally = Counter()
            for x in rows:
                tally[of[x['m']], x['p']] += f(x)
            out[title] = tally
        out['Highest score'] = {(i, x['p'], j): y for i, x in enumerate(self.bat) for j, (y, _) in enumerate(innings(x['sc']))}
        out['Runs in a Test'] = {(i, x['p']): x['runs'] for i, x in enumerate(self.bat)}
        out['Wickets in a Test'] = {(i, x['p']): x['wkts'] for i, x in enumerate(self.bowl)}
        for title, pattern in (('Biggest win by an innings', r'innings and (\d+) runs?$'), ('Biggest win by runs', r'won by (\d+) runs?$')):
            out[title] = {i: int(x[1]) for i, t in enumerate(self.tests) if (x := re.search(pattern, t['result']))}
        return out

    def set_on(self, title, table, low):
        """The day the last Test of the record began"""
        k = (min if low else max)(table, key=table.get)
        if isinstance(k, str):
            return max(self.tests[max(m)]['day'] for p, m in self.played.items() if self.names[p] == k)
        if isinstance(k, int):
            return self.tests[k]['day']
        if 'series' in title:
            return max(self.tests[i]['day'] for i, first in self.series().items() if first == k[0])
        return self.tests[(self.bowl if 'Wickets' in title else self.bat)[k[0]]['m']]['day']

    def stood(self, day):
        today = self.tests[-1]['day']
        return today.year - day.year - ((today.month, today.day) < (day.month, day.day)) >= self.out['meta']['stood']

    def test_hall(self):
        today, table, shown = self.tests[-1]['day'], self.records(), {e['v']['what']: e for e in self.out['hall']['records']}
        self.assertLessEqual(set(shown), set(table))
        for title, all_ in table.items():
            low = title == 'Bowling average'
            order = sorted(all_.values(), reverse=not low)
            e = shown.get(title)
            if not e:                                             # shared, or set too lately
                if order[0] != order[1]:
                    self.assertFalse(self.stood(self.set_on(title, all_, low)), title)
                continue
            s = self.said(e, rf"(?P<who>[^,]+), .+?\. Nobody has (?:been lower|passed it) since (?P<day>{DAY})\. (?:Second is (?P<second>.+) with (?P<b>[\d,.]+)|Second place is (?P<c>[\d,.]+), shared by (?P<n>\d+)), so the column stands (?P<lead>\d+)% clear of the roof\.")
            say = (lambda v: f'{v:.2f}') if isinstance(order[0], float) else (lambda v: f'{v:,}')
            self.assertNotEqual(order[0], order[1])
            self.assertEqual((e['title'], e['v']['value'], s['b'] or s['c']), (f'{title}: {say(order[0])}', say(order[0]), say(order[1])))
            lead = (order[1] / order[0] if low else order[0] / order[1]) - 1
            self.assertEqual(int(s['lead']), int(f'{100 * lead:.0f}'))
            self.assertAlmostEqual(e['v']['lead'], lead, delta=1e-4)
            day, facts = when(s['day']), dict(map(tuple, e['facts']))
            self.assertEqual(day, self.set_on(title, all_, low), title)
            self.assertTrue(self.stood(day))
            whole = today.year - day.year - ((today.month, today.day) < (day.month, day.day))
            self.assertEqual((facts['Has stood for'], e['v']['year'], facts['Record'].split()[0]), (f'{whole} years', str(day.year), say(order[0])))
            if 'win' not in title:                                # the holder is the one the scorecards give, and so is the runner-up
                key = lambda k: k if isinstance(k, str) else self.names[k[1]]
                self.assertEqual(key((min if low else max)(all_, key=all_.get)), s['who'])
                level = {key(k) for k, v in all_.items() if v == order[1]}
                self.assertTrue(s['second'] in level and len(level) == 1 if s['second'] else int(s['n']) == len(level), (title, level))
        self.assertEqual([e['v']['year'] for e in self.out['hall']['records']], sorted(e['v']['year'] for e in self.out['hall']['records']))
        self.assertEqual(shown['Batting average']['v']['value'], '99.94')

    # ---- links, the page and the script
    def test_links_go_somewhere(self):
        grounds, tests_page = {g['id'] for g in self.globe['grounds']}, (ROOT / 'src' / 'tests_page_v2.html').read_text(encoding='utf-8')
        links = [e['link'][0] for r in self.out['rooms'] for e in r['exhibits']] + [e['link'][0] for e in self.out['hall']['records']]
        slugs = set()
        for u in links:
            path, _, tail = u.partition('?star=') if '?star=' in u else u.partition('#')
            self.assertTrue((ROOT / path.removeprefix('../')).is_dir(), u)
            if '?star=' in u:
                slugs.add(tail)
            elif path == '../globe/' and tail:
                self.assertIn(tail, grounds)
            elif path == '../tests/' and tail:
                self.assertRegex(tests_page, rf'(?:id|data-tab|data-group)="{re.escape(tail)}"|{re.escape(tail)}')
        slugs |= {p[6] for r in self.walls['rooms'] for p in r['players'] if p[6]}
        if shutil.which('node'):
            code = "const C = require(process.argv[1]); console.log([...C.load(JSON.parse(require('fs').readFileSync(process.argv[2], 'utf8'))).slugs.keys()].join(' '))"
            r = subprocess.run(['node', '-e', code, str(ROOT / 'assets' / 'galaxy-core.js'), str(ROOT / 'data' / 'galaxy' / 'players.json')], capture_output=True, text=True, encoding='utf-8')
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertLessEqual(slugs, set(r.stdout.split()), 'links to a star The Galaxy does not have')
        self.assertGreater(len(slugs), 1000)

    def test_page_prints_every_label(self):
        page = unescape((ROOT / 'museum' / 'index.html').read_text(encoding='utf-8'))
        for where, things in [(r['id'], r['exhibits']) for r in self.out['rooms']] + [('hall', self.out['hall']['records'])]:
            for e in things:
                self.assertIn(f'<h4>{e["title"]}</h4><p class="mu-label">{e["label"]}</p>', page, f"{where} {e['id']}: run build.py")
                self.assertIn(f'id="x-{where}-{e["id"]}"', page)
        for g in self.out['gaps']:
            self.assertIn(g['label'], page)

    def test_a_gap_or_a_new_year_opens_a_room(self):
        days = lambda *ds: [dict(day=date(y, 1, 1), year=y) for y in ds]
        self.assertEqual([len(r) for r in split(days(1900, 1905, 1910, 1915, 1920, 1924, 1925, 1926))], [6, 2])
        self.assertEqual([len(r) for r in split(days(1900, 1901, 1907, 1908))], [2, 2])
        self.assertEqual([len(r) for r in split(days(1900, 1904, 1908))], [3])

    @unittest.skipUnless(shutil.which('node'), 'Node is not installed')
    def test_rooms_and_drawing(self):
        r = subprocess.run([shutil.which('node'), str(Path(__file__).with_name('test_museum.js'))], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
