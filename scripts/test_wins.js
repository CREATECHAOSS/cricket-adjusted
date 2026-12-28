// node scripts/test_wins.js   (also run by test_wins.py)
'use strict';
const assert = require('assert'), path = require('path'), root = path.join(__dirname, '..'), read = (n) => require('../assets/unpack.js')(require(path.join(root, 'data', 'wins', `${n}.json`)));
const C = require(path.join(root, 'assets', 'wins-core.js')), g = C.addYears(C.load(read('players')), read('years'));
const near = (a, b, tol = 1e-6) => assert(Math.abs(a - b) <= tol, `${a} is not ${b}`), man = (slug) => { const m = g.slugs.get(slug); assert(m, `${slug} is missing`); return m; };
const VIEWS = [...C.FORMATS, 'ALL'];
const tests = {
  'every link is its own, and the better-known namesake has the plain one'() {
    assert.strictEqual(g.slugs.size, g.men.length);
    assert(g.men.every((m) => /^[a-z0-9-]+$/.test(m.slug)));
    assert.strictEqual(man('imran-khan').first, 1971); assert.strictEqual(man('rashid-khan').teams[0], 'Afghanistan');
  },
  'all three formats together are the sum of the parts'() {
    const m = man('virat-kohli'), all = C.career(m, 'ALL'), parts = C.FORMATS.map((f) => C.career(m, f));
    for (const k of ['n', 'won', 'wins', 'bat', 'bowl', 'own', 'lost']) near(all[k], parts.reduce((s, p) => s + p[k], 0));
    near(all.half, Math.hypot(...parts.map((p) => p.half)));
    assert(all.half < parts.reduce((s, p) => s + p.half, 0), 'errors in different formats partly cancel');
  },
  'a heavier Test win moves only the Tests'() {
    const m = man('virat-kohli'), one = C.career(m, 'ALL', 1), three = C.career(m, 'ALL', 3);
    near(three.wins - one.wins, 2 * C.career(m, 'TEST').wins); assert.strictEqual(three.n, one.n);
    near(C.career(m, 'TEST', 3).wins, C.career(m, 'TEST', 1).wins);
    assert.strictEqual(C.career(man('donald-bradman'), 'ODI'), null);
  },
  'years add up to careers, for everyone in every format'() {
    for (const m of g.men) for (const f of C.FORMATS) {
      const c = C.career(m, f), ys = C.seasons(g, m, f);
      if (!c) { assert.strictEqual(ys.length, 0); continue; }
      for (const k of ['n', 'won', 'drew']) assert.strictEqual(ys.reduce((s, y) => s + y[k], 0), c[k], `${m.name} ${f} ${k}`);
      near(ys.reduce((s, y) => s + y.wins, 0), c.wins, .03); assert.strictEqual(ys[0].first, c.first); assert.strictEqual(ys.at(-1).last, c.last);
    }
  },
  'a line ends where the career does'() {
    const m = man('sachin-tendulkar');
    for (const v of VIEWS) { const p = C.curve(g, m, v), c = C.career(m, v); if (!c) continue; assert.strictEqual(p[0].wins, 0); assert.strictEqual(p.at(-1).n, c.n); near(p.at(-1).wins, c.wins, .05); near(p.at(-1).half, c.half, 1e-6); p.forEach((q, i) => assert(!i || q.half > p[i - 1].half, 'more matches, more doubt about the total')); }
  },
  'the best five years really are five, and the best'() {
    for (const m of g.men.slice(0, 200)) {
      const ys = C.seasons(g, m, 'ALL'), p = C.peak(g, m, 'ALL'); assert(p.last - p.first < 5);
      for (const y of ys) assert(ys.filter((z) => z.first >= y.first && z.first < y.first + 5).reduce((s, z) => s + z.wins, 0) <= p.wins + 1e-9, m.name);
    }
  },
  'every list is in order and keeps its places when searched'() {
    for (const view of VIEWS) for (const list of Object.keys(C.LISTS)) {
      const rows = C.board(g, {list, view, w: 1}), key = list === 'defeats' ? 'lost' : 'wins';
      rows.forEach((r, i) => { assert.strictEqual(r.place, i + 1); assert(!i || rows[i - 1][key] >= r[key]); assert(r.half > 0 && r.n > 0); });
    }
    const all = C.board(g, {list: 'careers', view: 'TEST', w: 1}), found = C.board(g, {list: 'careers', view: 'TEST', w: 1, find: 'shane warne'});
    assert.strictEqual(found.length, 1); assert.strictEqual(found[0].place, all.findIndex((r) => r.m === man('shane-warne')) + 1);
  },
  'filters do what they say'() {
    const rows = C.board(g, {list: 'careers', view: 'TEST', by: 'rate', least: 30, team: 'England', role: 'bowler', from: 1970, to: 1989});
    assert(rows.length > 3);
    for (const r of rows) { assert(r.n >= 30 && r.m.teams.includes('England') && C.role(r.m, 'TEST') === 'bowler'); const mid = (r.first + r.last) / 2; assert(mid >= 1970 && mid < 1990); }
  },
  'jobs'() {
    const jobs = {'ian-botham': 'all-rounder', 'garry-sobers': 'all-rounder', 'donald-bradman': 'batter', 'glenn-mcgrath': 'bowler', 'adam-gilchrist': 'keeper', 'jacques-kallis': 'all-rounder'};
    for (const [s, j] of Object.entries(jobs)) assert.strictEqual(C.role(man(s), 'TEST'), j, s);
  },
  'names are found by any part, with or without accents'() {
    assert.strictEqual(C.search(g, 'bradman', 'ALL')[0].slug, 'donald-bradman'); assert(C.search(g, 'de vill', 'ALL').includes(man('ab-de-villiers')));
    assert.strictEqual(C.search(g, 'BRADMAN', 'ODI').length, 0); assert.strictEqual(C.search(g, '  ', 'ALL').length, 0); assert.strictEqual(C.plain('Kané'), 'kane');
  },
  'the record splits into matches that add up'() {
    for (const m of g.men) for (const f of C.FORMATS) if (m.f[f]) {
      const o = C.without(m, f); near(o.kept + o.gone + o.drew + o.lost, o.n); assert(o.kept >= 0 && o.gone >= 0 && o.lost >= 0, m.name);
    }
  },
  'underrated and flattered are opposite ends'() {
    for (const f of C.FORMATS) for (const craft of ['bat', 'bowl']) {
      const a = C.underrated(g, f, craft), b = C.underrated(g, f, craft, 12, true);
      assert(a.of >= 90 && a.rows.length >= 5 && b.rows.length >= 5);
      for (const r of a.rows) assert(r.byAverage > r.byWins && r.wins > r.half); for (const r of b.rows) assert(r.byAverage < r.byWins);
    }
  },
  'four jobs share out everyone with enough matches'() {
    for (const f of C.FORMATS) { const k = C.kinds(g, f); assert.strictEqual(k.means.length, 4); assert.strictEqual(k.means.reduce((s, x) => s + x.n, 0), k.men.length); assert(k.both.length > 5); }
  },
};
let bad = 0;
for (const [name, run] of Object.entries(tests)) { try { run(); console.log('ok   ' + name); } catch (e) { bad++; console.log('FAIL ' + name + '\n     ' + e.message); } }
process.exit(bad ? 1 : 0);
