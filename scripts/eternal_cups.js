// Plays the Eternal Cup many times for scripts/eternal.py: node scripts/eternal_cups.js data/eternal/cup.json 20000
const fs = require('fs'), C = require('../assets/eternal-core.js'), [, , file, times] = process.argv, F = JSON.parse(fs.readFileSync(file, 'utf8')), N = +times;
const quant = (l, q) => { const s = [...l].sort((a, b) => a - b), i = q * (s.length - 1), k = Math.floor(i); return s[k] + (i - k) * ((s[k + 1] ?? s[k]) - s[k]); };
const r4 = (x) => Math.round(x * 1e4) / 1e4, out = {};
for (const [name, rise] of Object.entries(JSON.parse(fs.readFileSync(0, 'utf8')))) {
  const K = C.Cup(F, rise), n = K.n, won = Array(n).fill(0), semi = Array(n).fill(0), last = Array(n).fill(0); let upsets = 0, fav = 0, favPoints = 0, r = C.random(C.seedOf('the eternal cup'));
  for (let i = 0; i < N; i++) {
    const c = K.play(K.draw(r), r); won[c.winner]++; for (const t of c.rounds[2]) semi[t.won]++; for (const t of c.rounds[3]) last[t.won]++;
    for (const t of c.rounds.flat()) { upsets += t.upset; fav += (t.p >= .5) === (t.won === t.a); }
    favPoints += K.score(c, K.favourites(c.order)).reduce((a, b) => a + b, 0);
  }
  // How far a side's chance would move if we knew exactly how good all 32 were: 1,000 guesses at that, each over 20 draws.
  r = C.random(C.seedOf('how unsure')); const sure = Array.from({length: n}, () => []);
  for (let i = 0; i < 1000; i++) { const off = K.strengths(r), s = Array(n).fill(0); for (let d = 0; d < 20; d++) K.exact(K.draw(r), off).forEach((p, k) => { s[k] += p / 20; }); s.forEach((p, k) => sure[k].push(p)); }
  out[name] = {win: won.map((x) => r4(x / N)), final: last.map((x) => r4(x / N)), semi: semi.map((x) => r4(x / N)), lo: sure.map((l) => r4(quant(l, .1))), hi: sure.map((l) => r4(quant(l, .9))), mean: sure.map((l) => r4(l.reduce((a, b) => a + b, 0) / l.length)), upsets: r4(upsets / N), favourites: r4(fav / N / (n - 1)), favPoints: r4(favPoints / N)};
}
console.log(JSON.stringify(out));
