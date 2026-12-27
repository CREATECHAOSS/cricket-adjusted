// Writes what the page itself puts in a room of The Long Room (the exhibits made from the data), so that museum_models.py can let it cast shadows.
//   node blender/museum_plan.mjs OUT_FOLDER
import fs from 'node:fs'; import path from 'node:path'; import {createRequire} from 'node:module';
const out = process.argv[2], text = (f) => fs.readFileSync(f, 'utf8'), C = createRequire(import.meta.url)(path.resolve('assets/museum-core.js'));
const maker = await import('data:text/javascript;base64,' + Buffer.from(text('assets/museum-build.js')).toString('base64'));
const museum = JSON.parse(text('data/museum/museum.json')), walls = JSON.parse(text('data/museum/walls.json')), plan = C.plan(museum);
fs.mkdirSync(out, {recursive: true});
for (const s of plan.spaces) {
  const w = s.kind === 'room' ? walls.rooms[s.n] : null, lists = w && {stars: C.starsOf(s, w.players), studs: C.studsOf(s, w.tests), kinds: w.tests.map((t) => t[3])};
  const k = maker.build(C, s, lists, {next: '', since: museum.rooms[0].start, seal: museum.meta}, {bare: true}).raw, r = (a, n) => a.map((v) => +v.toFixed(n));
  fs.writeFileSync(path.join(out, `extra-${s.id}.json`), JSON.stringify({P: r(k.P, 3).map((v, i) => (i % 3 === 2 ? +(v - s.z0).toFixed(3) : v)), T: k.I, C: r(k.C, 3), S: r(k.S, 2)}));
}
console.log(plan.spaces.map((s) => s.id).join(' '));
