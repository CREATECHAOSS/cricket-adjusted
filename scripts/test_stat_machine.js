// The Stat Machine's sums and wording, on the published files. Run by test_stat_machine.py, or: node scripts/test_stat_machine.js
const assert = require('assert'), fs = require('fs'), path = require('path');
const C = require('../assets/stat-machine-core.js'), read = (f) => JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', 'stat-machine', f + '.json')));
const page = read('page'), map = read('map');
const near = (a, b, d) => assert(Math.abs(a - b) <= d, `${a} is not within ${d} of ${b}`);

near(C.below(0), .5, 1e-6); near(C.below(1.645), .95, 1e-4); near(C.below(-1), .1587, 1e-4);

for (const [k, g] of Object.entries(page.groups)) {
  const men = read('men-' + k);
  // A profile gives the same number as the lists of leaders
  g.rungs.forEach((r, j) => {
    for (const q of [...r.most, ...r.least]) {
      const p = C.profile(men, g.rungs, q.p)[j];
      near(p.value, r.rate ? Math.max(0, q.v) : q.v, .02 + .006 * r.sd); near(p.from, q.lo, .03 + .012 * r.sd); near(p.to, q.hi, .03 + .012 * r.sd);
      assert(p.lo <= p.e && p.e <= p.hi);
      if (p.clear) assert(p.says.startsWith(p.e > 0 ? r.top : r.bottom)); else assert(p.says.startsWith('Too close'));
      if (r.rate) assert(p.from >= 0);
    }
  });
  // A man is found by his surname, and typing nothing finds nobody
  const i = men.balls.indexOf(Math.max(...men.balls)), last = men.names[i].split(' ').pop();
  assert(C.find(men, last.toUpperCase()).includes(i), last);
  assert.deepStrictEqual(C.find(men, '  '), []);
  // Every dot is on the chart once, none on top of another
  const dots = C.piles(map[k], 60, 2, 5);
  assert.strictEqual(dots.length, map[k].length);
  assert.strictEqual(new Set(dots.map((d) => `${d.x} ${d.y}`)).size, dots.length);
  assert(dots.every((d) => d.x >= 0 && d.x < 60));
  assert(map[k].every((r) => r[0] >= 200 && r[0] <= 500), 'the axis runs from 100 to 100,000 balls');
  assert(page.known[k].every((x) => (x.ok ? x.half : x.least) >= 100 && (x.ok ? x.half : x.least) <= 100000));
}
const {rungs} = page.groups['T20-bat'], rate = rungs.find((r) => r.rate), gap = rungs.find((r) => !r.rate);
assert(!/[+−]/.test(C.show(rate, 5))); assert.strictEqual(C.show(gap, 5)[0], '+'); assert.strictEqual(C.show(gap, -5)[0], '−'); assert.strictEqual(C.show(gap, 0), C.show(gap, -.001));

assert.strictEqual(C.verdict({ok: true, t: [5, 5]}), 'real'); assert.strictEqual(C.verdict({ok: false, t: [3, 3]}), 'faint');
assert.strictEqual(C.verdict({ok: false, t: [5, -1]}), 'nothing'); assert.strictEqual(C.verdict({ok: false, t: [1, 1]}), 'nothing');
const joke = page.famous.find((f) => /Tuesday/.test(f.words));
assert(Object.values(joke.cells).every((c) => C.verdict(c) === 'nothing'), 'the joke found something');

// The page's search, with files that arrive when the test says so: a name typed before its list is there must still be found
(async () => {
  const all = {}, asked = {}, node = (tag) => {
    const o = {tag, style: {}, on: {}, kids: [], value: '', hidden: false, textContent: '', clientWidth: 0, className: ''};
    o.append = (...k) => { o.kids.push(...k); }; o.replaceChildren = (...k) => { o.kids = k; }; o.setAttribute = () => {};
    o.addEventListener = (k, f) => { (o.on[k] = o.on[k] || []).push(f); }; o.getBoundingClientRect = () => ({left: 0, top: 0, width: 0, height: 0}); o.querySelector = () => null; o.querySelectorAll = () => [];
    o.getContext = () => new Proxy({}, {get: () => () => ({width: 0}), set: () => true});
    return o;
  };
  const $ = (id) => (all[id] = all[id] || node(id)), walk = (e) => (e && e.kids ? [e, ...e.kids.flatMap(walk)] : [{tag: 'text', textContent: String(e), kids: []}]);
  const words = (e) => walk(e).map((x) => x.textContent).join(' '), press = (name) => walk($('sm-bar')).find((e) => e.tag === 'button' && words(e).trim() === name).on.click[0]({});
  const document = {getElementById: $, createElement: node, addEventListener() {}, documentElement: node('html'), body: node('body')}, errors = [];
  const names = Object.keys(page.groups), DATA = {page: 'page', map: 'map', men: Object.fromEntries(names.map((k) => [k, 'men-' + k]))};
  const fetch = (u) => new Promise((ok) => { asked[u] = () => ok({ok: true, json: () => Promise.resolve(read(u))}); });
  const rest = async () => { for (let i = 0; i < 20; i++) await new Promise((r) => setImmediate(r)); };
  const env = {window: {}, document, fetch, StatMachineCore: C, STAT_MACHINE_DATA: DATA, matchMedia: () => ({matches: false, addEventListener() {}}), innerWidth: 1000, devicePixelRatio: 1, addEventListener() {},
    getComputedStyle: () => ({getPropertyValue: () => '#000'}), location: {hash: ''}, history: {replaceState() {}}, console: {error: (e) => errors.push(e)}};
  new Function(...Object.keys(env), fs.readFileSync(path.join(__dirname, '../assets/stat-machine.js'), 'utf8'))(...Object.values(env));
  asked.page(); await rest(); assert.deepStrictEqual(errors, []);
  const type = (t) => { $('sm-find').value = t; $('sm-find').on.input.forEach((f) => f({})); };
  type('kohli');                                                   // neither the list nor the map has come
  assert($('sm-hits').hidden); asked['men-T20-bat'](); await rest();
  assert(!$('sm-hits').hidden && /Kohli/.test(words($('sm-hits'))), 'typed before the first list');
  press('Tests'); await rest();
  assert.strictEqual($('sm-find').value, '', 'another format starts a new search');
  type('pant'); assert($('sm-hits').hidden); asked['men-TEST-bat'](); await rest();
  assert(!$('sm-hits').hidden && /RR Pant/.test(words($('sm-hits'))), 'typed before the next list');
  assert.deepStrictEqual(errors, []);
})().catch((e) => { console.error(e); process.exit(1); });
