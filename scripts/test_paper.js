// The Monday Paper's page: every issue sets, in full rows of six columns, with nothing unescaped or missing.
const fs = require('fs'), path = require('path'), assert = require('assert');
const {set, widths, table, PAGES} = require('../assets/paper.js');
const dir = path.join(__dirname, '..', 'data', 'paper'), read = (f) => JSON.parse(fs.readFileSync(path.join(dir, f), 'utf8'));
for (const e of read('index.json').issues) {
  const d = read(`${e.id}.json`), html = set(d);
  assert.strictEqual((html.match(/<article/g) || []).length, d.stories.length);
  assert(!/undefined|NaN|\[object/.test(html), e.id);
  for (const s of d.stories) assert(PAGES[s.page], s.page);
}
for (let n = 1; n <= 9; n++) {
  for (const lead of [true, false]) {
    const w = widths(Array.from({length: n}, (_, i) => ({key: lead && !i ? 'lead' : 'x'})));
    let row = 0;
    for (const v of w) { row += v; assert(row <= 6, `${n} ${lead} ${w}`); if (row === 6) row = 0; }
    assert.strictEqual(row, 0, `${n} stories, lead ${lead}: ${w}`);
  }
}
assert(set({stories: [{key: 'x', label: 'a', page: 'ledger', href: 'ledger/', head: '<b>&', text: ['"x"']}]}).includes('&lt;b&gt;&amp;'));
assert(table({rows: [[0, 'A v B', 'B won', 'over 99% A']]}).includes('over 99%'));
console.log('ok');
