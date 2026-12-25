// Writes data/last-over/days.json: which chase, and which six balls, everybody gets on each day of the year.
// node scripts/last_over_days.js. Written once: a new list would change days people have already played.
//
// Each day is chosen by how often an ordinary player wins it (timing about 0.055 seconds out, scripts/last_over_check.js): most
// Mondays, one Sunday in six. No chase comes back within 200 days.
'use strict';
const fs = require('fs'), path = require('path'), {L, D, chance} = require('./last_over_check.js');
const FIRST = '2026-12-25', DAYS = 366, REST = 200, WANT = [0.17, 0.76, 0.66, 0.56, 0.46, 0.37, 0.27];      // Sunday first
function build() {
  const r = L.random(1225), used = new Map(), days = [], start = new Date(`${FIRST}T00:00:00Z`).getUTCDay();
  for (let i = 0; i < DAYS; i++) {
    const want = WANT[(start + i) % 7];
    for (;;) {
      const c = D.chases[Math.floor(r() * D.chases.length)], seed = Math.floor(r() * 1e6);
      if (i - (used.has(c.id) ? used.get(c.id) : -REST) < REST || Math.abs(chance(c, seed, 25) - want) > 0.13 || Math.abs(chance(c, seed, 150) - want) > 0.045) continue;
      used.set(c.id, i); days.push([c.id, seed]);
      break;
    }
  }
  return {first: FIRST, days};
}
module.exports = {WANT};
if (require.main === module) {
  const d = build();
  fs.writeFileSync(path.join(__dirname, '..', 'data', 'last-over', 'days.json'), JSON.stringify(d) + '\n');
  console.log(`${d.days.length} days from ${d.first}`);
}
