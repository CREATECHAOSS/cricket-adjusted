// Unpacks a file of balls with the page's own code and writes it out flat, for ask_check.py. With questions on stdin (JSON, a line each) it answers them instead.
const fs = require('fs'), path = require('path'), A = path.join(__dirname, '..'), C = require('../assets/ask-core.js');
const rd = (n) => JSON.parse(fs.readFileSync(path.join(A, 'data/ask', `${n}.json`), 'utf8'));
if (process.argv[2] === 'answer') {
  const who = rd('who'), held = {};
  for (const line of fs.readFileSync(0, 'utf8').split('\n').filter(Boolean)) {
    const q = JSON.parse(line);
    for (const f of Object.keys(held)) if (!C.files(q).includes(f)) delete held[f];
    for (const f of C.files(q)) if (!held[f]) held[f] = f.startsWith('balls') ? C.unpack(rd(f)) : rd(f);
    if (q.skip) {                                                         // matches the other table doesn't hold: dated year 0, so `from` leaves them out
      const no = new Set(q.skip);
      for (const D of Object.values(held)) if (D.games.id) D.games.id.forEach((x, g) => { if (no.has(String(x))) D.games.day[g] = '00000101'; });
      q.from = q.from || '1'; delete q.skip;
    }
    const a = C.answer(q, held, who);
    console.log(JSON.stringify(a.groups.map((g) => ({min: g.min, rows: (g.rows || g.bat.concat(g.bowl)).map((r) => [r.man, r.sub, r.v == null ? null : r.v, r.inns, r.r, r.b, r.o, r.team, r.m, r.w, r.d])}))));
  }
} else {
  const D = C.unpack(rd(`balls-${process.argv[2]}`)), N = D.S.length, out = new Int32Array(N * 12);
  let t = 0;
  for (let i = 0; i < D.n; i++) for (; t < D.start[i + 1]; t++) {
    const k = D.code[D.C[t]];
    out.set([D.inns.game[i], D.inns.n[i], D.men[D.S[t]], D.men[D.O[t]], D.men[D.W[t]], D.V[t], D.runs[D.C[t]], k[1], k[2], k[3], k[4], k[5]], t * 12);
  }
  fs.writeFileSync(process.argv[3], Buffer.from(out.buffer));
}
