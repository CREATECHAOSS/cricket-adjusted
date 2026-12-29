"""Checks on the one list of who is who (who_is_who.py, data/players/who_is_who.json): python -m unittest discover -s scripts -p test_who_is_who.py"""
import json
from pathlib import Path
import sys
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import player_links  # noqa: E402
import who_is_who as W  # noqa: E402

LIST = W.load()


def match(sides, people, day='2020-08-21'):
    a, b = sides
    ball = lambda bat, non, bowl, **w: dict(batter=bat, non_striker=non, bowler=bowl, runs=dict(batter=0, extras=0, total=0), **w)
    return dict(info=dict(dates=[day], teams=[a, b], players=sides, registry=dict(people=people)), innings=[
        dict(team=a, overs=[dict(over=0, deliveries=[ball(sides[a][0], sides[a][1], sides[b][0], wickets=[dict(kind='caught', player_out=sides[a][0], fielders=[dict(name=sides[b][0])])])])]),
        dict(team=b, overs=[dict(over=0, deliveries=[ball(sides[b][0], sides[b][1], sides[a][0], wickets=[dict(kind='bowled', player_out=sides[b][0])])])])])


class WhoIsWho(unittest.TestCase):
    def test_each_entry_says_why(self):
        for m in LIST['moved']:
            self.assertTrue(m['why'] and m['name'] and m['side'] and m['is'] != m['id'], m)
            self.assertIn(m['mixed'], ('ours', 'source, internationals', 'source, leagues'))
        for m in LIST['unsettled'].values():
            self.assertTrue(m['why'] and len(m['sides']) == 2)
        self.assertEqual(len({(m['id'], m['side']) for m in LIST['moved']}), len(LIST['moved']))
        self.assertFalse({m['id'] for m in LIST['moved']} & {m['is'] for m in LIST['moved']})                 # nobody is moved twice
        self.assertFalse(W.cleared() & {m['id'] for m in LIST['moved']})
        self.assertEqual(len(LIST['named']), 55)

    def test_two_men_of_one_name_in_one_match(self):
        d = W.right_ids(match({'Guernsey': ['J Butler', 'A'], 'Isle of Man': ['J Butler', 'B']}, {'J Butler': 'efcb778e', 'A': '1', 'B': '2'}))
        who, (one, two) = d['info']['registry']['people'], [i['overs'][0]['deliveries'][0] for i in d['innings']]
        self.assertEqual([who[one['batter']], who[one['bowler']], who[one['wickets'][0]['player_out']], who[one['wickets'][0]['fielders'][0]['name']]], ['efcb778e', 'efcb778e-b', 'efcb778e', 'efcb778e-b'])
        self.assertEqual([who[two['batter']], who[two['bowler']], who[two['wickets'][0]['player_out']]], ['efcb778e-b', 'efcb778e', 'efcb778e-b'])
        self.assertEqual([who[p] for p in d['info']['players']['Isle of Man']], ['efcb778e-b', '2'])

    def test_only_that_side_and_those_days(self):
        got = lambda name, i, side, day: W.right_ids(match({side: [name, 'A'], 'Kerala': ['C', 'D']}, {name: i, 'A': '1'}, day))['info']['registry']['people'][name]
        self.assertEqual(got('Asif Ali', '0a4736eb', 'Bahrain', '2025-01-01'), '0a4736eb-b')
        self.assertEqual(got('Asif Ali', '0a4736eb', 'Pakistan', '2020-01-01'), '0a4736eb')
        self.assertEqual([got('KV Sharma', '119678fd', 'Railways', d) for d in ('2016-01-05', '2018-01-09', '2021-01-10')], ['119678fd', '119678fd-b', '119678fd'])
        self.assertEqual(got('Mohammad Shahzad', '4c7df2c8', 'Afghanistan', '2016-03-08'), 'd6dcb0c9')
        self.assertEqual(got('Mohammad Shahzad', '4c7df2c8', 'United Arab Emirates', '2016-02-26'), '4c7df2c8')

    def test_what_looks_like_two_men(self):
        two = W.looks_like_two
        self.assertTrue(two([['Italy', '2019-05-25', '2019-06-20'], ['Singapore', '2019-07-22', '2020-03-04']]))          # two associates within months
        self.assertTrue(two([['Guernsey', '2015-01-01', '2015-01-01'], ['England', '2019-01-01', '2019-01-01'], ['Guernsey', '2023-01-01', '2023-01-01']]))          # and back again
        self.assertFalse(two([['Ireland', '2009-04-01', '2009-04-01'], ['England', '2009-05-24', '2022-06-19']]))          # Eoin Morgan: to a full member it can be quick
        self.assertFalse(two([['New Zealand', '2012-10-21', '2018-11-05'], ['United States of America', '2024-04-07', '2024-06-23']]))
        self.assertEqual(W.clashes([('2019-02-21', '2019-02-21', 'Saurashtra', {'u', 'v'}), ('2019-02-21', '2019-02-21', 'Arunachal Pradesh', {'u'}), ('2019-02-22', '2019-02-22', 'Kerala', {'v'})]),
                         {'u': ('2019-02-21', 'Arunachal Pradesh', 'Saurashtra')})

    def test_nobody_new_looks_like_two_men(self):
        """Every international and league match on file, looked through each week by degrees_data.py. A man here has to be looked at and put in
        data/players/who_is_who.json: under `moved` if he is two men, `one_man` if he's one, `unsettled` if we can't tell."""
        self.assertEqual(json.loads((ROOT / 'data/degrees/page.json').read_text(encoding='utf-8'))['new'], [])

    def test_ask_cricket_keeps_them_apart(self):
        who = {}
        for w in json.loads((ROOT / 'data/ask/who.json').read_text(encoding='utf-8')):
            who.setdefault(w[0], []).append((w[3], w[5]))
        sides = lambda n: sorted(s for s, _ in who[n])  # noqa: E731
        for name, want in (('Asif Ali', ['Bahrain', 'Pakistan']), ('Manpreet Singh', ['Italy', 'Singapore']), ('J Butler', ['Guernsey', 'Isle of Man']), ('Mohammad Shahzad', ['Afghanistan', 'United Arab Emirates']), ('Amir Hamza', ['Afghanistan', 'Spain'])):
            self.assertEqual(sides(name), want, name)
        for m in LIST['moved']:
            if m['mixed'] == 'ours':
                name = {'Samiullah Shenwari': 'Samiullah Shinwari'}.get(m['name'], m['name'])                  # as the scorecards spell him
                name = {'PM Liyanagamage': 'Pramod Madushan'}.get(name, name)
                self.assertEqual(sides(name).count(m['side']), 1, name)
                self.assertNotIn('', sides(name), name)          # his league matches are with the rest

    def test_our_afghanistan_files_split_nobody(self):
        """Every made-up ID in them has been looked at. A new one: is he on Cricsheet or the scorecards under another ID or spelling? Then `moved` or `scorecards`; if not, `alone`."""
        made, where = {}, {}
        for f in ('odis', 't20s'):
            with zipfile.ZipFile(ROOT / f'data/baselines/supplemental/{f}_json.zip') as z:
                for n in z.namelist():
                    if n.endswith('.json'):
                        i = W.right_ids(json.loads(z.read(n)))['info']
                        for side, squad in i['players'].items():
                            for m in squad:
                                p = i['registry']['people'][m]
                                where.setdefault(p, set()).add(side)
                                if p[0] == 'x':
                                    made[p] = m
        self.assertEqual({p: m for p, m in made.items() if p not in LIST['scorecards'] and p not in LIST['alone']}, {})
        self.assertFalse(set(LIST['alone']) & set(LIST['scorecards']))
        self.assertEqual({p for p, s in where.items() if len(s) > 1}, {'7fa12533', 'aa8d28ae'})               # Mark Chapman and David Wiese did play for two

    def test_nobody_is_on_the_pages_twice(self):
        """A man under the source's ID and a man under the scorecards', with one name and side, are one man until somebody says they aren't."""
        men, seen = player_links.people()[0], {}
        for m in men.values():
            for name in {m.get('full'), m.get('short')} - {None}:
                for side in m['sides']:
                    seen.setdefault((name, side), set()).add(m['id'])
        two = {k for k, v in seen.items() if {'c', 'k'} <= {i[0] for i in v}}
        self.assertEqual(two - {('Imran Khan', 'Pakistan'), ('Azam Khan', 'Pakistan'), ('Aminul Islam', 'Bangladesh')}, set())      # these are two men each

    def test_one_list(self):
        """No script keeps a list of its own, and whoever reads the archives' IDs reads them through this one."""
        for f in (ROOT / 'scripts').glob('*.py'):
            text = f.read_text(encoding='utf-8')
            if f.name not in ('who_is_who.py', 'test_who_is_who.py'):
                self.assertFalse([m['id'] for m in LIST['moved'] if m['id'] in text], f.name)
                self.assertNotIn('players/named', text, f.name)


if __name__ == '__main__':
    unittest.main()
