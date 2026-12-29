// Career Stories: every man's story can be told, in whole sentences, and never claims more than the rule allows. Run by test_stories.py.
const assert = require('assert'), fs = require('fs'), path = require('path');
const read = (f) => JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', f + '.json'), 'utf8')), S = require('../assets/story-core.js');
const all = new Map(), openings = new Map(); let sure = 0, size = 0;
for (let i = 0; i < 256; i++) {
  const k = i.toString(16).padStart(2, '0'), file = read(`player/${k}`), tales = read(`stories/${k}`);
  size = Math.max(size, fs.statSync(path.join(__dirname, '..', 'data', 'stories', k + '.json')).size);
  for (const [slug, s] of Object.entries(tales)) {
    assert(file[slug], `${slug} has a story and no file`);
    const f = file[slug], t = S.tell(f, s), text = t.paras.join(' '), named = Object.values(s.c || {}).some((v) => v.some((c) => c && c[0]));
    all.set(slug, text); sure += t.sure;
    assert(t.paras.length >= 1 && text.length > 60 && text.length < 1900, `${slug} ${text.length}: ${text}`);
    assert(!/undefined|NaN|null|Infinity|\[object|  | ,|\.\.|\ba (ODI|IPL)\b|\ban (Test|T20I)\b|\(\)/.test(text), `${slug}: ${text}`);
    for (const p of t.paras) assert(/^[A-Z0-9].*\.$/.test(p), `${slug}: ${p}`);
    assert.strictEqual(t.sure, named, slug);
    // the words that claim a real change are only for those the rule is sure of
    if (!named) assert(!/His peak|A slump followed|He had a slump|He got better|became a better|never as good|the best .*for last|was at his best|He faded|took time to arrive|came back from/.test(text), `${slug}: ${text}`);
    assert(!/\b(injur\w*|ill|illness|death|died|famil\w*|wife|father|brother|alcohol|bets?|odds)\b/i.test(text), `${slug}: ${text}`);
    const c = S.chart(s);
    assert(c.years.length && c.years.every((y) => y[2] === Number(y[2])) && c.marks.length <= 2, slug);
    const shape = text.replace(/[A-Z][\w’'.-]*( [A-Z][\w’'.-]*)*/g, 'X').replace(/[\d.,–*/]+/g, '#');
    openings.set(shape, (openings.get(shape) || 0) + 1);
  }
}
assert(all.size > 3000 && sure > 50 && sure < all.size * .06, `${all.size} ${sure}`);
assert(size < 40000, size);
assert(Math.max(...openings.values()) < all.size * .03, `the same story told ${Math.max(...openings.values())} times`);
