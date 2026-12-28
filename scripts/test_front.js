// "More on him": every link in data/players/links.json must open the right man on the page it leads to. Run by test_front.py.
const assert = require('assert'), fs = require('fs'), path = require('path');
const read = (f) => require('../assets/unpack.js')(JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', f + '.json'), 'utf8')));
const {links} = require('../assets/more-on-him.js'), W = require('../assets/wins-core.js');
const rows = read('players/links'), slugs = W.load(read('wins/players')).slugs, picks = new Map(read('selectors/players').map((p) => [p[1], p]));
const names = (f, k) => new Set(read(f)[k].map((p) => (typeof p === 'string' ? p : p[0])));
const careers = Object.fromEntries(['test', 'odi', 't20i'].map((f) => [f, names(`careers/${f}`, 'men')]));
const known = {tests: names('tests/tests_matchlevel', 'players'), IPL: names('white-ball/wb_ml_IPL', 'players'), T20I: names('white-ball/wb_ml_T20I', 'players'), ODI: names('white-ball/wb_ml_ODI', 'players'),
  'one-cricket': names('one-cricket/bowlers', 'players'), 'getting-in': names('settle/settle', 'players'), 'lost-years': new Set(read('lost-years/lost').gaps.map((g) => g.id))};
const twins = Object.fromEntries(['test-bat', 'test-bowl', 'odi-bat', 'odi-bowl'].map((g) => [g, names(`twins/${g}`, 'men')]));
const scout = read('scout/scout'), scouted = new Set([...Object.keys(scout.men), ...scout.unknown.map((r) => r[0])]);
const files = new Set(read('player/index').map((m) => m[1]));
const there = {
  player: (u) => files.has(u.hash.slice(1)),
  scout: (u) => scouted.has(u.hash.slice(1)),
  twins: (u) => { const [g, id] = u.hash.slice(1).split('/'); return twins[g].has(id); },
  wins: (u) => slugs.has(u.hash.slice(1)), selectors: (u) => { const [f, id] = u.hash.slice(1).split('/'); return picks.has(id) && picks.get(id)[2].some((w) => w[0].startsWith(f + '-')); },
  careers: (u) => careers[u.searchParams.get('f')].has(u.searchParams.get('p')), tests: (u) => known.tests.has(u.searchParams.get('player')) && u.hash === '#player',
  'white-ball': (u) => known[u.searchParams.get('format')].has(u.searchParams.get('player')) && u.hash === '#player',
  'one-cricket': (u) => known['one-cricket'].has(u.searchParams.get('p')), 'getting-in': (u) => known['getting-in'].has(u.searchParams.get('p')), 'lost-years': (u) => known['lost-years'].has(u.hash.slice(1)),
};
let n = 0;
for (const r of rows) {
  const from = r[2] ? ['wins', r[2]] : r[3] ? ['selectors', r[3].split('/')[1]] : r[7] ? ['getting-in', r[1]] : r[6] ? ['one-cricket', r[1]] : r[5] ? ['white-ball', r[1]] : r[9] ? ['twins', r[9].split('/')[1]] : r[10] ? ['lost-years', r[10]] : r[11] ? ['scout', r[11]] : ['tests', r[1]];
  const found = links(rows, ...from);
  assert(found.length, `${r[0] || r[1]} has no links from ${from[0]}`);
  for (const l of found) { n++; assert(there[l.page](new URL(l.href, 'https://x.test/a/')), `${r[0] || r[1]}: ${l.href}`); assert(l.page !== from[0]); }
}
assert.deepStrictEqual(links(rows, 'wins', 'nobody'), []);
assert.deepStrictEqual(links(rows, 'tests', ''), []);
console.log(`${n} links from ${rows.length} men all lead somewhere`);
