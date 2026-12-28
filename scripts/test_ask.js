// Ask Cricket in Node: every question on file is read, counted and written out, and known answers come out right. Run by test_ask.py.
const assert = require('assert'), fs = require('fs'), path = require('path'), A = path.join(__dirname, '..');
const C = require('../assets/ask-core.js'), R = require('../assets/ask-read.js'), S = require('../assets/ask-say.js');
const rd = (n) => JSON.parse(fs.readFileSync(path.join(A, 'data/ask', `${n}.json`), 'utf8')), who = rd('who'), words = rd('words'), read = R.reader(who, words);
let held = {};
const get = (q) => { const need = C.files(q); if (Object.keys(held).length + need.length > 9) held = {}; for (const f of need) if (!held[f]) held[f] = f.startsWith('balls') ? C.unpack(rd(f)) : rd(f); return C.answer(q, held, who); };
const questions = fs.readFileSync(path.join(A, 'data/ask/questions.txt'), 'utf8').split('\n').filter(Boolean).map((l) => l.slice(0, l.lastIndexOf(' | ')));
const jobs = [];
for (const t of questions) {
  const r = read(t);
  if (r.cant) { assert(r.why, t); continue; }
  assert.deepStrictEqual(R.unlink(R.link(r.q, who), who), r.q, `its link gives another reading: ${t}`);
  const seen = new Set([...S.shown(r.q), ...(r.q.ids ? ['ids'] : []), ...(r.q.vs ? ['vs', 'vsId'] : [])]);
  for (const k of Object.keys(r.q)) assert(seen.has(k), `${k} isn't shown for: ${t}`);
  for (const k of S.shown(r.q)) assert(S.options(k, r.q, words).some((o) => o[0] === (r.q[k] || '')), `${k} has no choice for ${r.q[k]}: ${t}`);
  for (const f of r.q.fmt ? [r.q.fmt] : C.used(r.q)) if (f !== 'T20') jobs.push([f, {...r.q, fmt: f}, t]); else jobs.push([f, r.q, t]);
}
jobs.sort((a, b) => (a[0] < b[0] ? -1 : 1));
let n = 0;
for (const [f, q, t] of jobs) {
  if (f === 'T20' && n++ > 1 || !C.used(q).length) continue;                // all twelve T20 files at once: twice is enough
  const html = get(q).groups.map((g) => S.card(q, g, who, words)).join('');
  assert(html.includes('<h2') && !/undefined|NaN|null|Infinity|\[object/.test(html), `a hole in the answer to: ${t} (${f})\n${html.replace(/<[^>]+>/g, ' ').slice(0, 600)}`);
}
// records nobody argues about; those that can still be broken are only given a floor
const top = (q) => { const r = get(q).groups[0].rows[0]; return [r.man != null ? who[r.man][0] : r.men ? r.men.map((m) => who[m][0]).sort().join(' and ') : r.team, r.v]; };
assert.deepStrictEqual(top({what: 'hs', fmt: 'TEST', to: '2026'}), ['Brian Lara', 400]);
assert.deepStrictEqual(top({what: 'total', fmt: 'TEST', order: 'low', to: '2026'}), ['New Zealand', 26]);
assert.deepStrictEqual(top({what: 'stand', fmt: 'TEST', to: '2026'}), ['Kumar Sangakkara and Mahela Jayawardene', 624]);
assert.deepStrictEqual(top({what: 'fast100', fmt: 'ODI', to: '2026'}), ['AB de Villiers', 31]);
assert.deepStrictEqual(top({what: 'runs', fmt: 'TEST', to: '2013'}), ['Sachin Tendulkar', 15921]);
assert.deepStrictEqual(top({what: 'wkts', fmt: 'ODI', to: '2026'}), ['Muthiah Muralidaran', 534]);
// a strike rate leaves out innings whose balls weren't written down
const don = get({ids: [who.findIndex((r) => r[2] === 'donald-bradman')], fmt: 'TEST'}).groups[0].bat[0];
assert.strictEqual(don.r, 6996); assert.strictEqual(C.value(don, 'avg').v.toFixed(2), '99.94'); assert(C.value(don, 'sr').v < 62);
// what it must refuse, and what it must own up to
assert.strictEqual(read('most catches in Tests').cant, 'fielding');
assert.strictEqual(read('Starc yorkers').cant, 'man'); assert.deepStrictEqual(read('Starc yorkers').left, ['yorkers']);
assert(read('kohly average in tests').said.some((s) => s.includes('was read as Virat Kohli')));
assert.strictEqual(who[read('Shaheen Afridi in T20Is').q.ids[0]][0], 'Shaheen Shah Afridi');
assert.strictEqual(read('who has got Kohli out most often').q.what, 'outs');
console.log(`${questions.length} questions, ${jobs.length} answers written`);
