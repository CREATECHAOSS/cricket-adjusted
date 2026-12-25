// The lift and the cup, photographed without a browser: node blender/trophy_photo.mjs out.png [seconds in] [titles] [width] [height] [name]
import {T, make, load, photograph} from './page_photo.mjs';
const [out, at = '9', titles = '3', w = '960', h = '540', name = 'Mumbai Tides'] = process.argv.slice(2), C = await load('assets/trophy.mjs'), S = await load('assets/stadium.mjs'), F = await load('assets/stadium-figures.mjs');
let s = 5; const rng = () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 2 ** 32; };
const won = Array.from({length: +titles}, (_, i) => ({no: 2 * i + 1, star: ['Ishaan Harshvat', 'Kit Applegarth', 'Nate Coolahan', 'Sebastian Featherstonehaugh'][i % 4]}));
const x = C.stage(T, S, F, {name, under: `Champions, season ${won.length ? won[won.length - 1].no : 1}`, star: won.length ? won[won.length - 1].star : '', titles: won}, {make, rng}), paper = x.papers();
x.scene.add(paper.mesh); x.camera.aspect = w / h;
for (let t = 0; t < +at; t += 1 / 40) paper.step(1 / 40, t);
x.show(+at);
process.exit(photograph(x.scene, x.camera, out, {w: +w, h: +h, panels: C.PANELS, hall: C.HALL, env: 0.85, exposure: 1.05}));
