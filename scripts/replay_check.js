// Holds Change One Ball's engine to the WPA model, a separate win-probability model, and to what really happened.
//   python scripts/ball_matches.py --wp wp.json
//   node scripts/replay_check.js wp.json [balls per match] [plays per ball] [part/parts] [day SD]
'use strict';
const fs = require('fs'), path = require('path'), root = path.join(__dirname, '..');
const {Engine, random} = require(path.join(root, 'assets', 'draft-engine.js')), {Replay} = require(path.join(root, 'assets', 'replay-engine.js'));
const read = (f) => JSON.parse(fs.readFileSync(f, 'utf8'));
const data = read(path.join(root, 'data', 'replay', 'matches.json')), wp = read(process.argv[2]);
const per = +(process.argv[3] || 6), plays = +(process.argv[4] || 200), [part, parts] = (process.argv[5] || '0/1').split('/').map(Number);
const E = Engine(data.tables), R = Replay(E, data, process.argv[6] ? {daySd: +process.argv[6]} : {}), rng = random(11 + part), files = {}, rows = [];
data.matches.forEach((m, i) => {
  if (i % parts !== part) return;
  const game = R.open(m, (files[m.year] = files[m.year] || read(path.join(root, 'data', 'replay', `${m.year}.json`)))[m.id]);
  if (wp[m.id].length !== game.balls.length) throw new Error(`${m.id}: ${game.balls.length} balls, WPA has ${wp[m.id].length}`);
  const y = m.tie ? 0.5 : m.won ? 0 : 1;
  for (let k = 0; k < per; k++) {
    const b = game.balls[Math.floor(rng() * game.balls.length)], p = R.odds(game, b.n, E.copy(b.before), plays, rng).first;
    rows.push([b.inn, b.over, p, b.inn ? 1 - wp[m.id][b.n] : wp[m.id][b.n], y, i]);
  }
});
const mean = (l) => l.reduce((a, b) => a + b, 0) / l.length, clip = (p) => Math.min(Math.max(p, 0.5 / plays), 1 - 0.5 / plays);
const loss = (l, k) => mean(l.map((r) => -(r[4] * Math.log(clip(r[k])) + (1 - r[4]) * Math.log(1 - clip(r[k])))));
const brier = (l, k) => mean(l.map((r) => (r[k] - r[4]) ** 2));
const show = (name, l) => {
  const a = l.map((r) => r[2]), b = l.map((r) => r[3]), ma = mean(a), mb = mean(b);
  const corr = mean(a.map((x, i) => (x - ma) * (b[i] - mb))) / Math.sqrt(mean(a.map((x) => (x - ma) ** 2)) * mean(b.map((x) => (x - mb) ** 2)));
  console.log(`${name.padEnd(22)} ${String(l.length).padStart(5)} balls  r ${corr.toFixed(3)}  mean gap ${(100 * mean(l.map((r) => Math.abs(r[2] - r[3])))).toFixed(1)} points, engine ${(100 * (ma - mb)).toFixed(1)} higher for the side batting first` +
    `  Brier engine ${brier(l, 2).toFixed(4)} WPA ${brier(l, 3).toFixed(4)}  log loss ${loss(l, 2).toFixed(4)} ${loss(l, 3).toFixed(4)}`);
};
show('all', rows); show('first innings', rows.filter((r) => !r[0])); show('chase', rows.filter((r) => r[0])); show('chase, last five overs', rows.filter((r) => r[0] && r[1] >= 15));
for (let d = 0; d < 10; d++) { const l = rows.filter((r) => Math.min(Math.floor(r[2] * 10), 9) === d); if (l.length) console.log(`  engine ${10 * d}-${10 * d + 10}%: said ${(100 * mean(l.map((r) => r[2]))).toFixed(1)}, happened ${(100 * mean(l.map((r) => r[4]))).toFixed(1)}, WPA said ${(100 * mean(l.map((r) => r[3]))).toFixed(1)}  (${l.length})`); }
