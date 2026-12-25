// The clubhouse photographed without a browser: node blender/clubhouse_photo.mjs out.png [bare|middling|glorious|sacked] [what to look at, or several: home,desk] [width] [height] [time of year]
// The careers are played here by the game's own rules, as in scripts/test_clubhouse.mjs. The light pictures are mixed by Python as the page does it.
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import {createRequire} from 'node:module'; import {spawnSync} from 'node:child_process'; import {fileURLToPath} from 'node:url'; import {T, load, make, photograph} from './page_photo.mjs';
const [out, which = 'middling', id = 'home', w = '960', h = '600', time = ''] = process.argv.slice(2), need = createRequire(import.meta.url), ROOT = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const {Engine, random} = need('../assets/draft-engine.js'), {Season} = need('../assets/draft-season.js'), {Career} = need('../assets/draft-career.js'), {plan} = need('../assets/clubhouse-plan.js'), data = need('../data/draft/profiles.json');
const E = Engine(data.tables), L = Season(E, data), C = Career(E, data, L), rng = random(11), s = L.create({name: 'Mumbai Tides', ground: 'Wankhede Stadium', pool: 'now', blood: true}, rng); E.weigh(data.players); while (s.stage === 'draft') L.take(s, L.choose(s, rng, L.turn(s) ? null : 0), rng);
const c = C.start(s), play = () => { const s = c.season; while (s.stage !== 'done') { if (s.stage === 'window') L.closeWindow(s, rng); else { if (L.yours(s)) s.xi = L.pickXI(s, 0); L.play(s, rng); } } C.close(c); }, on = () => { C.next(c, rng); C.keep(c, C.chooseKeep(c.season, 0), rng); C.buy(c); C.settle(c, rng, true); };
if (which !== 'bare') { const many = {middling: 4, glorious: 9, sacked: 4}[which]; play(); for (let i = 1; i < many; i++) { on(); play(); } if (which === 'middling') { on(); for (let i = 0; i < 9; i++) { if (c.season.stage === 'window') L.closeWindow(c.season, rng); else L.play(c.season, rng); } } }
if (which === 'glorious') { c.log = Array.from({length: 17}, (_, i) => { const x = c.log[i % c.log.length], l = x.at.slice(), a = l[0], t = l.indexOf(1); if (i % 6 !== 1) { l[t] = a; l[0] = 1; } return {...x, at: l, no: i + 1}; }); c.season.no = 17; c.owner = {...c.owner, trust: 92, sacked: false}; } if (which === 'sacked') c.owner = {...c.owner, trust: 0, sacked: true};
const p = plan(C, L, c); if (time) p.time = time;
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'clubhouse-')), py = (code, ...a) => { const r = spawnSync('python', ['-c', code, ...a], {encoding: 'utf8'}); if (r.status) throw Error(r.stderr); return r.stdout; }, pics = path.join(ROOT, 'assets/clubhouse');
const picture = (f, repeats) => { const to = path.join(tmp, `${f}.png`), [a, b] = JSON.parse(py('import sys,json\nfrom PIL import Image\ni=Image.open(sys.argv[1]).convert("RGB"); i.save(sys.argv[2]); print(json.dumps(i.size))', path.join(pics, `${f}.webp`), to)), t = new T.Texture({file: to, width: a, height: b}); if (repeats) t.wrapS = t.wrapT = T.RepeatWrapping; return t; };
const light = (parts, max) => { const to = path.join(tmp, 'light.png'); py(`import sys,json
import numpy as np
from PIL import Image
o=0
for f,t in json.loads(sys.argv[1]):
    a=np.asarray(Image.open(sys.argv[2]+'/'+f+'.webp').convert('RGB'))[...,0]/255; a=np.where(a<=.04045,a/12.92,((a+.055)/1.055)**2.4); o=o+a[...,None]*np.array(t)
o=np.clip(o/float(sys.argv[3]),0,1); o=np.where(o<=.0031308,o*12.92,1.055*o**(1/2.4)-.055); Image.fromarray((o*255).round().astype('uint8')).save(sys.argv[4])`, JSON.stringify(parts), pics, String(max), to); return new T.Texture({file: to, width: 1024, height: 1024}); };
const r = await (await load('assets/clubhouse.mjs')).build(T, p, {make, picture, light}); r.camera.aspect = w / h; r.dots.forEach((d) => { d.visible = false; });
if (r.beams) r.beams.visible = id === 'home';
const ids = id.split(','), shot = (k) => { r.look(r.place(k)); r.camera.updateMatrixWorld(true); return {cam: r.camera.matrixWorld.toArray(), fov: r.camera.fov, out: path.resolve(out.replace('.png', `-${k}.png`))}; }, more = ids.slice(1).map(shot); r.look(r.place(ids[0]));
const code = photograph(r.scene, r.camera, ids[1] ? out.replace('.png', `-${ids[0]}.png`) : out, {more, w: +w, h: +h, hall: '#000000', exposure: r.exposure, samples: 32}); fs.rmSync(tmp, {recursive: true}); process.exit(code);
