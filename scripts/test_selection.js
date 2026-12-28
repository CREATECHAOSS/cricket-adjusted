// The browser's sums, printed for test_selection.py. Run by it, with Node.
'use strict';
const S = require('../assets/selection-core.js'), D = require('../data/selection/men.json'), out = {};
for (const [k, C] of Object.entries(D.comps)) for (const [name, club] of Object.entries(C.clubs)) {
  const squad = S.men(club, D.keys), xi = club.best.map((i) => squad[i]), s = S.shares(xi, D.faced), five = xi.slice(0, 5), rest = S.best(squad, C, D.faced, five);
  out[`${k}|${name}`] = {worth: S.worth(xi, D.faced), bat: s.bat, bowl: s.bowl, legal: S.legal(xi, C, squad), kept: five.every((q) => rest.includes(q)) && rest.length === C.names, even: S.chance(C, S.lead(C, club, xi, club, xi, '', D.faced))};
}
// a small squad, where every eleven can be tried
const C = {...D.comps.SMA, names: 11}, club = Object.values(C.clubs).filter((c) => c.men.length <= 17).sort((a, b) => b.men.length - a.men.length)[0], squad = S.men(club, D.keys);
let top = -Infinity;
(function go(i, xi) { if (xi.length === 11) { if (S.legal(xi, C, squad)) top = Math.max(top, S.worth(xi, D.faced)); return; } if (squad.length - i < 11 - xi.length) return; go(i + 1, [...xi, squad[i]]); go(i + 1, xi); })(0, []);
out.every = [S.worth(S.best(squad, C, D.faced), D.faced), top];
out.phi = [S.phi(0), S.phi(1.2816), S.phi(-1.2816)];
console.log(JSON.stringify(out));
