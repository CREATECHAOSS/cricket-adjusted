// The search box: what it offers for the things a reader types, on the site's own lists.
const assert = require('node:assert'), fs = require('node:fs'), path = require('node:path');
const F = require('../assets/find-man.js'), S = require('../assets/site-search.js'), read = (f) => JSON.parse(fs.readFileSync(path.join(__dirname, '../data', f), 'utf8'));
const p = read('page/search.json'), d = {men: read('player/index.json'), pages: p.pages, rated: p.rated};
assert.equal(d.rated.length, d.men.length);
const hits = (t) => S.hits(F, d, t), first = (t) => (hits(t)[0] || {}).u, has = (t, u) => assert(hits(t).some((h) => h.u === u), `${t}: ${JSON.stringify(hits(t).map((h) => h.u))}`);

// a man
for (const [t, u] of [['kohli', 'virat-kohli'], ['Virat Kohli', 'virat-kohli'], ['bradman', 'donald-bradman'], ['joe root', 'joe-root'], ['tendulkar', 'sachin-tendulkar']]) assert.equal(first(t), `player/#${u}`, t);
// two men, however they are joined
for (const t of ['kohli v anderson', 'Virat Kohli vs James Anderson', 'kohli against james anderson', 'kohli and james anderson', 'kohli, james anderson']) { has(t, 'player/#virat-kohli+james-anderson'); assert.equal(first(t), 'rivalry/#virat-kohli+james-anderson', t); }
has('warner broad'.replace(' ', ' v '), 'rivalry/#david-warner+stuart-broad');
has('tendulkar and lara', 'player/#sachin-tendulkar+brian-lara');
assert(!hits('kohli v tendulkar').some((h) => h.u === 'player/#virat-kohli+virat-kohli'));
// a page or a topic
for (const [t, u] of [['draws', 'long-game/'], ['World Cup', 'world-cup/'], ['rain', 'rain/'], ['bunnies', 'rivalry/'], ['the draft', 'draft/'], ['echoes', 'echoes/'], ['dls', 'rain/'], ['myths', 'myths/'], ['museum', 'museum/'], ['how it works', 'nerds/'], ['wtc final', 'wtc/'], ['auction', 'draft/']]) assert.equal(first(t), u, `${t}: ${first(t)}`);
has('draws', 'captains-call/'); has('ground', 'grounds/'); has('world cup 2027', 'world-cup/');
// the tabs' short names, and words a newcomer would try
for (const [t, u] of [['tests, over by over', 'long-game/'], ['drawn tests', 'unfinished/'], ['newcomers', 'scout/'], ['rain targets', 'rain/'], ['your way', 'greatest/'], ['in other formats', 'one-cricket/'], ['pick a side', 'selection/'], ['declarations', 'captains-call/'], ['games', 'draft/'], ['rankings', 'tests/'], ['best batsman', 'tests/'], ['birthday', 'today/'], ['6 degrees', 'degrees/'], ['win probability', 'long-game/'], ['simulator', 'timeless/'], ['allrounder', 'wins/'], ['umpires', 'nerds/']]) has(t, u);
// a question goes to Ask Cricket, word for word
for (const t of ['most runs in world cups', 'who has the best average in Australia?', 'Kohli against left-arm spin in ODI chases', 'highest strike rate in the IPL since 2020']) assert.equal(first(t), `ask/#q=${encodeURIComponent(t)}`, `${t}: ${first(t)}`);
// and asking is always on offer, once; nothing breaks on odd input
for (const t of ['kohli', 'rain', 'zzzz', 'v', '???', '+', '<b>', 'a v b v c', '%', 'x'.repeat(300)]) { const h = hits(t); assert.equal(h.filter((x) => x.u.startsWith('ask/#q=')).length, 1, t); assert(h.length <= 8); assert.equal(new Set(h.map((x) => x.u)).size, h.length); }
assert.deepEqual(hits('  '), []);
// every page is found by its own name
for (const q of d.pages) assert(hits(q[1]).some((h) => h.u === `${q[0]}/`), q[1]);
console.log('search: all good');
