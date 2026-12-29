// Away From Home: the page's words on the real files, then a run through the page with a stand-in for the browser.  node scripts/test_away.js
const assert = require('assert'), fs = require('fs'), path = require('path'), A = require('../assets/away.js');
const D = require('../data/away/page.json'), men = require('../data/away/men.json'), bad = /undefined|NaN|null|Infinity/;
let n = 0;
for (const m of men) for (const kind of Object.keys(m.k)) for (const to of Object.keys(m.k[kind].to)) {
  A.SIZES[kind].forEach((_, size) => {
    const e = A.expect(D, m, kind, to, size), w = [A.range(e, kind, size), A.why(m, kind, to), ...A.was(m, kind, to).flatMap((r) => A.did(r, kind))].join(' ');
    assert(e.lo < e.avg && e.avg < e.hi && !bad.test(w), `${m.n}: ${w}`);
    n += 1;
  });
}
for (const k of A.KINDS) assert(A.hard(D, k).length >= 10);
assert.strictEqual(A.did(['X', 2020, 90, 0, 1, 40], 'TEST_bat')[1], '90 runs in 1 innings, never out');
assert.strictEqual(A.did(['X', 2020, 90, 3, 200, 30], 'TEST_bowl')[1], '3 wickets for 90, at 30.0');
assert.deepStrictEqual(A.find(men, 'root').map((m) => m.n).filter((x) => x === 'Joe Root'), ['Joe Root']);
assert(!A.find(men, ' ').length && !A.find(men, 'zzzz').length);

// the page: every id it asks for is in the HTML, and picking works
const html = fs.readFileSync(path.join(__dirname, '../src/away_page.html'), 'utf8'), els = {};
const el = (id) => {
  assert(html.includes(`id="${id}"`), id);
  return els[id] || (els[id] = {on: {}, hidden: false, value: '', children: [], addEventListener(t, f) { this.on[t] = f; }, focus() {}});
};
const click = (id, data) => els[id].on.click({target: {closest: () => ({dataset: data})}});
global.document = {getElementById: el};
global.location = {hash: ''};
global.history = {replaceState() {}};
global.fetch = (u) => Promise.resolve({ok: true, json: () => Promise.resolve(u === 'p' ? D : men)});
global.window = global;
global.AWAY = {page: 'p', men: 'm'};
const src = fs.readFileSync(path.join(__dirname, '../assets/away.js'), 'utf8');
new Function('module', src)(undefined);
setTimeout(() => {
  assert(els['aw-who'].textContent.startsWith('Joe Root in Australia') && /about \d+$/.test(els['aw-avg'].textContent));
  els['aw-q'].value = 'bumrah';
  els['aw-q'].on.input();
  click('aw-hits', {i: '0'});
  assert.strictEqual(els['aw-who'].textContent, 'Jasprit Bumrah in Australia, Test matches, with the ball');
  click('aw-lands', {v: 'England'});
  click('aw-kinds', {v: 'ODI_bowl'});
  assert.strictEqual(els['aw-who'].textContent, 'Jasprit Bumrah in England, ODI matches, with the ball');
  els['aw-size'].value = '3';
  els['aw-size'].on.change();
  assert(els['aw-range'].textContent.includes('50 overs or more'));
  click('aw-jobs', {v: 'ODI_bowl'});
  assert(els['aw-bars'].innerHTML.includes('India') && !bad.test(els['aw-bars'].innerHTML));
  console.log(`${men.length} men, ${n} forecasts: all read well`);
}, 50);
