// The Grid's page played through, without a browser: a small stand-in for the document. Run: node scripts/test_grid_page.js
const A = require('assert'), fs = require('fs'), path = require('path'), at = (f) => path.join(__dirname, '..', f), C = require(at('assets/grid-core.js'));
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
const shell = Object.fromEntries(['gr-stage', 'gr-live', 'gr-today', 'gr-endless'].map((k) => [k, new El('div')])), kept = {}, stage = shell['gr-stage'];
global.window = {GRID: ['data/grid/men.json', 'data/grid/days.json']};
global.document = {createElement: (t) => new El(t), getElementById: (k) => shell[k] || stage.all().find((x) => x.id === k) || null};
global.localStorage = {getItem: (k) => kept[k] || null, setItem: (k, v) => { kept[k] = v; }};
global.location = {hash: '', origin: 'https://x', pathname: '/grid/'};
global.GridCore = C;
global.fetch = async (u) => ({ok: true, json: async () => JSON.parse(fs.readFileSync(at(u), 'utf8'))});
const w = C.open(JSON.parse(fs.readFileSync(at('data/grid/men.json'), 'utf8'))), days = JSON.parse(fs.readFileSync(at('data/grid/days.json'), 'utf8'));
const load = async () => { eval(fs.readFileSync(at('assets/grid.js'), 'utf8')); await new Promise((r) => setTimeout(r, 200)); };
const say = () => stage.textContent, press = (t) => stage.all().find((x) => x.tag === 'button' && x.textContent.includes(t)).on.click();
const name = (i, p) => {
  document.getElementById(`gr-cell-${i}`).on.click();
  const box = stage.querySelector('.gr-pick input');
  A.equal(El.focus, box);
  box.value = w.names[p]; box.on.input();
  const li = stage.all().filter((x) => x.tag === 'li' && x.attrs.role === 'option'), k = li.findIndex((x) => x.textContent === w.names[p] + C.about(w, p));
  A.ok(k >= 0, w.names[p]);
  li[k].on.mousedown({preventDefault() {}});
};
(async () => {
  await load();
  const no = C.dayNo(days.first, C.iso(new Date())), g = C.ofDay(days, no), nine = C.nine(w, g), cell = C.cells(w, g);
  A.match(say(), /9 guesses left/);
  name(0, nine[0]);
  A.match(say(), /8 guesses left/); A.match(say(), /men fit that square/); A.equal(El.focus.id, 'gr-cell-1');
  name(1, w.names.findIndex((n, p) => !w.twin[p] && !C.has(w, cell[1][0], p)));
  A.match(say(), /is not a man for/); A.match(say(), /7 guesses left/);
  await load();                                                    // come back later: it's as it was left
  A.match(say(), /7 guesses left/);
  for (let i = 1; i < 8; i++) name(i, nine[i]);
  A.match(say(), /8 of 9/); A.match(say(), /Square by square/); A.match(say(), /Not answered/); A.match(say(), /Days played: 1/);
  const text = say(), quiet = w.names.filter((_, p) => C.mark(w, p, no) === days.quiet[no - 1])[0];
  A.ok(quiet && (nine.some((p) => w.names[p] === quiet) || !text.includes(quiet)));
  await load();
  A.match(say(), /8 of 9/);
  shell['gr-endless'].on.click();
  A.match(say(), /Endless play/); A.match(say(), /9 guesses left/);
  press('A different grid'); press('Give up');
  A.match(say(), /0 of 9/);
  A.doesNotMatch(say(), /undefined|null|NaN|false/);
  A.ok(!El.loose, 'an empty child would be printed as a word in a real browser');
  console.log('the page plays');
})().catch((e) => { console.error(e); process.exit(1); });
