"""The Ledger: nothing frozen ever changes, the page's chances are the frozen ones, and the marks add up."""
import datetime
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ledger as L  # noqa: E402
import ledger_model as M  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
FIRST = {   # the nine of 28 December 2026. Held here as well, so a file and its lock can't both be changed quietly
    'world-cup-2027': '8d05f4fa02e7feb182e8d8faab0758c2f7690397c7e71f069e2b895b274fefe9',
    'scout-2026': '5331206662145f2b2f8f2c38fd9215079f1757ac542c8e08340e0cf9f6ed4ee0',
    'careers-2026': 'c1b0246069b698ccce671e43ede4b6f43813f6523898e942dfef066c13d803a0',
    'records-2026': '2b1d599409e4c333b1d08a46cde4c173803ab271d03aee28c6c1c8ef85fe9700',
    't20-model-2027': 'f1e33c4c40cc8d1c07eb6f2d792a587cb575932da6b18d7817b7903137d20ff5',
    'perfect-innings': 'd1e9c5b9300a02a8f23801e97f72437dfb62f716bc928e8eb936f5b63f40d714',
    '2027Q1-matches': 'f07ece88e23eb19472f3270892f2dad9deeb59d954f897b34f7ba6f991c1ceb1',
    '2027Q1-men': '4e6fe4963f9664b0e497e9c2eb6f3e7b3e4333546baa1ffce798ae72e811569e',
    'wtc-2027': '717ccf584a5602b84ae0b2228f9f2c3612f607a55fc35c67c267a732468ffb20',
    't20-pace-2026': 'f0c90e6b77f95991771031aec33547616cc86e5de0c09ea4a7bd3d0125e8ad82',
    'ipl-2027': 'd67ed4dea169446c2479408df3eea44c7907ac9a93bc60be61d5fd409597297c',
}


def git(*a):
    return subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')


class Frozen(unittest.TestCase):
    def setUp(self):
        self.locks = L.read(L.OUT / 'locks.json')

    def test_nothing_frozen_has_changed(self):
        for k in self.locks:
            self.assertEqual(L.print_of(L.FROZEN / f'{k["id"]}.json'), k['sha256'], f'{k["id"]} is not what was frozen')
        self.assertEqual({k['id']: k['sha256'] for k in self.locks[:len(FIRST)]}, FIRST)

    def test_nothing_is_taken_away_or_slipped_in(self):
        self.assertEqual({p.stem for p in L.FROZEN.glob('*.json')}, {k['id'] for k in self.locks})
        self.assertEqual(len({k['id'] for k in self.locks}), len(self.locks))
        old = git('show', 'HEAD:data/ledger/locks.json')
        if old.returncode == 0:
            was = json.loads(old.stdout)
            self.assertEqual(self.locks[:len(was)], was, 'locks are only ever added to')

    def test_a_forecast_is_written_only_once(self):
        with self.assertRaises(SystemExit):
            L.lock(L.read(L.FROZEN / 'world-cup-2027.json'))

    def test_each_says_what_it_must(self):
        for F in L.frozen():
            self.assertTrue(all(F[k] for k in ('title', 'says', 'made', 'upto', 'rule', 'guess', 'by')), F['id'])
            self.assertLessEqual(F['upto'], F['made'])
            self.assertTrue(F['by'] == 'hand' or F['kind'] in L.MARKERS, F['id'])
            if F['kind'] == 'men' or F['kind'] == 'matches' and F['first'] == M.starts(F['quarter']):
                self.assertLess(F['made'], F['first'], 'made before it began')

    def test_what_they_were_copied_from_is_unchanged(self):
        for F in L.frozen():
            if 'source' in F:
                self.assertEqual(L.print_of(ROOT / F['source']), F['sha256'], F['id'])
        w = L.read(ROOT / 'data/forecasts/world_cup_2027.json')['odds']
        self.assertEqual({t: v[:2] for t, v in L.read(L.FROZEN / 'world-cup-2027.json')['sides'].items()}, {t: [v[3], v[5]] for t, v in w.items()})

    def test_men(self):
        for F in L.frozen():
            for rows in F['men'].values() if F['kind'] == 'men' else ():
                self.assertEqual(len({r[0] for r in rows}), len(rows))
                self.assertTrue(all(0 <= r[2] <= r[3] <= r[4] for r in rows))


class When(unittest.TestCase):
    def test_every_quarter_is_frozen_once_and_before_it_starts(self):
        """Every Monday for six years."""
        have, day = {'2027Q1-matches'}, datetime.date(2027, 1, 4)
        with tempfile.TemporaryDirectory() as t, mock.patch.object(L, 'OUT', Path(t)):
            while day.year < 2033:
                L.save(L.OUT / 'locks.json', [dict(id=k) for k in have])
                q = L.due(day)
                if q:
                    self.assertTrue(0 < (L.day(M.starts(q)) - day).days <= 7 or str(day) == M.starts(q), (q, day))
                    self.assertNotIn(f'{q}-matches', have)
                    have.add(f'{q}-matches')
                day += datetime.timedelta(7)
        self.assertEqual(len(have), 25)                                               # six years, and the first quarter of 2033


class Marks(unittest.TestCase):
    def setUp(self):
        self.F = L.read(L.FROZEN / '2027Q1-matches.json')

    def made_up(self):
        row = lambda date, a, b, res, comp='T20I', venue='Somewhere, Delhi', land='India': (f'{date}{a}{b}', date, venue, land, a, b, res, comp)
        m = pd.DataFrame([row('2027-01-05', 'India', 'Nepal', 1.), row('2027-01-06', 'India', 'Nepal', 0.), row('2027-01-07', 'India', 'Nepal', .5), row('2027-01-08', 'India', 'Nepal', np.nan),
                          row('2027-01-09', 'India', 'Atlantis', 1.), row('2026-12-31', 'India', 'Nepal', 1.), row('2027-04-01', 'India', 'Nepal', 1.),
                          row('2027-02-01', 'Royal Challengers Bengaluru', 'Mumbai Indians', 0., 'IPL', 'M Chinnaswamy Stadium, Bengaluru')], columns='mk date venue country t0 t1 res comp'.split())
        t = pd.DataFrame([row('2027-02-02', 'India', 'Australia', .5, 'TEST')], columns=m.columns)
        return {'TEST': t, 'T20I': m[m.comp == 'T20I'], 'LEAGUES': m[m.comp != 'T20I']}

    def test_matches(self):
        d = L.mark_matches(self.F, datetime.date(2027, 5, 1), self.made_up)
        self.assertEqual((len(d['yes_no']), d['void'], d['unknown']), (4, 2, 1))
        won, lost = [r for r in d['yes_no'] if r['group'] == 'T20I']
        self.assertAlmostEqual(won['said'] + lost['said'], 1, 3)
        self.assertGreater(won['said'], .7)
        self.assertEqual([r['result'] for r in d['yes_no'] if r['group'] == 'TEST'], ['Drawn'])

    def test_the_whole_run(self):
        """A year on, in a folder of its own: totals add up, misses come first, and nothing marked may vanish."""
        with tempfile.TemporaryDirectory() as t:
            out = Path(t)
            with mock.patch.multiple(L, OUT=out, FROZEN=out / 'frozen', MARKED=out / 'marked'):
                L.lock(self.F)
                L.mark(datetime.date(2027, 5, 1), self.made_up)
                d = L.read(out / 'ledger.json')
                self.assertEqual((d['settled'], d['entries'][0]['settled'], len(d['misses'])), (4, 4, 4))
                self.assertEqual([r['said'] for r in d['misses']], sorted(r['said'] for r in d['misses']))
                self.assertEqual(sum(b[1] for b in d['bins']), 3 + 3 * 2)             # a Test has three chances, a T20 two
                self.assertEqual(sum(b[3] for b in d['bins']), 4)
                with self.assertRaises(SystemExit):
                    L.mark(datetime.date(2027, 5, 8), lambda: {k: v[:1] if k == 'T20I' else v[:0] for k, v in self.made_up().items()})

    def test_ranges(self):
        n = L.total(dict(ranges=[dict(of='runs', low=0, middle=10, high=50, guess=30, real=20), dict(of='runs', low=0, middle=10, high=50, guess=60, real=60)]))
        self.assertEqual((n['settled'], n['held'], n['closer'], n['miss']['runs']), (2, 1, .5, [30, 5]))

    def test_the_men_wait_for_late_scorecards(self):
        F = L.read(L.FROZEN / '2027Q1-men.json')
        self.assertEqual(L.mark_men(F, datetime.date(2027, 4, 13)), {})
        T = {k: pd.DataFrame({'2027Q1': {F['men'][k][0][0]: 200}}) for k in ('runs', 'wkts')}
        with mock.patch.object(M, 'tallies', lambda: (T, {})):
            d = L.mark_men(F, datetime.date(2027, 4, 14))['ranges']
        self.assertEqual((len(d), d[0]['real'], d[1]['real']), (sum(map(len, F['men'].values())), 200, 0))

    def test_world_cup(self):
        F = L.read(L.FROZEN / 'world-cup-2027.json')
        semi = [dict(date='2027-11-17', teams=['India', 'England'], stage='Semi Final', winner='India'), dict(date='2027-11-18', teams=['South Africa', 'Australia'], stage='Semi Final', winner='Australia')]
        self.assertEqual(L.world_cup([], F), [])
        self.assertEqual(L.world_cup(semi[:1], F), [])
        self.assertEqual(len(L.world_cup(semi, F)), 20)
        rows = L.world_cup([*semi, dict(date='2027-11-21', teams=['India', 'Australia'], stage='Final', winner='India')], F)
        self.assertEqual((len(rows), sum(r['chances'][0][1] for r in rows)), (40, 5))
        self.assertAlmostEqual(next(r for r in rows if r['what'] == 'India to win the World Cup')['said'], F['sides']['India'][1], 3)

    def test_careers(self):
        F = L.read(L.FROZEN / 'careers-2026.json')
        self.assertEqual(L.mark_careers(F, datetime.date(2028, 1, 5)), {})
        with mock.patch.object(L, 'career_runs', lambda f, y: {m[0]: m[3] for m in F['men'][f]}):
            d = L.mark_careers(F, datetime.date(2028, 1, 20))
        self.assertEqual((len(d['ranges']), d['unknown']), (F['count'], 0))


class Page(unittest.TestCase):
    def test_the_page_gives_the_frozen_chances(self):
        F, out, r = L.read(L.FROZEN / '2027Q1-matches.json'), [], np.random.default_rng(1)
        for g, G in F['groups'].items():
            names = sorted(G['sides'])
            for _ in range(40):
                a = str(r.choice(names))
                b = str(r.choice([n for n in names if n != a and (g != 'LEAGUES' or n.split('|')[0] == a.split('|')[0])]))
                land = '' if g == 'LEAGUES' else str(r.choice([a, b, '']))
                ground = str(r.choice(list(G['sides'][a]['at']))) if g == 'LEAGUES' else ''
                z = M.leads(g, G, a, b, land, ground, a.split('|')[0] if g == 'LEAGUES' else None)
                out.append([g, a, b, dict(land=land, ground=ground), M.chance(G['scale'], z[0], z[2]).tolist(), M.chance(G['guess'], z[1], z[2]).tolist()])
        r = subprocess.run(['node', 'scripts/test_ledger.js'], cwd=ROOT, input=json.dumps(out), capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])


if __name__ == '__main__':
    unittest.main()
