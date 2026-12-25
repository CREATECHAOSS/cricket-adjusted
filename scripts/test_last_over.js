// Tests for The Last Over's rules, assets/last-over-core.js, and for how the 3D ground plays them out.
// node scripts/test_last_over.js [rules|perfect|sharp|...]: one part, so scripts/test_last_over.py can run the parts side by side.
'use strict';
const assert = require('assert/strict'), path = require('path'), {L, D, trial, chance, PLAYS} = require('./last_over_check.js');
const part = process.argv[2] || 'rules', check = require(path.join(__dirname, '..', 'data', 'last-over', 'check.json'));

async function rules() {
  const P = await import('../assets/stadium-plan.mjs'), chase = (id) => D.chases.find((c) => c.id === id), dhoni = chase('981005');
  // the same seed gives the same field and the same balls, whatever the reader does with them
  const a = L.start(dhoni, D.players, 7), b = L.start(dhoni, D.players, 7);
  assert.deepEqual(a.field, b.field); assert.deepEqual(L.bowl(a), L.bowl(b));
  const run = (late, zone) => { let s = L.start(dhoni, D.players, 11); const seen = []; for (let i = 0; i < 4 && !s.done; i++) { const d = L.bowl(s); seen.push([s.field, d]); s = L.after(s, L.hit(s, d, {zone, air: false}, late)); } return seen; };
  const x = run(null, 'off'), y = run(0.02, 'leg');
  for (let i = 0; i < Math.min(x.length, y.length); i++) assert.deepEqual(x[i], y[i]);
  // a good batter, a weak bowler and a shot along the ground give more room
  const swap = (bat, bowler) => { const s = L.start(dhoni, D.players, 7); s.men[0].bat = bat; s.bowler.bowl = bowler; return s; }, ball = {wide: false, line: 0.05, length: 'good', spin: false}, shot = {zone: 'straight', air: false};
  assert(L.window(swap(0.4, 0), ball, shot) > 1.3 * L.window(swap(-0.8, 0), ball, shot));
  assert(L.window(swap(0, -0.2), ball, shot) > L.window(swap(0, 0.3), ball, shot));
  assert(L.window(a, ball, shot) > L.window(a, ball, {zone: 'straight', air: true}));
  assert(L.window(a, {...ball, line: 0.4}, {zone: 'off', air: false}) > L.window(a, {...ball, line: 0.4}, {zone: 'leg', air: false}));
  // early goes to leg and late to off; a wide is a run and another ball, whatever he does; two men can't stand in one place
  let early = 0, late = 0;
  for (let seed = 1; seed < 400; seed++) {
    const s = L.start(dhoni, D.players, seed), d = L.bowl(s), w = d.wide ? 0 : L.window(s, d, shot);
    if (d.wide) { const o = L.hit(s, d, shot, L.LAG), t = L.after(s, o); assert.equal(o.kind, 'wide'); assert.equal(t.balls, s.balls); assert.equal(t.need, s.need - 1); continue; }
    early += L.hit(s, d, shot, L.LAG - 0.7 * w).path.a; late += L.hit(s, d, shot, L.LAG + 0.7 * w).path.a;
    assert.equal(s.field.length, 11);
    assert.equal(s.field.filter((f) => Math.hypot(f[0], f[1]) > 45).length, 5);             // five on the rope, as the rules allow
    assert(s.field.every((f) => Math.hypot(f[0], f[1]) <= 64));
    for (let i = 0; i < 11; i++) for (let j = 0; j < i; j++) assert(P.gap(s.field[i], s.field[j]) > 3);
  }
  assert(early > late + 20);                   // pi is straight and leg is beyond it

  // every ball adds up, and its path in the 3D ground agrees with the score
  const kinds = new Set();
  let n = 0;
  const see = (s, d, o, t) => {
    const what = JSON.stringify({d, o});
    n++; kinds.add(o.how || o.kind + (o.kind === 'run' ? o.bat : ''));
    assert.equal(t.need, s.need - o.runs, what); assert.equal(t.balls, s.balls - (o.kind === 'wide' ? 0 : 1), what); assert.equal(t.out, s.out + (o.how ? 1 : 0), what); assert(t.out <= 10, what);
    if (!t.done) { assert(t.on !== t.off && !t.men[t.on].out && !t.men[t.off].out, what); assert(t.balls > 0 && t.need > 0, what); }
    if (n % 7) return;
    const at = o.late == null ? null : d.arrive - L.LEAD + o.late, p = P.struck({...d, field: s.field}, o, at == null ? d.arrive : Math.max(d.arrive, at + 0.03));
    for (const g of p.segs) assert([...g.a, ...g.b, g.h, g.d].every(Number.isFinite) && g.d > 0, what);
    assert.equal(p.over, o.bat >= 4, what); assert.equal(!!p.out, !!o.how, what);
    assert.equal(Math.hypot(p.segs.at(-1).b[0], p.segs.at(-1).b[2]) > P.ROPE, o.bat >= 4, what);
    assert(p.end < 13 && p.end >= p.segs.reduce((q, g) => q + g.d, 0) - 1e-9, `${p.end} ${what}`);
    if (p.chase) assert(Math.hypot(...p.chase.at) < P.ROPE && p.chase.to > p.chase.from, what);
    for (let q = 0; q < p.end; q += 0.1) assert(P.ballAt(p.segs, q)[1] >= 0, what);
    const before = P.approach(d); for (let q = 0; q < d.arrive; q += 0.05) assert(P.gap(P.ballAt(before.segs, q), P.ballAt(p.segs, q)) < 0.05, what);       // no jump when he hits it
  };
  for (const who of ['fair', 'slog', 'random']) trial(who, 2, see);
  assert.deepEqual([...kinds].sort(), ['bowled', 'caught', 'lbw', 'run0', 'run1', 'run2', 'run3', 'run4', 'run6', 'runout', 'wide']);

  // the data: every chase can be played, and adds up to what happened
  for (const c of D.chases) {
    assert.equal(c.real.reduce((q, r) => q + r[3], 0), c.made); assert(c.need >= 4 && c.need <= 28 && c.balls >= 5 && c.balls <= 6 && c.out <= 9, c.id);
    assert.equal(c.won, c.made >= c.need ? 'yes' : c.made === c.need - 1 ? 'tie' : 'no', c.id);
    assert(c.bat.length >= 2 && c.bat.every((i) => D.players[i]) && D.players[c.bowler] && new Set(c.bat).size === c.bat.length, c.id);
  }
  const rinku = chase('1359487');
  assert.deepEqual([rinku.need, rinku.balls, rinku.real.map((r) => r[2]).join(' ')], [28, 5, '6 6 6 6 6']);
  assert.equal(D.famous.length, new Set(D.famous).size);
  console.log(`${n} balls and ${D.chases.length} chases ok`);
}
async function days() {
  const fs = require('fs'), {WANT} = require('./last_over_days.js'), file = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', 'last-over', 'days.json'), 'utf8')), days = L.Days(file), ids = new Set(D.chases.map((c) => c.id));
  assert(file.days.length >= 366 && file.days.every(([id]) => ids.has(id)));
  const last = {};
  file.days.forEach(([id], i) => { assert(!(id in last) || i - last[id] >= 200, id); last[id] = i; });
  assert.equal(days.no(new Date(2026, 11, 25, 0, 0, 1)), 1); assert.equal(days.no(new Date(2026, 11, 25, 23, 59)), 1); assert.equal(days.no(new Date(2026, 11, 26, 0, 1)), 2); assert.equal(days.no(new Date(2027, 11, 25)), 366); assert.equal(days.no(new Date(2020, 0, 1)), 1);
  assert.deepEqual(days.pick(1), days.pick(1 + file.days.length));
  // kind on Mondays, hard on Sundays, on the first 12 weeks
  const by = Array.from({length: 7}, () => []);
  for (let i = 0; i < 84; i++) { const day = new Date(Date.UTC(2026, 11, 25 + i)).getUTCDay(), {id, seed} = days.pick(i + 1); by[day].push(chance(D.chases.find((c) => c.id === id), seed, 40)); }
  const mean = by.map((l) => l.reduce((a, b) => a + b, 0) / l.length);
  mean.forEach((m, i) => assert(Math.abs(m - WANT[i]) < 0.09, `day ${i}: ${m} instead of ${WANT[i]}`));
  for (const [a, b] of [[1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [6, 0]]) assert(mean[a] > mean[b], `${mean}`);
  // a half-played over picks up where it was; the record counts each day once
  const {id, seed} = days.pick(3), c = D.chases.find((x) => x.id === id), taps = [['leg', 1, 0.0213], ['off', 0, -0.031], ['straight', 0, null]];
  let s = L.start(c, D.players, seed); for (const [zone, air, late] of taps) if (!s.done) s = L.after(s, L.hit(s, L.bowl(s), {zone, air: !!air}, late));
  assert.deepEqual(L.resume(c, D.players, seed, JSON.parse(JSON.stringify(taps))), s);
  let r = L.tally(undefined, 4, true); r = L.tally(r, 5, true); assert.deepEqual([r.run, r.best, r.played, r.won], [2, 2, 2, 2]); assert.equal(L.tally(r, 5, false), r);
  r = L.tally(r, 7, true); assert.deepEqual([r.run, r.best], [1, 2]); r = L.tally(r, 8, false); assert.deepEqual([r.run, r.played, r.won], [0, 4, 3]);
  let e = L.start(c, D.players, seed); while (!e.done) e = L.after(e, L.hit(e, L.bowl(e), {zone: 'off', air: true}, L.LAG));
  const text = L.share(3, e, 'https://x/'); assert.match(text, /^The Last Over 3: (won|tied|lost)/); assert(!text.includes(c.team) && !text.includes(D.players[c.bat[0]][0])); assert.equal(text.split('\n').length, 3);
  console.log(`${file.days.length} days ok; by day from Sunday ${mean.map((m) => Math.round(100 * m)).join(' ')}`);
}
// The page and the README quote these: they must be what the rules give, and the game must stay fair.
const BAND = {perfect: [85, 97], sharp: [58, 75], fair: [35, 52], slog: [0, 45], random: [0, 7], none: [0, 0]};
if (part === 'rules' || part === 'days') (part === 'rules' ? rules : days)().catch((e) => { console.error(e); process.exit(1); });
else {
  const t = trial(part, PLAYS), won = Math.round(100 * t.won), [lo, hi] = BAND[part];
  assert(Math.abs(won - check[part]) <= 1, `${part} wins ${won}%, data/last-over/check.json says ${check[part]}: run node scripts/last_over_check.js --write and build.py`);
  assert(won >= lo && won <= hi, `${part} wins ${won}%`);
  if (part === 'fair') assert(t.good > t.tail + 0.2, 'good batters are no kinder than tail-enders');
  if (part === 'slog') assert(t.out > 1.3, 'slogging is too safe');
  console.log(`${part}: won ${won}%, ${t.out.toFixed(2)} wickets an over`);
}
