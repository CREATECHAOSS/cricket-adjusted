// The Fortress: its words, then the page played through with a small stand-in for the document. Run: node scripts/test_fortress.js
const A = require('assert'), fs = require('fs'), path = require('path'), at = (f) => path.join(__dirname, '..', f), C = require(at('assets/fortress.js'));
const read = (k) => JSON.parse(fs.readFileSync(at(`data/fortress/${k}.json`), 'utf8')), P = read('page');
A.equal(C.chance(.186), '19 in 100'); A.equal(C.chance(.000397), '1 in 2,500'); A.equal(C.chance(null), '–'); A.equal(C.chance(.0995), '1 in 10');
A.equal(C.side('CPL|Guyana Amazon Warriors'), 'Guyana Amazon Warriors (CPL)');
A.equal(C.ended({end: {by: 'India', how: 'D', day: '2001-03-15'}}), 'Draw with India, 15 Mar 2001');
A.equal(C.ended({end: {by: 'India', how: 'L', margin: '171 runs', day: '2001-03-15'}}), 'Lost to India by 171 runs, 15 Mar 2001');
for (const [k] of C.FORMATS) {
  const F = read(k), R = C.runs(F);
  for (const [place] of C.PLACES) for (const unbeaten of [true, false]) {
    const L = C.pick(R, {place, unbeaten, order: 'long'});
    if (k === 'LEAGUES' && (place === 'home' || place === 'away')) A.equal(L.length, 0); else A.ok(L.length >= 10, k + place);
    L.forEach((r) => { A.ok(r.n === r.w + r.d + r.t && r.n > 1 && r.a <= r.b); if (!unbeaten) A.equal(r.n, r.w); if (r.end) A.ok(r.end.day >= r.b); });
  }
  C.alive(R, F.last, true).forEach((r) => A.equal(r.end, null));
}
class El {
  constructor(tag) { Object.assign(this, {tag, kids: [], attrs: {}, className: '', hidden: false, value: ''}); }
  setAttribute(k, v) { this.attrs[k] = v; } append(...x) { this.kids.push(...x); } replaceChildren(...x) { this.kids = x; } focus() {}
  get children() { return this.kids.filter((x) => x instanceof El); }
  set textContent(v) { this.kids = [v]; } get textContent() { return this.kids.map((x) => (x instanceof El ? x.textContent : String(x))).join(' '); }
}
const html = fs.readFileSync(at('src/fortress_page.html'), 'utf8'), shell = Object.fromEntries([...html.matchAll(/id="(ft-[\w-]+)"/g)].map((m) => [m[1], new El('div')]));
const text = () => Object.values(shell).filter((x) => !x.hidden).map((x) => x.textContent).join('\n'), press = (id, t) => shell[id].children.find((b) => b.textContent === t).onclick(), wait = () => new Promise((r) => setTimeout(r, 60));
global.Node = El;
global.self = {location: {hash: ''}, FORTRESS: Object.fromEntries(['page', 'TEST', 'ODI', 'T20I', 'LEAGUES'].map((k) => [k, k]))};
global.document = {getElementById: (k) => shell[k], createElement: (t) => new El(t), createDocumentFragment: () => new El('')};
global.fetch = async (k) => ({json: async () => read(k)});
(async () => {
  new Function(fs.readFileSync(at('assets/fortress.js'), 'utf8'))();
  await wait();
  A.match(shell['ft-runs'].textContent, /Pakistan.+34/s); A.ok(shell['ft-orders'].hidden && shell['ft-holds'].hidden); A.match(shell['ft-why'].textContent, /failed/);
  for (const n of ['Tests', 'ODIs', 'T20Is', 'T20 leagues']) {
    press('ft-formats', n); await wait();
    for (const p of [...shell['ft-places'].children]) { p.onclick(); press('ft-kinds', 'Won every one'); press('ft-kinds', 'Unbeaten'); }
    if (!shell['ft-orders'].hidden) { press('ft-orders', 'Least likely'); A.match(shell['ft-runs'].textContent, /1 in [\d,]+/); }
    for (const b of ['more', 'live-more', 'hard-more', 'own-more']) shell['ft-' + b].onclick();
    A.ok(shell['ft-hard'].children.length > 20 && shell['ft-own-rows'].children.length > 5);
    A.doesNotMatch(text(), /undefined|null|NaN|\|/, n);
  }
  press('ft-formats', 'ODIs'); await wait();
  shell['ft-team'].onchange({target: {value: 'Nepal'}});
  A.match(shell['ft-runs'].textContent, /Nepal/); A.doesNotMatch(shell['ft-runs'].textContent, /Australia, /); A.equal(shell['ft-own'].value, 'Nepal');
  console.log('ok');
})().catch((e) => { console.error(e); process.exit(1); });
