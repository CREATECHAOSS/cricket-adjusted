// node scripts/test_scout.js   (also run by test_scout.py)
'use strict';
const assert = require('assert'), fs = require('fs'), path = require('path'), root = path.join(__dirname, '..');
const T = require('../assets/scout.js'), raw = () => JSON.parse(fs.readFileSync(path.join(root, 'data', 'scout', 'scout.json'), 'utf8')), d = T.load(raw());
assert.strictEqual(T.search(d, 'bethell')[0].name, 'JG Bethell'); assert.strictEqual(T.search(d, ' ').length, 0);
for (const g of ['young', 'late', 'blank']) { const r = T.today(d, g, 23); assert(r.length && r.every((x, i) => !i || r[i - 1].p >= x.p)); if (g !== 'blank') assert(r.every((x) => (x.age < 24) === (g === 'young') && !!x.star === (g === 'late'))); }
assert(T.today(d, 'blank', 20)[0].p > T.today(d, 'blank', 33)[0].p);
assert(T.past(d, 2015).length > 20 && T.misses(d, true).every((x) => x.r[7] < 30) && T.misses(d, false).every((x) => x.r[7] >= 30));

function page(hash) {
  const all = {}, errors = [];
  const el = (id) => { const o = {id, dataset: {}, attrs: {}, on: {}, innerHTML: '', textContent: '', value: '', hidden: false, addEventListener: (k, f) => { (o.on[k] = o.on[k] || []).push(f); }, setAttribute: (k, v) => { o.attrs[k] = String(v); }, removeAttribute() {}, querySelectorAll: () => [], scrollIntoView() {}}; return o; };
  const document = {getElementById: (id) => (all[id] = all[id] || el(id))}, location = {hash};
  new Function('window', 'document', 'fetch', 'matchMedia', 'innerWidth', 'console', 'location', 'history', 'module', fs.readFileSync(path.join(root, 'assets', 'scout.js'), 'utf8'))(
    {SCOUT_DATA: 'x', addEventListener() {}}, document, () => Promise.resolve({ok: true, json: () => Promise.resolve(raw())}), () => ({matches: true}), 400, {error: (e) => errors.push(e)}, location, {replaceState() {}}, undefined);
  const $ = (id) => document.getElementById('sc-' + id);
  return {$, errors, click: (id, data) => $(id).on.click.forEach((f) => f({target: {closest: () => ({dataset: data, setAttribute() {}})}})), change: (id, v) => $(id).on.change.forEach((f) => f({target: {value: v}})),
    clean(where) { for (const [k, o] of Object.entries(all)) { const bad = (o.innerHTML + o.textContent).match(/.{0,40}(undefined|NaN|\bnull\b|Infinity|\[object).{0,20}/); assert(!bad, `${where} ${k}: ${bad && bad[0]}`); } }};
}
const settle = () => new Promise((r) => setTimeout(r, 60));
(async () => {
  const p = page(''); await settle();
  assert.deepStrictEqual(p.errors, []); p.clean('start');
  assert.strictEqual(p.$('name').textContent, 'KL Rahul'); assert(/gave him <b>\d+%/.test(p.$('line').innerHTML) && /star/.test(p.$('line').innerHTML));
  assert(/Failed/.test(p.$('test').innerHTML));
  for (const g of ['late', 'blank', 'young']) { p.click('group', {g}); p.clean(g); }
  for (const y of [1995, 2012, 2022, 2024, 2026]) { p.change('year', String(y)); p.clean(y); }
  d.all.forEach((m, i) => { if (i % 7 === 0 || m.by) { p.click('past', {m: m.id}); p.clean(m.name); } });
  const q = page(`#${d.unknown[0][0]}`); await settle(); assert(/isn’t on file/.test(q.$('line').textContent)); q.change('age', '30'); assert(/If he’s 30/.test(q.$('line').textContent));
  // a name typed before the file has loaded is found when it arrives
  const r = page(''); r.$('q').value = 'kohli'; await settle(); assert(!r.$('hits').hidden && /Kohli/.test(r.$('hits').innerHTML));
  console.log('scout page ok');
})().catch((e) => { console.error(e); process.exit(1); });
