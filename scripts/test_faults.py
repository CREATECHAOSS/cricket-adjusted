"""Checks on the sweep for things that can't be true (faults.py) and on what is put right (put_right.py): python -m unittest discover -s scripts -p test_faults.py"""
import copy
import json
from pathlib import Path
import sys
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import faults as F  # noqa: E402
import hist_odi  # noqa: E402
import hist_tests  # noqa: E402
import player_links  # noqa: E402
import put_right as P  # noqa: E402
import who_is_who as W  # noqa: E402

BASE = ROOT / 'data' / 'baselines'
MEN = {t: [f'{t}{n}' for n in range(1, 12)] for t in 'AB'}


def innings(side, *overs, **more):
    """Each over is a list of runs, or 'W' for the man facing out, or 'w' for a wide"""
    other, bats, out = 'B' if side == 'A' else 'A', list(MEN[side]), []
    on, off = bats.pop(0), bats.pop(0)
    for n, over in enumerate(overs):
        balls = []
        for x in over:
            r = x if isinstance(x, int) else 0
            ball = dict(batter=on, non_striker=off, bowler=MEN[other][n % 2], runs=dict(batter=r, extras=int(x == 'w'), total=r + (x == 'w')))
            if x == 'w': ball['extras'] = dict(wides=1)
            if x == 'W':
                ball['wickets'] = [dict(player_out=on, kind='bowled')]
                on = bats.pop(0) if bats else on
            balls.append(ball)
        out.append(dict(over=n, deliveries=balls))
    return dict(team=side, overs=out, **more)


def match(one, two, outcome, **info):
    return dict(info=dict(dates=['2020-01-01'], season='2020', teams=['A', 'B'], gender='male', match_type='T20', overs=20, players=copy.deepcopy(MEN), outcome=outcome, **info), innings=[one, two])


class Faults(unittest.TestCase):
    def kinds(self, d):
        return [k for k, _ in F.check(d)]

    def test_a_sound_match(self):
        a, b = innings('A', [1, 0, 4, 'w', 0, 0, 2], ['W', 0, 0, 0, 0, 0]), innings('B', [6, 0, 0, 0, 0, 0], [3])
        self.assertEqual(self.kinds(match(a, b, dict(winner='B', by=dict(wickets=10)))), [])
        self.assertEqual(self.kinds(match(b, a, dict(winner='B', by=dict(runs=1)))), [])

    def test_results_that_do_not_follow(self):
        a, b = innings('A', [1, 0, 4, 0, 0, 0]), innings('B', [3, 0, 0, 0, 0, 0])
        for o in (dict(winner='B', by=dict(runs=2)), dict(winner='B', by=dict(wickets=10)), dict(winner='A', by=dict(runs=3)), dict(result='tie'), dict(winner='A', by=dict(wickets=2))):
            self.assertEqual(self.kinds(match(a, b, o)), ['result'], o)
        for o in (dict(winner='A', by=dict(runs=2)), dict(winner='B', by=dict(runs=4), method='D/L'), dict(winner='B', method='Awarded'), dict(result='no result')):          # rain, and a match given away
            self.assertEqual(self.kinds(match(a, b, o)), [], o)

    def test_what_happens_to_balls_and_men(self):
        ok = lambda a, **i: match(a, innings('B', [0] * 6), dict(result='no result'), **i)
        self.assertEqual(self.kinds(ok(innings('A', [0] * 7))), ['long over'])
        self.assertEqual(self.kinds(ok(innings('A', [0] * 7, miscounted_overs={'0': dict(balls=7)}))), [])
        d = ok(innings('A', ['W', 0, 0, 0, 0, 0]))
        d['innings'][0]['overs'][0]['deliveries'][2]['batter'] = 'A1'
        self.assertEqual(self.kinds(d), ['out twice'])
        d['innings'][0]['overs'][0]['deliveries'][0]['wickets'][0]['kind'] = 'retired hurt'          # he may come back
        self.assertEqual(self.kinds(d), [])
        d['innings'][0]['overs'][0]['deliveries'][1]['runs']['total'] = 5
        self.assertEqual(self.kinds(d), ['runs'])
        self.assertEqual(self.kinds(ok(innings('A', *[[0] * 6] * 10))), ['quota', 'quota'])
        d = ok(innings('A', [0] * 6))
        d['info']['players']['A'].append('A12')                                                      # a substitute for concussion
        self.assertEqual(self.kinds(d), [])

    def test_one_match_on_file_twice(self):
        S, d = F.Sweep(), match(innings('A', *[[1, 0, 2, 0, 0, 0]] * 6), innings('B', [0] * 6), dict(winner='A', by=dict(runs=18)))
        S.add('IPL', '1', d)
        S.add('BBL', '2', d)
        self.assertEqual([f[:3] for f in S.new()], [('BBL', '2', 'twice')])
        S.add('IPL', '3', dict(info=dict(gender='male')))                                           # it says so and goes on
        self.assertEqual(S.new()[-1][2], 'unreadable')
        self.assertIn('2 things', F.words(S.new()))
        self.assertIn('nothing new', F.words([]))

    def test_every_known_fault_says_why_it_was_left(self):
        known = json.loads(F.LIST.read_text(encoding='utf-8'))['known']
        self.assertTrue(all(f['left'] and f['what'] for f in known))
        self.assertEqual(len({(f['match'], f['kind'], f['what']) for f in known}), len(known))


class PutRight(unittest.TestCase):
    def test_afghans_join_the_t20_tables_once(self):
        """every_ball.afghans: 23 matches, less any Cricsheet has let out, a day's slip allowed; nothing else is dropped."""
        from every_ball import afghans
        d = afghans([])
        self.assertEqual((d.mid.nunique(), d.inn.max()), (23, 1))
        self.assertTrue(((d.bat == 'Afghanistan') | (d.bowl == 'Afghanistan')).all())
        self.assertEqual(afghans([('2016-03-13', ('Zimbabwe', 'Afghanistan')), ('2016-03-20', ('South Africa', 'England'))]).mid.nunique(), 22)

    def test_our_afghanistan_files(self):
        """The one source we hold in full: nothing in it that isn't put right or listed."""
        S = F.Sweep()
        for name in ('odis', 't20s'):
            with zipfile.ZipFile(BASE / f'supplemental/{name}_json.zip') as z:
                for n in z.namelist():
                    if n.endswith('.json'):
                        d = P.put_right(n, json.loads(z.read(n)))
                        S.add('', Path(n).stem, d)
                        if '2024-06-26' in n:
                            self.assertEqual([F.totals(i)[1:3] for i in d['innings']], [(10, 71), (1, 53)])            # it had every ball twice
        self.assertEqual(S.new(), [])

    def test_the_scorecards_add_up(self):
        """With the men who came in for others put back, every innings makes its total."""
        for H, name, key in ((hist_tests, 'kaggle_tests.zip', 'kaggle_team_match_totals_exact'), (hist_odi, 'kaggle_odis.zip', 'kaggle_team_innings_exact')):
            got = H.load_kaggle(BASE / name)
            self.assertEqual(got[-1][key], 1.0, name)
            self.assertFalse(got[1].duplicated(['mk', 'pid', *(['inn'] if 'inn' in got[1] else [])]).any())
            self.assertLessEqual(int(got[1].groupby(['mk', 'team', *(['inn'] if 'inn' in got[1] else [])]).outs.sum().max()), 10)

    def test_nobody_has_a_second_entry_under_another_name(self):
        men, _ = player_links.people()
        for name, i in W.load()['also'].items():
            self.assertFalse('n:' + name in men, name)
        for name in ('Yousuf Youhana', 'Mohammad Nawaz (3)', 'NA Saini'):
            self.assertFalse('n:' + name in men, name)


if __name__ == '__main__':
    unittest.main()
