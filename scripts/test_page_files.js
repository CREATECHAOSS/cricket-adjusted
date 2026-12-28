// Every table the pages download (data/page/) must unpack to exactly the rows of the file it was made from. Run by test_page_files.py.
const assert = require('assert'), fs = require('fs'), path = require('path');
const read = (f) => JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', f + '.json'), 'utf8'));
const unpack = require('../assets/unpack.js'), W = require('../assets/wins-core.js');
const same = (a, b, what) => assert(JSON.stringify(a) === JSON.stringify(b), what);
for (const [name, source] of Object.entries(JSON.parse(process.argv[2]))) {
  const got = unpack(read(`page/${name}`)), want = read(source);
  assert.deepStrictEqual(Object.keys(got), Object.keys(want), name);
  for (const k of Object.keys(want)) same(got[k], want[k], `${name}: ${k}`);
}
const a = W.addYears(W.load(read('wins/players')), read('wins/years')), b = W.addYears(W.load(unpack(read('page/wins_players'))), unpack(read('page/wins_years')));
same(a.men, b.men, 'wins: men'); same(a.years, b.years, 'wins: years');
const C = require('../assets/mystery-core.js'), answers = read('mystery/answers'), men = (f) => C.Mystery(f, answers).players;
assert(men(read('timeless/players')).length > 3000);
same(men(read('timeless/players')), men(unpack(read('page/mystery'))), 'mystery');
console.log('all the same');
