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
import pandas as pd  # noqa: E402

BOX = {'test': 'tests/hist_tests_box.json', 'odi': 'white-ball/hist_odi_box.json'}


@lru_cache(None)
def read(path):
    return json.loads((ROOT / 'data' / path).read_text(encoding='utf-8'))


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
        for pid, f in self.men.items():
            if 's' in f:
                self.assertEqual([r[:6] for r in f['s']['rows']], [r[:6] for r in s[pid][2]])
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
