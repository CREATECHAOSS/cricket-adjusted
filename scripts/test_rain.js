/* The Rain Rule: the engine against Python's answers, its promises, and the page's own code on a make-believe page. */
const assert = require('assert'), fs = require('fs'), path = require('path');
const at = (f) => path.join(__dirname, '..', f), D = JSON.parse(fs.readFileSync(at('data/rain/rain.json'), 'utf8'));
const { make } = require(at('assets/rain-engine.js')), R = make(D);

for (const [s, u, w, need, u2, chance, need2, score, total] of D.checks) {
  assert(Math.abs(R.chance(u, w, need, s + 1) - chance) < 1e-4);
  assert.strictEqual(R.needAfter(u, w, need, s + 1, u2), need2);
  assert(Math.abs(R.heading(u, w, score) - total) < .01);
}
// losing overs never moves our chance by more than a run is worth, and never makes the target bigger
for (let s = 120; s <= 240; s += 20) for (let bowled = 0; bowled <= 84; bowled += 12) for (let w = 0; w < 9; w += 2) {
  const m = R.begin({ runs: s }), score = Math.round(s * bowled / 125), left = 120 - bowled;
  let last = m.target;
  for (let lost = 6; lost <= left - 12; lost += 6) {
    const x = R.lose(m, { bowled, score, down: w, lost }), t = R.targets(x), need = x.target - score;
    assert(t.ours <= last, 'more overs lost, bigger target');
    last = t.ours;
    if (need > 1) {
      const was = R.chance(left, w, m.target - score, m.day), step = Math.abs(R.chance(left - lost, w, need - .5, m.day) - R.chance(left - lost, w, need + .5, m.day));
      assert(Math.abs(R.chance(left - lost, w, need, m.day) - was) <= step * .6 + 1e-3);
    }
  }
  // no overs lost: nothing changes; two breaks in a row are the same as one
  const none = R.targets(R.lose(m, { bowled, score, down: w, lost: 0 }));
  assert.deepStrictEqual([none.ours, none.dls, none.table, none.rate], [s + 1, s + 1, s + 1, s + 1]);
  if (left >= 36) {
    const one = R.targets(R.lose(m, { bowled, score, down: w, lost: 18 }));
    const two = R.targets(R.lose(R.lose(m, { bowled, score, down: w, lost: 6 }), { bowled, score, down: w, lost: 12 }));
    for (const k of ['ours', 'dls', 'table', 'rate']) assert(Math.abs(one[k] - two[k]) <= 1, k);
  }
}
// our rebuild of DLS lands on real targets: that is how these matches were let in
const balls = (o) => Math.floor(o) * 6 + Math.round(o % 1 * 10);
for (const r of D.matches) {
  const m = R.begin({ runs: r.s1, balls: r.b1, down: r.w1, stopped: r.kind === 'first cut' });
  const t = r.kind === 'stopped' ? R.stop(m, { bowled: r.b2, score: r.s2, down: r.w2 }) : R.targets(R.lose(m, { bowled: 0, score: 0, down: 0, lost: 120 - balls(r.target_overs) }));
  assert(Math.abs(t.dls - r.target) <= 2, r.mid);
}

// ---- the page ----
const all = {};
const el = (id) => all[id] = all[id] || {
  id, value: '', checked: false, hidden: false, innerHTML: '', textContent: '', dataset: {}, on: {}, attrs: {},
  setAttribute(k, v) { this.attrs[k] = v; }, removeAttribute(k) { delete this.attrs[k]; }, querySelectorAll: () => [], addEventListener(k, f) { this.on[k] = f; }
};
const html = fs.readFileSync(at('src/rain_page.html'), 'utf8'), ids = new Set([...html.matchAll(/id="([\w-]+)"/g)].map((m) => m[1]));
for (const m of html.matchAll(/<input id="([\w-]+)"[^>]*value="([^"]*)"/g)) el(m[1]).value = m[2];
global.document = { getElementById: (id) => { assert(ids.has(id), 'no such element: ' + id); return el(id); } };
global.window = { RAIN_DATA: 'x', RainRule: { make } };
global.fetch = () => Promise.resolve({ ok: true, json: () => Promise.resolve(D) });
require(at('assets/rain.js'));
setTimeout(() => {
  const press = (id, dataset) => el(id).on.click({ target: { closest: () => ({ dataset }) } }), out = () => el('rr-result').innerHTML;
  const clean = () => { for (const e of Object.values(all)) assert(!/undefined|NaN|\[object/.test(e.innerHTML + e.textContent), e.id); };
  assert(/to win in 15 overs/.test(out()));
  press('rr-try', { i: 1 });
  assert(/after 9 overs, 4 down/.test(out()) && /DLS, our rebuild<\/th><td>76<\/td><td>Tie/.test(out()), out());
  press('rr-try', { i: 2 });
  assert(/was heading for/.test(out()));
  el('rr-more').on.click();
  assert(/Before the chase, 7 overs lost/.test(el('rr-breaks').innerHTML) && el('rr-err').hidden && /to win in 12 overs/.test(out()), out());
  assert(/Against ours/.test(out()) && /easier|harder|the same/.test(out()));
  for (const id of ['rr-result', 'rr-new', 'rr-stopped']) assert(!/\d%/.test(el(id).innerHTML), `${id}: no side's chance is shown`);
  clean();
  el('rr-undo').on.click();
  el('rr-runs').value = 'abc';
  el('rr-form').on.input();
  assert(!el('rr-err').hidden && /whole number/.test(el('rr-err').textContent));
  press('rr-which', { which: 'table' });
  clean();
  assert.strictEqual((el('rr-new').innerHTML.match(/<li>/g) || []).length, 10);
  console.log('ok');
}, 20);
