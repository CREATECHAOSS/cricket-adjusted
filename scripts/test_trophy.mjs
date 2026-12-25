// Builds the champions' cup, its confetti and the stage it is lifted on without a screen. Run: node scripts/test_trophy.mjs
import assert from 'node:assert/strict';
import * as T from '../assets/vendor/three.min.js';
import * as S from '../assets/stadium.mjs';
import * as F from '../assets/stadium-figures.mjs';
import {cup, confetti, stage, lines, TOP, BASE} from '../assets/trophy.mjs';

let s = 5;
const rng = () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 2 ** 32; };
const won = (n) => Array.from({length: n}, (_, i) => ({no: i + 1, star: i % 3 ? 'A Player' : ''}));
for (const [n, steps] of [[0, 1], [1, 1], [12, 1], [13, 2], [36, 3], [60, 3]]) {
  const g = cup(T, {name: 'Mine', titles: won(n)}), box = new T.Box3().setFromObject(g, true), plates = [];
  g.traverse((o) => { if (o.geometry) assert([...o.geometry.attributes.position.array].every(Number.isFinite)); if (o.isInstancedMesh) plates.push(o.count); });
  assert(Math.abs(box.min.y + BASE * steps) < 0.03 && Math.abs(box.max.y - TOP) < 0.03, `${n} titles: ${box.min.y} to ${box.max.y}`);
  assert(Math.abs(box.max.x + box.min.x) < 0.05, 'the handles match');
  assert.deepEqual(plates, n ? [Math.min(n, 36)] : [], 'a plate for every title');
}
assert.deepEqual([lines('Perth Swans'), lines('St John’s Wood Owls')], [['Perth Swans'], ['St John’s', 'Wood Owls']]);
const c = confetti(T, rng, 60, 9);
let t = 0, air = true;
while (air && t < 60) { air = c.step(0.05, t); t += 0.05; if (t < 9) assert(air); }
assert(t > 9 && t < 30, `the last of it lands after ${t.toFixed(0)}s`);
assert(c.bits.every((b) => !b.on));
const x = stage(T, S, F, {name: 'Mine', titles: won(2)}, {rng}), high = [];
for (let at = 0; at < 14; at += 0.1) {
  x.show(at); high.push(x.trophy.position.y);
  x.scene.traverse((o) => { if (o.isInstancedMesh) assert(o.instanceMatrix.array.every(Number.isFinite), `${at}`); });
}
assert(high[30] > high[10] + 1 && high[139] < high[30], 'up it goes, then down to the stand');
console.log('ok  trophy, confetti and the lift');
