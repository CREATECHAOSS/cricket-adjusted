// Beat the Model: node scripts/test_beat.js
'use strict';
const assert = require('assert'), fs = require('fs'), path = require('path'), vm = require('vm');
const root = path.join(__dirname, '..'), C = require('../assets/beat-core.js'), L = require('../assets/ledger.js');
const read = (f) => JSON.parse(fs.readFileSync(path.join(root, f), 'utf8'));
let seed = 7;
const rand = () => { seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
const near = (a, b, e, m) => assert(Math.abs(a - b) <= e, `${m || ''} ${a} v ${b}`), mean = (v) => v.reduce((a, b) => a + b, 0) / v.length;
const KINDS = ['tests', 't20is', 'mid-tests', 'mid-odis', 'mid-t20s'];

// the score: the figures the page quotes, and honesty is the best policy
near(C.score([1, 0, 0], 0), 100, 1e-9); near(C.score([1, 0, 0], 2), 0, 1e-9); near(C.score([.5, 0, .5], 2), 75, 1e-9); near(C.score([1 / 3, 1 / 3, 1 / 3], 1), 66.667, .01);
for (const truth of [[.7, 0, .3], [.2, .5, .3], [.95, 0, .05]]) {
  const worth = (p) => truth.reduce((s, t, k) => s + t * C.score(p, k), 0), best = worth(truth);
  for (let i = 0; i <= 20; i++) for (let j = 0; i + j <= 20; j++) assert(worth([i / 20, j / 20, 1 - (i + j) / 20]) <= best + 1e-9);
}
for (let d = 0; d <= 100; d += 7) for (let s = 0; s <= 100; s += 3) { const p = C.split(s, d); assert.strictEqual(p[0] + p[1] + p[2], 100); assert(p.every((v) => v >= 0)); }
assert.deepStrictEqual(C.split(70, 0), [30, 0, 70]);

// random pickers: any split of two sides averages 66.7, and of three results 50 + ... worked out below; always level scores 75
{
  const two = Array.from({length: 40000}, () => { const u = rand(); return C.score([u, 0, 1 - u], rand() < .6 ? 0 : 2); });
  near(mean(two), 200 / 3, .6, 'two results');
  const three = Array.from({length: 40000}, () => { const [x, y] = [rand(), rand()].sort((a, b) => a - b); return C.score([x, y - x, 1 - y], rand() < .3 ? 1 : 0); });
  near(mean(three), 58.333, .6, 'three results');          // E(1-p)^2 = 1/2 and E(p^2) = 1/6 twice: 100(1 - (1/2 + 1/3)/2)
}
// and on the real matches: a random picker scores what the sums say, and never looks better than us
for (const k of KINDS) {
  const A = read(`data/beat/${k}-answers.json`), Q = read(`data/beat/${k}.json`), check = read('data/beat/check.json')[k], test = Q[0].comp === 'TEST';
  assert.strictEqual(A.length, Q.length); assert.strictEqual(A.length, check.matches); assert(check.offered);
  near(mean(A.map((a) => C.score(a[1], a[0]))), check.score, .06, k);
  const picks = A.map(([y, ours]) => { const [d, u] = test ? [rand(), rand()].sort((a, b) => a - b) : [0, rand()]; return {p: test ? [d, u - d, 1 - u] : [u, 0, 1 - u], k: y, ours}; });
  const r = C.duel(picks); near(r.you, test ? 58.333 : 66.667, 6, k); assert.strictEqual(r.verdict, 'behind', k);
}

// a player as good as the model: called ahead or behind by luck in few games however often he looks. A better one is found out.
{
  const play = (skill) => {
    const picks = [];
    for (let i = 0; i < 400; i++) {
      const t = .15 + .7 * rand(), wob = () => Math.min(.97, Math.max(.03, t + .24 * (rand() - .5))), a = skill ? t : wob(), b = skill ? Math.min(.97, Math.max(.03, t + .8 * (rand() - .5))) : wob();
      picks.push({p: [a, 0, 1 - a], ours: [b, 0, 1 - b], k: rand() < t ? 0 : 2});
    }
    for (let n = C.NEED; n <= 400; n += 3) { const v = C.duel(picks.slice(0, n)).verdict; if (v !== 'luck') return v; }
    return 'luck';
  };
  const equal = Array.from({length: 400}, () => play(false)).filter((v) => v !== 'luck').length / 400;
  assert(equal <= .06, `false alarms ${equal}`);
  const better = Array.from({length: 60}, () => play(true)).filter((v) => v === 'ahead').length / 60;
  assert(better >= .9, `found ${better}`);
}

// confidence: the honest fit, the too sure are told so, and the words' figures are right
{
  const many = (n, said, truth) => Array.from({length: n}, () => ({p: [said, 0, 1 - said], ours: [.5, 0, .5], k: rand() < truth ? 0 : 2}));
  assert.strictEqual(C.confidence(many(29, .9, .5)).verdict, 'early');
  assert.strictEqual(C.confidence(many(300, .8, .5)).verdict, 'over');
  assert.strictEqual(C.confidence(many(300, .6, .9)).verdict, 'under');
  assert.strictEqual(C.confidence(many(300, .7, .7)).verdict, 'fits');
  const twenty = Array.from({length: 20}, (_, i) => ({p: [.2, 0, .8], k: i < 13 ? 2 : 0})), c = C.confidence(twenty);
  assert.strictEqual(c.bands.length, 1); assert.strictEqual(c.bands[0].yes, 13); near(c.bands[0].said, .8, 1e-9); near(c.bands[0].range[0], .466, .01); near(c.bands[0].range[1], .8, .01);
  assert.strictEqual(C.confidence([{p: [.5, 0, .5], k: 0}]).n, 0);
}

// coming matches: locked once the date begins anywhere, marked by the right match whichever way round it is written
{
  assert.strictEqual(C.lock('2027-01-10'), Date.UTC(2027, 0, 9, 10)); assert(C.open('2027-01-10', C.lock('2027-01-10') - 1)); assert(!C.open('2027-01-10', C.lock('2027-01-10')));
  const x = {g: 'T20I', comp: 'IPL', a: 'India', b: 'England', date: '2027-01-10', p: [.7, 0, .3], made: Date.UTC(2027, 0, 5)};
  const row = (when, what, chances, more) => ({group: 'T20I', comp: 'T20I', when, what, chances, result: 'England won', ...more}), noon = Date.UTC(2027, 0, 20);
  const got = C.settle(x, [row('2027-01-08', 'India v England', [[.9, 1], [.1, 0]]), row('2027-01-10', 'England v India', [[.4, 1], [.6, 0]]), row('2027-01-11', 'India v England', [[.9, 1], [.1, 0]])], '2027-01-18', noon);
  assert.strictEqual(got.state, 'settled'); assert.strictEqual(got.k, 2); assert.deepStrictEqual(got.ours, [.6, 0, .4]);
  assert.strictEqual(C.settle(x, [row('2027-01-11', 'India v England', [[.6, 1], [.4, 0]])], '2027-01-18', noon).k, 0);                       // a day late
  assert.strictEqual(C.settle(x, [row('2027-01-12', 'India v England', [[.6, 1], [.4, 0]])], '2027-01-18', noon).state, 'locked');
  assert.strictEqual(C.settle(x, [], '2027-01-30', noon).state, 'void'); assert.strictEqual(C.settle(x, [], '2027-01-01', Date.UTC(2027, 0, 6)).state, 'open');
  assert.strictEqual(C.settle({...x, made: C.lock(x.date)}, [row('2027-01-10', 'England v India', [[.4, 1], [.6, 0]])], '2027-01-18', noon).state, 'void');     // never after the lock
  const t = C.settle({...x, g: 'TEST', p: [.4, .3, .3]}, [row('2027-01-10', 'England v India', [[.2, 0], [.3, 1], [.5, 0]], {group: 'TEST', comp: 'TEST'})], '2027-01-18', noon);
  assert.strictEqual(t.k, 1); assert.deepStrictEqual(t.ours, [.5, .3, .2]);
  const l = {...x, g: 'LEAGUES', a: 'IPL|Royal Challengers Bangalore', b: 'IPL|Mumbai Indians'}, bold = {group: 'LEAGUES', comp: 'IPL'};
  assert.strictEqual(C.settle(l, [row('2027-01-10', 'Royal Challengers Bengaluru v Mumbai Indians', [[.5, 0], [.5, 1]], bold)], '2027-01-18', noon).k, 2);
  assert.strictEqual(C.settle(l, [row('2027-01-10', 'Royal Challengers Bengaluru v Mumbai Indians', [[.5, 0], [.5, 1]], {...bold, comp: 'BBL'})], '2027-01-18', noon).state, 'locked');
}
// our odds for them are The Ledger's
for (const f of fs.readdirSync(path.join(root, 'data/ledger/frozen')).filter((v) => v.endsWith('-matches.json'))) {
  for (const [g, G] of Object.entries(read(`data/ledger/frozen/${f}`).groups)) {
    const s = Object.keys(G.sides);
    for (let i = 0; i < 200; i++) {
      const a = s[Math.floor(rand() * s.length)], b = s[Math.floor(rand() * s.length)], where = g === 'LEAGUES' ? Object.keys(G.sides[a].at)[0] : [a, b, ''][i % 3];
      if (a !== b) C.chances(g, G, a, b, where).forEach((v, j) => near(v, L.chances(g, G, a, b, {land: where, ground: where})[0][j], 1e-12, g));
    }
  }
}

// nothing in the questions gives an answer away: only these fields, no date or year, and the first-named side wins no more than its share
for (const k of KINDS) {
  const Q = read(`data/beat/${k}.json`), mid = k.startsWith('mid'), want = (mid ? ['comp', 'a', 'b', 'at', 'land', 'inns', 'overs'] : ['comp', 'a', 'b', 'at', 'land', 'home', 'fa', 'fb', 'ab']).join();
  Q.forEach((q) => { assert.strictEqual(Object.keys(q).join(), want); assert(!/(19|20)\d\d/.test(JSON.stringify(Object.values(q).filter((v) => typeof v === 'string'))), JSON.stringify(q)); });
  if (!mid) { const A = read(`data/beat/${k}-answers.json`).filter((a) => a[0] !== 1), w = A.filter((a) => a[0] === 0).length; assert(Math.abs(w - A.length / 2) < 2.6 * Math.sqrt(A.length) / 2, `${k} ${w} of ${A.length}`); }
}

// the page itself, on a stand-in: what it asks for and shows before the pick, and after
(async () => {
  const html = fs.readFileSync(path.join(root, 'src/beat_page.html'), 'utf8'), js = fs.readFileSync(path.join(root, 'assets/beat.js'), 'utf8'), asked = [], els = {}, store = {};
  const stub = (id) => ({id, hidden: false, textContent: '', _h: '', dataset: {}, style: {}, value: '', kids: {}, attrs: {}, setAttribute(k, v) { this.attrs[k] = v; }, focus() {}, scrollIntoView() {}, querySelectorAll(s) { return s === 'input' ? this.inputs() : []; },
    inputs() { return [...this._h.matchAll(/data-k="([ds])"/g)].map((m) => this.kids[m[1]] || (this.kids[m[1]] = {...stub(m[1]), dataset: {k: m[1]}})); },
    querySelector(s) { this.inputs(); const m = s.match(/data-(\w)="(\w)"/); if (!m) return this.inputs()[0]; if (m[1] === 'k') return this.kids[m[2]]; return this._h.includes(`data-${m[1]}="${m[2]}"`) ? this.kids[m[1] + m[2]] || (this.kids[m[1] + m[2]] = stub(s)) : null; },
    get innerHTML() { return this._h; }, set innerHTML(v) { this._h = v; this.kids = {}; }});
  for (const m of js.matchAll(/\$\('([\w-]+)'\)/g)) assert(html.includes(`id="${m[1]}"`), `no ${m[1]} on the page`);
  for (const m of html.matchAll(/id="([\w-]+)"/g)) els[m[1]] = stub(m[1]);
  const F = {files: {}, counts: {}, ledger: 'data/ledger/ledger.json', frozen: 'data/ledger/frozen/', marked: 'data/ledger/marked/', full: ['India', 'England', 'Australia'], fixtures: []};
  for (const k of KINDS) { F.counts[k] = read(`data/beat/${k}.json`).length; for (const f of [k, `${k}-answers`]) F.files[f] = `data/beat/${f}.json`; }
  const win = {BeatCore: C, BEAT: F, location: {href: 'https://x/beat/#a'}, localStorage: {getItem: (k) => store[k] || null, setItem: (k, v) => { store[k] = v; }}};
  const wait = () => new Promise((r) => setTimeout(r, 30));
  vm.runInNewContext(js, {window: win, document: {getElementById: (id) => els[id]}, navigator: {}, Date: class extends Date { constructor(...a) { super(...(a.length ? a : [Date.UTC(2027, 0, 2)])); } static now() { return Date.UTC(2027, 0, 2); } }, Math, JSON, Promise, Set, Object, Array, Error, String,
    fetch: (f) => { asked.push(f); return Promise.resolve({ok: true, json: () => Promise.resolve(read(f.split('?')[0]))}); }});
  await wait();
  for (const kind of KINDS) {
    els['bm-kind'].onchange({target: {value: kind}}); await wait();
    assert(!asked.some((f) => f.includes(`${kind}-answers`)), `${kind}: the answers were asked for before a pick`);
    const shown = () => Object.values(els).map((e) => e.textContent + e.innerHTML).join(' '), was = shown(), Q = read(`data/beat/${kind}.json`), A = read(`data/beat/${kind}-answers.json`);
    const i = Q.findIndex((q) => `${q.a} v ${q.b}` === els['bm-title'].textContent && els['bm-place'].textContent.includes(q.at)); assert(i >= 0);
    assert(els['bm-after'].hidden && !/\bwon by|Drawn/.test(was), kind);
    els['bm-lock'].onclick(); await wait();
    assert(asked.some((f) => f.includes(`${kind}-answers`)));
    const rec = JSON.parse(store['beat-the-model-1']).past.at(-1);
    assert.strictEqual(rec.kind, kind); assert.deepStrictEqual(rec.ours, A[rec.i][1]); assert.strictEqual(rec.k, A[rec.i][0]); assert(!els['bm-after'].hidden && els['bm-result'].textContent.length > 3);
    if (A[rec.i][3]) assert(!was.includes(A[rec.i][3]));
    near(rec.p.reduce((a, b) => a + b, 0), 1, 1e-9);
  }
  assert(els['bm-nums'].innerHTML.includes('>5<'));
  els['bm-kind'].onchange({target: {value: 'mid-tests'}}); await wait();
  for (let i = 0; i < 28; i++) { els['bm-lock'].onclick(); await wait(); els['bm-another'].onclick(); await wait(); }                      // to a verdict, in words
  assert(/You’re [\d.]+ (behind|ahead) on average\. The true gap is likely between [\d.]+( ahead| behind)? and [\d.]+ (behind|ahead)\./.test(els['bm-luck'].innerHTML), els['bm-luck'].innerHTML);
  els['bm-date'].value = '2027-01-02'; els['bm-save'].onclick();
  assert(/locked/.test(els['bm-save-note'].textContent) && !JSON.parse(store['beat-the-model-1']).coming.length);        // begun somewhere already
  els['bm-date'].value = '2027-01-20'; els['bm-save'].onclick();
  assert.strictEqual(JSON.parse(store['beat-the-model-1']).coming.length, 1); assert(els['bm-mine-list'].innerHTML.includes('Open.') && els['bm-mine-list'].innerHTML.includes('The model:'));
  console.log('test_beat.js: all passed');
})().catch((e) => { console.error(e); process.exit(1); });
