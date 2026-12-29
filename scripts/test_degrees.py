"""Six Degrees of Bradman: the packing, the rules that keep one entry per man, the puzzle's days, and the words on the page. Run: python scripts/test_degrees.py"""
import datetime
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import degrees  # noqa: E402
import degrees_check  # noqa: E402
import degrees_data  # noqa: E402
import degrees_words  # noqa: E402

DATA = degrees.OUT
PAGE = json.loads((DATA / 'page.json').read_text(encoding='utf-8'))
CHECK = json.loads((DATA / 'check.json').read_text(encoding='utf-8'))
DAYS = json.loads((DATA / 'days.json').read_text(encoding='utf-8'))
node = unittest.skipUnless(shutil.which('node'), 'Node.js is not installed')


def small():
    """Three sides and a man who changes country; more than 300 men in one of them, so long places are used."""
    team = lambda c, a, n=11: [f'{c}{i}' for i in range(a, a + n)]
    rows = [['TEST', 'k:1', '1900-01-01', 1, "Lord's, London", 'A', 'B', team('a', 0), team('b', 0)]]
    rows += [['ODI', f'c:{i}', f'19{10 + i}-05-05', 2, 'Oval', 'A', 'B', team('a', 11 * i, 12), team('b', i)] for i in range(1, 30)]
    rows += [['T20I', 'c:99', '2000-02-02', 3, 'Oval', 'C', 'A', team('c', 0, 10) + ['b3'], team('a', 0, 9) + ['a200', 'a330']]]
    return rows


class Tests(unittest.TestCase):
    @node
    def test_packing_loses_nothing(self):
        rows = small()
        order = degrees.men_in_order(rows)
        raw = degrees.pack(rows, {p: p.upper() for p in order}, {'a0': 'a0', 'b3': 'b3-two'}, [('a0', 'b3')], '2026-12-30')
        js = """const C=require(process.argv[1]);const w=C.read(new Uint8Array(require('fs').readFileSync(0)));
        console.log(JSON.stringify({page:w.page.slice(0,2),puzzles:w.puzzles,rows:w.list.map((m,i)=>[w.formats[m.format],new Date(m.day).toISOString().slice(0,10),w.grounds[m.ground],...m.sides.map(s=>w.sides[s]),
        ...[0,1].map(j=>[...w.who.subarray(w.team[2*i+j],w.team[2*i+j+1])].map(p=>w.names[p].toLowerCase()).sort())])}))"""
        got = json.loads(subprocess.run(['node', '-e', js, str(degrees.ROOT / 'assets/degrees-core.js')], input=raw, capture_output=True, check=True).stdout)
        self.assertEqual(got['rows'], [[r[0], r[2], degrees.ground(r[4]), r[5], r[6], sorted(r[7]), sorted(r[8])] for r in rows])
        self.assertEqual(got['page'][0], 1)
        self.assertEqual(got['puzzles'], [[order.index('a0'), order.index('b3')]])

    def test_small_enough(self):
        self.assertLess((DATA / 'web.bin').stat().st_size, 300_000)

    def test_two_men_under_one_number(self):
        two = degrees_data.two_men
        self.assertTrue(two([['Italy', '2019-05-25', '2019-06-20'], ['Singapore', '2019-07-22', '2020-03-04']]))          # two associates within months
        self.assertTrue(two([['Guernsey', '2015-01-01', '2015-01-01'], ['England', '2019-01-01', '2019-01-01'], ['Guernsey', '2023-01-01', '2023-01-01']]))          # and back again
        self.assertFalse(two([['Ireland', '2009-04-01', '2009-04-01'], ['England', '2009-05-24', '2022-06-19']]))          # Eoin Morgan: to a full member it can be quick
        self.assertFalse(two([['New Zealand', '2012-10-21', '2018-11-05'], ['United States of America', '2024-04-07', '2024-06-23']]))

    def test_second_program(self):
        """The distances worked out another way, on a web small enough to do by hand."""
        rows = [['ODI', 'x', '2000-01-01', 1, '', 'A', 'B', ['1', '2'], ['3', '4']], ['ODI', 'y', '2000-01-02', 2, '', 'A', 'C', ['2', '5'], ['6']]]
        order = {str(i): i - 1 for i in range(1, 7)}
        total, most, reached = degrees_check.distances(rows, order, False)
        self.assertEqual([list(map(int, x)) for x in (total, most, reached)], [[3, 2, 1, 1, 3, 0], [2, 1, 1, 1, 2, 0], [3, 3, 2, 2, 3, 1]])
        total, most, _ = degrees_check.distances(rows, order, True)
        self.assertEqual((int(total[0]), int(most[0]), int(most[1])), (7, 2, 1))
        self.assertEqual((CHECK['mates'], CHECK['opp'], CHECK['bare'], CHECK['missing'], CHECK['men']), (0, 0, 0, [], PAGE['men']))
        self.assertGreater(CHECK['links'], 1000)

    def test_days(self):
        pairs = [tuple(p) for p in DAYS['pairs']]
        self.assertGreaterEqual(len(pairs), 60)
        self.assertTrue(all(a != b for a, b in pairs))
        for i in range(60, len(pairs)):
            self.assertFalse(set(pairs[i]) & {p for x in pairs[i - 60:i] for p in x}, i)

    def test_figures_hold_together(self):
        for x in (PAGE['mates'], PAGE['opp']):
            self.assertEqual(sum(x['round']), x['men'])
            self.assertGreaterEqual(sum(x['spread']), x['men'] * (x['men'] - 1) / 2)          # the islands' own pairs on top
            self.assertEqual(len(x['longest']['links']), len(x['spread']))
            self.assertEqual(x['spread'][-1], x['pairs'])
            self.assertEqual([m['v'] for m in x['top']], sorted(m['v'] for m in x['top']))
        self.assertEqual(sum(c[1] for c in PAGE['cover']), PAGE['matches'])
        for _, held, played, missing, _ in PAGE['cover']:
            self.assertEqual(played - held, missing)
            self.assertGreaterEqual(missing, 0)
        for o in PAGE['oldest']:
            self.assertGreaterEqual(datetime.date.fromisoformat(PAGE['to']).year - int(o['y'][-4:]), 0)

    def test_words(self):
        w = degrees_words.words()
        for v in w.values():
            self.assertNotIn('None', v)
        self.assertIn(PAGE['mates']['top'][0]['n'], w['FINDINGS'])
        self.assertIn('Donald Bradman', w['FIRST'])

    @node
    def test_rules(self):
        r = subprocess.run(['node', str(degrees.ROOT / 'scripts/test_degrees.js')], capture_output=True, text=True, encoding='utf-8')
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == '__main__':
    unittest.main()
