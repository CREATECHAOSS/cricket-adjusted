// The batting order's sum against the same innings played out ball by ball, on made-up tables. Run by test_order.py.
const assert = require('assert'), C = require('./order_core.js'), fill = (n, f) => Array.from({length: n}, (_, i) => f(i)), zero = fill(7, () => 0);
const T = {T: fill(20, (o) => fill(10, (w) => [.38, .38, .06, .005, .1 + o * .003, .03 + o * .004, .04 + .003 * w].map(Math.log))), S: fill(4, (q) => fill(3, () => [0, 0, 0, 0, .1 * q, .15 * q, -.05 * q])), wide: [.03, .03, .05], wideRuns: 1.2, bye: .02, runOut: fill(6, (i) => .003 + .002 * i), width: [5, 10, 15, 0]};
const man = (hit, out) => fill(3, () => [0, 0, 0, 0, hit, hit, out]), same = fill(9, () => man(0, 0)), s = {balls: 48, down: 2, strike: 1, seen: [20, 0]};
const men = [man(.1, 0), man(.5, .3), man(.2, -.3), man(0, 0), man(-.2, .2), man(-.5, .5), man(-.8, .8), man(-1, 1), man(-1, 1)], V = C.runs(T, zero, men, s);
let a = 9; const r = () => { a = (a + 0x6D2B79F5) >>> 0; let t = Math.imul(a ^ (a >>> 15), a | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
function play() {
  let on = 1, off = 0, n = 1, w = s.down, run = 0; const q = men.map(() => 0); q[0] = C.seat(T, s.seen[0]);
  for (let b = s.balls; b < 120 && w < 10 && n < men.length; b++) {
    const o = Math.floor(b / 6), ph = o < 6 ? 0 : o < 15 ? 1 : 2, ro = T.runOut[[6, 11, 15, 17, 19].filter((c) => o >= c).length], p = T.T[o][Math.min(w, 9)].map((t, k) => Math.exp(t + T.S[q[on]][ph][k] + men[on][ph][k]));
    run += T.wide[ph] * T.wideRuns + T.bye; const me = on; let turn = false;
    if (r() < ro) { run += .6; w++; n++; if (r() < .5) on = n; else { off = on; on = n; } }
    else { let u = r() * p.reduce((x, y) => x + y, 0), k = 0; while (k < 6 && (u -= p[k]) >= 0) k++; if (k === 6) { w++; n++; on = n; } else { run += C.RUNS[k]; turn = k === 1 || k === 3; } }
    if (T.width[q[me]] && r() < 1 / T.width[q[me]]) q[me]++;
    if (turn) [on, off] = [off, on]; if (b % 6 === 5) [on, off] = [off, on];
  }
  return run;
}
let sum = 0, sq = 0; const N = 60000; for (let i = 0; i < N; i++) { const x = play(); sum += x; sq += x * x; }
const m = sum / N, se = Math.sqrt((sq / N - m * m) / N); assert(Math.abs(m - V) < 4 * se, `${m} played, ${V} worked out, +-${se}`);
// better men sooner, more runs; men all alike, the order can't matter
assert(V > C.runs(T, zero, [men[0], ...men.slice(1).reverse()], s) + 3);
assert.strictEqual(C.runs(T, zero, same, s), C.runs(T, zero, [...same].reverse(), s));
console.log('ok');
