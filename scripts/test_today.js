// On This Day's dates and words: node scripts/test_today.js
'use strict';
const assert = require('assert'), fs = require('fs'), path = require('path');
const T = require('../assets/today.js'), read = (f) => JSON.parse(fs.readFileSync(path.join(__dirname, '../data/today', `${f}.json`), 'utf8'));
let at = [1, 1], n = 0;
do { assert(at[1] <= T.long(at[0])); at = T.step(...at, 1); n++; } while (at[0] !== 1 || at[1] !== 1);
assert.strictEqual(n, 366);
assert.deepStrictEqual([T.step(2, 28, 1), T.step(3, 1, -1), T.step(1, 1, -1), T.step(12, 31, 1)], [[2, 29], [2, 29], [12, 31], [1, 1]]);
assert.deepStrictEqual(T.birthday('2000-02-29', '2026-12-29'), [2000, 2, 29]);
for (const bad of ['', '2001-02-29', '2027-01-01', '1850-01-01', '1990-13-01', 'x']) assert.strictEqual(T.birthday(bad, '2026-12-29'), null, bad);
const feb = read('all-02'), jul = read('all-07');
assert(T.born(feb, 2024, 2, 29).on.some((r) => T.line(r) === 'Australia v New Zealand'));
const none = T.born(jul, 1956, 7, 28);
assert(!none.on.length && none.before.day === 26 && none.before.row[4] === 'England won by an innings and 170 runs');
for (let y = 1877; y < 2027; y++) for (let d = 1; d < 30; d++) for (const r of T.born(feb, y, 2, d).on) assert.strictEqual(r[0], y);
for (let m = 1; m <= 12; m++) { const D = read(T.two(m)); for (let d = 1; d <= T.long(m); d++) assert(!/undefined|NaN/.test(T.thin(D.n[T.two(d)]))); }
assert(T.thin([1, 1990]).startsWith('1 match in'));
const src = fs.readFileSync(path.join(__dirname, '../assets/today.js'), 'utf8');
assert(!/localStorage|sessionStorage|pushState|replaceState|location|cookie|sendBeacon/.test(src), 'a birthday must not be saved, or put in the address');
console.log('today.js: all right');
