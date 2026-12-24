"""Checks the globe page's data against its source, and runs test_globe.js: python -m unittest discover -s scripts -p test_globe.py"""

from collections import Counter
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from globe import OUT, SIDE, SOURCE, build, host, load_grounds, lookup, winner  # noqa: E402

# Rough boxes: south, north, west, east
BOUNDS = {
    'Australia': (-44, -10, 112, 154), 'Bangladesh': (20.5, 26.7, 88, 92.7), 'England': (49.9, 55.9, -6.5, 1.9), 'Wales': (51.3, 53.5, -5.4, -2.6),
    'India': (8, 35.5, 68, 97.5), 'Ireland': (51.4, 55.4, -10.7, -5.9), 'Northern Ireland': (54, 55.4, -8.2, -5.4), 'New Zealand': (-47.4, -34.3, 166, 178.7),
    'Pakistan': (23.6, 37.1, 60.8, 77.1), 'South Africa': (-35, -22, 16.4, 33), 'Sri Lanka': (5.9, 9.9, 79.6, 81.9), 'United Arab Emirates': (22.6, 26.1, 51.5, 56.4),
    'Zimbabwe': (-22.5, -15.6, 25.2, 33.1), 'Antigua': (16.9, 17.8, -62, -61.6), 'Barbados': (13, 13.4, -59.7, -59.4), 'Dominica': (15.2, 15.7, -61.5, -61.2),
    'Grenada': (11.9, 12.6, -61.9, -61.3), 'Guyana': (1.1, 8.6, -61.5, -56.4), 'Jamaica': (17.7, 18.6, -78.4, -76.1), 'St Kitts': (17, 17.5, -62.9, -62.5),
    'St Lucia': (13.7, 14.2, -61.1, -60.8), 'St Vincent': (12.5, 13.4, -61.5, -61.1), 'Trinidad': (10, 11.4, -62, -60.4)}


class Globe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = json.loads(SOURCE.read_text(encoding='utf-8'))
        cls.grounds = load_grounds()
        cls.out = json.loads(OUT.read_text(encoding='utf-8'))
        cls.col = {c: i for i, c in enumerate(cls.source['match_cols'])}

    def test_every_ground_is_inside_its_country(self):
        for g in self.grounds:
            s, n, w, e = BOUNDS[g['country']]
            self.assertTrue(s <= g['lat'] <= n and w <= g['lon'] <= e, f"{g['id']} at {g['lat']}, {g['lon']} is outside {g['country']}")
        self.assertEqual(len({(g['lat'], g['lon']) for g in self.grounds}), len(self.grounds), 'two grounds share a position')
        self.assertEqual(len({g['id'] for g in self.grounds}), len(self.grounds))

    def test_country_agrees_with_the_source(self):
        where = lookup(self.grounds)
        for m in self.source['matches']:
            country = m[self.col['country']]                 # blank for the Tests that come from Cricsheet
            k = where.get((m[self.col['ground']].split(',')[0].strip(), m[self.col['city']]))
            if country and k is not None:
                c = self.grounds[k]['country']
                self.assertEqual(SIDE.get(c, c) if c != 'United Arab Emirates' else c, country, m)

    def test_ground_totals_add_up_to_the_source(self):
        d, where = self.out, lookup(self.grounds)
        left = sum(u['tests'] for u in d['unplaced'])
        self.assertEqual(len(d['matches']) + left, len(self.source['matches']))
        self.assertEqual((d['meta']['placed'], d['meta']['tests']), (len(d['matches']), len(self.source['matches'])))
        self.assertEqual(len({m[1] for m in d['matches']}), len(d['matches']), 'a Test is counted twice')
        want, placed = Counter(), set()
        for k, m in enumerate(self.source['matches']):
            g = where.get((m[self.col['ground']].split(',')[0].strip(), m[self.col['city']]))
            if g is not None:
                want[g] += 1
                placed.add(k)
        self.assertEqual(Counter(m[2] for m in d['matches']), want)
        for cells, column in ((7, 'runs'), (8, 'outs')):
            at = self.source['bat_cols'].index(column)
            self.assertEqual(sum(m[cells] for m in d['matches']), sum(r[at] for r in self.source['bat'] if r[1] in placed))

    def test_file_is_up_to_date(self):
        self.assertEqual(json.loads(json.dumps(build(self.source, self.grounds))), self.out, 'run scripts/globe.py')

    def test_known_grounds(self):
        d, at = self.out, {g['id']: i for i, g in enumerate(self.out['grounds'])}
        first = {}
        for m in d['matches']:
            first.setdefault(m[2], m[0])
        for ground, day in (('mcg', '1877-03-15'), ('oval', '1880-09-06'), ('lords', '1884-07-21'), ('gymkhana', '1933-12-15'), ('dhaka', '1955-01-01')):
            self.assertEqual(first[at[ground]], day, ground)
        count = Counter(m[2] for m in d['matches'])
        self.assertEqual([count[at[g]] for g in ('lords-durban', 'old-wanderers', 'dhaka', 'ma-aziz', 'waca', 'st-johns')], [4, 22, 17, 8, 44, 22])      # closed grounds: final
        self.assertLessEqual({'chepauk', 'gabba'}, {d['grounds'][m[2]]['id'] for m in d['matches'] if m[5] == -2})
        names = [t['name'] for t in d['teams']]
        self.assertEqual({names[m[6]] if m[6] >= 0 else None for m in d['matches'] if m[2] == at['dhaka'] and m[0] < '1971'}, {'Pakistan'})
        self.assertEqual({m[6] for m in d['matches'] if d['grounds'][m[2]]['country'] == 'United Arab Emirates'}, {-1})

    def test_names_and_results(self):
        where = lookup(self.grounds)
        self.assertNotEqual(where["Lord's", 'London'], where["Lord's", 'Durban'])
        self.assertEqual((host('Bangladesh', 1959), host('Bangladesh', 2001), host('Barbados', 1990), host('United Arab Emirates', 2012)), ('Pakistan', 'Bangladesh', 'West Indies', None))
        self.assertEqual([winner(r, ['India', 'England']) for r in ('Match drawn', 'Match tied', 'England won by 4 wickets', 'India awarded the match')], [-1, -2, 1, 0])
        with redirect_stdout(StringIO()) as said:
            self.assertEqual(winner('no result', ['India', 'England']), -1)
        self.assertTrue(said.getvalue().startswith('note:'))
        fresh = json.loads(json.dumps({k: self.source[k] for k in ('match_cols', 'matches', 'teams', 'players', 'meta', 'bat_cols', 'bowl_cols')}))
        fresh.update(bat=self.source['bat'], bowl=self.source['bowl'])
        fresh['matches'][0][self.col['ground']] = 'A New Ground, Somewhere'
        out = build(fresh, self.grounds)
        self.assertIn(dict(ground='A New Ground, Somewhere', city=fresh['matches'][0][self.col['city']], tests=1), out['unplaced'])
        self.assertEqual(len(out['matches']), len(self.out['matches']) - 1)

    @unittest.skipUnless(shutil.which('node'), 'Node is not installed')
    def test_page_sums_and_scene(self):
        r = subprocess.run([shutil.which('node'), str(Path(__file__).with_name('test_globe.js'))], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
