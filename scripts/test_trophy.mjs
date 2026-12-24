// Builds the champions' trophy and its confetti without a screen. Run: node scripts/test_trophy.mjs
import assert from 'node:assert/strict';
import * as T from '../assets/vendor/three.min.js';
import {cup, confetti, TOP, BASE} from '../assets/trophy.mjs';

const g = cup(T, null), box = new T.Box3().setFromObject(g, true);
g.traverse((o) => { if (o.geometry) assert([...o.geometry.attributes.position.array].every(Number.isFinite)); });
assert(box.min.y > -0.05 && Math.abs(box.max.y - TOP) < 0.02, `stands on the floor, ball on top: ${box.min.y} to ${box.max.y}`);
assert(Math.abs(box.max.x + box.min.x) < 0.01 && box.max.x > BASE, 'the handles match and reach past the base');
let s = 5;
const rng = () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 2 ** 32; }, c = confetti(T, rng, 60, 9);
let t = 0, air = true;
while (air && t < 60) { air = c.step(0.05, t); t += 0.05; if (t < 9) assert(air); }
assert(t > 9 && t < 30, `the last of it lands after ${t.toFixed(0)}s`);
assert(c.bits.every((b) => !b.on));
console.log('ok  trophy and confetti');
