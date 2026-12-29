// Name That Match's page played through, without a browser: a small stand-in for the document. Run: node scripts/test_name_match_page.js
const A = require('assert'), fs = require('fs'), path = require('path'), at = (f) => path.join(__dirname, '..', f.split('?')[0].replace(/^\.\.\//, '')), C = require(at('assets/name-match-core.js'));
class El {
  constructor(tag) { Object.assign(this, {tag, kids: [], on: {}, attrs: {}, className: '', id: '', hidden: false, value: '', disabled: false}); }
  addEventListener(k, f) { this.on[k] = f; }
  setAttribute(k, v) { this.attrs[k] = v; } removeAttribute(k) { delete this.attrs[k]; } getAttribute(k) { return this.attrs[k]; }
  append(...x) { this.kids.push(...x); } replaceChildren(...x) { this.kids = x.filter((y) => y != null && y !== false); if (x.some((y) => y === false || y === null || y === undefined)) El.loose = true; }
  get children() { return this.kids.filter((x) => x instanceof El); } get firstChild() { return this.kids[0]; }
  set textContent(v) { this.kids = [v]; } get textContent() { return this.kids.map((x) => (x instanceof El ? x.textContent : String(x))).join(''); }
  all() { return this.children.flatMap((x) => [x, ...x.all()]); }
  querySelector(s) { return this.all().find((x) => (s === '.gr-pick input' ? x.tag === 'input' : false)) || null; }
  focus() { El.focus = this; } select() {} scrollIntoView() {}
}
const shell = Object.fromEntries(['nm-stage', 'nm-live', 'nm-today', 'nm-endless'].map((k) => [k, new El('div')])), kept = {}, stage = shell['nm-stage'];
let broken = false;
global.window = {innerWidth: 375, NAME_MATCH: ['../data/name-match/matches.json', '?v=1']};
global.document = {createElement: (t) => new El(t), getElementById: (k) => shell[k] || stage.all().find((x) => x.id === k) || null};
global.localStorage = {getItem: (k) => kept[k] || null, setItem: (k, v) => { kept[k] = v; }};
global.location = {hash: '', origin: 'https://x', pathname: '/name-match/'};
global.NameMatchCore = C;
global.fetch = async (u) => (broken ? {ok: false, status: 503} : {ok: true, json: async () => JSON.parse(fs.readFileSync(at(u), 'utf8'))});
const w = C.open(JSON.parse(fs.readFileSync(at('data/name-match/matches.json'), 'utf8')));
const wait = () => new Promise((r) => setTimeout(r, 120)), load = async () => { eval(fs.readFileSync(at('assets/name-match.js'), 'utf8')); await wait(); };
const say = () => stage.textContent, press = (t) => stage.all().find((x) => x.tag === 'button' && x.textContent.includes(t)).on.click(), $ = (k) => document.getElementById(k);
const guess = (a, b, y) => { $('nm-side-0').value = a; $('nm-side-1').value = b; $('nm-year').value = String(y); stage.all().find((x) => x.tag === 'form').on.submit({preventDefault() {}}); };
(async () => {
  await load();
  const no = C.dayNo(w.first, C.iso(new Date())), id = C.ofDay(w, no), m = w.matches[id], [a, b] = w.of(id), y = +m.date.slice(0, 4), clean = (t) => A.doesNotMatch(t, /undefined|null|NaN|false|\[object/);
  const others = w.lands.filter((t) => t !== a && t !== b), top = () => stage.kids.filter((k) => k.tag !== 'form').map((k) => k.textContent).join(' ');
  m.sides.forEach((s) => A.ok(!top().includes(s))); A.ok(!top().includes(String(y))); clean(say());
  guess('', others[0], y); A.match(say(), /Choose two sides and a year/);
  guess(others[0], others[0], y); A.match(say(), /two different sides/);
  guess(others[0], w.clubs[0], y); A.match(say(), /never meet/); A.match(say(), /Guess 1 of 5/);
  guess(others[0], others[1], 2003); A.match(say(), /Guess 2 of 5/); A.ok(say().includes(m.clues[0]) && !say().includes(m.clues[1]));
  guess(others[1], others[0], 2003); A.match(say(), /tried that one/);
  await load();                                                    // come back later
  A.match(say(), /Guess 2 of 5/);
  guess(others[0], others[2], 2003); guess(others[0], others[3], 2003); A.ok(say().includes(m.clues[2]));
  guess(b, a, y === 2026 ? 2025 : y + 1);
  A.match(say(), /Named in 4/); A.match(say(), /near enough/); A.ok(say().includes(m.result) && say().includes(m.stars[0])); clean(say());
  A.ok(stage.all().some((x) => x.attrs.href === '../greatest-matches/?m=' + id));
  await load(); A.match(say(), /Named: 1 of 1/);
  for (let i = 0; i < 30; i++) { shell['nm-endless'].on.click(); await wait(); A.match(say(), /Endless play/); press('Give up'); A.match(say(), /It was this one/); clean(say()); }
  broken = true; press('Another match'); await wait(); A.match(say(), /couldn’t be loaded/);
  broken = false; press('Try again'); await wait(); A.match(say(), /Guess 1 of 5/);
  A.ok(!El.loose);
  console.log('the page plays');
})().catch((e) => { console.error(e); process.exit(1); });
