// Tests for bowling in The Last Over, assets/last-over-bowl.js, and that it left the batting side alone.
// node scripts/test_last_over_bowl.js [rules|days|perfect|fair|...]: one part, so scripts/test_last_over.py can run the parts side by side.
'use strict';
const assert = require('assert/strict'), crypto = require('crypto'), fs = require('fs'), path = require('path'), {L, B, D, trial, PLAYS} = require('./last_over_bowl_check.js');
const part = process.argv[2] || 'rules', data = (f) => JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', 'last-over', f), 'utf8')), check = data('check-bowl.json');
const chase = (id) => D.chases.find((c) => c.id === id), ON_TIME = L.LAG;

// Every over of the day, as the rules gave it before anyone could bowl: the fields, the balls and what the same taps come to. The seeds are
// the real ones; the players are made up, because real ratings move with the weekly data.
const BEFORE = '8329dda13dad36b6';
function print(core) {
  const h = crypto.createHash('sha256'), days = data('days.json').days, zones = ['off', 'straight', 'leg'];
  const men = Array.from({length: 11}, (_, i) => [`Batter ${i}`, 0.4 - 0.12 * i, 0, 1, 0]).concat([['Quick', -0.5, 0.1, 1.1, 0], ['Spinner', -0.3, 0.05, 0.8, 1]]);
  for (const [i, [, seed]] of days.entries()) {
    let s = core.start({need: 6 + i % 18, balls: 6, runs: 150, out: 4, score: [[20, 12], [5, 4]], bat: [2, 3, 4, 5, 6, 7, 8], bowler: 11 + i % 2}, men, seed);
    for (let i = 0; !s.done; i++) { const ball = core.bowl(s), o = core.hit(s, ball, {zone: zones[i % 3], air: i % 2 === 0}, i % 5 === 4 ? null : core.LAG + 0.03 * (i % 3 - 1)); h.update(JSON.stringify([s.field, s.aims, ball, o])); s = core.after(s, o); }
  }
  return h.digest('hex').slice(0, 16);
}

async function rules() {
  const P = await import('../assets/stadium-plan.mjs'), dhoni = chase('981005'), death = chase('1181768'), start = (c, seed) => B.start(c, D.players, seed);
  // the same taps give the same over, from the start or from half-way, and after a trip through storage
  const taps = [['yorker', 'off', 'off', 0.02], ['quick', 'stumps', 'straight', -0.071], ['loop', 'leg', 'leg', null], ['turn', 'off', 'leg', 0.3]];
  let s = start(dhoni, 9); for (const [type, line, field, late] of taps) if (!s.done) s = B.after(s, B.play(s, {type, line, field}, late));
  assert.deepEqual(B.resume(dhoni, D.players, 9, JSON.parse(JSON.stringify(taps))), s);
  // the ball doesn't depend on who faces it, so in a game for two hit() can take a person's shot at it
  const pick = {type: 'yorker', line: 'stumps', field: 'off'}, set = {...B.field(start(death, 5), 'off'), pick}, ball = B.letGo(set, pick, ON_TIME);
  assert.equal(ball.was, 'perfect'); assert.equal(ball.length, 'yorker'); assert.deepEqual(B.letGo({...set, men: set.men.map((m) => ({...m, bat: 1}))}, pick, ON_TIME), ball);
  assert(Number.isFinite(L.hit(set, ball, {zone: 'leg', air: true}, 0.01).runs));
  // the reader's field stands still, and is a legal one
  for (const plan of B.PLANS) { const f = B.field(set, plan).field; assert.equal(f.length, 11); assert.equal(f.filter((m) => Math.hypot(...m) > 45).length, 5); for (let i = 0; i < 11; i++) for (let j = 0; j < i; j++) assert(P.gap(f[i], f[j]) > 3); }
  // room to let go: more for a better bowler, less for a yorker
  const swap = (bowl, wide = 1) => ({...set, bowler: {...set.bowler, bowl, wide}});
  assert(B.room(swap(0.3), pick) > 1.25 * B.room(swap(0), pick)); assert(B.room(swap(0), pick) > B.room(swap(0, 2.5), pick));
  assert(B.room(set, {...pick, type: 'length'}) > 1.3 * B.room(set, pick));
  // early floats up, late drops short, and way out is often wide
  const count = (type, late) => { const n = {}; for (let seed = 0; seed < 600; seed++) { const g = B.letGo({...set, seed}, {...pick, type}, late).gift; n[g] = (n[g] || 0) + 1; } return n; }, w = B.room(set, pick);
  let n = count('yorker', ON_TIME); assert.deepEqual(n, {null: 600});
  n = count('yorker', ON_TIME - 1.3 * w); assert(n.toss > 350 && n.wide > 40 && !n.half); n = count('yorker', ON_TIME + 1.3 * w); assert(n.half > 350 && !n.toss); n = count('length', ON_TIME + 1.7 * w); assert(n.sitter > 200); n = count('bouncer', ON_TIME + 3 * w); assert.equal(n.wide, 600);
  assert(count('yorker', null).wide > 250);
  // the batter learns: after two of the same ball it is the one they wait for, and the chances add up
  let t = set; for (let i = 0; i < 2; i++) t = {...t, log: t.log.concat({pick})};
  assert.equal(B.expects(t).top, 'yorker'); assert(B.expects(t).sure > B.expects(set).type.yorker + 0.2);
  for (const e of [B.expects(t), B.expects(set)]) for (const k of ['type', 'line']) assert(Math.abs(Object.values(e[k]).reduce((a, b) => a + b, 0) - 1) < 1e-9);
  assert(B.expects(set, 'leg').line.leg > B.expects(set, 'straight').line.leg);

  // every ball adds up, can be drawn on the 3D ground, and lands where the score says
  const kinds = new Set();
  let balls = 0;
  const see = (s, o, t) => {
    const what = JSON.stringify(o), d = o.ball;
    balls++; kinds.add(o.how || o.kind + (o.kind === 'run' ? o.bat : '')); if (d.gift) kinds.add(d.gift);
    assert.equal(t.need, s.need - o.runs, what); assert.equal(t.balls, s.balls - (o.kind === 'wide' ? 0 : 1), what); assert.equal(o.kind === 'wide', d.wide, what); assert.equal(o.how && t.out - s.out, o.how && 1, what);
    if (!t.done) assert.equal(t.plan, o.pick.field);
    if (balls % 5) return;
    const at = o.late == null ? null : d.arrive - L.LEAD + o.late, p = P.struck({...d, field: B.field(s, o.pick.field).field}, o, at == null ? d.arrive : Math.max(d.arrive, at + 0.03));
    for (const g of p.segs) assert([...g.a, ...g.b, g.h, g.d].every(Number.isFinite) && g.d > 0, what);
    assert.equal(p.over, o.bat >= 4, what); assert.equal(!!p.out, !!o.how, what); assert(p.end < 14, what);
    if (d.toss) assert(P.ballAt(P.approach(d).segs, d.arrive * 0.8)[1] > 0.6, what);
    for (let q = 0; q < p.end; q += 0.1) assert(P.ballAt(p.segs, q)[1] >= 0, what);
  };
  for (const who of ['fair', 'random']) trial(who, 2, see);
  assert.deepEqual([...kinds].sort(), ['bowled', 'caught', 'half', 'lbw', 'run0', 'run1', 'run2', 'run3', 'run4', 'run6', 'runout', 'sitter', 'toss', 'wide']);
  console.log(`${balls} balls bowled ok`);
}
// A good batter, a good bowler: the same chases with only that changed.
async function players() {
  const r = L.random(3), bell = () => Math.sqrt(-2 * Math.log(1 - r())) * Math.cos(2 * Math.PI * r());
  const kept = (change) => { let won = 0; for (const c of D.chases) for (let j = 0; j < 8; j++) { let s = change(B.start(c, D.players, j * 7919 + 1)); while (!s.done) { const types = Object.keys(B.balls(s)); s = B.after(s, B.play(s, {type: types[(s.log.length + j) % 4], line: 'stumps', field: 'straight'}, L.LAG + 0.055 * bell())); } won += +(s.done === 'lost'); } return won / D.chases.length / 8; };
  const bowler = (v) => (s) => ({...s, bowler: {...s.bowler, bowl: v}}), batters = (v) => (s) => ({...s, men: s.men.map((m) => ({...m, bat: v}))}), [good, weak, star, tail] = [bowler(0.3), bowler(-0.1), batters(0.35), batters(-0.4)].map(kept);
  assert(good > weak + 0.15, `good bowlers ${good}, weak ${weak}`); assert(tail > star + 0.25, `against tail-enders ${tail}, against the best ${star}`);
  console.log(`good bowler ${good.toFixed(2)}, weak ${weak.toFixed(2)}; tail ${tail.toFixed(2)}, stars ${star.toFixed(2)}`);
}
function days() { assert.equal(print(L), BEFORE, 'the batting rules changed: overs of the day that people have played would come out differently'); console.log('overs of the day as they were'); }

// The page and the README quote some of these. {part: [least, most]} in % of chases defended.
const BAND = {perfect: [66, 85], sharp: [60, 76], fair: [47, 62], poor: [20, 42], blind: [40, 56], random: [3, 14], crossed: [38, 54], same0: [20, 42], same1: [25, 44], same2: [25, 44], same3: [20, 42]};
module.exports = {print};
if (require.main !== module) { /* asked for print() */ } else if (part in {rules, days, players}) Promise.resolve({rules, days, players}[part]()).catch((e) => { console.error(e); process.exit(1); });
else {
  const t = trial(part, PLAYS), won = Math.round(100 * t.won), [lo, hi] = BAND[part], again = 'run node scripts/last_over_bowl_check.js --write and build.py';
  assert(won >= lo && won <= hi, `${part} defends ${won}%`);
  if (part in check && part !== 'real') assert(Math.abs(won - check[part]) <= 1, `${part} defends ${won}%, check-bowl.json says ${check[part]}: ${again}`);
  if (part === 'fair') { assert(t.small > 0.1 && t.big < 0.97, `small targets ${t.small}, big ones ${t.big}`); assert(t.runs > 7 && t.runs < 13, `${t.runs} an over`); }
  if (part === 'random') assert(t.small < 0.05, `random bowling defends ${t.small} of the small targets`);
  if (part.startsWith('same')) assert(won < check.fair - 10, `six of the same ball defends ${won}%, mixing them ${check.fair}%`);
  console.log(`${part}: defended ${won}%, ${t.runs.toFixed(1)} an over`);
}
