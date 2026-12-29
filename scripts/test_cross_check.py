"""Pages that speak of the same man or side must agree:  python -m unittest discover -s scripts -p test_cross_check.py

The scorecards (data/tests/hist_tests_*.json, data/white-ball/hist_odi_*.json) are the truth. Pages made once and left alone, such as Career
Forecasts, are held to the scorecards up to the day they say they end, so a weekly refresh can't make these fail by adding matches."""
import json
import re
import sys
import unittest
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from cricsheet_io import link_by_name, namesakes  # noqa: E402
import packed  # noqa: E402
import put_right  # noqa: E402
import pandas as pd  # noqa: E402

BOX = {'test': 'tests/hist_tests_box.json', 'odi': 'white-ball/hist_odi_box.json'}


@lru_cache(None)
def read(path):
    return packed.loads((ROOT / 'data' / path).read_text(encoding='utf-8'))


@lru_cache(None)
def played(fmt):
    """{id: {match: [day, team, runs, wickets]}}"""
    d, out = read(BOX[fmt]), defaultdict(dict)
    for rows, cols, key, at in ((d['bat'], d['bat_cols'], 'runs', 2), (d['bowl'], d['bowl_cols'], 'wkts', 3)):
        i = cols.index(key)
        for r in rows:
            out[d['player_ids'][r[0]]].setdefault(r[1], [str(d['matches'][r[1]][0])[:10], d['teams'][r[2]], 0, 0])[at] += r[i]
    return out


@lru_cache(None)
def names(fmt):
    d = read(BOX[fmt])
    return dict(zip(d['player_ids'], d['players']))


@lru_cache(None)
def caps():
    a = read('tests/hist_tests_careers.json')['rows']['all']
    return {r[a['cols'].index('id')]: r[a['cols'].index('tests')] for r in a['data']}


def upto(fmt, pid, day):
    """Matches he batted or bowled in, runs and wickets, to that day."""
    ms = [m for m in played(fmt)[pid].values() if m[0] <= day]
    return len(ms), sum(m[2] for m in ms), sum(m[3] for m in ms)


class Totals(unittest.TestCase):
    def test_career_forecasts_starts_from_the_scorecards(self):
        for fmt in ('test', 'odi'):
            d, who = read(f'careers/{fmt}.json'), defaultdict(list)
            for pid, n in names(fmt).items():
                who[n].append(pid)
            for m in d['men']:
                got = [(pid, *upto(fmt, pid, d['meta']['through'])) for pid in who[m[0]]]
                if d['meta'].get('corrected', '') < '2026-12-29':          # frozen before the missing innings were put back
                    got = [(g[0], g[1], g[2] - sum(r['runs'] for r in put_right.cards('TEST' if fmt == 'test' else 'ODI') if r['id'] == g[0]), g[3]) for g in got]
                got = [g for g in got if g[2] == m[5][-1] and (g[1] <= m[10] <= caps()[g[0]] if fmt == 'test' else g[1] == m[10])]
                self.assertTrue(got, (fmt, m[0], m[5][-1], m[10]))

    def test_the_lost_years_quotes_real_careers(self):
        d = read('lost-years/lost.json')
        for g in d['gaps']:
            n, runs, wkts = upto('test', g['id'], d['meta']['through'])
            self.assertEqual(g['tot'][1:], [runs, wkts], g['n'])
            self.assertTrue(n <= g['tot'][0] <= caps()[g['id']], (g['n'], g['tot'][0], n, caps()[g['id']]))
        tests = {g['n']: g['tot'][0] for g in d['gaps']}
        self.assertEqual((tests['Donald Bradman'], tests['Jack Hobbs']), (52, 61))

    def test_the_record_book_counts_what_it_says(self):
        for fmt in BOX:
            f = read('records/records.json')['formats'][fmt]
            row = {r['key']: r for r in f['records']}
            for key, at in (('runs', 1), ('wickets', 2), ('caps', 0)):
                r = row.get(key)
                if r:
                    self.assertTrue(any(upto(fmt, p, '9999')[at] >= r['value'] for p, n in names(fmt).items() if n == r['who']), (fmt, key))
        self.assertEqual(next(r for r in read('records/records.json')['formats']['test']['records'] if r['key'] == 'caps')['played'], 200)
        self.assertIn("caps: 'Most matches batted or bowled in'", (ROOT / 'assets' / 'records.js').read_text(encoding='utf-8'))


class Odds(unittest.TestCase):
    def test_nobody_has_a_better_chance_of_a_run_record_on_one_page_than_another(self):
        theirs = {r[0]: {m[0]: m[1] for m in r[6]} for r in read('careers/records.json')['records'] if r[1] == 'World'}
        for fmt, men in theirs.items():
            r = next(x for x in read('records/records.json')['formats'][fmt]['records'] if x['key'] == 'runs')
            self.assertEqual(r['theirs'], men)
            for n in r['next']:
                for who, p in n['men']:
                    self.assertLessEqual(p, men.get(who, .005 if 4 * r['value'] else 1) if who in men or p < .02 else 1, (fmt, who))
                self.assertGreaterEqual(n['p'] + 1e-9, max([p for _, p in n['men']] or [0]))
                if n['p'] < .1:
                    self.assertEqual(n['range'], [r['value']] * 3)

    def test_agreeing_twice_changes_nothing(self):
        import records
        d = read('records/records.json')
        self.assertEqual(records.agree(json.loads(json.dumps(d))), d)

    def test_the_cup_page_says_why_its_favourites_are_not_the_best_side(self):
        d = read('world-cup/cup.json')
        fav, best = max(d['odds'], key=lambda t: d['odds'][t][5]), max(d['cup']['sides'], key=lambda t: d['cup']['sides'][t]['s'])
        if fav != best:
            side = d['cup']['sides'][fav]
            self.assertTrue(side['home'] is True and side['s'] + d['cup']['homeEdge'] > d['cup']['sides'][best]['s'])
            self.assertIn('because they play at home', (ROOT / 'assets' / 'worldcup.js').read_text(encoding='utf-8'))


class Men(unittest.TestCase):
    APART = {('c:487b8546', 'k:97047')}         # MW Jones and Michael Jones: two men, though each could be the other by name

    def test_no_stand_in_for_a_missing_name_is_a_player(self):
        for fmt in BOX:
            self.assertEqual([n for n in names(fmt).values() if 'Unknown' in n or re.match(r'[kc]:', n)], [])
        for fmt in ('test', 'odi', 't20i'):
            self.assertEqual([m[0] for m in read(f'careers/{fmt}.json')['men'] if 'nknown' in m[0]], [])

    def test_nobody_is_two_men(self):
        for fmt in BOX:
            men = {pid: ({m[1] for m in ms.values()}, set(ms), min(m[0] for m in ms.values()), max(m[0] for m in ms.values())) for pid, ms in played(fmt).items()}
            by = defaultdict(list)
            for pid in men:
                by[names(fmt)[pid].split(' ')[-1]].append(pid)
            for pid in men:
                if pid.startswith('c:') and ' ' in names(fmt)[pid]:
                    a, first = men[pid], names(fmt)[pid].split(' ')[0]
                    for k in by[names(fmt)[pid].split(' ')[-1]]:
                        b, other = men[k], names(fmt)[k].split(' ')[0]
                        if k.startswith('k:') and a[0] & b[0] and (pid, k) not in self.APART and not a[1] & b[1] and int(a[2][:4]) - int(b[3][:4]) <= 8:
                            same = other[0] == first[0] if first.isupper() or other.isupper() else other == first
                            self.assertFalse(same, (fmt, names(fmt)[pid], pid, names(fmt)[k], k))

    def test_the_scout_has_each_man_once(self):
        d, two = read('scout/scout.json'), {'Mohammad Wasim', 'Zakir Hasan', 'Shahadat Hossain'}                   # two men each
        seen = defaultdict(set)
        for pid, name, team in [(k, *m[:2]) for k, m in d['men'].items()] + [u[:3] for u in d['unknown']]:
            seen[name, team].add(pid)
        self.assertEqual([k for k, ids in seen.items() if len(ids) > 1 and k[0] not in two], [])

    def test_corrected_forecasts_say_so(self):
        for page, name in (('careers', 'Gulbadin Naib'), ('scout', 'Kamran Ghulam')):
            text = (ROOT / 'src' / f'{page}_page.html').read_text(encoding='utf-8')
            self.assertTrue('Corrected' in text and name in text, page)
        first = read('scout/frozen_2026-12-21.json')
        self.assertIn('Kamran Ghulam', [m[1] for m in first['men']])                                              # as first published
        self.assertIn('Kamran Ghulam', [m[1] for m in first['corrections']['men']])
        now, was = read('scout/scout.json'), {m[1]: m[4] for m in first['men']}                                    # the list redone with every match
        for name in ('D Ferreira', 'R Mondol'):
            new = next(r[-1][3] for n, _, r in now['men'].values() if n == name)
            self.assertRegex((ROOT / 'src/scout_page.html').read_text(encoding='utf-8'), f'{name}[^.]* {was[name]}% to {new}%')

    def test_two_men_with_one_name_stay_two(self):
        d = read('tests/tests_matchlevel.json')
        ids = defaultdict(set)
        for pid, ms in played('test').items():
            if max(m[0] for m in ms.values()) >= '2002':
                ids[names('test')[pid]].add(pid)
        self.assertEqual(len(ids['Shahadat Hossain']), 2)
        self.assertEqual([p for p in d['players'] if p.startswith('Shahadat Hossain')], ['Shahadat Hossain', 'Shahadat Hossain (2023)'])

    def test_namesakes(self):
        got = namesakes([(1, '2005', {'A': 'x', 'B': 'b'}), (2, '2006', {'A': 'x'}), (3, '2023', {'A': 'y', 'B': 'b'})])
        self.assertEqual(got, {(3, 'A'): 'A (2023)'})

    def test_link_by_name_joins_one_man_and_no_more(self):
        t = lambda *r: (pd.DataFrame(r, columns=['mk', 'pid', 'team']),)
        days = {'k1': '2020-01-01', 'c1': '2024-01-01', 'c2': '2025-01-01', 'c9': '2040-01-01'}
        run = lambda K, C, kn, cn, pairs={}, link={}: link_by_name(link, K, C, kn, cn, pairs, days)
        k, c = t(('k1', 'k:1', 'Ireland')), t(('c1', 'c:a', 'Ireland'))
        self.assertEqual(run(k, c, {'k:1': 'Craig Young'}, {'c:a': 'CA Young'}), {'c:a': 'k:1'})
        self.assertEqual(run(k, c, {'k:1': 'Craig Young'}, {'c:a': 'Colin Young'}), {})                                  # two full names
        self.assertEqual(run(k, t(('c1', 'c:a', 'England')), {'k:1': 'Craig Young'}, {'c:a': 'CA Young'}), {})           # another country
        self.assertEqual(run(k, t(('c9', 'c:a', 'Ireland')), {'k:1': 'Craig Young'}, {'c:a': 'CA Young'}), {})           # too long after
        self.assertEqual(run(k, c, {'k:1': 'Craig Young'}, {'c:a': 'CA Young'}, {'c1': 'k1'}), {})                       # both in one match
        self.assertEqual(run(k, t(('c1', 'c:a', 'Ireland'), ('c2', 'c:b', 'Ireland')), {'k:1': 'Craig Young'}, {'c:a': 'CA Young', 'c:b': 'CJ Young'}), {})    # which?
        self.assertEqual(run(k, c, {'k:1': 'Craig Young'}, {'c:a': 'CA Young'}, link={'c:z': 'k:1'}), {})                # already spoken for


class PlayerFile(unittest.TestCase):
    """The Player File copies the other pages: each figure is looked up again here, where it came from."""
    @classmethod
    def setUpClass(cls):
        cls.men = {f['id']: dict(f, slug=s) for i in range(256) for s, f in read(f'player/{i:02x}.json').items()}

    def test_wins_and_careers(self):
        d = read('wins/players.json')
        at = [d['cols'].index(c) for c in ('n', 'first', 'last', 'won', 'bat', 'bowl', 'half')]
        for pid, name, _, by in d['players']:
            self.assertEqual(self.men[pid]['w'], {k: [r[i] for i in at] for k, r in by.items()}, name)
            self.assertEqual(self.men[pid]['n'], name)
        for fmt in BOX:
            for pid, f in self.men.items():
                c = f.get('c', {}).get(fmt.upper())
                if c and pid in played(fmt):
                    n, runs, wkts = upto(fmt, pid, '9999')
                    self.assertTrue(n <= c[0] and c[3] == runs and c[5] == wkts, (fmt, f['n'], c, n, runs, wkts))

    def test_ratings_are_his_and_he_played_for_that_side(self):
        n = 0
        for fmt, file, v in (('TEST', 'tests/tests_ridge', 'true_avg'), ('ODI', 'white-ball/wb_ridge_ODI', 'true_raa_100'), ('T20I', 'white-ball/wb_ridge_T20I', 'true_raa_100'), ('IPL', 'white-ball/wb_ridge_IPL', 'true_raa_100')):
            rows = defaultdict(list)
            for r in read(f'{file}.json')['rows']:
                rows[r['name'], r['role']].append(r)
            for pid, f in self.men.items():
                for r in f.get('r', []):
                    if r[0] == fmt:
                        his = rows[f.get('o', f['n']), r[1]]
                        self.assertEqual([(x[v], x['ci_low'], x['ci_high'], x['balls']) for x in his], [tuple(r[2:])], (fmt, f['n']))
                        if fmt != 'IPL' and f['t']:
                            self.assertTrue(set(his[0]['teams']) & set(f['t']), (fmt, f['n']))
                        if pid.startswith('c:'):
                            self.assertEqual(pid, 'c:' + his[0]['id'])
                        n += 1
        self.assertGreater(n, 2000)

    def test_averages_allowing_for_his_era_belong_to_the_same_career(self):
        lists = {'bat': (read('tests/alltime_batting.json')['rows'], 'runs', 3), 'bowl': (read('tests/alltime_bowling.json')['rows'], 'wkts', 5)}
        n = 0
        for job, (rows, k, i) in lists.items():
            have = {(r['first'], r['last'], r['avg'], r['adj_avg'], r['mat'], r[k]) for r in rows}
            for f in self.men.values():
                e = f.get('e', {}).get(job)
                if e:
                    self.assertIn(tuple(e), have)
                    self.assertTrue(e[0] == f['c']['TEST'][1] and abs(e[2] - f['c']['TEST'][i + 1]) < .015, (f['n'], e, f['c']['TEST']))
                    n += 1
        self.assertGreater(n, 1500)

    def test_forecasts_twins_lost_years_and_scout(self):
        for fmt in ('test', 'odi', 't20i'):
            theirs = {m[0]: m for m in read(f'careers/{fmt}.json')['men']}
            for f in self.men.values():
                c = f.get('f', {}).get(fmt.upper())
                if c:
                    x = theirs[dict(f['x'][8])[fmt]] if f['x'] else next(x for x in theirs.values() if x[5] == c['h'] and x[3] == c['last'] and x[1] in f['t'])
                    m = [x] if x[1] in f['t'] else []
                    self.assertEqual([(x[7], x[8], [[q[0], q[2], q[4]] for q in x[6]]) for x in m], [(c['over'], c['till'], c['fan'])], f['n'])
        for g in read('lost-years/lost.json')['gaps']:
            if g['id'] in self.men and ('R' in g or 'W' in g):
                self.assertTrue(any(x['a'] == g['from'] and all(x.get(k) == g[k]['v'] for k in 'RW' if k in g) for x in self.men[g['id']]['l']), g['n'])
        s = read('scout/scout.json')['men']
        import player_links
        tied = {ours: theirs for theirs, ours in player_links.ties(self.men).items()}
        for pid, f in self.men.items():
            if 's' in f:
                self.assertEqual([r[:6] for r in f['s']['rows']], [r[:6] for r in s[tied.get(pid, pid)][2]])
            if 'tw' in f:
                d = read(f"twins/{f['tw'][0]}.json")
                i = next(i for i, m in enumerate(d['men']) if m[0] == pid)
                self.assertEqual([t[1] for t in f['tw'][1:]], [d['men'][j][1] for j, _ in d['twins']['card'][i][:3]])

    def test_his_matches_were_his(self):
        row = {r[1]: r for r in read('greatest-matches/index.json')['rows']}
        for pid, f in self.men.items():
            for m in f.get('m', [0])[1:]:
                self.assertEqual((row[m[0]][2], row[m[0]][10]), (m[3], m[7]))
                fmt = {'TEST': 'test', 'ODI': 'odi'}.get(m[0].split('-')[0])
                if fmt:
                    self.assertIn(m[3], [x[0] for x in played(fmt)[pid].values()], (f['n'], m))
            for b in f.get('b', {}).values():
                self.assertTrue(b[7] in row and b[0] > 0 and b[10] == row[b[7]][2])
                if b[7].split('-')[0] in ('TEST', 'ODI', 'T20I') and f['t']:
                    self.assertTrue({b[8], b[9]} & set(f['t']), (f['n'], b))


class Stories(unittest.TestCase):
    """Career Stories (data/stories/): every figure in a story, counted again here from the scorecards."""
    @classmethod
    def setUpClass(cls):
        cls.said = {s: r for i in range(256) for s, r in read(f'stories/{i:02x}.json').items()}
        cls.men = {s: f for i in range(256) for s, f in read(f'player/{i:02x}.json').items()}
        cls.rows = {}
        for fmt in ('TEST', 'ODI'):
            d, day = read(BOX[fmt.lower()]), read('stories/through.json')[fmt]
            for job, a, b in (('bat', 'runs', 'outs'), ('bowl', 'conc', 'wkts')):
                c, his = d[f'{job}_cols'].index, defaultdict(list)
                for r in d[job]:
                    m = d['matches'][r[c('m')]]
                    if m[0] <= day:
                        his[d['player_ids'][r[c('p')]]].append((m[0], r[c('m')], r[c(a)], r[c(b)], r[c('pni')], d['teams'][r[c('o')]], r[c('sc' if job == 'bat' else 'fig')] if fmt == 'TEST' else None))
                cls.rows[fmt, job] = {p: sorted(l) for p, l in his.items()}

    def check(self, g, rows, why):
        self.assertEqual(g[:3], [len(rows), sum(r[2] for r in rows), sum(r[3] for r in rows)], why)
        self.assertAlmostEqual(g[4], sum(r[4] for r in rows) / len(rows), delta=.06, msg=why)

    def test_every_figure_is_on_the_scorecards(self):
        n = 0
        for slug, s in self.said.items():
            pid = self.men[slug]['id']
            for job, by in s['t'].items():
                for fmt, g in by.items():
                    if fmt in ('TEST', 'ODI'):
                        self.check(g, self.rows[fmt, job][pid], slug)
            f, job = s['m']
            if f in ('TEST', 'ODI'):
                l = self.rows[f, job][pid]
                if 's' in s:
                    self.check(s['s'][0], l[:10], slug); self.check(s['e'], l[-10:], slug)
                self.assertEqual([[y, k] for y, k, _ in s['y']], [[y, sum(int(r[0][:4]) == y for r in l)] for y in sorted({int(r[0][:4]) for r in l})], slug)
            for job, both in s.get('c', {}).items():
                for c in both:
                    for fmt in ('TEST', 'ODI') if c else ():
                        l = self.rows[fmt, job].get(pid, [])
                        if len(l) >= 10:                                 # fewer don't count towards his form
                            inside = [r for r in l if c[1] <= r[0] <= c[2]]
                            for g, rows in ((c[4].get(fmt), inside), (c[5].get(fmt), [r for r in l if r not in inside])):
                                self.assertEqual(bool(g), bool(rows), slug)
                                if g:
                                    self.check(g, rows, slug); n += 1
            for job, (fmt, day, other, _, did, _) in s['d'].items():
                if fmt == 'TEST':
                    self.assertTrue(any((r[0], r[5], r[6]) == (day, other, did) and r[4] >= max(x[4] for x in self.rows[fmt, job][pid]) - 1e-9 for r in self.rows[fmt, job][pid]), slug)
        self.assertGreater(n, 1500)


class Tests(unittest.TestCase):
    """The Road to the Final, The Captain's Call, The Long Game, Greatest Matches and The Ledger speak of the same Tests."""
    @classmethod
    def setUpClass(cls):
        d = read(BOX['test'])
        cls.box = defaultdict(list)                                         # {day: [(sides, result)]}
        for m in d['matches']:
            cls.box[str(m[0])[:10]].append(({d['teams'][m[2]], d['teams'][m[3]]}, m[8]))

    def result(self, day, a, b):
        got = [r for sides, r in self.box[day] if sides == {a, b}]
        self.assertEqual(len(got), 1, (day, a, b))
        return got[0]

    def test_the_championship_table_is_made_of_real_results(self):
        d = read('wtc/live.json')
        s, points = d['C']['sides'], defaultdict(int)
        for x, m in zip(d['C']['tests'], d['more']):
            for i, n in x['docked']:
                points[i] -= n
            if x['res'] is None:
                continue
            r = self.result(m['played'], s[x['h']], s[x['a']])
            self.assertEqual(x['res'], 1 if r.startswith(s[x['h']]) else 0 if r.startswith(s[x['a']]) else .5, (m, r))
            home, away = {1: (12, 0), 0: (0, 12), .5: (6, 6) if 'tied' in r.lower() else (4, 4)}[x['res']]
            points[x['h']] += home
            points[x['a']] += away
        self.assertEqual({t['i']: t['points'] for t in d['table']}, {i: points[i] for i in range(len(s))})

    def test_a_test_has_the_same_odds_on_the_road_to_the_final_and_in_the_ledger(self):
        """They start from the same strengths. The Road plays the Tests in order, so a side can be a little stronger or weaker by the later ones."""
        import ledger_model as M
        w, q = read('wtc/live.json'), read('ledger/frozen/2027Q1-matches.json')
        if w['last'] != q['upto']:
            return                                                          # the Road has moved on, as it should; the frozen quarter never does
        F, s, n = q['groups']['TEST'], w['C']['sides'], 0
        for t in w['tests']:
            x = w['C']['tests'][t['k']]
            z = M.leads('TEST', F, s[x['h']], s[x['a']], s[x['h']])
            for ours, theirs in zip(t['p'], M.chance(F['scale'], z[0], z[2])):
                self.assertLess(abs(ours - theirs), .035, (s[x['h']], s[x['a']], t['p']))
            n += 1
        self.assertGreater(n, 5)

    def test_a_declaration_is_the_same_on_every_page(self):
        d, great = read('captains-call/calls.json'), read('greatest-matches/index.json')
        rows = {r[1]: r for r in great['rows']}
        for r in (dict(zip(d['keys'], r)) for r in d['rows']):
            i = read(f"long-game/{r['date'][:4]}.json")[r['id']]['inns']
            lead = sum(x[2] * (1 if x[0] == i[2][0] else -1) for x in i[:3])
            self.assertEqual((r['score'], r['down'], r['lead'], r['over']), (*i[2][2:4], lead, sum(x[1] for x in i[:3])), r['id'])
            res = self.result(r['date'], r['side'], r['other'])
            self.assertEqual(r['won'], 100 if res.startswith(r['side']) else 0 if res.startswith(r['other']) else 50, (r['id'], res))
            self.assertEqual(rows[f"TEST-{r['id']}"][2], r['date'])

    def odds(self):
        """{Test: its row in The Long Game's index}, and a reader of its odds over by over: (side batting first, draw), shares."""
        import base64
        years = {}
        def at(t):
            y = years.setdefault(t[1][:4], read(f'long-game/{t[1][:4]}.json'))
            b = base64.b64decode(y[t[0]]['odds'])
            return [(b[i] / 250, b[i + 1] / 250) for i in range(0, len(b), 4)], y[t[0]]['inns']
        return {t[0]: t for t in read('long-game/index.json')['tests']}, at

    def test_a_declaration_has_the_same_odds_on_both_pages(self):
        d, (tests, at), n = read('captains-call/calls.json'), self.odds(), 0
        for r in (dict(zip(d['keys'], r)) for r in d['rows']):
            p, inns = at(tests[r['id']])
            i = sum(x[1] for x in inns[:3])
            if i < len(p):                                                               # a ball was bowled after it
                a, draw = p[i]
                win = a if tests[r['id']][2] == r['side'] else 1 - a - draw
                for ours, theirs in zip(r['close'], (win, draw)):
                    self.assertLess(abs(ours - 100 * theirs), .5, r['id'])               # one file keeps tenths of a point, the other 250ths
                n += 1
        self.assertGreater(n, 200)

    def test_the_greatest_matches_and_beat_the_model_have_the_same_tests_odds(self):
        import base64
        tests, at = self.odds()
        rows, years, mine = {r[1]: r for r in read('greatest-matches/index.json')['rows'] if r[0] == 'TEST'}, {}, {}
        for i, t in tests.items():
            x = years.setdefault(t[1][:4], read(f'greatest-matches/TEST-{t[1][:4]}.json'))[i]
            b = base64.b64decode(x['o'])
            over = [(b[k] / 250, b[k + 1] / 250) for k in range(0, len(b), 4) if b[k + 3] >> 4 & 1]
            mine[t[1], frozenset(t[2:4])] = (t, at(t)[0])
            self.assertEqual(over, mine[t[1], frozenset(t[2:4])][1], (i, t))
        self.assertEqual(len(rows), len(tests))
        for kind, least in (('tests', 200), ('mid-tests', 300)):
            n = 0
            for q, (_, p, day, _) in zip(read(f'beat/{kind}.json'), read(f'beat/{kind}-answers.json')):
                if (day, frozenset((q['a'], q['b']))) in mine:
                    t, o = mine[day, frozenset((q['a'], q['b']))]
                    a, draw = o[q.get('overs') or 0]
                    first = a if q['a'] == t[2] else 1 - a - draw
                    self.assertLess(max(abs(first - p[0]), abs(draw - p[1])), .005, (kind, q, t))
                    n += 1
            self.assertGreaterEqual(n, least)

    def test_a_test_starts_with_the_ledgers_odds(self):
        import ledger_model as M
        began, (tests, at), frozen = read('long-game/start.json'), self.odds(), {}
        self.assertEqual(set(began), set(tests))
        for i, p in began.items():
            if p:
                a, draw = at(tests[i])[0][0]
                self.assertLess(max(abs(a - p[0]), abs(draw - p[1])), .003, i)
                q = M.quarter(tests[i][1])
                f = ROOT / f'data/ledger/frozen/{q}-matches.json'
                if f.exists():                                                           # from 2027: the file itself
                    F = frozen.setdefault(q, json.loads(f.read_text(encoding='utf-8'))['groups']['TEST'])
                    x, y = (F['sides'][s]['r'] for s in tests[i][2:4])
                    ways = [M.chance(F['scale'], x - y + h * F['elo_home'], (F['draw'], F['draw_land'].get(c, 0.))) for h, c in [(1, tests[i][2]), (-1, tests[i][3]), *((0, c) for c in F['draw_land'])]]
                    self.assertLess(min(max(abs(u - v) for u, v in zip(w, p)) for w in ways), .001, i)
        self.assertLess(sum(p is None for p in began.values()), 20)                      # sides The Ledger didn't know yet


class Ledger(unittest.TestCase):
    """What The Ledger froze is what the page said, for as long as the page still says it."""
    def test_records(self):
        said = {(f, r['key'], by): n['p'] for f, d in read('records/records.json')['formats'].items() for r in d['records'] for by, n in zip((2030, 2035, 2040), r.get('next', []))}
        z = read('ledger/frozen/records-2026.json')
        if read('records/records.json')['last'] == z['upto']:
            from records import UNSURE                                                   # taken off the page on 29 December 2026; what was frozen stays frozen
            rows = {tuple(r[:2]) + (r[4],): r[5] for r in z['rows'] if r[1] not in UNSURE.get(r[0], ())}
            self.assertEqual(rows, {k: said[k] for k in rows})

    def test_careers(self):
        z = read('ledger/frozen/careers-2026.json')
        for fmt, men in z['men'].items():
            d = read(f'careers/{fmt}.json')
            if d['meta']['through'] == z['upto']:
                now = {(m[0], m[1], m[5][-1]): [[q[0], q[2], q[4]] for q in m[6]] for m in d['men']}
                for m in men:
                    self.assertEqual(m[5], now[m[1], m[2], m[3]], m[1])

    def test_the_cup(self):
        z, d = read('ledger/frozen/world-cup-2027.json'), read('world-cup/cup.json')
        if z['upto'] == d['upto']:
            self.assertEqual({k: v[:2] for k, v in z['sides'].items()}, {k: [v[3], v[5]] for k, v in d['odds'].items()})

    def test_the_road_to_the_final(self):
        z, d = read('ledger/frozen/wtc-2027.json'), read('wtc/live.json')
        if z['upto'] == d['last']:
            self.assertEqual({k: v[:2] for k, v in z['sides'].items()}, {s: [d['say']['final'][i], d['say']['title'][i]] for i, s in enumerate(d['C']['sides'])})


class T20(unittest.TestCase):
    def test_the_arms_race_scores_like_the_ball_by_ball_pages(self):
        """Runs an over count extras, over legal balls. Batting rates elsewhere are off the bat, so they are a little lower."""
        d, r = read('white-ball/wb_ml_IPL.json'), {(m, y): v for m, c, y, v, _ in read('arms-race/seasons.json')['rows'] if c == 'IPL'}
        year, cols, at = d['match_cols'].index('year'), d['bat_cols'], defaultdict(lambda: [0, 0, 0])
        for x in d['bat']:
            for i, k in enumerate(('runs', 'balls', 'f6')):
                at[d['matches'][x[cols.index('m')]][year]][i] += x[cols.index(k)]
        for y, (runs, balls, six) in at.items():
            if ('rr', y) in r:
                self.assertTrue(.2 < r['rr', y] - 6 * runs / balls < .8, (y, r['rr', y], 6 * runs / balls))
                self.assertLess(abs(r['six', y] - 120 * six / balls), .06 * r['six', y], y)


class NewPages(unittest.TestCase):
    """Ask Cricket, The Collapse, Beat the Model, The Selection Room and The Monday Paper."""

    def test_ask_cricket_counts_the_same_runs_and_wickets(self):
        for fmt, name in (('test', 'TEST'), ('odi', 'ODI')):
            d, cards, who = read(BOX[fmt]), read(f'ask/cards-{name}.json'), read('ask/who.json')
            G, T = cards['games'], cards['teams']
            match = lambda day, a, b: (str(day).replace('-', ''), *sorted((a, b)))
            ours = [match(r[0], *(d['teams'][r[d['match_cols'].index(t)]] for t in ('t1', 't2'))) for r in d['matches']]
            its = [match(day, T[a], T[b]) for day, a, b in zip(G['day'], G['a'], G['b'])]
            self.assertEqual(sorted(ours), sorted(its), fmt)
            for job, col, field in (('bat', 'runs', 'r'), ('bowl', 'wkts', 'k')):
                c, i, want, got, man, him = read(f'ask/cards-{name}-{job}.json'), d[f'{job}_cols'].index(col), defaultdict(int), defaultdict(int), defaultdict(int), defaultdict(int)
                for r in d[job]:
                    want[ours[r[1]]] += r[i]
                    man[r[0]] += r[i]
                for g, w, x in zip(c['rows']['g'], c['rows']['w'], c['rows'][field]):
                    got[its[g]] += x
                    him[who[c['men'][w]][0], w] += x
                self.assertEqual({k: v for k, v in want.items() if v}, {k: v for k, v in got.items() if v}, (fmt, job))
                self.assertEqual(sorted(v for v in man.values() if v), sorted(v for v in him.values() if v), f'{fmt} {job}: careers')

    def test_beat_the_model_gives_the_real_result(self):
        d = read(BOX['test'])
        real = {(r[0], frozenset((d['teams'][r[2]], d['teams'][r[3]]))): r[d['match_cols'].index('result')] for r in d['matches']}
        for kind in ('tests', 'mid-tests'):
            for q, (out, _, day, text) in zip(read(f'beat/{kind}.json'), read(f'beat/{kind}-answers.json')):
                was = real[day, frozenset((q['a'], q['b']))]
                self.assertEqual(out, 1 if was in ('Match drawn', 'Match tied') else 0 if was.startswith(q['a']) else 2, (day, was, text))

    def test_the_collapses_happened(self):
        cards = read('ask/cards-TEST.json')
        G, T = cards['games'], cards['teams']
        days = defaultdict(set)
        for day, a, b in zip(G['day'], G['a'], G['b']):
            days[str(day)].add(frozenset((T[a], T[b])))
        for r in read('collapse/page.json')['worst']:
            self.assertIn(frozenset(r[1:3]), days[r[0].replace('-', '')], r)
        for c in read('collapse/innings.json'):
            self.assertEqual(c['falls'][c['first'] + c['n'] - 1][1] - c['falls'][c['first']][1], c['runs'], (c['date'], c['side']))
            if c['comp'] == 'TEST':
                self.assertIn(frozenset((c['side'], c['opp'])), days[c['date'].replace('-', '')], c['date'])

    def test_the_selection_room_picks_from_the_auctions_squads(self):
        import csv
        squads = defaultdict(set)
        with open(ROOT / 'data/draft/ipl_2027_squads.csv', encoding='utf-8', newline='') as f:
            for r in csv.DictReader(f):
                squads[r['club']].add(r['player'])
        clubs = read('selection/men.json')['comps']['IPL']['clubs']
        self.assertEqual(set(clubs), set(squads))
        for club, c in clubs.items():
            self.assertLessEqual({m[0] for m in c['men']}, squads[club], club)

    def test_the_papers_newest_issue_has_the_road_to_the_finals_odds(self):
        live = read('wtc/live.json')
        newest = max((read(f"paper/{i['id']}.json") for i in read('paper/index.json')['issues']), key=lambda d: d['to'])
        if newest['to'] >= live['last'] and newest['made'] == live['read']:
            for a, b in zip(newest['wtc'], live['say']['final']):
                self.assertAlmostEqual(a, b, delta=.002)


class Words(unittest.TestCase):
    def test_pages_say_rightly_whether_they_are_kept_up(self):
        from refresh_all import EXTRAS
        for name in EXTRAS:
            for page in (ROOT / 'src').glob(f'{name.replace("-", "_")}_page.html'):
                self.assertNotIn('not updated', page.read_text(encoding='utf-8'), page.name)

    def test_counts_that_leave_matches_out_say_so_beside_the_number(self):
        for asset, words in (('twins.js', 'between full members'), ('careers.js', 'he batted or bowled in'), ('wins.js', 'Only matches between the twelve full members count')):
            self.assertIn(words, (ROOT / 'assets' / asset).read_text(encoding='utf-8'), asset)


if __name__ == '__main__':
    unittest.main()
