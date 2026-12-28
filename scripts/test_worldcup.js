// node scripts/test_worldcup.js   (also run by test_worldcup.py)
'use strict';
const assert = require('assert'), fs = require('fs'), path = require('path'), root = path.join(__dirname, '..');
const read = (n) => JSON.parse(fs.readFileSync(path.join(root, 'data', 'world-cup', `${n}.json`), 'utf8'));
const WC = require('../assets/worldcup-core.js'), D = read('cup'), past = read('past');
const near = (a, b, tol, m) => assert(Math.abs(a - b) <= tol, `${m}: ${a} is not ${b}`);

// 2027: the right number of sides at every stage of every run, and every match of the 57 (plus the Qualifier)
for (let i = 0; i < 200; i++) {
  const o = WC.play(D.cup, WC.rng(i)), n = (k) => Object.values(o.reach).filter((v) => v >= k).length, at = (s) => o.log.filter((g) => g.stage === s).length;
  assert.deepStrictEqual([1, 2, 3, 4, 5, 6].map(n), [14, 12, 7, 4, 2, 1]);
  assert.deepStrictEqual(['super series', 'group', 'super', 'semi-final', 'final'].map(at), [3, 30, 21, 2, 1]);
  assert.strictEqual(at('qualifier'), 20 + 9 + 1);
  assert.strictEqual(o.tables.super.reduce((s, q) => s + q.p, 0), 42);
  assert(o.log.every((g) => g.off || Number.isFinite(g.m)));
}
// the past formats: right number of semi-finalists, and carried points for the Super Six
for (const [y, p] of Object.entries(past)) for (let i = 0; i < 40; i++) {
  const o = WC.play(p.cup, WC.rng(i)), v = Object.values(o.reach);
  assert.strictEqual(v.filter((k) => k >= 4).length, 4, y); assert.strictEqual(v.filter((k) => k === 6).length, 1, y); assert(o.reach[o.winner] === 6 && o.reach[o.loser] === 5);
  if (p.cup.format === 'carry') { const per = {1999: 6, 2003: 6, 2007: 8}[y]; assert.strictEqual(o.tables.super.length, per); assert.strictEqual(o.log.filter((g) => g.stage === 'super').length, {1999: 9, 2003: 9, 2007: 24}[y]); }
}
// the published chances are what this code gives, and equal sides get equal chances
const o = WC.odds(D.cup, 20000, 5); for (const t in o) for (const j of [1, 2, 3, 4, 5]) near(o[t][j], D.odds[t][j], .018, `${t} ${j}`);
const flat = {sides: Object.fromEntries('abcdefgh'.split('').map((k) => [k, {s: 0, home: false}])), homeEdge: 0, spread: .3, unit: .15, off: 0, format: 'semis', groups: [['a', 'b', 'c', 'd'], ['e', 'f', 'g', 'h']]};
for (const v of Object.values(WC.odds(flat, 20000, 1))) near(v[5], .125, .01, 'equal');
// the nudge leaves a single match's chance where the forecast put it
{ const two = {...flat, sides: {...flat.sides, a: {s: 1.1, home: false}}}; let w = 0, n = 0; const r = WC.rng(9); for (let i = 0; i < 30000; i++) for (const g of WC.play(two, r).log) if (g.stage === 'group' && (g.a === 'a' || g.b === 'a')) { n++; w += (g.a === 'a') === (g.m > 0); } near(w / n, WC.chance(two, 'a', 'b'), .008, 'nudge'); }

// Just enough of a page to run assets/worldcup.js
const all = {}, el = (id) => { const o = {id, on: {}, innerHTML: '', textContent: '', hidden: false, elements: {}}; let val = '';
  Object.defineProperty(o, 'value', {get: () => { if (val) return val; const m = /<option value="([^"]*)"/.exec(o.innerHTML); return m ? m[1] : ''; }, set: (v) => { val = v; }});
  o.addEventListener = (k, f) => { (o.on[k] = o.on[k] || []).push(f); }; o.fire = (k, e = {}) => (o.on[k] || []).forEach((f) => f({preventDefault() {}, ...e})); return o; };
const document = {getElementById: (id) => (all[id] = all[id] || el(id))}, $ = (id) => document.getElementById('wc-' + id), errors = [];
$('swap').elements = {side: el('side'), out: el('out'), in: el('in')}; $('which').value = 'now';
const clean = (w) => { for (const [k, o] of Object.entries({...all, ...$('swap').elements})) { const t = o.innerHTML + o.textContent, m = /.{0,60}(undefined|NaN|null|Infinity|\[object).{0,40}/.exec(t); assert(!m, `${w} ${k}: ${m}`); } };
new Function('window', 'document', 'fetch', 'console', fs.readFileSync(path.join(root, 'assets', 'worldcup.js'), 'utf8'))({WC, WORLD_CUP_DATA: {cup: 'cup', past: 'past', check: 'check'}}, document, (u) => Promise.resolve({ok: true, json: () => Promise.resolve(read(u))}), {error: (e) => errors.push(e)});
const until = async (f) => { for (let i = 0; i < 2000 && !f(); i++) await new Promise((r) => setTimeout(r, 10)); assert(f()); };
(async () => {
  await until(() => $('honest').innerHTML || errors.length); assert.deepStrictEqual(errors, []); clean('start');
  if (process.argv[2]) console.log($('lead').innerHTML, '\n', $('rest').innerHTML, '\n', $('past-note').innerHTML, '\n', $('year-note').innerHTML, '\n', $('proof').innerHTML);
  assert(Object.values(D.odds).every((v) => v[5] < 1 / 3 && v[5] < .3) && Math.max(...Object.values(D.odds).map((v) => v[5])) > .2, 'the line at the top says three times in four');
  for (const y of Object.keys(past)) { $('years').fire('click', {target: {closest: () => ({dataset: {y}})}}); clean(y); }
  for (const w of ['now', ...Object.keys(past)]) { $('which').value = w; $('which').fire('change'); for (let i = 0; i < 5; i++) $('play').fire('click'); clean(`play ${w}`); }
  const f = $('swap').elements; f.side.value = 'India'; f.side.fire('change'); const [a, b] = [D.men.India[0], D.men.India[11]];
  assert(f.out.innerHTML.includes(a[0]) && f.in.innerHTML.includes(b[0]) && !f.in.innerHTML.includes(a[0]));
  $('swap').fire('submit'); await until(() => /After/.test($('moved').innerHTML)); clean('swap');
  assert(f.in.innerHTML.includes(a[0]) && f.out.innerHTML.includes(b[0]), 'they change places');
  const row = $('moved').innerHTML.split('<tr').find((r) => r.includes('is-on')).match(/([\d.]+)%/g).map(parseFloat); assert(b[4] >= a[4] || row[1] <= row[0], 'a better man out never helps'); if (process.argv[2]) console.log(row, a, b);
  $('undo').fire('click'); assert($('moved').innerHTML === '' && f.out.innerHTML.includes(a[0]));
  console.log('ok');
})().catch((e) => { console.error(e); process.exit(1); });
