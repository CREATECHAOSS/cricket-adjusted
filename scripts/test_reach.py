"""Within Reach: career totals everybody knows, words that hold together, and the second program where the raw files are."""
import csv
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest
import zipfile

ROOT = Path(__file__).resolve().parent.parent
P = json.loads((ROOT / 'data/reach/page.json').read_text(encoding='utf-8'))


class Reach(unittest.TestCase):
    def test_known_totals(self):
        """Matches and catches have one source here, so hold it against finished careers."""
        with zipfile.ZipFile(ROOT / 'data/baselines/wins_field.zip') as z:
            rows = list(csv.DictReader(io.TextIOWrapper(z.open('wins_field.csv'), encoding='utf-8')))
        with zipfile.ZipFile(ROOT / 'data/baselines/kaggle_tests.zip') as z:
            who = {r['player_name']: r['player_id'] for r in csv.DictReader(io.TextIOWrapper(z.open('players_info.csv'), encoding='utf-8'))}
        for name, fmt, matches, catches in (('Mark Boucher', 't', 147, 532), ('Rahul Dravid', 't', 164, 210), ('Adam Gilchrist', 't', 96, 379), ('Mahela Jayawardene', 'o', 448, 218), ('Kumar Sangakkara', 'o', 404, 402)):
            r = [x for x in rows if x['fmt'] == fmt and x['player'] == who[name]]
            self.assertEqual((len(r), sum(int(float(x['ct'] or 0)) for x in r)), (matches, catches), name)

    def test_rows(self):
        for n, slug, side, f, k, now, (got, of), miss, last, quiet, goals in P['men']:
            self.assertNotEqual(side, 'Afghanistan')
            self.assertTrue(f != 'T20I' or not miss and all(g[0] == 'round' for g in goals), n)
            for g in goals:
                self.assertTrue(now < g[1] and (g[1] - now) * of <= P['far'] * got and (g[1] - now) * of > miss * got, (n, g))
        self.assertTrue(all(r[0] <= P['last'] for r in P['done']))

    def test_words(self):
        r = subprocess.run(['node', '-e', """
const A = require('./assets/reach.js'), assert = require('assert'), P = require('./data/reach/page.json');
const R = (f, k, now, got, of, miss, goals) => A.row(['X', 'x', 'England', f, k, now, [got, of], miss, '2026-12-01', 0, goals]);
let r = R('TEST', 'runs', 985, 985, 18, 0, [['round', 1000]]);
assert.strictEqual(A.goal(r, r.goals[0]), '15 runs short of 1,000 Test runs');
assert.strictEqual(A.pace(r, r.goals[0]), 'He has 985. At his usual rate (55 a match in his last 18) that’s one more Test.'.replace('55 a', '55 runs a'));
r = R('ODI', 'matches', 99, 20, 20, 1, [['round', 100], ['place', 121, 1, ['A', 'B']]]);
assert.strictEqual(A.goal(r, r.goals[0]), '1 ODI short of 100 ODIs');
assert.strictEqual(A.goal(r, r.goals[1]), '22 ODIs from the world record for most ODIs, held by A and B');
assert.strictEqual(A.pace(r, r.goals[0]), 'He has at least 99.');
r = R('TEST', 'hundreds', 33, 8, 20, 0, [['place', 35, 8, ['A']]]);
assert.strictEqual(A.goal(r, r.goals[0]), '2 hundreds from passing A and going 8th in the world for Test hundreds');
assert.strictEqual(A.pace(r, r.goals[0]), 'He has 33. At his usual rate (8 hundreds in his last 20 Tests) that’s about 5 Tests.');
assert.deepStrictEqual([1, 2, 3, 4, 11, 12, 13, 21, 22, 112].map(A.nth), ['1st', '2nd', '3rd', '4th', '11th', '12th', '13th', '21st', '22nd', '112th']);
for (const m of P.men) { const q = A.row(m); for (const g of q.goals) { const t = A.goal(q, g) + '. ' + A.pace(q, g); assert(!/undefined|NaN|null|(?<![0-9.,])1 (runs|hundreds|wickets|catches|Tests|ODIs|T20Is)\\b/.test(t), t); assert(A.far(q, g) >= 1 && A.far(q, g) <= P.far, t); } }
for (const d of P.done) assert(!/undefined|NaN|null/.test(A.happened(d).say));
console.log('ok');"""], capture_output=True, text=True, encoding='utf-8', cwd=ROOT)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr[-900:])

    def test_second_program(self):
        sys.path.insert(0, str(ROOT / 'scripts'))
        from every_ball import root
        if not all((root() / f).exists() for f in ('tests_json.zip', 'odis_json.zip', 't20s_json.zip')) or os.environ.get('GITHUB_EVENT_NAME') == 'pull_request':
            return                                                                                              # the weekly refresh always runs it
        r = subprocess.run([sys.executable, str(ROOT / 'scripts/reach_check.py')], capture_output=True, text=True, encoding='utf-8', env={**os.environ, 'PYTHONUTF8': '1'})
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr[-500:])


if __name__ == '__main__':
    unittest.main()
