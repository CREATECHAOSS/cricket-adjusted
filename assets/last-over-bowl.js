// The Last Over from the other end: the reader bowls, and a computer bats. No page code and no drawing in here.
// It stands on last-over-core.js, which it doesn't change: letGo() makes a ball like the core's bowl() does, and the core's hit() says
// what a shot at it comes to. In a game for two, batter() is left out and hit() gets the other player's shot and timing instead.
//
// One ball: s = field(s, pick.field); ball = letGo(s, pick, late); r = batter(s, ball, pick); o = L.hit(s, r.ball, r.shot, r.late). play() does all of it.
// A pick is {type, line, field}. late is seconds after the right moment to let go (negative is early), or null if the reader never did.
(function (root, make) {
  if (typeof module === 'object' && module.exports) module.exports = make(require('./last-over-core.js')); else root.LastOverBowl = make(root.LastOver);
})(typeof self !== 'undefined' ? self : this, function (L) {
  'use strict';
  const clamp = (x, a, b) => Math.min(Math.max(x, a), b), bell = (rng) => Math.sqrt(-2 * Math.log(1 - rng())) * Math.cos(2 * Math.PI * rng());
  const draw = (rng, chances) => { let r = rng() * Object.values(chances).reduce((a, b) => a + b, 0); for (const k in chances) if ((r -= chances[k]) < 0) return k; return Object.keys(chances)[0]; };
  // The balls to pick from. room: how forgiving the release is; arrive: seconds to the bat; bounce: where it pitches (the bat is at 8.5); usual: how much a batter expects it before seeing any.
  const PACE = {
    yorker: {length: 'yorker', bounce: 7.7, arrive: 0.76, room: 0.78, usual: 0.6},
    length: {length: 'good', bounce: 2.8, arrive: 0.75, room: 1.12, usual: 0.5},
    slower: {length: 'good', bounce: 3.6, arrive: 1, slower: true, room: 0.95, usual: 0.45},
    bouncer: {length: 'short', bounce: -0.8, arrive: 0.78, room: 0.92, usual: 0.35},
  };
  const SPIN = {
    yorker: {length: 'yorker', bounce: 7.5, arrive: 1.02, room: 0.78, usual: 0.4},
    turn: {length: 'good', bounce: 4.2, arrive: 1.16, turn: 0.32, room: 1.05, usual: 0.65},
    quick: {length: 'good', bounce: 3, arrive: 0.95, room: 1.1, usual: 0.5},
    loop: {length: 'good', bounce: 4.8, arrive: 1.34, slower: true, turn: 0.2, room: 0.92, usual: 0.35},
  };
  const LINES = {off: 0.42, stumps: 0.02, leg: -0.3}, PLANS = ['off', 'straight', 'leg'];
  const balls = (s) => (s.bowler.spin ? SPIN : PACE);
  const RUNUP = 1.55, MOMENT = -0.16;            // the ball leaves the hand at 0; the right moment to tap is just before, as the arm comes over

  function start(chase, players, seed) { return field(L.start(chase, players, seed), 'straight'); }
  // The reader sets the field, so nobody is moved about.
  function field(s, plan) {
    const men = L.FIELDS[plan].concat(L.BACK).map((f) => f.slice()), aims = {};
    for (const z in L.ZONES) aims[z] = {ground: L.aim(men, z, false), air: L.aim(men, z, true)};
    return {...s, plan, field: men, aims};
  }

  // ---------- letting go ----------
  // How far from the right moment a release may be before the ball goes wrong: more for a better death bowler, less for a yorker.
  function room(s, pick) {
    const b = s.bowler;
    return 0.072 * clamp(Math.exp(1.1 * b.bowl), 0.72, 1.45) * clamp(1.12 - 0.12 * b.wide, 0.88, 1.08) * balls(s)[pick.type].room * {off: 0.92, stumps: 1, leg: 0.94}[pick.line];
  }
  // The ball that comes out. Early and it stays up, late and it is dragged down. was: 'perfect', 'good', 'early', 'late' or 'slipped'.
  function letGo(s, pick, late) {
    const rng = L.random(s.seed * 79 + s.log.length * 6700417 + 5), want = balls(s)[pick.type], x = late == null ? 9 : (late - L.LAG) / room(s, pick), far = Math.abs(x);
    const ball = {wide: false, line: LINES[pick.line] + 0.06 * bell(rng), length: want.length, slower: !!want.slower, spin: s.bowler.spin, turn: (want.turn || 0) * (rng() < 0.5 ? -1 : 1), bounce: want.bounce + (rng() - 0.5) * 0.5, arrive: want.arrive + 0.03 * (rng() - 0.5), loose: clamp((far - L.clean) / (1 - L.clean), 0, 1), gift: null, was: 'perfect', x};
    if (far <= L.clean) return ball;
    ball.was = 'good';
    ball.line += (rng() < 0.5 ? -1 : 1) * 0.16 * Math.min(far, 1);
    if (far <= 1) return ball;
    ball.was = far > 4 ? 'slipped' : x < 0 ? 'early' : 'late';
    const stray = clamp(0.07 + 0.28 * (far - 1), 0, 0.6) + (pick.line === 'stumps' ? 0 : 0.08);
    if (rng() < stray || (pick.type === 'bouncer' && x > 1.6)) return Object.assign(ball, {wide: true, line: (pick.line === 'leg' || (pick.line === 'stumps' && rng() < 0.5) ? -1 : 1) * (1.25 + 0.3 * rng()), length: 'good', bounce: 4, gift: 'wide'});
    if (want.length === 'short') return Object.assign(ball, x < 0 ? {gift: 'sitter', length: 'good', bounce: 1.4} : {gift: 'sitter', bounce: -2.2, arrive: ball.arrive + 0.05});
    if (x < 0) return Object.assign(ball, want.length === 'yorker' || want.slower ? {gift: 'toss', length: 'full', toss: true, bounce: 6.2} : {gift: 'half', length: 'full', bounce: 5.8});
    return Object.assign(ball, want.length === 'yorker' ? {gift: 'half', length: 'full', bounce: 5.8} : {gift: 'sitter', length: 'short', bounce: 0.6});
  }

  // ---------- the batter ----------
  // What they expect, from what they have seen in this over: a chance for each ball and each line. The last ball counts most.
  function expects(s, plan = s.plan) {
    const rng = L.random(s.seed * 73 + 11), type = {}, line = {off: 0.7, stumps: 0.9, leg: 0.5};
    for (const k in balls(s)) type[k] = balls(s)[k].usual * (0.6 + 0.8 * rng());      // every batter comes in with their own hunch
    s.log.forEach((o, i) => { if (!o.pick) return; const w = 0.8 ** (s.log.length - 1 - i); type[o.pick.type] += 1.25 * w; line[o.pick.line] += 0.8 * w; });
    if (plan !== 'straight') line[plan] += 0.5;                                      // the field gives something away
    for (const t of [type, line]) { const all = Object.values(t).reduce((a, b) => a + b, 0); for (const k in t) t[k] /= all; }
    const top = Object.keys(type).reduce((a, b) => (type[b] > type[a] ? b : a));
    return {type, line, top, sure: type[top]};
  }
  // How well a shot suits a ball and a field, for choosing one.
  function value(s, ball, zone, air) {
    const a = s.aims[zone][air ? 'air' : 'ground'];
    let gap = 1.2;
    s.field.forEach((f, i) => { if (i < L.DEEP) { const g = Math.abs(Math.atan2(f[0], f[1] - L.BAT) - a) % (2 * Math.PI); gap = Math.min(gap, g, 2 * Math.PI - g); } });
    return L.window(s, ball, {zone, air}) * (0.4 + gap);
  }
  // The computer's shot at this ball: {shot, late, guess, read, ball}. read: they saw it coming. ball is what hit() should be given: a yorker or a slower ball they were waiting for is a half-volley.
  function batter(s, ball) {
    const rng = L.random(s.seed * 71 + s.log.length * 32452843 + 7), e = expects(s), man = s.men[s.on], set = balls(s), mine = s.pick.type;
    const guess = {type: draw(rng, e.type), line: draw(rng, e.line)}, read = guess.type === mine, seen = read || !!ball.gift, rate = s.need / s.balls;
    const g = set[guess.type], think = ball.gift || guess.line === s.pick.line ? ball : {...ball, line: LINES[guess.line], length: g.length};
    const air = s.balls === 1 && s.need > 3 ? rng() < 0.92 : s.need <= 2 && s.balls > 1 ? rng() < 0.08 : rng() < 1 / (1 + Math.exp(-(1.5 * (rate - 2.1) + (ball.gift ? 0.9 : read ? 0.4 : -0.3) + 0.6 * man.bat)));
    const worth = {}; for (const z in L.ZONES) worth[z] = value(s, think, z, air) ** 8;
    const shot = {zone: draw(rng, worth), air};
    const calm = Math.exp(-0.3 * man.bat), spread = 0.056 * calm * (ball.gift ? 0.5 : read ? 0.5 : 0.92) * (ball.gift ? 1 : 1.36 - 0.62 * ball.loose);
    const fooled = ball.gift || read ? 0 : -0.37 * calm * (1 - 0.35 * ball.loose) * (ball.arrive - g.arrive);       // waiting for the quick one, they are early on the slow one
    const facing = seen && ball.length !== 'full' && !ball.gift ? {...ball, slower: false, length: ball.length === 'yorker' || ball.slower ? 'full' : 'good'} : ball;
    return {shot, late: L.LAG + fooled + spread * bell(rng), guess, read, ball: facing};
  }

  // The whole ball against the computer. s must have its field set.
  function play(s, pick, late) {
    const t = {...field(s, pick.field), pick}, ball = letGo(t, pick, late), r = batter(t, ball), o = L.hit(t, r.ball, r.shot, ball.wide ? null : r.late);
    return Object.assign(o, {ball, pick, guess: r.guess, read: r.read, let: late});
  }
  const after = (s, o) => { const t = L.after(s, o); return t.done ? t : field(t, o.pick ? o.pick.field : s.plan); };
  // An over as far as it has been bowled. taps: [[type, line, field, how late or null], ...]. The same answer every time.
  function resume(chase, players, seed, taps) {
    let s = start(chase, players, seed);
    for (const [type, line, plan, late] of taps) if (!s.done) s = after(s, play(s, {type, line, field: plan}, late));
    return s;
  }
  return {PACE, SPIN, LINES, PLANS, RUNUP, MOMENT, balls, start, field, room, letGo, expects, batter, play, after, resume};
});
