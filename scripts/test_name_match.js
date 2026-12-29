// Name That Match's rules, its days, and every line in words. Run: node scripts/test_name_match.js
const A = require('assert'), fs = require('fs'), path = require('path'), C = require('../assets/name-match-core.js');
const read = (f) => JSON.parse(fs.readFileSync(path.join(__dirname, '../data', f), 'utf8')), w = C.open(read('name-match/matches.json')), files = {};
A.equal(new Set(w.order).size, w.order.length);
A.deepEqual([...w.order].sort(), Object.keys(w.matches).sort());
for (const id of w.order) {
  const m = w.matches[id], f = C.file(w, id), rec = (files[f] = files[f] || read(`greatest-matches/${f}.json`))[id.split('-')[1]];
  A.ok(rec, `no line for ${id}`);
  const P = C.line(rec, m.g === 'TEST', m.won), t = C.words(P);
  A.equal(P.length, rec.n.reduce((a, b) => a + b, 0) + 1);
  P.forEach((p) => A.ok(p.a >= 0 && p.b >= 0 && p.a + p.b <= 100.01));
  A.ok(t.length < 1000 && !/NaN|undefined/.test(t), t);
  m.sides.concat(m.event ? ['Cup'] : []).forEach((s) => A.ok(!t.includes(s), t));               // the words give nothing away
  A.doesNotMatch(t, /(19|20)\d\d|over|innings/);
  A.match(t, m.won === 0 ? /batting first wins/ : m.won === 1 ? /batting second wins/ : /Neither/);
  A.equal(m.clues.length, C.GUESSES - 1);
  const y = +m.date.slice(0, 4), [a, b] = w.of(id);
  A.ok(C.guess(w, id, [b, a], y).exact && C.guess(w, id, [a, b], y + 1).done && !C.guess(w, id, [a, b], y - 2).done);
  A.ok([...w.lands, ...w.clubs].includes(a) && y >= w.years[0] && y <= w.years[1]);
}
A.deepEqual(C.turns([50, 80, 30, 90, 10], 15), [0, 1, 2, 3, 4]);
A.deepEqual(C.turns([50, 55, 60, 70], 15), [0, 3]);
const id = 'ODI-1144530';                                              // the final of 2019
const r = C.guess(w, id, ['England', 'India'], 2015);
A.ok(!r.done); A.equal(C.told(w, r), 'England played, but not against them. It was later.');
A.equal(C.told(w, C.guess(w, id, ['Pakistan', 'India'], 2019)), 'Neither of them played. The year is right.');
A.equal(C.told(w, C.guess(w, id, ['New Zealand', 'England'], 2021)), 'You have both sides. It was earlier.');
for (let no = 1; no < 500; no += 7) for (let i = 0; i < 5; i++) { const x = C.any(w, no, Math.random, [w.order[0]]); for (let k = 0; k <= C.AHEAD; k++) A.notEqual(x, C.ofDay(w, no + k)); }
A.equal(C.ofDay(w, w.order.length + 1), w.order[0]);
A.equal(C.share(4, 2, true, 'u'), 'Name That Match 4: 2 of 5\n🟥🟩⬜⬜⬜\nu');
A.equal(C.share(4, 5, false, 'u'), 'Name That Match 4: not this time\n🟥🟥🟥🟥🟥\nu');
A.deepEqual(C.tally(C.tally({}, 3, true, 1), 4, false, 5), {played: 2, won: 1, first: 1, days: 2, most: 2, last: 4});
console.log('the lines hold');
