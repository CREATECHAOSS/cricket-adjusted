"""The galaxy page's preview picture, drawn from its own data: assets/galaxy-core.js places the stars (so it needs Node), numpy paints
them the way the page's shaders do. Called by share_cards.py; `python scripts/galaxy_card.py OUT.png [W H [star-slug | year]]` draws any
view of the galaxy without a browser, to check a change to the camera or the colours.
"""
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
PLACE = """
const C = require('./assets/galaxy-core.js'), g = C.load(require('./data/galaxy/players.json')), [w, h, ask] = process.argv.slice(1), W = +w, H = +h, aspect = W / H;
const pick = g.slugs.get(ask) || null, year = pick || !ask ? null : +ask, view = {pick, year, team: null};
const cam = {...(pick ? C.closeUp(g, pick) : year ? C.atYear(year, aspect) : C.overview(g, aspect)), aspect}, see = C.eye(cam);
const to = (p) => { const s = see(p); return [(s.x + 1) / 2 * W, (1 - s.y) / 2 * H, s.depth]; }, {x, y, z} = g.box, lines = [[[0, 0, z[0]], [0, 0, z[1]], 0.5]];
for (let d = 1880; d <= g.last; d += 10) {
  const Z = C.zOf(d), c = [[x[0], y[0], Z], [x[1], y[0], Z], [x[1], y[1], Z], [x[0], y[1], Z]];
  c.forEach((a, i) => lines.push([a, c[(i + 1) % 4], 0.2]));
}
const seen = C.onScreen(g.players, cam, W, H).sort((a, b) => b.depth - a.depth);
console.log(JSON.stringify({lines: lines.map(([a, b, k]) => [to(a), to(b), k]), stars: seen.map((s) => ({x: s.x, y: s.y, r: s.r, depth: s.depth, light: C.light(s.p, view), tint: C.rgb(C.colour(s.p.team)),
  from: to([s.p.pos[0], s.p.pos[1], C.zOf(s.p.first)]), to: to([s.p.pos[0], s.p.pos[1], C.zOf(s.p.last + 1)])})), names: C.labels(seen, view, W, H, 16).map((l) => [l.x, l.y, l.p.name])}));
"""


def sky(w, h, ask=''):
    """(picture as an h x w x 3 array of 0 to 1, names to write)"""
    import numpy as np
    r = subprocess.run(['node', '-e', PLACE, str(w), str(h), str(ask)], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', check=True)
    d, im = json.loads(r.stdout), np.zeros((h, w, 3)) + np.array([.02, .027, .05])

    def line(a, b, tint, ka, kb):
        if min(a[2], b[2]) < 3:
            return
        t = np.linspace(0, 1, int(min(max(abs(a[0] - b[0]), abs(a[1] - b[1]), 1), 9000)))
        x, y = (a[0] + (b[0] - a[0]) * t).astype(int), (a[1] + (b[1] - a[1]) * t).astype(int)
        on = (x >= 0) & (x < w) & (y >= 0) & (y < h)
        im[y[on], x[on]] += np.array(tint) * (ka + (kb - ka) * t[on])[:, None]
    for a, b, k in d['lines']:
        line(a, b, (.42, .55, .85), k, k)
    for s in d['stars']:
        mid, k = (s['x'], s['y'], s['depth']), .24 * s['light']
        line(s['from'], mid, s['tint'], 0, k)
        line(mid, s['to'], s['tint'], k, 0)
    for s in d['stars']:
        r = min(s['r'], 40)
        size, lit = max(r, .9) * 3.2 + 1, s['light'] * min(1, max(.45, r / .9)) * min(1, max(0, (s['depth'] - 6) / 40))
        x0, x1, y0, y1 = max(0, int(s['x'] - size)), min(w, int(s['x'] + size) + 1), max(0, int(s['y'] - size)), min(h, int(s['y'] + size) + 1)
        if x0 >= x1 or y0 >= y1:
            continue
        yy, xx = np.mgrid[y0:y1, x0:x1]
        u, v = (xx + .5 - s['x']) / size, (yy + .5 - s['y']) / size
        far = np.hypot(u, v)
        core, hot, rim = np.clip((.33 - far) / .07, 0, 1), np.clip(1 - far / .33, 0, 1), np.clip(1 - far, 0, 1)
        flare = (np.exp(-abs(u) * 34) + np.exp(-abs(v) * 34)) * rim ** 2 * .55 * min(1, max(0, (r - 3) / 5))
        tint, white = np.array(s['tint']), (hot * .8)[..., None]
        body = (tint * (1 - white) + white) * ((.62 + .38 * hot) * core)[..., None] + tint * (rim ** 3 * .42 + flare)[..., None]
        im[y0:y1, x0:x1] = im[y0:y1, x0:x1] * (1 - np.clip(core * lit, 0, 1)[..., None] * .94) + body * lit
    return np.clip(im, 0, 1), d['names']


def draw_galaxy(headline, under, fonts):
    from PIL import Image, ImageDraw, ImageFont
    picture, names = sky(2400, 1130)                                         # twice the size, then halved, for smooth edges
    im = Image.new('RGB', (2400, 1260), '#05070D')
    im.paste(Image.fromarray((picture * 255).astype('uint8')), (0, 0))
    d, font = ImageDraw.Draw(im), lambda name, size: ImageFont.truetype(str(fonts / name), size * 2)
    taken = []
    for x, y, name in names:
        wide = d.textlength(name, font=font('segoeui.ttf', 17)) + 12
        if x + wide < 2380 and y < 860 and len(taken) < 7 and all(abs(y - b) > 60 or x + wide < a or a + w < x for a, b, w in taken):
            taken.append((x, y, wide))
            d.text((x + 6, y - 14), name, font=font('segoeui.ttf', 17), fill='#EEF1F7', stroke_width=5, stroke_fill='#05070D')
    d.text((120, 960), headline, font=font('georgiab.ttf', 56), fill='#FFFFFF', stroke_width=12, stroke_fill='#05070D')
    d.text((122, 1118), under, font=font('segoeui.ttf', 29), fill='#C9D2E4')
    d.text((122, 70), 'CRICKET, ADJUSTED', font=font('segoeuib.ttf', 22), fill='#FFB38F')
    # 256 colours keep the file small; this method keeps the stars' hues, which are few pixels among many dark ones.
    return im.resize((1200, 630), Image.LANCZOS).quantize(256, method=Image.Quantize.FASTOCTREE)


if __name__ == '__main__':
    from PIL import Image, ImageDraw
    out, w, h, ask = (sys.argv[1:] + [None, '1400', '800', ''][len(sys.argv) - 1:])[:4]
    picture, names = sky(int(w), int(h), ask)
    im = Image.fromarray((picture * 255).astype('uint8'))
    for x, y, name in names:
        ImageDraw.Draw(im).text((x, y), name, fill='#EEF1F7')
    im.save(out)
