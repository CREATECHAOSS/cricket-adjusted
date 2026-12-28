// The rows the pages unpack are the rows the scripts read. Run by test_packed.py, which passes a file that packed.py has unpacked.
const assert = require('assert'), fs = require('fs'), path = require('path');
const read = (f) => JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', f), 'utf8')), want = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const unpack = require('../assets/unpack.js'), W = require('../assets/wins-core.js');
const same = (a, b, what) => assert(JSON.stringify(a) === JSON.stringify(b), what);
const plain = JSON.stringify([{a: [[1, 2]]}, [1]]);
same(JSON.parse(plain).map(unpack), JSON.parse(plain), 'other files come back as they are');
for (const f of Object.keys(want).filter((k) => !k.startsWith('wins'))) for (const k of Object.keys(want[f])) same(unpack(read(f))[k], want[f][k], `${f}: ${k}`);
const g = W.addYears(W.load(unpack(read('wins/players.json'))), unpack(read('wins/years.json'))), h = W.addYears(W.load(want['wins/players.json']), want['wins/years.json']);
same(g.men, h.men, 'wins: men'); same(g.years, h.years, 'wins: years');
const C = require('../assets/mystery-core.js'), answers = read('mystery/answers.json'), men = (f) => C.Mystery(read(f), answers).players;
assert(men('timeless/players.json').length > 3000);
same(men('timeless/players.json'), men('page/mystery.json'), 'mystery');
