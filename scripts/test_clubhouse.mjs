// What stands in the Draft's clubhouse for a bare, a middling and a glorious career, and that the 3D room can be built from each.
// Run by test_draft_engine.py, or: node scripts/test_clubhouse.mjs
import assert from 'node:assert'; import fs from 'node:fs'; import {createRequire} from 'node:module'; import {T, load, make} from '../blender/page_photo.mjs';
const need = createRequire(import.meta.url), {Engine, random} = need('../assets/draft-engine.js'), {Season} = need('../assets/draft-season.js'), {Career} = need('../assets/draft-career.js'), {plan, surname, CUPS} = need('../assets/clubhouse-plan.js'), data = need('../data/draft/profiles.json');
const E = Engine(data.tables), L = Season(E, data), C = Career(E, data, L), same = assert.deepStrictEqual, copy = (x) => JSON.parse(JSON.stringify(x)), thing = (p, id) => p.things.find((t) => t.id === id); E.weigh(data.players);
const rng = random(11), s = L.create({name: 'Mine', ground: 'MCG', pool: 'now', blood: true}, rng); while (s.stage === 'draft') L.take(s, L.choose(s, rng, L.turn(s) ? null : 0), rng);
const c = C.start(s), play = () => { const s = c.season; while (s.stage !== 'done') { if (s.stage === 'window') L.closeWindow(s, rng); else { if (L.yours(s)) s.xi = L.pickXI(s, 0); L.play(s, rng); } } C.close(c); }, on = () => { C.next(c, rng); C.keep(c, C.chooseKeep(c.season, 0), rng); C.buy(c); C.settle(c, rng, true); };

const bare = copy(c); play(); for (let i = 0; i < 4; i++) { on(); play(); } on(); const middling = copy(c); play();
// the same career with every final won, then as many seasons again and again until the cabinet is too small
const glory = copy(c), win = (x) => { const l = x.at.slice(), me = x.me || 0, a = l[me], t = l.indexOf(1); l[t] = a; l[me] = 1; return {...x, at: l}; }; glory.log = Array.from({length: 30}, (_, i) => ({...win(c.log[i % c.log.length]), no: i + 1})); glory.season.no = 30; glory.owner = {...glory.owner, trust: 90, sacked: false};
const ok = (t) => console.log(`ok  ${t}`), before = [bare, middling, glory].map((x) => JSON.stringify(x)), [a, b, g] = [bare, middling, glory].map((x) => plan(C, L, x));
assert([bare, middling, glory].every((x, i) => JSON.stringify(x) === before[i]), 'the save changed'); ok('looking into the clubhouse changes nothing in the save');

assert(a.bare && !a.cups.length && !a.eleven.length && !a.caps && !a.retired.length && !a.holds && !a.party && a.time === 'spring'); same(thing(a, 'cup'), undefined); ok('a new career is a bare room');
assert(!b.bare); same(b.cups.length, C.titles(middling).length); same(b.caps, middling.log.length); same(b.eleven.map((x) => x.id), C.records(middling).eleven.map((x) => x.id)); same(b.records.hs.score.replace('*', ''), String(middling.tops.hs.x[0])); same(b.records.bf.figures, middling.tops.bf.x.join('/')); ok('a career in progress shows its own cups, caps, eleven and records');
assert(g.holds && g.party && thing(g, 'cup')); same(g.titles.length, 30); same(g.cups.length, CUPS); same(g.cups[CUPS - 1].no, 30); same(g.caps, 11); same(g.owner.mood, 'delighted'); same(g.time, 'autumn'); ok('a glorious one fills the cabinet, and the newest cups stay');
const sacked = plan(C, L, {...copy(c), owner: {...c.owner, sacked: true, trust: 0}}); assert(sacked.owner.sacked && /desk/.test(sacked.owner.text)); same(plan(C, L, {...copy(c), owner: {...c.owner, off: true}}).owner, null); ok('the letter says so when he has been sacked, and there is none without an owner');
same([surname('DA Warner'), surname('AB de Villiers'), surname('Rashid Khan'), surname('Mohsin')], ['Warner', 'de Villiers', 'Khan', 'Mohsin']);
for (const p of [a, b, g, sacked]) { for (const t of p.things) assert(t.title && t.say && t.go.length && ![t.say, ...t.more].some((x) => /undefined|NaN|null|\[object/.test(x)), `${t.id}: ${t.say} ${t.more}`); same(new Set(p.things.map((t) => t.id)).size, p.things.length); }
const page = ['draft-season-page', 'draft-career-page'].map((f) => fs.readFileSync(new URL(`../assets/${f}.js`, import.meta.url), 'utf8')).join(''); for (const id of new Set([a, b, g].flatMap((p) => p.things.flatMap((t) => t.go)))) assert(page.includes(`{id: '${id}'`), `nothing on the page is called ${id}`); ok('everything has words, and somewhere on the page to go');

// ---------- the 3D room, without a screen ----------
const {build, TIMES} = await load('assets/clubhouse.mjs'), blank = async () => new T.Texture(), asked = new Set(), kit = {make, picture: (f) => { asked.add(f); return blank(); }, light: (l) => { l.forEach(([f, tint]) => { asked.add(f); assert(tint.every(Number.isFinite)); }); return blank(); }};
for (const [name, p] of [['bare', a], ['middling', b], ['glorious', g], ['sacked', sacked]]) {
  const r = await build(T, p, kit); let corners = 0; r.scene.updateMatrixWorld(true);
  r.scene.traverse((o) => { if (!o.isMesh) return; const q = o.geometry.attributes.position; corners += (o.geometry.index ? o.geometry.index.count : q.count) * (o.isInstancedMesh ? o.count : 1); assert(Array.from(q.array).every(Number.isFinite), name); assert(o.matrixWorld.elements.every(Number.isFinite), name); });
  same(r.hits.map((h) => h.userData.id), p.things.map((t) => t.id));
  for (const t of p.things) for (const wide of [0.7, 1.8]) {                // on a phone or a computer, going up to a thing puts it in the picture
    const at = r.place(t.id); r.camera.aspect = wide; r.look(at); r.camera.updateMatrixWorld(true); const v = at.at.clone().project(r.camera); assert(Math.hypot(v.x, v.y) < 0.02 && v.z < 1, `${name} ${t.id}`); assert(Math.abs(at.eye.x) < 4.5 && Math.abs(at.eye.z) < 3.25 && at.eye.y < 3.4, `${t.id}: outside the room`);
    const ray = new T.Raycaster(); ray.setFromCamera(new T.Vector2(0, 0), r.camera); r.hits.forEach((h) => { h.visible = true; }); const hit = ray.intersectObjects(r.hits)[0]; same(hit && hit.object.userData.id, t.id, `${name}: a tap in the middle of ${t.id}`);
  }
  assert(corners / 3 < 260000, `${name}: ${Math.round(corners / 3)} triangles`); ok(`the ${name} room can be built: ${Math.round(corners / 3000)},000 triangles`);
}
for (const t in TIMES) asked.add(`view-${t}`);
const missing = [...asked].filter((f) => !fs.existsSync(new URL(`../assets/clubhouse/${f}.webp`, import.meta.url))); same(missing, [], 'pictures the room asks for'); ok('every picture it asks for is there');
