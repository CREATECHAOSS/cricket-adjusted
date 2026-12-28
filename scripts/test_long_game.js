// The Long Game's sums on the published files: node scripts/test_long_game.js
const assert = require('assert'), fs = require('fs'), path = require('path');
const C = require('../assets/long-game-core.js'), read = (f) => JSON.parse(fs.readFileSync(path.join(__dirname, '../data/long-game', `${f}.json`), 'utf8'));
const D = read('index'), t = D.tests.find((r) => r[1] === '2019-08-22' && r[4] === 'Headingley'), m = C.match(t, read('2019')[t[0]]);

assert.strictEqual(C.title(t), 'Australia v England, Headingley 2019');
assert.strictEqual(C.when(t[1]), '22 August 2019');
assert.deepStrictEqual(m.innings.map((x) => `${x.name} ${C.total(x)}`), ['Australia 179', 'England 67', 'Australia 246', 'England 362/9']);
assert.strictEqual(m.at.length, m.n + 1);
assert.strictEqual(C.position(m, 0), 'Australia 0/0');
assert.match(C.position(m, m.innings[1].from + 5), /^England \d+\/\d, trail by \d+$/);
assert.match(C.position(m, m.innings[2].from), /^Australia 0\/0, lead by 112$/);
assert.strictEqual(C.position(m, m.innings[3].from), 'England 0/0, need 359 to win');
assert.strictEqual(C.position(m, m.n), 'England won by 1 wicket');
assert.deepStrictEqual([m.at[m.n].a, m.at[m.n].d, m.at[m.n].b], [0, 0, 1]);
assert.strictEqual(m.stars[0][0], 'BA Stokes');

// Kolkata 2001 is not on file; a follow-on that is
const all = D.tests.slice(-300).map((r) => C.match(r, read(r[1].slice(0, 4))[r[0]])), again = all.find((x) => x.innings[2] && x.innings[2].again);
assert.match(C.position(again, again.innings[2].from), /following on, trail by \d+$/);

assert.deepStrictEqual([0, .004, .02, .5, .985, .996, 1].map(C.pct), ['0%', '<1%', '2%', '50%', '99%', '>99%', '100%']);
assert.strictEqual(C.search(D.tests, 'headingley 2019')[0][0], t[0]);
assert.strictEqual(C.search(D.tests, '  ').length, 0);
assert.strictEqual(C.search(D.tests, 'zzz').length, 0);
assert.deepStrictEqual([90, 200, 30, 0].map(C.left), ['1 day', '2 days and 20 overs', '30 overs', '0 overs']);

const ask = C.table(read('table')), sum = (o) => o.win + o.draw + o.lose;
for (const p of [[0, 0, 0, 450], [1, -120, 4, 300], [2, 333, 7, 111], [3, -77, 9, 33]]) assert(Math.abs(sum(ask(...p)) - 1) < .01, p);
assert.deepStrictEqual(ask(3, -100, 2, 0), {win: 0, draw: 1, lose: 0});
assert.strictEqual(ask(3, 1, 5, 40).win, 1);
assert(ask(3, -99, 2, 90).win > ask(3, -199, 2, 90).win);
assert(ask(3, -300, 2, 20).draw > .9);
console.log('long game: ok');
