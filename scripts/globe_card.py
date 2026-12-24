"""Pictures of the Test Grounds globe without a browser: assets/globe-core.js places everything (so this needs Node) and numpy paints
it much as the page's shaders do. Used by share_cards.py and stadium_pictures.py; `python scripts/globe_card.py OUT.png [W H LAT LON]`.
"""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
PLACE = """
const C = require('./assets/globe-core.js'), data = require('./data/globe/globe.json'), land = require('./data/globe/land.json'), [w, h, lat, lon] = process.argv.slice(1).map(Number);
const cam = C.camera({lat, lon, zoom: 0}, w / h), sub = (a, b) => a.map((x, i) => x - b[i]), dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], unit = (a) => { const l = Math.hypot(...a); return a.map((x) => x / l); };
const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]], f = unit(sub(cam.target, cam.pos)), r = unit(cross(f, cam.up)), u = cross(r, f), k = h / 2 / Math.tan(C.FOV * Math.PI / 360);
const to = (p) => { const d = sub(p, cam.pos), z = dot(d, f); return [w / 2 + dot(d, r) / z * k, h / 2 - dot(d, u) / z * k, z]; }, times = (p, s) => p.map((x) => x * s);
const D = C.dots(land), spots = [], hosts = new Set(D.country.filter((c) => c >= 0));
D.lat.forEach((y, i) => { const p = C.xyz(y, D.lon[i]); if (C.seen(p, cam.pos)) spots.push([...to(p), D.country[i] >= 0 ? 1 : 0, Math.max(0, dot(unit(sub(cam.pos, p)), p))]); });
const pillars = []; C.tally(data).forEach((s, i) => { const g = data.grounds[i], p = C.xyz(g.lat, g.lon), q = C.pillar('vs', s); if (C.seen(p, cam.pos) && q.width) pillars.push({a: to(p), b: to(times(p, 1 + 0.36 * q.height * cam.size)), c: q.colour, w: 0.0064 * q.width * cam.size * k}); });
const mid = to([0, 0, 0]), far = Math.hypot(...cam.pos); console.log(JSON.stringify({spots, pillars, mid, r: k / Math.sqrt(far * far - 1), dot: k * 0.0068 / 2}));
"""


def globe(w, h, lat=17, lon=66):
    """The globe as an h x w x 3 array of 0 to 1."""
    import numpy as np
    d = json.loads(subprocess.run(['node', '-e', PLACE, str(w), str(h), str(lat), str(lon)], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', check=True).stdout)
    yy, xx = np.mgrid[0:h, 0:w]
    im = np.zeros((h, w, 3)) + np.array([.016, .027, .06])
    rng = np.random.default_rng(4)
    for x, y, v in zip(rng.integers(0, w, w // 5), rng.integers(0, h, w // 5), rng.random(w // 5)):
        im[y:y + 2, x:x + 2] += .1 + .4 * v ** 3
    q = np.hypot(xx - d['mid'][0], yy - d['mid'][1]) / d['r']
    im += np.array([.2, .5, 1.])[None, None] * (np.exp(-np.clip(q - 1, 0, None) / .05) * .62 * (q >= 1))[..., None]
    f = 1 - np.sqrt(np.clip(1 - q ** 2, 0, 1))
    sea = np.array([.022, .038, .075]) + (np.array([.1, .24, .44]) - np.array([.022, .038, .075])) * (f ** 3)[..., None]
    im = np.where((q < 1)[..., None], sea, im)

    def light(x, y, r, tint, k, power=2):
        x0, x1, y0, y1 = max(0, int(x - r)), min(w, int(x + r) + 2), max(0, int(y - r)), min(h, int(y + r) + 2)
        if x0 < x1 and y0 < y1:
            a = np.clip(1 - np.hypot(xx[y0:y1, x0:x1] - x, yy[y0:y1, x0:x1] - y) / r, 0, 1) ** power
            im[y0:y1, x0:x1] += (a * k)[..., None] * np.array(tint)
    for x, y, z, on, tilt in d['spots']:
        light(x, y, max(1.4, d['dot'] / z) * 1.5, (.36, .62, .7) if on else (.16, .24, .38), .95 * (.35 + .65 * tilt), .7)
    for p in sorted(d['pillars'], key=lambda p: -p['a'][2]):
        (ax, ay, az), (bx, by, _), wide = p['a'], p['b'], max(p['w'] / p['a'][2], 1.6)
        light(ax, ay, wide * 8, p['c'], .3)
        n = int(max(abs(ax - bx), abs(ay - by), 1) / max(wide * .3, 1)) + 2
        for i in range(n):
            t = i / (n - 1)
            light(ax + (bx - ax) * t, ay + (by - ay) * t, wide * 4.2, p['c'], .22 * (1 - .4 * t) * min(1, 14 / n))
        for i in range(n):
            t = i / (n - 1)
            x, y = ax + (bx - ax) * t, ay + (by - ay) * t
            x0, x1, y0, y1 = max(0, int(x - wide) - 1), min(w, int(x + wide) + 2), max(0, int(y - wide) - 1), min(h, int(y + wide) + 2)
            if x0 < x1 and y0 < y1:
                a = np.clip(wide - np.hypot(xx[y0:y1, x0:x1] - x, yy[y0:y1, x0:x1] - y) + .5, 0, 1)[..., None]
                im[y0:y1, x0:x1] = im[y0:y1, x0:x1] * (1 - a) + a * np.clip(np.array(p['c']) * (.45 + .72 * t) + .25 * max(0, t - .78) / .22, 0, 1)
    return np.clip(im, 0, 1)


if __name__ == '__main__':
    from PIL import Image
    a = sys.argv[1:] + [None, 1200, 675, 17, 66][len(sys.argv) - 1:]
    Image.fromarray((globe(*(float(v) if i > 1 else int(v) for i, v in enumerate(a[1:]))) * 255).astype('uint8')).save(a[0])
