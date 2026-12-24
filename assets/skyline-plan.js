// Skyline's plan: turns an opened match (assets/replay-engine.js) into a city, one building per ball. No drawing code in here,
// so scripts/test_skyline.js can hold every match's city to its real score. assets/skyline-scene.js draws the plan.
//
// x runs along the river, over 1 to over 20. The first innings stands on the far bank (z below 0), the chase on the near one,
// so the same over of both innings face each other. A building's height is its runs; a wicket's is always the same.
(function (root, make) {
  if (typeof module === 'object' && module.exports) module.exports = make(); else root.SkylinePlan = make();
})(typeof self !== 'undefined' ? self : this, function () {
  'use strict';
  const WIDE = 1, NOBALL = 2, BYE = 3, WICKET = 4, WIDE_OUT = 6, NOBALL_OUT = 7;          // kinds of ending, as in scripts/ball_matches.py
  const CITY = {pitch: 5.6, river: 6, walk: 2.2, col: 1.9, row: 1.95, wide: 1.55, base: 0.45, run: 2.2, wicket: 11, tower: 1.15, sway: 11, ribbon: [19, 24]};
  const START = -10 * CITY.pitch, END = -START;
  // Each side's light, and a second one for when the two sides' are too alike.
  const LIGHTS = {
    'Chennai Super Kings': ['#ffd21f', '#ff9d1c'], 'Mumbai Indians': ['#2f7bff', '#8fc0ff'], 'Kolkata Knight Riders': ['#8b4dff', '#d9b04a'],
    'Royal Challengers Bangalore': ['#ff3131', '#e0b04a'], 'Royal Challengers Bengaluru': ['#ff3131', '#e0b04a'], 'Rajasthan Royals': ['#ff4fa3', '#3f8bff'],
    'Sunrisers Hyderabad': ['#ff7a1a', '#ffd9a0'], 'Delhi Daredevils': ['#3f6dff', '#7fe0ff'], 'Delhi Capitals': ['#3f6dff', '#7fe0ff'],
    'Kings XI Punjab': ['#ff3b4d', '#d5dce6'], 'Punjab Kings': ['#ff3b4d', '#d5dce6'], 'Deccan Chargers': ['#a9c0d6', '#4a6bff'],
    'Kochi Tuskers Kerala': ['#b04dff', '#ff8a2a'], 'Pune Warriors': ['#35c9d6', '#d5dce6'], 'Rising Pune Supergiant': ['#d04dff', '#7fe0ff'],
    'Rising Pune Supergiants': ['#d04dff', '#7fe0ff'], 'Gujarat Lions': ['#ff8f3a', '#2f9bff'], 'Lucknow Super Giants': ['#35d0ff', '#ff9a3d'], 'Gujarat Titans': ['#e0b45a', '#5b8cff'],
  };
  // The matches offered first: [id, why]. scripts/test_skyline.js checks what they say.
  const FAMOUS = [['1181768', '2019 final: won by one run'], ['1359487', '2023: Rinku Singh hits the last five balls for six'], ['336040', '2008 final: won off the last ball'],
    ['1426280', '2024: 42 sixes in one match'], ['1426268', '2024: 287 plays 262'], ['598027', '2013: Chris Gayle makes 175'], ['1473468', '2025: 111 is enough'], ['1082617', '2017: all out for 49']];
  const rgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
  const apart = (a, b) => Math.hypot(...rgb(a).map((x, i) => x - rgb(b)[i]));
  function lights(sides) {
    const [a, b] = sides.map((s) => LIGHTS[s] || ['#ffb35c', '#7fe0ff']);
    return [[a[0], b[0]], [a[0], b[1]], [a[1], b[0]], [a[1], b[1]]].find((two) => apart(...two) >= 120);
  }

  const many = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;
  const NUMBERS = ['no run', 'a single', 'two', 'three', 'four', 'five', 'six'];
  function inWords(b) {
    const runs = b.runs ? ` (${many(b.runs, 'run')})` : '';
    if (b.out) return (b.kind === WICKET ? `${b.gone} is out` : b.kind === WIDE_OUT ? `${b.gone} is out off a wide` : `${b.gone} is run out${b.kind === NOBALL_OUT ? ' off a no-ball' : ''}`) + runs;
    if (b.kind === WIDE) return b.runs > 1 ? `${b.runs} wides` : 'a wide';
    if (b.kind === NOBALL) return b.runs > 1 ? `a no-ball (${b.runs} runs)` : 'a no-ball';
    return b.kind === BYE ? many(b.runs, 'extra') : NUMBERS[b.runs] || many(b.runs, 'run');
  }
  function mark(b) {
    if (b.out) return 'W';
    if (b.kind === WIDE) return `${b.runs > 1 ? b.runs : ''}wd`;
    if (b.kind === NOBALL) return `${b.runs > 1 ? b.runs : ''}nb`;
    return b.kind === BYE ? `${b.runs}b` : b.runs ? String(b.runs) : '•';
  }
  const resultOf = (m) => (m.tie ? `Tied; ${m.sides[m.won]} won the super over` : `${m.sides[m.won]} won by ${m.by[0] ? many(m.by[0], 'run') : many(m.by[1], 'wicket')}`);
  const score = ([runs, wickets]) => (wickets >= 10 ? `${runs}` : `${runs}/${wickets}`);

  // match: what Replay.open gives. The last two overs of the chase get more time each, as do sixes and wickets.
  function plan(match) {
    const {row} = match, balls = [], overs = [[], []];
    let time = 0;
    for (const b of match.balls) {
      const x = b.before, runs = b.bat + b.extra, bank = b.inn ? 1 : -1, last = balls[balls.length - 1];
      const over = overs[b.inn][b.over] = overs[b.inn][b.over] || {balls: [], runs: 0, wickets: 0, legal: 0, score: null};
      const look = b.out ? 'wicket' : b.bat === 6 ? 'six' : b.bat === 4 ? 'four' : 'block', j = over.balls.length;
      const was = last && last.inn === b.inn ? last.score : [0, 0];
      const e = {n: b.n, inn: b.inn, over: b.over, ball: over.legal + 1, runs, bat: b.bat, kind: b.kind, out: b.out > 0, look,
        bowler: x.bowlers[x.bowler].name, batter: x.bat[x.striker].name, gone: b.out ? x.bat[b.out === 1 ? x.striker : x.partner].name : null,
        score: [was[0] + runs, was[1] + (b.out ? 1 : 0)],
        // two columns to a block, the first pair by the river; extra deliveries push the block back from it
        x: START + (b.over + 0.5) * CITY.pitch + (j % 2 ? 0.5 : -0.5) * CITY.col, z: bank * (CITY.river + CITY.walk + (Math.floor(j / 2) + 0.5) * CITY.row),
        w: b.out ? CITY.tower : CITY.wide, h: b.out ? CITY.wicket : CITY.base + runs * CITY.run, time};
      time += (b.out ? 2.4 : b.bat === 6 ? 2 : b.bat === 4 ? 1.4 : 1) * (b.inn && b.over >= 18 ? 1.7 : 1);
      balls.push(e);
      over.balls.push(e); over.runs += runs; over.wickets += e.out ? 1 : 0; over.score = e.score;
      if (b.kind !== WIDE && b.kind !== NOBALL && b.kind !== WIDE_OUT && b.kind !== NOBALL_OUT) over.legal++;
      over.depth = Math.ceil(over.balls.length / 2) * CITY.row;
    }
    return {row, balls, overs, time, turn: overs[0].reduce((a, o) => a + o.balls.length, 0), lights: lights(row.sides), result: resultOf(row)};
  }
  const name = (b) => `Over ${b.over + 1}, ball ${b.ball}: ${b.bowler} to ${b.batter}, ${inWords(b)}`;
  // The score line after `n` balls: [first side's score or null, second side's or null]
  function scores(p, n) {
    const l = p.balls[n - 1];
    return l ? (l.inn ? [p.balls[p.turn - 1].score, l.score] : [l.score, null]) : [null, null];
  }
  // How far along the match is, in balls, `t` beats after ball `from` began, and back.
  function ballAt(p, beat) {
    let lo = 0, hi = p.balls.length;
    while (lo < hi) { const mid = (lo + hi) >> 1; if (p.balls[mid].time <= beat) lo = mid + 1; else hi = mid; }
    if (!lo) return 0;
    const b = p.balls[lo - 1], end = lo < p.balls.length ? p.balls[lo].time : p.time;
    return Math.min(lo, lo - 1 + (beat - b.time) / (end - b.time));
  }
  const beatAt = (p, now) => {
    const i = Math.min(p.balls.length - 1, Math.floor(now)), b = p.balls[i], end = i + 1 < p.balls.length ? p.balls[i + 1].time : p.time;
    return b.time + Math.min(1, now - i) * (end - b.time);
  };

  // ---------- the ribbon ----------
  // Where to ask for the odds: the start, the end of every over, and every ball of the chase's last two overs.
  function stops(p) {
    const out = [{after: 0, inn: 0, x: START}];
    p.balls.forEach((b, i) => {
      const next = p.balls[i + 1], ends = !next || next.over !== b.over || next.inn !== b.inn, last = p.overs[b.inn].length - 1;
      if (!ends && !(b.inn && b.over >= last - 1)) return;
      const legal = p.overs[b.inn][b.over].legal || 1, done = ends && next ? 1 : Math.min(1, (b.ball - 1 + (b.kind === WIDE || b.kind === NOBALL || b.kind === WIDE_OUT || b.kind === NOBALL_OUT ? 0.5 : 1)) / Math.max(6, legal));
      out.push({after: i + 1, inn: b.inn, x: START + (b.over + done) * CITY.pitch});
      if (next && next.inn !== b.inn) out.push({after: i + 1, inn: 1, x: START});
    });
    return out;
  }
  // The two strands as points [x, y, z, after], smoothed; `first` holds the first side's chance at each stop. A strand leans
  // towards the bank of the side more likely to win.
  function ribbon(list, first, steps) {
    return [0, 1].map((inn) => {
      const at = list.map((s, i) => ({...s, p: first[i]})).filter((s) => s.inn === inn), out = [];
      at.forEach((s, i) => {
        const a = at[i - 1] || s, b = at[i + 1], c = at[i + 2] || b;
        if (!b) { out.push([s.x, s.p, s.after]); return; }
        for (let k = 0; k < steps; k++) {
          const t = k / steps, m0 = (b.p - a.p) / 2, m1 = (c.p - s.p) / 2, t2 = t * t, t3 = t2 * t;
          const q = (2 * t3 - 3 * t2 + 1) * s.p + (t3 - 2 * t2 + t) * m0 + (3 * t2 - 2 * t3) * b.p + (t3 - t2) * m1;
          out.push([s.x + (b.x - s.x) * t, Math.min(1, Math.max(0, q)), s.after + (b.after - s.after) * t]);
        }
      });
      return out.map(([x, q, after]) => ({x, y: CITY.ribbon[inn], z: (0.5 - q) * 2 * CITY.sway, first: q, after}));
    });
  }

  // ---------- which building is under the pointer ----------
  // from, dir: a ray. Returns the nearest building among the first `shown`, or null. `slack` widens them, for fingers.
  function pick(p, from, dir, shown, slack) {
    let best = null, near = Infinity;
    for (let i = 0; i < Math.min(shown, p.balls.length); i++) {
      const b = p.balls[i], w = b.w / 2 + (slack || 0), lo = [b.x - w, 0, b.z - w], hi = [b.x + w, b.h + (slack || 0), b.z + w];
      let t0 = 0, t1 = near;
      for (let k = 0; k < 3 && t0 <= t1; k++) {
        const u = (lo[k] - from[k]) / dir[k], v = (hi[k] - from[k]) / dir[k];
        if (Number.isNaN(u) || Number.isNaN(v)) continue;
        t0 = Math.max(t0, Math.min(u, v)); t1 = Math.min(t1, Math.max(u, v));
      }
      if (t0 <= t1 && t0 < near) { near = t0; best = b; }
    }
    return best;
  }

  // ---------- where the camera stands ----------
  // Pictures are framed for a lens of 38 degrees. Narrow screens look more along the river; wide ones see more of its side.
  const mix = (a, b, t) => a + (b - a) * t, clamp = (x, a, b) => Math.min(b, Math.max(a, x));
  function hero(aspect) {
    const t = clamp((aspect - 0.55) / 1.25, 0, 1);
    return {at: [mix(106, 93, t), mix(31, 18, t), mix(10, 33, t)], look: [mix(20, 17, t), mix(11, 8, t), mix(0, -1, t)]};
  }
  // Beside the ball at `now`: ahead of it on the river, looking back at what has been built.
  function follow(p, now, aspect) {
    const f = clamp(now, 0, p.balls.length) - 0.5, i = clamp(Math.floor(f), 0, p.balls.length - 1), b = p.balls[i], bank = b.inn ? 1 : -1, far = aspect < 1 ? 1.45 : 1;
    const legal = p.overs[b.inn][b.over].balls.length, x = START + (b.over + (b.n - p.overs[b.inn][b.over].balls[0].n + 0.5) / legal) * CITY.pitch;
    return {at: [x + 21 * far, 10 * far, -bank * 5], look: [x - 7, 6.5, bank * 7]};
  }
  return {CITY, START, END, FAMOUS, lights, apart, plan, name, inWords, mark, score, scores, resultOf, ballAt, beatAt, stops, ribbon, pick, hero, follow};
});
