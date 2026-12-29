// Plays readers through At Your Age's own sums for your_age_check.py: node your_age_try.js TODAY BIRTHDAY...
const A = require('../assets/your-age.js'), D = require('../data/your-age/men.json'), L = require('../data/your-age/greats.json');
const [now, ...born] = process.argv.slice(2);
console.log(JSON.stringify(born.map((b) => {
  const dob = A.day(b), age = A.day(now) - dob, G = A.groups(D, age), w = A.week(D, age), a = G.before.length, off = w.rows.map((r) => Math.abs(r[2] - age));
  return {parts: A.parts(dob, age), groups: [a, G.playing.length, G.finished.length, G.younger.length], since: A.since(D, dob), twins: A.twins(D, dob).map((i) => Math.abs(D.born[i] - dob)),
    older: D.things.slice(1).map((t) => A.older(t[3], age)), week: w.near ? [true, w.n, w.rows.length] : [false, 0, w.rows.length, off], nearest: A.nearest(D, age).map((r) => Math.abs(r[1] - age)),
    soon: A.soon(D, age).map((i) => D.n[i]), greats: L.map((g) => A.done(D, g, age)), lead: A.lead(D, age, G), share: A.share(D, a)};
})));
