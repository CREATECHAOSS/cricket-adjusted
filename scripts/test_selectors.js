// Checks for assets/selectors-core.js, on a small file and on the page's own: node scripts/test_selectors.js
'use strict';
const assert = require('assert'), fs = require('fs'), path = require('path'), C = require('../assets/selectors-core.js');
const at = (f) => path.join(__dirname, '../data/selectors', f), read = (f) => JSON.parse(fs.readFileSync(at(f), 'utf8'));

// man, role + 5 x state, projected x 10, made x 10
const file = {men: [['A', 'a'], ['B', 'b'], ['C', 'c'], ['D', 'd']], matches: [['2020-01-01', 'Y', [0, 0, 20, -35, 1, 0, -10, 5, 2, 5, 15, 0, 3, 10, 30, 0]], ['2020-02-01', 'Z', [2, 0, 12, 40, 0, 5, -50, 0, 1, 3, 0, 0]]]};
const m = C.match(file, 0), [s] = C.sides(m);
assert.deepStrictEqual(m.rows[0], {man: 0, role: 0, state: C.PICKED, worth: 2, did: -3.5});
assert.deepStrictEqual([s.picked.map((r) => r.man), s.better.map((r) => r.man), s.unseen.map((r) => r.man)], [[0, 1], [2], [3]], 'above the lowest man picked');
const c = C.career(file, 'c'), t = C.summary(c);
assert.deepStrictEqual(c.map((r) => [r.state, r.over]), [[C.FREE, true], [C.PICKED, false]]);
assert.deepStrictEqual([t.picked, t.did, t.free, t.over, t.unseen], [1, 4, 1, 1, 0]);
assert.match(C.words(t, 'C', 'TEST'), /Picked for 1 Test\. .*\+1\.2 runs.*\+4\.0.*missed 1 Test while.*all of them/);
assert.deepStrictEqual(C.career(file, 'nobody'), []);
assert.deepStrictEqual([C.sign(-0.04), C.sign(-2), C.sign(3, 0), C.day('2024-02-09')], ['0.0', '−2.0', '+3', '9 Feb 2024']);

const page = read('page.json'), players = read('players.json');
for (const f of fs.readdirSync(at('')).filter((x) => /^(TEST|ODI|T20I)-/.test(x))) {
  const d = read(f), last = C.match(d, d.matches.length - 1);
  assert(last.rows.every((r) => d.men[r.man] && C.ROLES[r.role] && r.state <= 3), f);
  for (const side of C.sides(last)) for (const r of side.better) assert(r.worth > Math.min(...side.picked.map((q) => q.worth)), f);
}
const india = read('T20I-India.json'), k = C.summary(C.career(india, page.start.T20I)), row = players.find((p) => p[1] === page.start.T20I)[2].find((w) => w[0] === 'T20I-India');
assert.strictEqual(k.picked, row[1], 'the list and the file agree on his caps');
assert.strictEqual(C.find(players, 'kohli')[0][0], 'V Kohli');
assert(C.find(players, 'sangakk')[0][0] === 'KC Sangakkara' && C.find(players, '  ').length === 0);
// Tournaments: names, choices and links
const cups = {team: 'New Zealand', cups: ['World Cup 2019'], matches: [['2019-01-03', 'Y', []], ['2019-07-09', 'India', [], 0, 'semi-final'], ['2020-01-01', 'Z', []]]};
assert.deepStrictEqual(C.choices(cups, {year: '2019'}), [[0, 'v Y, 3 Jan'], [1, 'v India, 9 Jul (World Cup semi-final)']]);
assert.deepStrictEqual(C.choices(cups, {cup: 'World Cup 2019'}), [[1, 'v India, 9 Jul, semi-final']]);
assert.deepStrictEqual([C.titled(C.match(cups, 1)), C.titled(C.match(cups, 0)), C.matchLink('ODI', cups, 1), C.findMatch(cups, '2020-01-01')], ['World Cup semi-final 2019', '', 'ODI/New-Zealand/2019-07-09', 2]);
const eng = read('ODI-England.json'), wc = C.choices(eng, {cup: 'World Cup 2019'});
assert.strictEqual(wc.length, 11);
assert.deepStrictEqual(wc.slice(-2).map((x) => x[1]), ['v Australia, 11 Jul, semi-final', 'v New Zealand, 14 Jul, final']);
for (const [f, [t, d]] of Object.entries(page.open)) { const x = read(`${f}-${C.slug(t)}.json`); assert.strictEqual(C.match(x, C.findMatch(x, d)).round, 'final', f); }
console.log('ok');
