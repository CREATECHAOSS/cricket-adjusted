// Checks for assets/captains-core.js, on a small file and on the page's own: node scripts/test_captains.js
'use strict';
const assert = require('assert'), fs = require('fs'), path = require('path'), C = require('../assets/captains-core.js');
const base = {id: '1', date: '2020-01-05', side: 'A', other: 'B', ground: 'G', captain: 'Joe Bloggs', score: 200, down: 4, lead: 300, over: 280, left: 90, close: [50, 40], wait: [50, 44], hours: 12, early: 0, late: 0, low: 0, high: 0, saved: 3, like: 20, won: 100, before: [[4, 280, 4, 48, 42]], after: [[50, 40], [49, 42]]};
const file = (...rows) => { const keys = Object.keys(base); return {keys, rows: rows.map((r) => keys.map((k) => ({...base, ...r})[k])), least: 10, wait: [1, 2], ask: [5], ahead: 12, last: '2020-01-05', game: [['1', 0, 300, 4, 90, [[50, 40], [60, 10]]]]}; };
const D = C.read(file({}, {id: '2', early: 6, low: 3, high: 9}, {id: '3', late: 4, low: 2, high: 5}, {id: '4', early: 9, low: 5, like: 3}, {id: '5', early: 5, low: 0, high: 8}));
assert.deepStrictEqual(D.rows.map((r) => r.kind), ['right', 'soon', 'late', 'unknown', 'right'], 'no blame where one version of the odds finds no cost');
assert.deepStrictEqual(C.LISTS.cost(D.rows).map((r) => r.id), ['2', '3']);
assert.deepStrictEqual(C.LISTS.best(D.rows).map((r) => r.id), ['1']);
assert.match(C.verdict(D.rows[1]), /^Too soon.*12 more overs.*6 points more.*between 3 and 9/);
assert.match(C.verdict(D.rows[3]), /^Fewer than ten/);
assert.deepStrictEqual(C.curve(D.rows[0], D.wait).map((p) => [p.x, p.v]), [[-4, 69], [0, 70], [1, 70], [2, 70]]);
assert.deepStrictEqual(C.marked(D.game[0], 1), {v: [70, 65], best: 0, off: 5});
assert.deepStrictEqual([C.pts(1), C.pts(.04), C.pts(12.4), C.when('2020-01-05'), C.search(D.rows, 'bloggs 2020').length, C.search(D.rows, ' ').length], ['1 point', '0 points', '12 points', '5 Jan 2020', 5, 0]);

const page = JSON.parse(fs.readFileSync(path.join(__dirname, '../data/captains-call/calls.json'), 'utf8')), P = C.read(page);
assert(P.rows.length > 250 && P.game.length > 20);
for (const r of P.rows) {
  assert(r.low <= r.cost + .11 && r.cost <= r.high + .11, r.id);
  assert.strictEqual(r.after.length, page.wait.length, r.id);
  assert(C.curve(r, page.wait).every((p) => p.w >= 0 && p.d >= 0 && p.w + p.d <= 100.2), r.id);
  assert(!/undefined|NaN|null/.test(C.verdict(r) + C.result(r)), r.id);
}
for (const g of P.game) { assert(g.m && g.odds.length === page.ask.length + 1); const v = g.odds.map(C.points); assert(Math.max(...v) - Math.min(...v) >= 3.8, g.m.id); }
assert(C.LISTS.cost(P.rows).length >= 10 && C.LISTS.best(P.rows).length >= 10);
assert(!P.rows.some((r) => r.date === '2020-12-17' && r.side === 'India'), '36 all out was no declaration');
console.log('ok');
