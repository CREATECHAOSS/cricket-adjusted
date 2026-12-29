"""The Race: records everybody knows, the page's words, and the second program where the raw T20Is are on file."""
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
load = lambda n: json.loads((ROOT / f'data/race/{n}.json').read_text(encoding='utf-8'))
sys.path.insert(0, str(ROOT / 'scripts'))
import race  # noqa: E402


class Race(unittest.TestCase):
    def test_history(self):
        D = {n: load(n) for n in ('TEST-bat', 'TEST-bowl', 'ODI-bat', 'ODI-bowl')}
        took = lambda n, k: [(D[n]['men'][ms[0]][0], d) for d, ms, _ in D[n]['leads'][k]]
        for n, k, who, day in (('TEST-bat', 'runs', 'Allan Border', '1993-02-25'), ('TEST-bat', 'runs', 'Brian Lara', '2005-11-25'), ('TEST-bat', 'runs', 'Sachin Tendulkar', '2008-10-17'),
                               ('TEST-bowl', 'wickets', 'Fred Trueman', '1963-03-15'), ('TEST-bowl', 'wickets', 'Muthiah Muralidaran', '2007-12-01'), ('ODI-bat', 'hundreds', 'Virat Kohli', '2023-11-15'),
                               ('ODI-bowl', 'wickets', 'Muthiah Muralidaran', '2009-02-05')):
            self.assertIn((who, race.day(day)), took(n, k))
        for n in D:
            for k, L in D[n]['leads'].items():
                self.assertTrue(all(a[0] < b[0] and a[2] <= b[2] and a[1] != b[1] for a, b in zip(L, L[1:])), (n, k))
        self.assertEqual(sum(next(m for m in D['TEST-bat']['men'] if m[0] == 'Donald Bradman')[4][1::2]), 6996)
        self.assertEqual(sum(next(m for m in D['TEST-bowl']['men'] if m[0] == 'Shane Warne')[4][1::2]), 708)

    def test_t20is(self):
        for n in ('T20I-bat', 'T20I-bowl'):
            d = load(n)
            self.assertEqual(d['leads'], {})                                                                   # Afghanistan's are missing: nobody may be said to have led
            self.assertNotIn(race.SHORT, {m[2] for m in d['men']})

    def test_page(self):
        r = subprocess.run(['node', '-e', """
const A = require('./assets/race.js'), assert = require('assert'), P = require('./data/race/page.json'), F = {};
const L = [[1, 10], [3, 20], [5, 40]], M = [[2, 15], [4, 30], [5, 35]];
assert.deepStrictEqual(A.passes([L, M]), [[3, [0], [1], 20], [4, [1], [0], 30], [5, [0], [1], 40]]);
assert.strictEqual(A.passes([[[1, 5], [2, 9]], [[1, 5], [3, 9]]]).length, 0);
assert.strictEqual(A.total(L, 0), null); assert.strictEqual(A.total(L, 4), 20);
assert.strictEqual(A.span(366), '1 year'); assert.strictEqual(A.date(68607), '3 November 2007');
for (const [l] of A.LISTS) {
  const D = F[l] = A.open(JSON.parse(JSON.stringify(require(`./data/race/${A.file(l)}.json`))));
  assert.strictEqual(new Set(D.all.map((m) => m.key)).size, D.all.length, l);
  assert.strictEqual(new Set(D.all.map((m) => m.name)).size, D.all.length, l);
}
for (const [l, keys, n, names] of [...P.races, ...P.fights]) assert.deepStrictEqual(keys.map((k) => F[l].all.find((m) => m.key === k).name), names);
for (const [l, keys, n] of P.races) assert.strictEqual(A.passes(keys.map((k) => A.line(F[l].all.find((m) => m.key === k), l, 'date'))).length, n);
console.log('ok');"""], capture_output=True, text=True, encoding='utf-8', cwd=ROOT)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr[-900:])

    def test_second_program(self):
        from every_ball import root
        if not (root() / 't20s_json.zip').exists() or os.environ.get('GITHUB_EVENT_NAME') == 'pull_request':
            return                                                                                              # the weekly refresh always runs it
        r = subprocess.run([sys.executable, str(ROOT / 'scripts/race_check.py')], capture_output=True, text=True, encoding='utf-8', env={**os.environ, 'PYTHONUTF8': '1'})
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr[-500:])


if __name__ == '__main__':
    unittest.main()
