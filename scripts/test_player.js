// The Player File: every man's page can be written, and says what the other pages' own code says. Run by test_player.py.
const assert = require('assert'), fs = require('fs'), path = require('path');
const read = (f) => require('../assets/unpack.js')(JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', f + '.json'), 'utf8')));
const F = require('../assets/find-man.js'), C = require('../assets/player-core.js'), W = require('../assets/wins-core.js'), S = require('../assets/selectors-core.js'), Settle = require('../assets/settle-engine.js'), {links} = require('../assets/more-on-him.js');
const index = read('player/index'), all = new Map(), near = (a, b, d, why) => assert(Math.abs(a - b) <= d, `${why}: ${a} and ${b}`);
for (let i = 0; i < 256; i++) { const k = i.toString(16).padStart(2, '0'); for (const [slug, f] of Object.entries(read(`player/${k}`))) { assert.strictEqual(C.shelf(slug), k, slug); all.set(slug, f); } }
assert.deepStrictEqual([...all.keys()].sort(), index.map((r) => r[1]).sort());
assert(all.size > 3500 && fs.statSync(path.join(__dirname, '..', 'data', 'player', 'index.json')).size < 3e5);

// Match Winners, by its own sums
const g = W.load(read('wins/players')); let n = 0;
for (const m of g.men) {
  const f = all.get(m.slug), c = W.career(m, 'ALL'), w = C.wins(f);
  assert.strictEqual(f.id, m.id); near(w.v, c.wins, 1e-6, m.slug); near(w.half, c.half, 1e-6, m.slug); assert.strictEqual(w.n, c.n);
  if (f.wy.length) near(f.wy[f.wy.length - 1][1], c.wins, .35, `${m.slug} by year`);
}
// Getting In, by its own innings
const T = new Settle(read('settle/settle'));
for (const f of all.values()) if (f.g) {
  const m = T.named(f.o || f.n) , r = T.against(m); n++;
  near(f.g[5], T.play(m).ahead[0], .051, f.n); near(f.g[6], T.play(T.usual(m.place)).ahead[0], .051, f.n);
  near(f.g[2], r.mid, .0006, f.n); near(f.g[3], r.lo, .0006, f.n); near(f.g[4], r.hi, .0006, f.n);
}
assert(n > 800, n);
// The Selectors, by its own count
const byId = new Map([...all.values()].map((f) => [f.id, f]));
for (const k of ['TEST-India', 'ODI-England', 'T20I-West-Indies']) {
  const file = read(`selectors/${k}`); let seen = 0;
  for (const [, id] of file.men) {
    const f = byId.get(id);
    if (!f) continue;
    const s = S.summary(S.career(file, id)), p = f.p[k]; seen++;
    assert.deepStrictEqual([p[0], p[3], p[4], p[5]], [s.picked, s.free, s.over, s.unseen], `${f.n} ${k}`);
    if (s.picked) { near(p[1], s.expected, .006, f.n); near(p[2], s.did, .006, f.n); }
  }
  assert(seen > 40, k);
}
// Every man's page: whole sentences, no holes, and links to him elsewhere
const rows = read('players/links');
for (const [slug, f] of all) {
  const told = C.facts(f), text = JSON.stringify(told.map((x) => [x.title, x.lines, (x.rated || []).map((r) => [C.trade(r), C.good(r)]), (x.matches || []).map((m) => [m.text, m.more, m.side || ''])])) + C.line(f);
  assert(!/undefined|NaN|null|Infinity|\[object/.test(text), `${slug}: ${text}`);
  assert(told.length || C.more(f).length || f.x, slug);
  for (const x of told) { assert(/^\.\.\/[a-z-]+\//.test(x.href) && x.link, slug); for (const l of x.lines) assert(/[.%)]$/.test(l), `${slug}: ${l}`); }
}
for (const slug of ['virat-kohli', 'donald-bradman', 'jasprit-bumrah']) {
  const there = new Set(links(rows, 'player', slug).map((l) => l.href)), said = C.facts(all.get(slug)).map((x) => x.href).filter((h) => /wins|twins|careers/.test(h));
  for (const h of said) assert(there.has(h) || /careers|twins/.test(h), h);
}
// Two men: the same answer whichever is named first, and only what both have
const pair = (a, b) => C.compare(all.get(a), all.get(b)), call = (d) => d.parts.flatMap((p) => p.rows.map((r) => [p.fmt, r.what, r.who]));
for (const [a, b] of [['virat-kohli', 'joe-root'], ['virat-kohli', 'donald-bradman'], ['jasprit-bumrah', 'shane-warne'], ['jg-bethell', 'donald-bradman']]) {
  const x = call(pair(a, b)), y = call(pair(b, a));
  assert.deepStrictEqual(x.map((r) => [r[0], r[1], r[2] ? 3 - r[2] : r[2]]), y, `${a} ${b}`);
}
assert(pair('virat-kohli', 'donald-bradman').notes[0].startsWith('They never played at the same time') && !pair('virat-kohli', 'joe-root').notes.some((t) => /same time/.test(t)));
assert.deepStrictEqual(pair('virat-kohli', 'donald-bradman').parts.map((p) => p.fmt), ['Tests']);
const low = C.compare({n: 'A', t: [], c: {TEST: [9, 2010, 2015, 0]}, r: [['TEST', 'bowl', 20, 18, 22, 5000]]}, {n: 'B', t: [], c: {TEST: [9, 2010, 2015, 0]}, r: [['TEST', 'bowl', 30, 28, 32, 5000]]});
assert.strictEqual(low.parts[0].rows.find((r) => /Bowling/.test(r.what)).who, 1);                     // fewer runs a wicket is better
// Afghanistan's men say what we lack of them, alone and side by side; nobody else does
assert(/a fifth of Afghanistan’s T20Is/.test(C.lacks(all.get('rashid-khan'))) && !C.lacks(all.get('virat-kohli')) && pair('rashid-khan', 'virat-kohli').notes.some((t) => /T20I figures here/.test(t)));
// The search box and addresses
const first = (q) => (F.search(index, q)[0] || [])[1];
assert.deepStrictEqual(['kohli', 'virat koh', 'V Kohli', 'jacob bethell', 'de villiers', 'zzz', ''].map(first), ['virat-kohli', 'virat-kohli', 'virat-kohli', 'jg-bethell', 'ab-de-villiers', undefined, undefined]);
assert.deepStrictEqual([F.parse('#virat-kohli'), F.parse('#a-b+c-d+e'), F.parse('#<b>'), F.parse('#%')], [['virat-kohli'], ['a-b', 'c-d'], [], []]);
console.log(`${all.size} men`);
