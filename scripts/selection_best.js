// Adds each side's best eleven to data/selection/men.json, and how many of its men can't be told from the next. Run by sel_page.py weekly.
'use strict';
const fs = require('fs'), path = require('path'), S = require('../assets/selection-core.js');
const file = path.join(__dirname, '..', 'data', 'selection', 'men.json'), D = JSON.parse(fs.readFileSync(file, 'utf8'));
for (const [k, C] of Object.entries(D.comps)) {
  let toss = 0, all = 0, last = 0;
  const gaps = [];
  for (const club of Object.values(C.clubs)) {
    const squad = S.men(club, D.keys), xi = S.best(squad, C, D.faced);
    if (!S.legal(xi, C, squad)) throw new Error('no legal eleven: ' + JSON.stringify(S.lacks(xi, C, squad)));
    club.best = xi.map((q) => q.i);
    club.gaps = [];                                            // points over the next man, and whether it's a toss-up
    for (const a of S.against(xi, squad, C, D.faced)) if (a.next) { all++; toss += a.toss; gaps.push(a.gap * C.scale * 25); club.gaps.push([+(a.gap * C.scale * 25).toFixed(2), +a.toss]); }
  }
  gaps.sort((a, b) => a - b);
  C.gaps = {men: all, toss, middle: +gaps[gaps.length >> 1].toFixed(2), most: +gaps[gaps.length - 1].toFixed(1), over: gaps.filter((g) => g >= 2).length};
  console.log(k, JSON.stringify(C.gaps));
}
fs.writeFileSync(file, JSON.stringify(D) + '\n');
