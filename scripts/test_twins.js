// node scripts/test_twins.js   (also run by test_twins.py)
'use strict';
const assert = require('assert'), fs = require('fs'), path = require('path'), root = path.join(__dirname, '..');
const T = require('../assets/twins.js'), read = (n) => JSON.parse(fs.readFileSync(path.join(root, 'data', 'twins', `${n}.json`), 'utf8'));
const KEYS = ['test-bat', 'test-bowl', 'odi-bat', 'odi-bowl', 'page'];
const d = read('test-bat'), find = (n) => d.men.findIndex((m) => m[1] === n);
assert.strictEqual(d.men[T.search(d.men, 'dravid')[0]][1], 'Rahul Dravid');
assert.strictEqual(T.search(d.men, '  ').length, 0);
assert.strictEqual(T.rare(1), '1 pair in 10,000 is this close'); assert.strictEqual(T.rare(.98), '1 pair in 50 is this close'); assert.strictEqual(T.rare(.76), '24 pairs in 100 are this close');
assert.deepStrictEqual(T.parse('#odi-bowl/k:2041'), {fmt: 'odi', job: 'bowl', id: 'k:2041'}); assert.strictEqual(T.parse(''), null); assert.strictEqual(T.parse('#nonsense'), null);
assert(T.at(-9) === 0 && T.at(9) === 100 && T.at(0) === 50);
const a = d.men[find('Virender Sehwag')], same = T.compare(d.traits, a, a, true);
assert(same.both.some((r) => r.t[0] === 'speed' && r.a > 0) && !same.apart);

// just enough of a page to run the script
function page(hash) {
  const all = {}, errors = [], heard = {};
  const el = (id) => { const o = {id, dataset: {}, attrs: {}, on: {}, innerHTML: '', textContent: '', value: '', hidden: false, addEventListener: (k, f) => { (o.on[k] = o.on[k] || []).push(f); }, setAttribute: (k, v) => { o.attrs[k] = String(v); }, removeAttribute() {}, querySelectorAll: () => [], scrollIntoView() {}}; return o; };
  const document = {getElementById: (id) => (all[id] = all[id] || el(id)), querySelectorAll: () => []}, location = {hash};
  const window = {TWINS_DATA: Object.fromEntries(KEYS.map((k) => [k, k])), addEventListener: (k, f) => { heard[k] = f; }};
  new Function('window', 'document', 'fetch', 'matchMedia', 'console', 'location', 'history', 'module', fs.readFileSync(path.join(root, 'assets', 'twins.js'), 'utf8'))(
    window, document, (u) => Promise.resolve({ok: true, json: () => Promise.resolve(read(u))}), () => ({matches: true}), {error: (e) => errors.push(e)}, location, {replaceState: (x, y, h) => { location.hash = h; }}, undefined);
  const $ = (id) => document.getElementById('tw-' + id);
  return {$, errors, location, heard, click: (id, data) => $(id).on.click.forEach((f) => f({target: {closest: (s) => { const k = /data-(\w+)/.exec(s)[1]; return k in data ? {dataset: data, setAttribute() {}} : null; }}})),
    clean(where) { for (const [k, o] of Object.entries(all)) { const bad = (o.innerHTML + o.textContent).match(/.{0,40}(undefined|NaN|null|Infinity|\[object).{0,20}/); assert(!bad, `${where} ${k}: ${bad && bad[0]}`); } }};
}
const settle = () => new Promise((r) => setTimeout(r, 30));
(async () => {
  const p = page('');
  await settle();
  assert.deepStrictEqual(p.errors, []); p.clean('start');
  assert.strictEqual(p.$('name').textContent, 'Rahul Dravid');
  assert(/data-k="ball"/.test(p.$('lists').innerHTML) && /Failed/.test(p.$('next').innerHTML) && !/Passed/.test(p.$('next').innerHTML));
  const ball = d.twins.ball[find('Rahul Dravid')][0][0];
  p.click('lists', {t: String(ball), k: 'ball'}); assert(/Ball by ball/.test(p.$('traits').innerHTML)); p.clean('ball');
  for (const [f, j] of [['test', 'bowl'], ['odi', 'bowl'], ['odi', 'bat']]) {
    p.click('fmt', {f}); p.click('job', {j}); await settle(); p.clean(`${f} ${j}`);
    const g = read(`${f}-${j}`);
    for (let i = 0; i < g.men.length; i += 9) { p.click('odd', {m: String(i)}); p.clean(g.men[i][1]); }
  }
  // a name typed while the next list is still loading is looked up in that list, not the old one
  const r = page(''); await settle();
  r.click('job', {j: 'bowl'}); r.$('q').value = 'mcgrath'; r.$('q').on.input.forEach((f) => f());
  assert(r.$('hits').hidden && !/Nobody/.test(r.$('hits').innerHTML));
  await settle();
  assert(!r.$('hits').hidden && /Glenn McGrath/.test(r.$('hits').innerHTML));
  r.$('q').on.keydown.forEach((f) => f({key: 'Enter', preventDefault() {}}));
  assert.strictEqual(r.$('name').textContent, 'Glenn McGrath');
  const q = page('#odi-bowl/k:2041'); await settle();
  assert.strictEqual(q.$('name').textContent, 'Muthiah Muralidaran'); assert.strictEqual(q.$('man').dataset.man, 'k:2041');
  console.log('twins page ok');
})().catch((e) => { console.error(e); process.exit(1); });
