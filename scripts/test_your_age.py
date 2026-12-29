"""At Your Age: the page keeps a birthday to itself, its words hold together at every age, and the second program agrees where the tables are."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent.parent
D = json.loads((ROOT / 'data/your-age/men.json').read_text(encoding='utf-8'))
JS = (ROOT / 'assets/your-age.js').read_text(encoding='utf-8')


class YourAge(unittest.TestCase):
    def test_private(self):
        for w in ('localStorage', 'sessionStorage', 'cookie', 'indexedDB', 'location.hash', 'replaceState', 'pushState', 'sendBeacon', 'XMLHttpRequest', 'location.href'):
            self.assertNotIn(w, JS)
        self.assertEqual(sorted(re.findall(r'fetch\(([^)]*)\)', JS)), ['root.YOURAGE.greats', 'root.YOURAGE.men'])         # two fixed files, the same for everybody
        page = (ROOT / 'your-age/index.html').read_text(encoding='utf-8')
        self.assertRegex(page, r'<input type="date" id="ya-dob"(?![^>]*\bname=)')                                         # with no name a form can't send it
        self.assertNotIn('{{YA_', page)

    def test_data(self):
        n = len(D['names'])
        self.assertTrue(all(len(D[k]) == n for k in ('born', 'first', 'last', 'n', 'team')))
        for a, z in zip(D['first'], D['last']):
            self.assertTrue(14 * 365 < a <= z < 53 * 366)                                                                 # a wrong birth date would show here first
        for name in ('Hasan Raza', 'Shahid Afridi'):
            self.assertIn(D['names'].index(name), D['doubted'])

    def test_every_age(self):
        r = subprocess.run(['node', '-e', """
const A = require('./assets/your-age.js'), D = require('./data/your-age/men.json'), L = require('./data/your-age/greats.json'), assert = require('assert');
const now = A.day('2026-12-29'), D0 = (y, m, d) => A.day(`${y}-${m}-${d}`);
assert.deepStrictEqual(A.parts(D0(2000, '02', 29), D0(2023, '03', '01') - D0(2000, '02', 29)), [23, 0]);
assert.strictEqual(A.old(D0(1990, '05', '01'), D0(2020, '05', '02') - D0(1990, '05', '01')), '30 years and 1 day');
assert.strictEqual(A.older([10, 5, 5], 15), 1);
for (let age = 0; age < 43000; age += age < 21000 ? 97 : 1500) {
  const G = A.groups(D, age), a = G.before.length, w = A.week(D, age);
  assert.strictEqual(Object.values(G).reduce((s, x) => s + x.length, 0), D.names.length);
  assert(w.rows.length); assert(A.nearest(D, age).length === 3);
  for (const i of A.lately(D, age, G)) assert(!D.quiet.includes(i));
  const words = [A.lead(D, age, G), A.time(D, a), A.share(D, a), ...w.rows.map(A.feat), ...A.nearest(D, age).map(A.deed), ...L.map((g) => A.done(D, g, age))];
  for (const t of words) assert(t && !/undefined|NaN|null|\\b1 (years|days|runs|wickets|matches)\\b/.test(t), t);
  assert(!/[0-9]{2}/.test(A.share(D, a).replace('in 10', '')), A.share(D, a));
}
console.log('ok');"""], capture_output=True, text=True, encoding='utf-8', cwd=ROOT)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, 'ok'), r.stderr[-900:])

    def test_second_program(self):
        if not (ROOT / '.refresh/wins/T20_match.parquet').exists() or os.environ.get('GITHUB_EVENT_NAME') == 'pull_request':
            return                                                                         # it needs Match Winners' tables; the weekly refresh always runs it
        r = subprocess.run([sys.executable, str(ROOT / 'scripts/your_age_check.py')], capture_output=True, text=True, encoding='utf-8', env={**os.environ, 'PYTHONUTF8': '1'})
        self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr[-500:])


if __name__ == '__main__':
    unittest.main()
