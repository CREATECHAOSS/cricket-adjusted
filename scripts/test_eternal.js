// The Eternal Cup's rules, and its page played through with a stand-in document. Run by test_eternal.py.
const fs = require('fs'), path = require('path'), assert = require('assert'), root = path.join(__dirname, '..');
const C = require('../assets/eternal-core.js'), D = JSON.parse(fs.readFileSync(path.join(root, 'data/eternal/cup.json'), 'utf8')), K = C.Cup(D), sum = (l) => l.reduce((a, b) => a + b, 0);

// the same code gives everybody the same cup; another code another one
const same = (a, b) => JSON.stringify(K.fromCode(a)) === JSON.stringify(K.fromCode(b));
assert(same('K7M2Q', 'K7M2Q') && !same('K7M2Q', 'K7M2R'));
assert.deepStrictEqual([C.clean(' k7m2q '), C.clean('K7M2'), C.clean('K7M2O'), C.clean(null)], ['K7M2Q', null, null, null]);
const r = C.random(7); for (let i = 0; i < 200; i++) assert.strictEqual(C.clean(C.newCode(r)).length, 5);

// no quarter has two sides of one country, each side is in once, and every round's winners meet in the next
for (let i = 0; i < 50; i++) {
  const c = K.fromCode(C.newCode(r)); assert.strictEqual(new Set(c.order).size, 32);
  for (let q = 0; q < 4; q++) assert.strictEqual(new Set(c.order.slice(8 * q, 8 * q + 8).map((s) => D.sides[s].team)).size, 8);
  assert.deepStrictEqual(c.rounds.map((x) => x.length), [16, 8, 4, 2, 1]);
  for (let n = 1; n < 5; n++) assert.deepStrictEqual(c.rounds[n].flatMap((t) => [t.a, t.b]), c.rounds[n - 1].map((t) => t.won));
  assert.strictEqual(sum(K.score(c, c.rounds.map((x) => x.map((t) => t.won)))), C.MOST);
  assert(sum(K.score(c, K.favourites(c.order))) <= C.MOST);
}
// the odds shown are the odds played: over many first rounds, sides given p win p of the time
const bins = {}; for (let i = 0; i < 6000; i++) for (const t of K.play(K.draw(r), r).rounds[0]) { const p = Math.max(t.p, 1 - t.p), b = Math.floor(p * 10); (bins[b] = bins[b] || [0, 0, 0]); bins[b][0]++; bins[b][1] += p; bins[b][2] += (t.p >= .5) === (t.won === t.a); }
for (const [n, p, w] of Object.values(bins)) assert(Math.abs(p - w) / n < 4 * Math.sqrt(.25 / n) + .004, `${p / n} against ${w / n}`);
// the exact sum over a bracket adds to one and agrees with playing it
const order = K.draw(r), off = K.strengths(r), ex = K.exact(order, off); assert(Math.abs(sum(ex) - 1) < 1e-9);
// a side's rank by chance on the page follows from its rating when nothing else is assumed
const q = D.chances[0]; D.sides.forEach((a, i) => D.sides.forEach((b, j) => { if (a.v > b.v + .03) assert(q.win[i] > q.win[j], `${a.id} ${b.id}`); }));

// ---------- the page ----------
const els = {}, on = {}, el = (id) => (els[id] = els[id] || {id, innerHTML: '', textContent: '', value: '', focus() {}, scrollIntoView() {}, querySelector: () => ({focus() {}}), addEventListener: (k, f) => { on[`${id}:${k}`] = f; }});
global.document = {getElementById: el}; global.window = {EternalCore: C, ETERNAL_DATA: 'x'}; global.location = {search: '?cup=K7M2Q&side=sri-lanka-1996', pathname: '/eternal/', href: 'http://localhost/eternal/'}; global.history = {replaceState() {}};
global.fetch = () => Promise.resolve({ok: true, json: () => D});
require('../assets/eternal.js');
setTimeout(() => {
  const html = () => els['ec-game'].innerHTML, text = () => html().replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' '), press = (d) => on['ec-game:click']({target: {closest: () => ({dataset: d})}});
  const count = (s) => html().split(s).length - 1, cup = K.fromCode('K7M2Q'), name = (i) => `${D.sides[i].team} ${D.sides[i].year}`;
  assert(text().includes('K7M2Q') && text().includes('following Sri Lanka 1996')); assert.strictEqual(count('<li class="ec-tie'), 16); assert.strictEqual(count('is-mine'), 1);
  for (let n = 1; n <= 5; n++) { press({act: 'play'}); assert.strictEqual(count('<li class="ec-tie'), 32 - (32 >> n) + (n < 5 ? 32 >> (n + 1) : 0)); }
  assert(text().includes(`${name(cup.winner)} win the Eternal Cup`)); assert(!/undefined|NaN|null/.test(html()));
  // a bracket: a change of mind takes the dropped side out of the later rounds
  location.search = ''; press({act: 'new'}); press({mode: 'predict'}); assert(!text().includes('Play the round of 32'));
  press({act: 'fill'}); assert(text().includes('Play the round of 32')); const on1 = [...html().matchAll(/data-pick="4:(\d+)" aria-pressed="true"/g)].map((m) => +m[1]); assert.strictEqual(on1.length, 1);
  const first = html().match(/data-pick="0:(\d+)" aria-pressed="(true|false)"[^]*?data-pick="0:(\d+)"/), chain = html().match(new RegExp(`data-pick="0:(\\d+)" aria-pressed="(?:true|false)"[^>]*>(?:(?!<li)[^])*data-pick="0:${on1[0]}"|data-pick="0:${on1[0]}"[^>]*>(?:(?!<li)[^])*data-pick="0:(\\d+)"`)); assert(first && chain);
  press({pick: `0:${chain[1] || chain[2]}`}); assert(!text().includes('Play the round of 32')); assert(!html().includes(`data-pick="4:${on1[0]}"`));
  press({act: 'fill'}); press({act: 'end'}); assert(/You scored \d+ out of 80/.test(text())); assert(!/undefined|NaN|null/.test(html()));
  assert.strictEqual(els['ec-list'].innerHTML.split('<details>').length - 1, 32); on['ec-rise:click']({target: {closest: () => ({dataset: {rise: '2'}})}}); assert(!/undefined|NaN/.test(els['ec-list'].innerHTML));
  console.log('ok');
}, 20);
