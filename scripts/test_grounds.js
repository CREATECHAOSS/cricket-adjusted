// node scripts/test_grounds.js   (also run by test_grounds.py)
'use strict';
const assert = require('assert'), fs = require('fs'), path = require('path'), root = path.join(__dirname, '..');
const read = (n) => JSON.parse(fs.readFileSync(path.join(root, 'data', 'grounds', `${n}.json`), 'utf8'));
const C = require(path.join(root, 'assets', 'grounds-core.js')), d = C.load(read('grounds')), men = read('men'), check = read('check');
const near = (a, b, tol = 1e-9) => assert(Math.abs(a - b) <= tol, `${a} is not ${b}`);

// Just enough of a page to run assets/grounds.js: elements remember their HTML and their listeners.
function page(hash = '', wide = 1000) {
  const all = {}, heard = {};
  const el = (id) => {
    const o = {id, dataset: {}, style: {}, attrs: {}, on: {}, innerHTML: '', textContent: '', value: '', hidden: false, clientWidth: wide, offsetWidth: 180};
    o.addEventListener = (k, f) => { (o.on[k] = o.on[k] || []).push(f); };
    o.setAttribute = (k, v) => { o.attrs[k] = String(v); }; o.removeAttribute = (k) => { delete o.attrs[k]; };
    o.insertAdjacentHTML = (_, h) => { o.innerHTML += h; };
    o.querySelectorAll = () => []; o.scrollIntoView = () => {}; o.append = () => {};
    o.getBoundingClientRect = () => ({left: 0, top: 0});
    const kids = {}; o.querySelector = (s) => (kids[s] = kids[s] || el(`${id} ${s}`));
    o.elements = {by: null, up: null, country: null, find: null}; if (id === 'gr-filters') for (const k in o.elements) o.elements[k] = document.getElementById(`filter ${k}`);
    return o;
  };
  const document = {getElementById: (id) => (all[id] = all[id] || el(id)), createElement: () => el('new')};
  const window = {GroundsCore: C, GROUNDS_DATA: {grounds: 'grounds', men: 'men', check: 'check'}, addEventListener: (k, f) => { heard[k] = f; }}, location = {hash};
  const errors = [], run = new Function('window', 'document', 'fetch', 'innerWidth', 'matchMedia', 'console', 'location', 'history', fs.readFileSync(path.join(root, 'assets', 'grounds.js'), 'utf8'));
  run(window, document, (u) => Promise.resolve({ok: true, json: () => Promise.resolve(read(u))}), 1200, () => ({matches: true}), {error: (e) => errors.push(e)}, location, {replaceState: (a, b, h) => { location.hash = h; }});
  const $ = (id) => document.getElementById('gr-' + id);
  const click = (o, data) => o.on.click.forEach((f) => f({target: {closest: (s) => { const k = /data-(\w+)/.exec(s); return k && k[1] in data ? {dataset: data, setAttribute() {}} : null; }}}));
  return {$, errors, location, heard, press: (id, data) => click($(id), data), open: (g, f) => click(document.getElementById('gr'), {g: String(g.i), ...(f && {f})}),
    filter: (k, v) => { document.getElementById(`filter ${k}`).value = v; $('filters').on.input.forEach((f) => f({})); },
    clean(where) { for (const [k, o] of Object.entries(all)) assert(!/undefined|NaN|null|Infinity|\[object/.test(o.innerHTML + o.textContent), `${where} ${k}: ${(o.innerHTML + o.textContent).match(/.{0,60}(undefined|NaN|null|Infinity|\[object).{0,40}/)}`); }};
}

const tests = {
  'par: an ordinary ground makes the ordinary total, a fast one more'() {
    near(C.par(d.meta, 0), d.meta.rates.T20.total); assert(C.par(d.meta, 100) > C.par(d.meta, 0) * 1.09 && C.par(d.meta, -100) < C.par(d.meta, 0) * .92);
    near(C.perOver(d.meta, 'ODI', 100), 1.1 * d.meta.rates.ODI.rpo);
  },
  'the table is in order, and a filter keeps the places'() {
    for (const f of Object.keys(C.FORMATS)) {
      const r = C.board(d, f); assert(r.every((x, i) => !i || x.v.runs.now[0] <= r[i - 1].v.runs.now[0]), f); assert.strictEqual(r[0].place, 1);
      const up = C.board(d, f, {up: true}); assert.strictEqual(up[0].v.runs.now[0], r[r.length - 1].v.runs.now[0]);
      const india = C.board(d, f, {country: 'India'}); assert(india.length > 5 && india.every((x) => x.g.country === 'India')); assert(india.some((x, i) => x.place !== i + 1));
    }
    assert.strictEqual(C.board(d, 'TEST', {find: 'lords'})[0].g.id, 'lords');
  },
  'the finder knows towns, countries and missing apostrophes'() {
    assert.strictEqual(C.search(d, 'lords', 'TEST')[0].id, 'lords'); assert.strictEqual(C.search(d, 'Bengal', 'T20')[0].id, 'chinnaswamy'); assert(C.search(d, 'sri lanka', 'ODI').every((g) => g.country === 'Sri Lanka')); assert.deepStrictEqual(C.search(d, ' ', 'ODI'), []);
  },
  'only what passed the test is on the page'() {
    for (const g of d.grounds) for (const [f, x] of Object.entries(g.f)) for (const k of Object.keys(x.v)) { assert(check.leanings[`${k}.${f}`].passed, `${k} ${f}`); assert(C.MEASURES[k], k); }
    assert(Object.keys(men).filter((k) => k.startsWith('TEST')).every((k) => men[k].every((r) => r.length === 7)), 'no fair averages for Tests'); assert.strictEqual(C.men(men, 'TEST', 'bat', 'av'), null);
  },
  'grounds that changed moved further than their range'() { const c = C.changed(d); assert(c.rows.length && c.rows.length < c.of && c.rows.every((r) => Math.abs(r.v) > r.half)); },
  'flattered and hard done by point the right way'() {
    for (const f of ['ODI', 'T20']) for (const by of ['av', 'rate']) {
      assert(C.men(men, f, 'bat', by, false)[0].d < 0 && C.men(men, f, 'bat', by, true)[0].d > 0); assert(C.men(men, f, 'bowl', by, false)[0].d > 0 && C.men(men, f, 'bowl', by, true)[0].d < 0);
    }
  },
  'halves are measured from the average ground'() {
    for (const k of Object.keys(d.lasts)) { const l = C.lasting(d, ...k.split('.')), w = l.pts.reduce((s, p) => s + p.n * p.a, 0); near(w, 0, 1e-6); assert(l.then > 0 && l.lo <= l.r && l.r <= l.hi, k); }
    for (const f of ['TEST', 'ODI', 'T20']) assert(C.lasting(d, 'runs', f).lo > 0 && C.lasting(d, 'first', f).lo < 0 && C.lasting(d, 'home', f).lo < 0, f);
  },
  async 'the page runs through every view and every ground'() {
    const p = page(); await new Promise((r) => setTimeout(r, 40));
    assert.deepStrictEqual(p.errors, []); p.clean('start');
    assert(/Chinnaswamy/.test(p.$('name').innerHTML) && /batting first/.test(p.$('hero').innerHTML)); assert(/failed/.test(p.$('verdicts').innerHTML));
    for (const f of ['TEST', 'ODI', 'T20']) {
      p.press('fmt', {f});
      for (const i of Object.keys(C.IDEAS)) { p.press('ideas', {i}); p.clean(i); assert(/<circle/.test(p.$('cloud').innerHTML)); }
      for (const j of ['bat', 'bowl']) for (const b of ['av', 'rate']) for (const z of ['', '1']) { p.press('job', {j}); p.press('by', {b}); p.press('way', {z}); p.clean(`${f} ${j} ${b}`); assert(/<tr>/.test(p.$('men').innerHTML)); }
      for (const by of ['runs', 'fours', 'bat', 'spinw', 'raw', 'n']) { p.filter('by', by); p.clean(by); }
      p.filter('find', 'nowhere at all'); assert(/No ground fits/.test(p.$('rows').innerHTML)); p.filter('find', '');
    }
    p.$('other').value = 'dubai'; p.$('other').on.change.forEach((f) => f({target: p.$('other')}));
    for (const g of d.grounds) { p.open(g); for (const f of Object.keys(g.f)) { p.press('fmt', {f}); for (const m of ['runs', 'fours']) { p.press('of', {m}); p.clean(g.id); } } assert(/<circle/.test(p.$('path').innerHTML), g.id); }
    p.$('path').onpointermove({clientX: 400}); p.$('path').onpointerleave(); p.$('cloud').onpointermove({target: {dataset: {p: 0}}, clientX: 9, clientY: 9});
    assert.deepStrictEqual(p.errors, []);
  },
  async 'a link opens its ground and format'() {
    const p = page('#lords+test', 340); await new Promise((r) => setTimeout(r, 40));
    assert(/Lord/.test(p.$('name').innerHTML) && /Tests/.test(p.$('name').innerHTML)); p.location.hash = '#leicester+test'; p.heard.hashchange(); assert(/T20s/.test(p.$('name').innerHTML), 'no Tests there, so it shows T20s'); p.clean('link');
  },
};
(async () => { let n = 0; for (const [k, f] of Object.entries(tests)) { await f(); n++; if (process.argv.includes('-v')) console.log('ok', k); } console.log(`${n} tests passed`); })().catch((e) => { console.error(e); process.exit(1); });
