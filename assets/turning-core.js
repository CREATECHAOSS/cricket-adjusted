/* The Turning Points: the sums and the words, with no page in here (scripts/test_turning.js runs them). */
(function (root) {
  'use strict';
  const KEYS = ['fx', 'first', 'inn', 'at', 'bat', 'striker', 'bowler', 'runs', 'extras', 'wide', 'kind', 'out', 'p', 'to', 'moved', 'say', 'alts', 'tight'];
  /** A row of balls.json with names on it. `first`: the match's first-named side is the one chasing. */
  const ball = (D, i) => { const r = Object.fromEntries(KEYS.map((k, j) => [k, D.rows[i][j]])), f = D.fx[r.fx]; return {...r, i, f, cup: +r.fx.split('-')[0], bat: D.teams[r.bat], chaser: D.teams[r.first ? f.a : f.b], other: D.teams[r.first ? f.b : f.a]}; };
  /** Every side's chance of the title when the chasing side has chance p of this match: [[side, chance]], as listed. */
  const titles = (D, b, p) => b.f.t.map((t, j) => { const [win, lose] = b.first ? [b.f.A[j], b.f.B[j]] : [b.f.B[j], b.f.A[j]]; return [D.teams[t], p * win + (1 - p) * lose]; });
  /** How much title changes hands between two chances of this match, in points. */
  const moved = (D, b, p, q) => { const x = titles(D, b, p), y = titles(D, b, q); return 50 * x.reduce((s, v, j) => s + Math.abs(v[1] - y[j][1]), 0); };
  const pct = (p) => (p <= 0 ? '0%' : p >= 1 ? '100%' : p < .01 ? 'under 1%' : p > .99 ? 'over 99%' : `${Math.round(100 * p)}%`);
  const place = (n) => `${n}${n % 100 > 10 && n % 100 < 14 ? 'th' : ['th', 'st', 'nd', 'rd'][n % 10] || 'th'}`;
  const many = (n, one, more = `${one}s`) => `${n} ${n === 1 ? one : more}`;
  /** What a ball brought, in a word or two. */
  function got(b) {
    const n = b.runs + b.extras;
    if (b.kind) return (b.kind === 'run out' ? `run out${b.out && b.out !== b.striker ? ` (${b.out})` : ''}` : b.kind) + (n ? `, ${many(n, 'run')}` : '');
    if (b.wide & 2) return n > 1 ? `no-ball, ${many(n, 'run')}` : 'no-ball';
    if (b.wide & 1) return n > 1 ? `wides, ${many(n, 'run')}` : 'wide';
    return n === 0 ? 'no run' : n === 4 && b.runs === 4 ? 'four' : n === 6 && b.runs === 6 ? 'six' : b.runs ? many(n, 'run') : many(n, 'bye or leg-bye', 'byes or leg-byes');
  }
  const code = (b) => (b.kind ? 'W' : b.wide ? '+1' : String(b.runs + b.extras));
  const NAMES = {W: 'Wicket', 0: 'No run', 1: '1 run', 2: '2 runs', 3: '3 runs', 4: 'Four', 5: '5 runs', 6: 'Six', '+1': 'Wide'};
  /** Where the match stood: "England want 9 from 3 balls, 8 down". */
  function stood(b) {
    const [score, down, left, want] = b.say, gone = `${down} down`;
    const balls = left > 36 ? `${Math.floor(left / 6)}${left % 6 ? `.${left % 6}` : ''} overs` : many(left, 'ball');
    const where = b.inn === 2 ? 'Super over. ' : '';
    return want === null ? `${where}${b.bat} ${score} for ${down} with ${balls} left` : `${where}${b.bat} want ${want} from ${balls}, ${gone}`;
  }
  const stage = (f) => f.r ? f.r.replace(/^Quarter Final/, 'Quarter-final').replace(/^Semi Final/, 'Semi-final') : 'Group match';
  /** Sides worth a bar: those whose chance is ever a point or more, the biggest movers first, then the best placed. Never more than `most`. */
  function shown(D, b, most = 6) {
    const now = titles(D, b, b.to), was = titles(D, b, b.p), swing = b.f.t.map((_, j) => Math.abs(b.f.A[j] - b.f.B[j]));
    return b.f.t.map((_, j) => j).filter((j) => Math.max(now[j][1], was[j][1], swing[j]) >= .01).sort((x, y) => swing[y] - swing[x] || now[y][1] - now[x][1]).slice(0, most).sort((x, y) => now[y][1] - now[x][1]);
  }
  const of = (n) => `${n}’${/s$/.test(n) ? '' : 's'}`;
  root.Turning = {of, ball, titles, moved, pct, place, many, got, code, NAMES, stood, stage, shown};
  if (typeof module !== 'undefined') module.exports = root.Turning;
})(typeof window === 'undefined' ? globalThis : window);
