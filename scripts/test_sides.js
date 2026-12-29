// node scripts/test_sides.js   (also run by test_sides.py)
'use strict';
const assert = require('assert'), fs = require('fs'), path = require('path'), root = path.join(__dirname, '..');
const read = (n) => JSON.parse(fs.readFileSync(path.join(root, 'data', 'sides', `${n}.json`), 'utf8'));
const C = require(path.join(root, 'assets', 'sides-core.js')), odi = read('odi'), leagues = read('leagues');
const near = (a, b, tol = 1e-9) => assert(Math.abs(a - b) <= tol, `${a} is not ${b}`), Q = (y, q = 0) => (y - odi.from_) * 4 + q;

// Just enough of a page to run assets/sides.js: elements remember their HTML and their listeners.
function page() {
  const all = {}, waits = [];
  const el = (id) => {
    const o = {id, dataset: {}, style: {}, attrs: {}, on: {}, innerHTML: '', textContent: '', value: '', hidden: false, clientWidth: 1000, offsetWidth: 180};
    o.addEventListener = (k, f) => { (o.on[k] = o.on[k] || []).push(f); };
    o.setAttribute = (k, v) => { o.attrs[k] = String(v); };
    o.insertAdjacentHTML = (_, h) => { o.innerHTML += h; };
    o.querySelectorAll = () => []; o.scrollIntoView = () => {}; o.remove = () => {};
    o.getBoundingClientRect = () => ({left: 0});
    const kids = {}; o.querySelector = (s) => (kids[s] = kids[s] || el(`${id} ${s}`));
    return o;
  };
  const only = [el('best list'), el('series'), el('home')]; only.forEach((o) => { o.dataset.only = 'ODI'; });
  const document = {getElementById: (id) => (all[id] = all[id] || el(id)), querySelectorAll: (s) => (s.includes('data-only') ? only : s === '.gs-wait' ? waits : [])};
  const window = {SidesCore: C, SIDES_DATA: {odi: 'odi', leagues: 'leagues', check: 'check'}, addEventListener() {}};
  const errors = [], run = new Function('window', 'document', 'fetch', 'innerWidth', 'matchMedia', 'console', fs.readFileSync(path.join(root, 'assets', 'sides.js'), 'utf8'));
  run(window, document, (u) => Promise.resolve({ok: true, json: () => Promise.resolve(read(u))}), 1200, () => ({matches: true}), {error: (e) => errors.push(e)});
  const $ = (id) => document.getElementById('gs-' + id);
  return {$, only, errors, press: (id, data) => $(id).on.click.forEach((f) => f({target: {closest: (s) => (s === 'button' ? {dataset: data, setAttribute() {}} : null)}})), set: (id, value, kind = 'change') => { $(id).value = value; $(id).on[kind].forEach((f) => f({target: $(id)})); },
    clean() { for (const [k, o] of Object.entries(all)) assert(!/undefined|NaN|null|\[object/.test(o.innerHTML + o.textContent), `${k}: ${(o.innerHTML + o.textContent).match(/.{0,60}(undefined|NaN|null|\[object).{0,40}/)}`); }};
}

const tests = {
  'odds follow from the lead'() {
    near(C.chance(5, 0), .5); near(C.chance(5, .2) + C.chance(5, -.2), 1);
    const r = C.spread(5, .1, .05); assert(r.lo < r.p && r.p < r.hi);
    near(C.most(.5, 5), .5); near(C.most(1, 5), 1); near(C.most(.6, 3), .648);
  },
  'two sides against each other: turned round, the odds turn round'() {
    const k = Q(1986, 3), a = 'West Indies', b = 'England', m = C.meet(odi, a, b, k, ''), w = C.meet(odi, b, a, k, '');
    near(m.p + w.p, 1); near(m.lo + w.hi, 1); assert(m.p > .5);
    assert(C.meet(odi, a, b, k, a).p > m.p && C.meet(odi, a, b, k, b).p < m.p, 'home helps');
    near(C.meet(odi, a, b, k, b).p + C.meet(odi, b, a, k, b).p, 1);
    assert.strictEqual(C.meet(odi, a, a, k, ''), null); assert.strictEqual(C.meet(odi, a, 'Bangladesh', k, ''), null, 'not in the same era');
  },
  'every moment on the slider has two sides or more'() {
    for (const g of [odi, ...Object.keys(leagues.comps).map((k) => C.league(leagues, k))]) for (const k of C.moments(g)) {
      const here = C.present(g, k); assert(here.length > 1); assert(C.meet(g, here[0].t, here[1].t, k, '').p >= .5);
    }
  },
  'a gap in the record is a gap in the line'() {
    assert.deepStrictEqual(C.pieces([{k: 1}, {k: 2}, {k: 5}]).map((p) => p.length), [2, 1]);
    for (const t of C.sides(odi)) { const l = C.line(odi, t); assert(l.every((p, i) => !i || p.k > l[i - 1].k), t); }
  },
  'a league’s first season is no peak'() {
    for (const k of Object.keys(leagues.comps)) { const g = C.league(leagues, k), p = C.peaks(g); assert.strictEqual(new Set(g.seasons).size, g.seasons.length); assert(p.length > 3 && p.every((x) => x.when !== g.seasons[0] && x.won <= x.n), k); assert(C.LEAGUES[k], k); }
  },
  async 'the page runs through every view'() {
    const p = page(); await new Promise((r) => setTimeout(r, 30));
    assert.deepStrictEqual(p.errors, []); p.clean();
    assert(/West Indies/.test(p.$('best').innerHTML) && /<path/.test(p.$('chart').innerHTML)); assert.strictEqual(p.$('moment').textContent, 'October 1986');
    assert(/Bangladesh<\/b> beat Australia/.test(p.$('upsets').innerHTML)); assert.strictEqual((p.$('proof').innerHTML.match(/Failed/g) || []).length, 2);
    p.press('list', {l: 'reigns'}); assert(/Australia/.test(p.$('best').innerHTML)); p.press('ties', {s: 'shock'}); p.press('where', {at: 'a'}); p.press('where', {at: 'b'});
    p.set('add', 'Kenya'); p.set('add', 'Netherlands'); p.set('when', '0', 'input'); p.set('when', String(C.moments(odi).length - 1), 'input'); p.clean();
    for (const x of ['pointermove', 'pointerdown']) p.$('chart').querySelector('svg').on[x].forEach((f) => f({clientX: 400}));
    p.$('chart').querySelector('svg').clientWidth = 1000; p.$('chart').querySelector('svg').on.pointermove[0]({clientX: 400});
    p.press('view', {v: 'LEAGUES'}); assert(p.only.every((o) => o.hidden)); assert(/>2020</.test(p.$('chart').innerHTML) && !/2007\/08/.test(p.$('chart').innerHTML));
    for (const k of Object.keys(leagues.comps)) { p.set('comp', k); assert(/<path|<circle/.test(p.$('chart').innerHTML), k); assert(/<tr>/.test(p.$('upsets').innerHTML), k); p.press('where', {at: 'a'}); p.clean(); }
    for (const t of C.sides(C.league(leagues, 'SMA')).slice(0, 5)) p.press('pick', {off: t});
    p.press('view', {v: 'ODI'}); p.clean(); assert(p.only.every((o) => !o.hidden)); assert.deepStrictEqual(p.errors, []);
  },
  'the page opens with the side it says was greatest': () => { const p = C.peaks(odi)[0]; assert.deepStrictEqual([p.t, String(p.when).slice(0, 4)], ['West Indies', '1986'], 'change the first words of src/sides_page.html'); },
};
(async () => { let n = 0; for (const [k, f] of Object.entries(tests)) { await f(); n++; if (process.argv.includes('-v')) console.log('ok', k); } console.log(`${n} tests passed`); })().catch((e) => { console.error(e); process.exit(1); });
