// node scripts/test_settle.js
const fs = require('fs'), path = require('path'), assert = require('assert');
const at = (p) => path.join(__dirname, '..', p), read = (p) => JSON.parse(fs.readFileSync(at(p), 'utf8'));
const S = require(at('assets/settle-engine.js'))(read('data/settle/settle.json')), real = read('scripts/settle_fixture.json');
let n = 0;
const test = (name, f) => { f(); n++; console.log('ok', name); };

test('the page plays out an innings as the Python does', () => {
  for (const [name, v] of Object.entries(real)) {
    const p = S.play(S.named(name));
    [0, 10, 30].forEach((t, i) => assert(Math.abs(p.ahead[t] - v[i]) < .02, `${name} ${t}: ${p.ahead[t]} ${v[i]}`));
  }
});
test('chances are chances and a man in can only get out', () => {
  for (const m of S.men) {
    const p = S.play(m);
    assert(p.out.every((x) => x > 0 && x < .6) && p.here.every((x, t) => x >= 0 && (!t || x <= p.here[t - 1])), m.name);
    assert(p.ahead[0] > 0 && p.ahead[0] < 70 && p.length > 1, `${m.name} ${p.ahead[0]}`);
  }
});
test('harder to get out means longer in and more runs, all else equal', () => {
  const a = S.play(S.usual(3)), b = S.play({ ...S.usual(3), level: -.3 });
  assert(b.here[20] > a.here[20] && b.ahead[0] > a.ahead[0]);
});
test('coming in later leaves less to make', () => {
  const m = S.named('V Kohli');
  assert(S.play(m, 0).ahead[0] > S.play(m, 10).ahead[0] && S.play(m, 10).ahead[0] > S.play(m, 17).ahead[0]);
});
test('the danger in a T20 does not fall as he stays in', () => {
  const [mid, lo] = S.curve;
  assert(lo[10] > 1.2 && mid[20] >= mid[10] * .97 && mid[40] >= mid[20] * .97);
});
test('search finds a man by surname, and ranges hold the estimate', () => {
  assert.strictEqual(S.find('kohli')[0].name, 'V Kohli');
  assert.strictEqual(S.find('zzz').length, 0);
  for (const m of S.men) { const r = S.against(m); assert(r.lo <= r.mid && r.mid <= r.hi); }
});
console.log(n, 'passed');
