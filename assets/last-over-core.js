// The rules of The Last Over: the bowler's field and ball, and what a shot does. No page code and no drawing in here, so
// scripts/test_last_over.js plays thousands of overs with it.
//
// The chase, the batters and the bowler are real (data/last-over/chases.json). The field, the ball and the shot are made up.
// Metres and angles are the 3D ground's (assets/stadium-plan.mjs): the batter stands at z = +8.8, the bowler runs in from z = -23,
// the off side of a right-hander is +x, and a shot at angle a goes towards (sin a, cos a), so straight back past the bowler is pi.
(function (root, make) {
  if (typeof module === 'object' && module.exports) module.exports = make(); else root.LastOver = make();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const ROPE = 66, BAT = 8.5, KEEPER = 9, BOWLER = 10;
  const LEAD = 0.11;                           // the bat takes this long to come down, so the right moment is this much before the ball arrives
  const LAG = 0.02;                            // about what a screen and a finger add
  const ZONES = {leg: [3.62, 4.95], straight: [2.68, 3.6], off: [1.35, 2.66]};
  const FAR = {leg: 'the leg side', straight: 'straight', off: 'the off side'};
  // Nine fielders, then the keeper and the bowler. Five on the rope and four in the ring, as the last overs allow.
  const DEEP = 5, BACK = [[0.4, 21], [-0.7, -7.2]];
  const FIELDS = {
    off: [[59, 12], [52, -31], [24, -57], [-46, 38], [-55, -26], [-10, -31], [-27, -4], [-20, 34], [23, -15]],
    leg: [[-60, 12], [-52, -31], [-22, -57], [46, 38], [55, -26], [10, -31], [27, -4], [20, 34], [-24, -15]],
    straight: [[21, -58], [-21, -58], [-60, -6], [60, -2], [-36, 49], [26, 14], [19, -24], [-19, -24], [-27, 18]],
  };
  const clamp = (x, a, b) => Math.min(Math.max(x, a), b);
  function random(seed) {                      // mulberry32, as in draft-engine.js
    let a = seed >>> 0;
    return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  }
  const bell = (rng) => Math.sqrt(-2 * Math.log(1 - rng())) * Math.cos(2 * Math.PI * rng());
  const pick = (rng, chances) => { let r = rng() * Object.values(chances).reduce((a, b) => a + b, 0); for (const k in chances) if ((r -= chances[k]) < 0) return k; return Object.keys(chances)[0]; };
  const toRope = (d, r) => { const b = BAT * d[1]; return -b + Math.sqrt(b * b - BAT * BAT + r * r); };      // from the bat to a circle round the middle
  const point = (d, s) => [d[0] * s, BAT + d[1] * s];

  // ---------- the over ----------
  // chase: a row of chases.json; players: its table of [name, batting, bowling, wides, spin].
  function start(chase, players, seed) {
    const man = (i) => ({name: players[i][0], bat: players[i][1]}), b = players[chase.bowler];
    const men = chase.bat.map(man).map((q, i) => ({...q, runs: i < 2 ? chase.score[i][0] : 0, balls: i < 2 ? chase.score[i][1] : 0, out: false}));
    const s = {seed: seed >>> 0, need: chase.need, balls: chase.balls, runs: chase.runs, out: chase.out, men, on: 0, off: 1, next: 2, bowler: {name: b[0], bowl: b[2], wide: b[3], spin: !!b[4]}, made: 0, log: [], done: null};
    return set(s);
  }
  function set(s) {                            // the captain sets a field for the next ball
    const rng = random(s.seed * 97 + s.log.length * 7919 + 1), last = s.log.length ? s.log[s.log.length - 1].plan : '';
    s.plan = pick(rng, {off: last === 'off' ? 0.6 : 1, leg: last === 'leg' ? 0.6 : 1, straight: last === 'straight' ? 0.5 : 0.8});
    s.field = FIELDS[s.plan].map((f) => [f[0] + (rng() - 0.5) * 5, f[1] + (rng() - 0.5) * 5]).map((f) => { const k = Math.min(1, 63 / Math.hypot(...f)); return [f[0] * k, f[1] * k]; }).concat(BACK.map((f) => f.slice()));
    s.aims = {};
    for (const zone in ZONES) s.aims[zone] = {ground: aim(s.field, zone, false), air: aim(s.field, zone, true)};
    return s;
  }
  // The ball he bowls: where it pitches, its line, and when it reaches the bat (seconds after he lets go).
  function bowl(s) {
    const rng = random(s.seed * 89 + s.log.length * 104729 + 2), b = s.bowler;
    if (rng() < clamp(0.05 * b.wide, 0.015, 0.11)) return {wide: true, line: (rng() < 0.5 ? -1 : 1) * (1.25 + 0.35 * rng()), length: 'good', bounce: 4, arrive: b.spin ? 1.15 : 0.8, spin: b.spin};
    const good = clamp(b.bowl, -0.3, 0.35), length = b.spin ? pick(rng, {yorker: 0.12 + 0.3 * Math.max(good, 0), good: 0.4 + 0.5 * good, full: 0.33 - 0.4 * good, short: 0.15 - 0.2 * good}) : pick(rng, {yorker: 0.36 + 0.6 * good, good: 0.27, full: 0.2 - 0.4 * good, short: 0.19 - 0.1 * good});
    const slower = !b.spin && rng() < 0.27, mid = {off: 0.27, leg: -0.14, straight: 0.05}[s.plan] + (rng() < 0.2 ? (rng() - 0.5) * 0.6 : 0);
    return {
      wide: false, line: clamp(mid + 0.12 * bell(rng), -0.5, 0.75), length, slower, spin: b.spin, turn: b.spin ? (rng() < 0.5 ? -1 : 1) * (0.1 + 0.25 * rng()) : 0,
      bounce: {yorker: 7.7, full: 5.6, good: 2.8, short: -0.6}[length] + (rng() - 0.5) * 0.8,
      arrive: b.spin ? 1.05 + 0.25 * rng() : slower ? 0.95 + 0.08 * rng() : 0.72 + 0.1 * rng(),
    };
  }

  // ---------- a shot ----------
  // How far from the right moment a shot may be before it misses: wider for a good batter, a weaker bowler and a shot that suits the ball.
  function window_(s, ball, shot) {
    const {zone, air} = shot, off = Math.max(ball.line - 0.05, 0), leg = Math.max(0.05 - ball.line, 0);
    const across = zone === 'leg' ? off / 0.5 : zone === 'off' ? leg / 0.4 : (off + leg) / 0.9, length = {yorker: air ? 0.72 : 0.9, full: 1.1, good: 1, short: zone === 'straight' ? 0.75 : zone === 'leg' ? 1.08 : 1}[ball.length];
    const skill = clamp(Math.exp(0.5 * (s.men[s.on].bat - s.bowler.bowl)), 0.6, 1.35);
    return 0.108 * (ball.spin ? 1.12 : 1) * skill * length * (1 - 0.38 * Math.min(across, 1)) * (air ? 0.76 : 1.1);
  }
  const clean = 0.25;                           // the part of the window where the ball comes off the middle

  // Who gets to a ball rolling at angle a, hit at v metres a second: {i, at, t}, or null when it reaches the rope.
  const DRAG = 0.43, LEGS = 7.2;
  const rollTime = (v, x) => { const u = 1 - x * DRAG / v; return u > 0.02 ? -Math.log(u) / DRAG : Infinity; };
  function stop(field, a, v) {
    const d = [Math.sin(a), Math.cos(a)], rope = toRope(d, ROPE);
    for (let x = 3; x < rope - 0.5; x += 0.75) {
      const t = rollTime(v, x), p = point(d, x);
      for (let i = 0; i < field.length; i++) {
        const reach = 0.9 + LEGS * Math.max(t - (i === BOWLER ? 0.55 : 0.4), 0);
        if (Math.hypot(field[i][0] - p[0], field[i][1] - p[1]) < reach && (i !== KEEPER || x > 8)) return {i, at: p, x, t: t === Infinity ? x / 6 : t};
      }
      if (t === Infinity) { const i = nearest(field, p); return {i, at: p, x, t: 0.4 + Math.hypot(field[i][0] - p[0], field[i][1] - p[1]) / LEGS}; }
    }
    return null;
  }
  const nearest = (field, p) => field.reduce((best, f, i) => (Math.hypot(f[0] - p[0], f[1] - p[1]) < Math.hypot(field[best][0] - p[0], field[best][1] - p[1]) ? i : best), 0);
  // Where in his chosen part of the ground a batter would aim: the widest gap.
  function aim(field, zone, air) {
    const [from, to] = ZONES[zone], turn = 2 * Math.PI, men = [];
    field.forEach((f, i) => { if (i !== KEEPER && (i < DEEP || !air)) men.push([(Math.atan2(f[0], f[1] - BAT) + turn) % turn, i < DEEP ? 0 : 0.12, i < DEEP ? 1 : 1.4]); });
    let best = (from + to) / 2, most = -1;
    for (let a = from; a <= to; a += 0.03) {
      let room = 9;
      for (const [b, extra, k] of men) { const g = Math.abs(a - b); room = Math.min(room, extra + k * Math.min(g, turn - g)); }
      if (room > most) { most = room; best = a; }
    }
    return best;
  }

  // What happens. shot: {zone, air}; late: seconds after the right moment (negative is early), or null if he didn't swing.
  function hit(s, ball, shot, late) {
    const rng = random(s.seed * 83 + s.log.length * 15485863 + 3 + (late == null ? 0 : Math.round(late * 1000) * 31)), W = window_(s, ball, shot);
    const o = {kind: 'run', bat: 0, runs: 0, how: null, end: null, late, x: null, timing: '', path: null, by: -1, at: null, t: 0, air: false, plan: s.plan, ball, shot};
    if (ball.wide) return Object.assign(o, {kind: 'wide', runs: 1, timing: 'wide'});
    if (late != null) late -= LAG;
    const x = late == null ? 9 : late / Math.min(W, late > 0 ? 0.16 : 9), far = Math.abs(x);
    o.x = x;
    o.timing = late == null ? 'left' : far > 1 ? 'missed' : far <= clean ? 'middled' : x < 0 ? 'early' : 'late';
    if (far > 1) {                             // missed, or left alone
      if (Math.abs(ball.line) < 0.19 && ball.length !== 'short') {
        const r = rng();
        if (r < 0.62) return Object.assign(o, {kind: 'wicket', how: 'bowled'});
        if (r < 0.78 && late != null) return Object.assign(o, {kind: 'wicket', how: 'lbw'});
      }
      return o;
    }
    const batter = s.men[s.on].bat, q = far <= clean ? 1 : 1 - ((far - clean) / (1 - clean)) ** (shot.air ? 0.75 : 1.3);
    const power = clamp(1 + 0.16 * batter, 0.82, 1.09) * {yorker: 0.76, full: 1.04, good: 0.96, short: shot.zone === 'straight' ? 0.88 : 1}[ball.length] * (ball.slower ? 0.96 : 1) * (1 + 0.07 * bell(rng));
    let a = s.aims[shot.zone][shot.air ? 'air' : 'ground'] + (shot.air ? 0.17 : 0.1) * bell(rng);
    if (far > 0.8 && rng() < 0.55) {           // off the edge
      o.timing = 'edged';
      if (x > 0 && rng() < 0.42) return Object.assign(o, {kind: 'wicket', how: 'caught', by: KEEPER, air: true, at: s.field[KEEPER].slice(), t: 0.42, path: {a: 0.03, x: 12.5, peak: 0.2}});
      a = x > 0 ? 0.45 + 0.5 * rng() : 5.35 + 0.5 * rng();
      return roll(24 * (0.7 + 0.5 * rng()), a);
    }
    a -= 0.42 * Math.sign(x) * Math.max(far - clean, 0);            // early drags it to leg, late slices it to off
    if (!shot.air) return roll(33.5 * power * (0.3 + 0.7 * q), a);

    const d = [Math.sin(a), Math.cos(a)], rope = toRope(d, ROPE), carry = Math.max(79 * power * (0.3 + 0.7 * q), 12);
    o.air = true;
    if (carry > rope - 1.5) { o.path = {a, x: carry, peak: carry * 0.27}; return Object.assign(o, {bat: 6, runs: 6, t: 2.5 + carry / 130}); }
    const at = point(d, carry), t = 1.1 + carry / 34 + 0.9 * (1 - q), by = nearest(s.field, at), away = Math.hypot(s.field[by][0] - at[0], s.field[by][1] - at[1]), reach = 2 + 7 * Math.max(t - 0.45, 0);
    o.path = {a, x: carry, peak: 3 + carry * 0.24};
    if (away < reach && rng() < (away < 0.55 * reach ? 0.94 : 0.7)) return Object.assign(o, {kind: 'wicket', how: 'caught', by, at, t});
    if (carry > rope - 8 && away > 5) return Object.assign(o, {bat: 4, runs: 4, t: t + 0.4});
    return ran(by, at, t + away / LEGS * 0.8 + 0.3);

    function roll(v, angle) {
      const w = stop(s.field, angle, v), e = [Math.sin(angle), Math.cos(angle)];
      o.path = {a: angle, x: w ? w.x : toRope(e, ROPE), peak: 0};
      if (!w) return Object.assign(o, {bat: 4, runs: 4, t: Math.min(rollTime(v, toRope(e, ROPE)), 5)});
      return ran(w.i, w.at, w.t);
    }
    function ran(i, p, time) {                 // how many they run before the throw is in
      const home = Math.min(Math.hypot(p[0], p[1] - 10), Math.hypot(p[0], p[1] + 10)), total = time + 0.75 + home / 29, legs = Math.max(total - 0.6, 0) / 3.1;
      let n = Math.min(Math.floor(legs), 3);
      Object.assign(o, {by: i, at: p, t: time});
      if (s.balls === 1 && n < s.need && s.need - n <= 1) {        // last ball: one more run or nothing
        const safe = rng() < clamp((legs - n - 0.25) * 1.5, 0.03, 0.97);
        if (safe) n++; else return Object.assign(o, {kind: 'runout', how: 'runout', bat: n, runs: n, end: rng() < 0.5 ? 1 : -1});
      }
      return Object.assign(o, {bat: n, runs: n});
    }
  }

  // The over after that ball: a new state, ready for the next one.
  function after(s, o) {
    const t = {...s, men: s.men.map((m) => ({...m})), log: s.log.concat(o)}, m = t.men[t.on];
    o.who = m.name;
    t.need -= o.runs; t.runs += o.runs; t.made += o.runs;
    if (o.kind !== 'wide') { t.balls--; m.balls++; m.runs += o.bat; }
    if (o.bat % 2) [t.on, t.off] = [t.off, t.on];
    if (o.how) {
      const gone = o.kind === 'runout' ? (o.end > 0 ? 'on' : 'off') : 'on';
      t.men[t[gone]].out = true; o.gone = t.men[t[gone]].name; t.out++;
      if (t.next < t.men.length) t[gone] = t.next++; else t.done = 'all out';
    }
    if (t.need <= 0) t.done = 'won'; else if (t.done || !t.balls) t.done = t.need === 1 ? 'tied' : 'lost';
    return t.done ? t : set(t);
  }
  const label = (o) => (o.kind === 'wide' ? 'wd' : o.kind === 'wicket' ? 'W' : o.kind === 'runout' ? `${o.bat}W` : o.bat ? `${o.bat}` : '•');
  // ---------- over of the day ----------
  // file: data/last-over/days.json. Day 1 is file.first; the day changes at the reader's own midnight, and after the last one the list starts again.
  function Days(file) {
    const [y, m, d] = file.first.split('-').map(Number), first = Date.UTC(y, m - 1, d);
    return {no: (date) => Math.max(1, Math.round((Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()) - first) / 86400000) + 1), pick(no) { const [id, seed] = file.days[(no - 1) % file.days.length]; return {id, seed}; }};
  }
  // An over as far as it has been played. taps: [[zone, in the air (1 or 0), how late or null], ...]. The rules give the same answer every time.
  function resume(chase, players, seed, taps) {
    let s = start(chase, players, seed);
    for (const [zone, air, late] of taps) if (!s.done) s = after(s, hit(s, bowl(s), {zone, air: !!air}, late));
    return s;
  }
  // The reader's record. Winning day after day keeps the run going; a loss, a tie or a missed day ends it.
  function tally(old, no, won) {
    const r = {played: 0, won: 0, run: 0, best: 0, last: 0, ...old};
    if (r.last >= no) return old;
    const run = won ? (r.last === no - 1 ? r.run : 0) + 1 : 0;
    return {played: r.played + 1, won: r.won + (won ? 1 : 0), run, best: Math.max(r.best, run), last: no};
  }
  // What to paste in a chat: how each ball went and nothing about the match.
  const SQUARE = {wd: '➕', W: '❌', '•': '⚫'};
  const share = (no, s, url) => [`The Last Over ${no}: ${s.done === 'won' ? `won ${s.balls ? `with ${s.balls} ball${s.balls === 1 ? '' : 's'} left` : 'off the last ball'}` : s.done === 'tied' ? 'tied' : 'lost'}`, s.log.map((o) => { const t = label(o); return SQUARE[t] || (o.how ? SQUARE.W : `${t}\ufe0f\u20e3`); }).join(''), url].join('\n');
  return {BACK, Days, resume, tally, share, start, bowl, hit, after, label, window: window_, aim, stop, random, clean, LEAD, LAG, ZONES, FAR, FIELDS, ROPE, BAT, KEEPER, BOWLER, DEEP, toRope};
});
