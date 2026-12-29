// The Grid's rules and every day it holds. Run: node scripts/test_grid.js
const A = require('assert'), fs = require('fs'), path = require('path'), C = require('../assets/grid-core.js');
const read = (f) => JSON.parse(fs.readFileSync(path.join(__dirname, '../data', f), 'utf8'));
const w = C.open(read('grid/men.json')), days = read('grid/days.json'), who = (q) => { const p = C.search(w, q)[0]; return p == null ? null : w.names[p]; };

// spelling
for (const [typed, name] of Object.entries({'sachin tendulker': 'Sachin Tendulkar', 'sr tendulkar': 'Sachin Tendulkar', kholi: 'Virat Kohli', 'mahendra singh dhoni': 'MS Dhoni', muralitharan: 'Muthiah Muralidaran', 'mohammed yusuf': 'Mohammad Yousuf',
  'yousuf youhana': 'Mohammad Yousuf', 'don bradman': 'Donald Bradman', 'ab de viliers': 'AB de Villiers', 'jaques kallis': 'Jacques Kallis', shewag: 'Virender Sehwag', 'Bill OReilly': "Bill O'Reilly", 'steven smith': 'Steven Smith', 'steve smith': 'Steve Smith', 'chris gale': 'Chris Gayle'})) A.equal(who(typed), name, typed);
A.deepEqual(C.search(w, 'zzzzqqq'), []);
A.deepEqual(C.search(w, 'a'), []);
A.equal(C.slips('kholi', 'kohli', 2), 1);
w.names.forEach((n, p) => p % 9 || A.ok(C.search(w, n, 60).includes(p), n));
// men of one name can be told apart
const seen = new Set();
w.names.forEach((n, p) => { const k = `${n}, ${C.about(w, p)}`; A.ok(!seen.has(k), k); seen.add(k); A.ok(!w.twin[p] || /[A-Za-z]/.test(C.about(w, p)), k); });
A.equal(new Set(w.names.map((_, p) => C.id(w, p))).size, w.men);

// things everybody knows
const is = (name, yes, no = []) => { const p = w.names.indexOf(name); A.ok(p >= 0, name); yes.forEach((k) => A.ok(C.has(w, w.at[k], p), `${name} ${k}`)); no.forEach((k) => A.ok(!C.has(w, w.at[k], p), `${name} not ${k}`)); };
is('Sachin Tendulkar', ['India', 'at Mumbai Indians', 't100', 'o100', 't10000', 't100m', 'cupwon', 'i100', 'o5w'], ['iwon', 't5w', 'at Chennai Super Kings', 't20cup']);
is('Donald Bradman', ['Australia', 't100', 't200', 'b1970'], ['o100', 't5w', 't100m', 'd1970', 'tdebut']);
is('Eoin Morgan', ['England', 'Ireland', 'cupwon', 'at Kolkata Knight Riders'], ['India']);
is('Garry Sobers', ['West Indies', 't100', 't5w', 'tboth', 't200w'], ['t10w', 'cup']);
is('Muthiah Muralidaran', ['t10w', 't300w', 'cupwon', 'at Chennai Super Kings', 'at Royal Challengers'], ['t100']);
is('Joe Root', ['t10000', 'cupwon', 'at Rajasthan Royals'], ['Australia']);
is('Virat Kohli', ['at Royal Challengers', 'iwon', 't20cup', 'cupwon'], ['i3t', 'at Mumbai Indians']);

// each day: fair, and not the one before
A.ok(days.grids.length >= 60);
for (let n = 1; n <= days.grids.length; n++) {
  const g = C.ofDay(days, n), nine = C.nine(w, g);
  A.equal(new Set(g).size, 6, n);
  A.ok(C.sound(w, g), `day ${n}`);
  A.equal(new Set(nine).size, 9);
  C.cells(w, g).forEach(([a, b], i) => { A.ok(C.has(w, a, nine[i]) && C.has(w, b, nine[i]) && w.known[nine[i]]); A.ok(C.fits(w, a, b).length >= C.FEWEST); });
}
A.equal(new Set(days.grids.map((g) => [...g].sort((a, b) => a - b).join())).size, days.grids.length);
A.equal(days.quiet.length, days.grids.length);
days.quiet.slice(0, 40).forEach((x, i) => A.equal(w.names.filter((_, p) => C.mark(w, p, i + 1) === x).length, 1));              // exactly one man is left out
const rand = C.dice('test');
for (let i = 0; i < 40; i++) A.ok(C.sound(w, C.draw(w, rand)));
A.equal(C.dice('x')(), C.dice('x')());

// a game played through
const g = C.ofDay(days, 1), nine = C.nine(w, g), G = {grid: g, got: Array(9).fill(null), left: C.GUESSES}, cell = C.cells(w, g);
const wrong = w.names.findIndex((_, p) => !C.has(w, cell[0][0], p));
A.equal(C.guess(w, G, 0, nine[0]), 'yes'); A.equal(G.left, 8);
A.equal(C.guess(w, G, 0, nine[1]), 'shut'); A.equal(C.guess(w, G, 1, nine[0]), 'used'); A.equal(G.left, 8);
const bad = w.names.findIndex((_, p) => p !== nine[0] && !C.has(w, cell[1][0], p));
A.equal(C.guess(w, G, 1, bad), 'no'); A.equal(G.left, 7);
for (let i = 1; i < 8; i++) A.equal(C.guess(w, G, i, nine[i]), 'yes');
A.ok(C.over(G)); A.equal(C.guess(w, G, 8, nine[8]), 'shut'); A.equal(C.total(w, G).right, 8);
A.ok(wrong >= 0);
// Afghanistan's men since 2024: what they may have done in a match we lack costs nothing, and anything else does
const rk = w.names.indexOf('Rashid Khan'), odd = {grid: ['o200w', 'India', 't5w', 'at Gujarat Titans', 'i100w', 't10000'], got: Array(9).fill(null), left: 9};
A.equal(C.guess(w, odd, 0, rk), 'unsure'); A.equal(odd.left, 9); A.equal(odd.got[0], null);
A.equal(C.guess(w, odd, 6, rk), 'yes'); A.equal(C.guess(w, {...odd, got: Array(9).fill(null)}, 3, rk), 'no');
A.equal(C.share(w, G, 1, 'u').split('\n').slice(1).join(''), '🟩🟩🟩🟩🟩🟩🟩🟩⬜u');
const all = C.fits(w, ...cell[0]);
A.equal(C.rare(w, ...cell[0], all[0]).score, 0);
A.equal(C.rare(w, ...cell[0], all[all.length - 1]).less, 0);
const x = C.others(w, ...cell[0], (p) => p === all[0]);
A.ok(!x.top.includes(all[0]) && x.top.length === 3 && x.least !== all[0]);
A.deepEqual(C.tally(C.tally({}, 1, 9), 2, 5), {played: 2, days: 2, most: 2, full: 1, last: 2});
A.equal(C.dayNo('2026-12-30', '2026-12-31'), 2);
console.log('the grid holds');
