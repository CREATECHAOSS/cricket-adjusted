// Holds The Timeless Test to real Tests.   node scripts/timeless_check.js PART OF PLAYS OUT.json FOLDS.json
// FOLDS.json is written by timeless_check.py: every match with both elevens, rated without that match. Prints nothing; timeless_check.py adds up.
'use strict';
const fs = require('fs'), path = require('path'), root = path.join(__dirname, '..');
const {Timeless, random} = require(path.join(root, 'assets', 'timeless-core.js')), read = (f) => JSON.parse(fs.readFileSync(f, 'utf8'));
const [part, of, plays, out, folds] = process.argv.slice(2), F = read(folds), file = read(path.join(root, 'data', 'timeless', 'players.json')), tables = read(path.join(root, 'data', 'timeless', 'tables.json'));
const at = (c) => file.cols.indexOf(c), rows = [];
for (const [k, fold] of F.entries()) {
  const T = Timeless({...file, games: [], players: file.players.map((r, i) => { const x = r.slice(); ['bat', 'rate', 'bowl', 'econ'].forEach((c, j) => { x[at(c)] = fold.players[i][j]; }); return x; })}, tables);
  fold.games.forEach((g, i) => {
    if (i % +of !== +part) return;
    const rng = random(1000 * k + i), xi = g.xi.map((l) => l.map((p) => T.players[p])), won = [0, 0], inns = [];
    for (let j = 0; j < +plays; j++) {
      const m = T.match(xi, {level: g.level, first: j % 2}, rng);
      if (m.result < 2) won[m.result]++;
      m.innings.forEach((n, q) => { const s = inns[q] = inns[q] || [0, 0, 0, 0]; s[0]++; s[1] += n.runs; s[2] += n.wickets; s[3] += n.over; });
    }
    rows.push({g: g.i, won, inns});
  });
}
fs.writeFileSync(out, JSON.stringify(rows));
