"""The Draft's clubhouse: the room, empty and furnished, modelled in Blender with its light worked out beforehand.

    python blender/run.py blender/clubhouse_models.py shapes            the rooms' shapes and the four surfaces (a few seconds): assets/clubhouse/bare.mjs, full.mjs
    python blender/run.py blender/clubhouse_models.py light [samples]   and the light in both rooms (some minutes): assets/clubhouse/*.webp

The room is 9 m wide and 6.5 m deep. Blender's x is the page's x, its y (into the room) the page's -z, its z the page's y.
Three lights are baked apart, each as a grey picture, so that the page can mix them for any time of year: the sky through the window, the
sun, and the lamps. A dot's value is its light over SCALE, stored as sRGB. What comes and goes with the career isn't in here but in things.py.
"""
import json, math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
import bmesh, bpy, numpy as np
from mathutils import Matrix, Vector

args = sys.argv[sys.argv.index('--') + 1:]
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT = os.path.join(ROOT, 'assets', 'clubhouse'); os.makedirs(OUT, exist_ok=True)
TAU = 2 * math.pi; HW, HD, H = 4.5, 3.25, 3.4                               # half the width, half the depth, the height
WIN = (-0.85, 2.05, 0.92, 2.82)                                             # the window: x from, x to, sill, top
SCALE = {'sky': 1.2, 'sun': 4.0, 'lamp': 4.0}; SIZE = 1024
sc = begin()


# ---------- surfaces: grey pictures that repeat, 1 where the paint colour shows as it is ----------
def waves(shape, cells, rng, octaves=4):
    """Smooth noise that repeats, about 0 to 1. cells: how many bumps across (y, x)."""
    h, w = shape; out = np.zeros(shape); total = 0
    for o in range(octaves):
        cy, cx = cells[0] * 2 ** o, cells[1] * 2 ** o
        if cy > h or cx > w: break
        g = rng.random((cy, cx)); y, x = np.mgrid[0:h, 0:w]; y = y * cy / h; x = x * cx / w; i, j = y.astype(int), x.astype(int); s = lambda t: t * t * (3 - 2 * t); u, v = s(y - i), s(x - j); at = lambda a, b: g[a % cy, b % cx]
        out += 0.5 ** o * ((at(i, j) * (1 - v) + at(i, j + 1) * v) * (1 - u) + (at(i + 1, j) * (1 - v) + at(i + 1, j + 1) * v) * u); total += 0.5 ** o
    return out / total


def grain(n, rng, rings=14):
    """Wood, its grain running across (along u)."""
    bend = waves((n, n), (3, 2), rng, 3); y = np.mgrid[0:n, 0:n][0] / n
    lines = 0.5 + 0.5 * np.sin(TAU * (rings * y + 2 * bend)); fine = waves((n, n), (n // 4, 6), rng, 2); pores = (waves((n, n), (n // 2, 20), rng, 1) > 0.83)
    return 0.8 + 0.12 * lines ** 1.5 + 0.18 * (fine - 0.5) - 0.13 * pores


def surfaces():
    rng = np.random.default_rng(4); n = 512; wood = grain(n, rng)
    m = 1024; rows = 12; floor = np.zeros((m, m)); y = np.mgrid[0:m, 0:m][0]
    for r in range(rows):                                                   # boards 0.2 m wide, laid across
        a, b = round(m * r / rows), round(m * (r + 1) / rows); g = grain(m, rng, 9)[: b - a]; cut = rng.integers(0, m); tone = [0.86 + 0.2 * rng.random() for _ in range(2)]; x = (np.arange(m) - cut) % m; second = x > m * (0.4 + 0.25 * rng.random()); g = g * np.where(second, *tone); edge = np.where(second[1:] != second[:-1])[0]
        d = np.minimum(np.arange(b - a), np.arange(b - a)[::-1]); g *= np.clip(0.35 + d / 4, 0, 1)[:, None]
        for e in (*edge, cut): g[:, [(e - 1) % m, e % m, (e + 1) % m]] *= 0.45
        for e in (*edge, cut):
            for dy in (0.25, 0.75):
                for dx in (-12, 12): cy, cx = int((b - a) * dy), int(e + dx) % m; g[max(cy - 2, 0):cy + 2, max(cx - 2, 0):cx + 2] *= 0.4
        floor[a:b] = g
    plaster = 0.93 + 0.1 * (waves((n, n), (5, 5), rng, 5) - 0.5) + 0.06 * (waves((n, n), (90, 90), rng, 2) - 0.5)
    cork = 0.72 + 0.5 * (waves((256, 256), (70, 70), rng, 2) - 0.45); cork[waves((256, 256), (60, 60), rng, 1) > 0.86] *= 0.55
    return {'wood': wood, 'floor': floor, 'plaster': plaster, 'cork': cork}


def keep(name, a, quality, where=OUT):
    """a: 0 to 1 as it should look (sRGB)."""
    a = np.clip(a, 0, 1); a = np.dstack([a] * 3) if a.ndim == 2 else a; h, w = a.shape[:2]
    im = bpy.data.images.new(name, w, h); im.colorspace_settings.name = 'Non-Color'; im.pixels.foreach_set(np.dstack([a[::-1], np.ones((h, w))]).astype(np.float32).ravel()); p = os.path.join(where, name + '.webp'); im.filepath_raw = p; im.file_format = 'WEBP'; im.save(filepath=p, quality=quality); print(name, os.path.getsize(p) // 1024, 'KB'); return im


SURF = {k: keep(k, a, 72) for k, a in surfaces().items()}
TILE = {'wood': 1.1, 'floor': 2.4, 'plaster': 2.0, 'cork': 0.7, 'plain': 1.0}      # metres to one repeat


# ---------- pieces: each knows its surface, its colour and which way its grain runs ----------
class Room(list):
    def add(self, o, kind='plain', run=None):
        """run: the way the grain goes, 0 1 2 for x y z. Without it, the longest way."""
        me = o.data; uv = me.uv_layers.new(name='tile').data; size = [max(v.co[i] for v in me.vertices) - min(v.co[i] for v in me.vertices) for i in range(3)]; run = size.index(max(size)) if run is None else run; t = TILE[kind]; off = (random.random(), random.random()) if kind == 'wood' else (0, 0)
        for p in me.polygons:
            n = p.normal; face = max(range(3), key=lambda i: abs(n[i])); rest = [i for i in range(3) if i != face]; u = run if run in rest else rest[0]; v = [i for i in rest if i != u][0]
            for l in p.loop_indices: c = me.vertices[me.loops[l].vertex_index].co; uv[l].uv = (c[u] / t + off[0], c[v] / t + off[1])
        o['kind'] = kind; self.append(o); return o

    def box(self, x0, x1, y0, y1, z0, z1, c, kind='wood', bevel=0.006, run=None): return self.add(box(x1 - x0, y1 - y0, z1 - z0, ((x0 + x1) / 2, (y0 + y1) / 2, z0), c, bevel, 1), kind, run)


def frame(room, x0, x1, z0, z1, at, wide, deep, c, way='y', bevel=0.008):
    """Four mitred-looking strips. way: 'y' for something on the back wall, 'x' for a side wall (then x0, x1 run along y)."""
    for a, b, p, q in ((x0 - wide, x1 + wide, z1, z1 + wide), (x0 - wide, x1 + wide, z0 - wide, z0), (x0 - wide, x0, z0, z1), (x1, x1 + wide, z0, z1)):
        lo, hi = min(at, at + deep), max(at, at + deep); room.box(*((a, b, lo, hi) if way == 'y' else (lo, hi, a, b)), p, q, c, bevel=bevel)


def shell(room, bare):
    wall, oak, ceil = (rgb('#a5a797'), rgb('#7d6a55'), rgb('#cfcabc')) if bare else (rgb('#8fb39c'), rgb('#94603a'), rgb('#f4ecda')); boards = rgb('#93826c') if bare else rgb('#b07a46'); T = 0.3
    room.box(-HW, HW, -HD, HD, -0.1, 0, boards, 'floor', 0, 0); room.box(-HW, HW, -HD, HD, H, H + 0.1, ceil, 'plaster', 0)
    a, b, lo, hi = WIN
    for x0, x1, z0, z1 in ((-HW, a, 0, H), (b, HW, 0, H), (a, b, 0, lo), (a, b, hi, H)): room.box(x0, x1, HD, HD + T, z0, z1, wall, 'plaster', 0)
    for s in (-1, 1): room.box(*sorted((s * HW, s * (HW + 0.1))), -HD, HD, 0, H, wall, 'plaster', 0)
    # the wainscot: rails and sunk panels, on three walls
    top = 0.98
    def run(way, at, side, p, q):
        n = max(1, round((q - p) / 0.62)); w = (q - p) / n; d = lambda k: sorted((at, at - side * k)); put = lambda u0, u1, k, z0, z1, g=None, bev=0.006: room.box(*((u0, u1, *d(k)) if way == 'y' else (*d(k), u0, u1)), z0, z1, shade(oak, random.uniform(0.9, 1.08)), bevel=bev, run=g)
        along = 0 if way == 'y' else 1
        put(p, q, 0.045, 0, 0.16, along); put(p, q, 0.012, 0.16, top - 0.09, 2, 0); put(p, q, 0.035, top - 0.09, top - 0.02, along); put(p, q, 0.065, top - 0.02, top + 0.02, along, 0.012)
        for i in range(n + 1): u = p + i * w; put(max(p, u - 0.045), min(q, u + 0.045), 0.032, 0.16, top - 0.09, 2)
        for i in range(n): put(p + i * w + 0.1, p + (i + 1) * w - 0.1, 0.024, 0.24, top - 0.17, 2, 0.012)
    run('y', HD, 1, -HW, a - 0.1); run('y', HD, 1, b + 0.1, HW); run('x', -HW, -1, -HD, HD); run('x', HW, 1, -HD, HD)
    # window: a deep sill, the frame and its bars
    white = rgb('#d8d2c2') if bare else rgb('#f3ecdc')
    room.box(a - 0.14, b + 0.14, HD - 0.16, HD + T, lo - 0.05, lo, white, bevel=0.012); frame(room, a, b, lo, hi, HD, 0.1, -0.05, white)
    for x in (a, b): room.box(x - 0.03, x + 0.03, HD + 0.1, HD + 0.2, lo, hi, white)
    for z in (lo, hi): room.box(a, b, HD + 0.1, HD + 0.2, z - 0.03, z + 0.03, white)
    w = (b - a) / 3
    for i in (1, 2): room.box(a + i * w - 0.035, a + i * w + 0.035, HD + 0.09, HD + 0.19, lo, hi, white)
    for i in range(3): room.box(a + (i + 0.5) * w - 0.012, a + (i + 0.5) * w + 0.012, HD + 0.12, HD + 0.16, lo, hi, white, bevel=0.003)
    for z in (lo + 0.95, lo + 1.42): room.box(a, b, HD + 0.12, HD + 0.16, z - 0.012, z + 0.012, white, bevel=0.003)
    if bare: room.box(a, b, HD + 0.12, HD + 0.16, lo + 0.463, lo + 0.487, white, bevel=0.003)
    for x in (-3, -1, 1, 3): room.box(x - 0.09, x + 0.09, -HD, HD, H - 0.2, H, shade(oak, 0.85), bevel=0.012, run=1)
    for s in (-1, 1): room.box(*sorted((s * HW, s * (HW - 0.07))), -HD, HD, H - 0.28, H - 0.2, shade(oak, 0.9), bevel=0.02)
    room.box(-HW, HW, HD - 0.07, HD, H - 0.28, H - 0.2, shade(oak, 0.9), bevel=0.02)


PEGS = [round(1.72 - 0.44 * i, 3) for i in range(11)]                       # along the left wall, from the cabinet towards the reader


def bench(room, y0, y1, c, x=-HW + 0.1):
    for i in range(3): room.box(x + 0.02 + 0.13 * i, x + 0.135 + 0.13 * i, y0, y1, 0.44, 0.475, shade(c, random.uniform(0.92, 1.08)), bevel=0.008, run=1)
    n = max(2, round((y1 - y0) / 1.5) + 1)
    for i in range(n):
        y = lerp(y0 + 0.14, y1 - 0.2, i / (n - 1))
        room.box(x + 0.04, x + 0.1, y, y + 0.06, 0, 0.44, shade(c, 0.85)); room.box(x + 0.32, x + 0.38, y, y + 0.06, 0, 0.44, shade(c, 0.85)); room.box(x + 0.04, x + 0.38, y + 0.01, y + 0.05, 0.36, 0.44, shade(c, 0.85)); room.box(x + 0.06, x + 0.36, y + 0.015, y + 0.045, 0.1, 0.16, shade(c, 0.8))


def pegs(room, c):
    room.box(-HW, -HW + 0.03, PEGS[-1] - 0.3, PEGS[0] + 0.3, 1.8, 1.94, c, run=1)
    for y in PEGS: room.add(tube([(-HW + 0.02, y, 1.86), (-HW + 0.09, y, 1.865), (-HW + 0.125, y, 1.9)], 0.012, rgb('#c9a24a'), 7))


def shade_lamp(room, x, y, z, c, cord=None):
    if cord: room.add(tube([(x, y, z + 0.16), (x, y, cord)], 0.006, rgb('#2a2622'), 5))
    if c:
        o = turned('shade', [(0.035, 0.17), (0.05, 0.15), (0.06, 0.1), (0.19, 0.015), (0.2, 0.0), (0.185, 0.004), (0.055, 0.09), (0.03, 0.1)], 28, 50, (True, True)); place(o, (x, y, z))
        for v in o.data.attributes['paint'].data: v.color = (*c, 1)
        room.add(o)


BULBS = [(-2.7, 0.2, 2.42), (0.6, 0.2, 2.42), (3.1, 0.2, 2.42)]
CAB = (-4.05, -1.4, 2.78); SHELVES = [0.8, 1.4, 2.0]; CABTOP = 2.62


def furnished(room):
    oak, dark, brass = rgb('#a5693a'), rgb('#744726'), rgb('#d9b257'); random.seed(3)
    shell(room, False); pegs(room, oak); bench(room, PEGS[-1] - 0.3, PEGS[0] + 0.3, oak)
    room.box(-HW, -HW + 0.24, PEGS[-1] - 0.3, PEGS[0] + 0.3, 2.1, 2.13, oak, run=1)      # the shelf for the caps
    for y in (PEGS[-1] - 0.2, PEGS[5], PEGS[0] + 0.2): room.box(-HW, -HW + 0.2, y - 0.015, y + 0.015, 2.0, 2.1, oak); room.box(-HW, -HW + 0.03, y - 0.015, y + 0.015, 1.94, 2.1, oak)
    # the trophy cabinet: cupboards below, three shelves above
    x0, x1, front = CAB
    room.box(x0, x1, front, HD, 0, 0.1, shade(dark, 0.7)); room.box(x0, x1, front, HD, 0.1, 0.76, dark); room.box(x0 - 0.03, x1 + 0.03, front - 0.03, HD, 0.76, 0.8, oak, bevel=0.012)
    n = 4; w = (x1 - x0) / n
    for i in range(n):
        a = x0 + i * w; room.box(a + 0.015, a + w - 0.015, front - 0.018, front, 0.13, 0.73, oak, run=2); room.box(a + 0.08, a + w - 0.08, front - 0.028, front - 0.018, 0.2, 0.66, shade(oak, 1.1), bevel=0.01, run=2)
        k = a + (w - 0.05 if i % 2 == 0 else 0.05); room.add(place(turned('knob', [(0.006, 0), (0.006, 0.012), (0.014, 0.018), (0.014, 0.026), (0.006, 0.032)], 10, 40), (k, front - 0.018, 0.45), (math.pi / 2, 0, 0))); [setattr(v, 'color', (*brass, 1)) for v in room[-1].data.attributes['paint'].data]
    room.box(x0, x1, HD - 0.03, HD, 0.8, CABTOP, rgb('#8f6a45'), run=2)
    for x in (x0, x1 - 0.05): room.box(x, x + 0.05, front, HD, 0.8, CABTOP, dark, run=2)
    for z in SHELVES[1:]: room.box(x0 + 0.05, x1 - 0.05, front + 0.03, HD - 0.03, z - 0.025, z, oak)
    room.box(x0 - 0.05, x1 + 0.05, front - 0.05, HD, CABTOP, CABTOP + 0.06, oak, bevel=0.015); room.box(x0 - 0.02, x1 + 0.02, front - 0.02, HD, CABTOP + 0.06, CABTOP + 0.11, dark, bevel=0.012); room.box(x0 - 0.08, x1 + 0.08, front - 0.08, HD, CABTOP + 0.11, CABTOP + 0.14, oak, bevel=0.01)
    # the desk, its chair and lamp
    X, Y = 1.45, 1.1; room.box(X - 0.8, X + 0.8, Y - 0.4, Y + 0.4, 0.73, 0.77, oak, bevel=0.012); room.box(X - 0.68, X + 0.68, Y - 0.3, Y + 0.3, 0.77, 0.773, rgb('#2f6049'), 'plain', 0)
    for s in (-1, 1):
        a = X + s * 0.53; room.box(a - 0.2, a + 0.2, Y - 0.34, Y + 0.34, 0.08, 0.73, dark)
        for i in range(3): z = 0.12 + 0.2 * i; room.box(a - 0.175, a + 0.175, Y - 0.352, Y - 0.34, z, z + 0.18, oak, run=0); room.add(tube([(a - 0.05, Y - 0.352, z + 0.1), (a - 0.045, Y - 0.375, z + 0.095), (a + 0.045, Y - 0.375, z + 0.095), (a + 0.05, Y - 0.352, z + 0.1)], 0.006, brass, 6))
        room.box(a - 0.22, a + 0.22, Y - 0.36, Y + 0.36, 0, 0.08, shade(dark, 0.8))
    room.box(X - 0.33, X + 0.33, Y - 0.33, Y - 0.31, 0.58, 0.73, oak)
    L = (X + 0.52, Y + 0.16); room.add(place(turned('foot', [(0.09, 0), (0.09, 0.012), (0.03, 0.03), (0.012, 0.05), (0.012, 0.3), (0.02, 0.32)], 24, 40), (*L, 0.77))); [setattr(v, 'color', (*brass, 1)) for v in room[-1].data.attributes['paint'].data]
    room.add(loft('green', [[((L[0] + x, L[1] + r * math.cos(a), 1.07 + r * math.sin(a) * 1.1), rgb('#1f6a48')) for a in (math.pi * i / 10 for i in range(11))] for x, r in ((-0.16, 0.05), (-0.15, 0.075), (0.15, 0.075), (0.16, 0.05))], 60, around=False))
    green = rgb('#5a2a1c'); cx, cy = X, Y + 0.85                            # a captain's chair behind it
    room.add(turned('seat', [(0.05, 0.44), (0.24, 0.44), (0.26, 0.46), (0.25, 0.49), (0.05, 0.5)], 24, 40)); place(room[-1], (cx, cy, 0)); [setattr(v, 'color', (*green, 1)) for v in room[-1].data.attributes['paint'].data]
    for a in (0.8, 2.35, 3.95, 5.5): room.add(tube([(cx + 0.2 * math.cos(a), cy + 0.2 * math.sin(a), 0.45), (cx + 0.27 * math.cos(a), cy + 0.27 * math.sin(a), 0)], lambda t: 0.02 - 0.006 * t, dark, 8))
    arc = [(cx + 0.27 * math.cos(a), cy + 0.27 * math.sin(a), 0.78) for a in (lerp(-0.5, math.pi + 0.5, i / 14) for i in range(15))]; room.add(tube(arc, 0.024, dark, 8))
    for p in arc[1:-1:2]: room.add(tube([(lerp(cx, p[0], 0.85), lerp(cy, p[1], 0.85), 0.48), p], 0.01, dark, 6))
    # the scouting board, the honours board and the shelf of records: their frames; the page puts the rest in
    room.box(2.55, 4.15, HD - 0.03, HD, 1.22, 2.3, rgb('#c79a63'), 'cork', 0); frame(room, 2.55, 4.15, 1.22, 2.3, HD, 0.07, -0.05, oak)
    room.box(HW - 0.03, HW, 0.75, 2.55, 1.2, 2.55, rgb('#5c3119'), run=1); frame(room, 0.75, 2.55, 1.2, 2.55, HW, 0.08, -0.06, dark, 'x')
    room.box(HW - 0.07, HW, 0.62, 2.68, 2.63, 2.69, oak, bevel=0.015, run=1)
    room.box(HW - 0.025, HW, -2.45, 0.2, 1.22, 2.5, rgb('#4d7362'), 'plain', 0.004); frame(room, -2.45, 0.2, 1.22, 2.5, HW, 0.05, -0.045, oak, 'x')
    # the rug, the armchair, curtains, a kit bag and three lamps
    for k, (w, d, z, c) in enumerate(((1.75, 1.15, 0.012, '#6e1f1c'), (1.62, 1.02, 0.014, '#c9a566'), (1.55, 0.95, 0.016, '#6e1f1c'), (1.1, 0.5, 0.018, '#24394f'), (1.02, 0.42, 0.02, '#7d2a22'))): room.box(0.1 - w, 0.1 + w, -1.0 - d, -1.0 + d, 0 if k == 0 else z - 0.002, z, rgb(c), 'plain', 0)
    hide = rgb('#7a3b20'); ax, ay = 3.45, -0.75
    def cushion(w, d, h, at, turn=(0, 0, 0), c=hide): o = place(box(w, d, h, (0, 0, -h / 2), c, min(w, d, h) * 0.36, 4), at, turn); room.add(o)
    cushion(0.62, 0.62, 0.2, (ax, ay, 0.4)); cushion(0.86, 0.8, 0.26, (ax, ay, 0.22), c=shade(hide, 0.8))
    for s in (-1, 1): cushion(0.8, 0.2, 0.36, (ax, ay + s * 0.4, 0.45))
    cushion(0.22, 0.86, 0.66, (ax + 0.34, ay, 0.66), (0, 0.16, 0)); cushion(0.12, 0.58, 0.46, (ax + 0.22, ay, 0.7), (0, 0.16, 0), shade(hide, 1.12))
    for sx in (-1, 1):
        for sy in (-1, 1): room.add(tube([(ax + sx * 0.33, ay + sy * 0.33, 0.12), (ax + sx * 0.35, ay + sy * 0.35, 0)], 0.022, dark, 8))
    a, b, lo, hi = WIN
    for x, s in ((a - 0.12, -1), (b + 0.12, 1)):
        rows = []
        for z in np.linspace(0.12, 2.98, 9):
            pull = 0.2 * math.exp(-((z - 1.25) / 0.35) ** 2) if z > 0.9 else 0.2 * math.exp(-((0.9 - 1.25) / 0.35) ** 2) * (z / 0.9) ** 0.5
            rows.append([((x + s * (0.17 - u * 0.2) * (1 - pull * 2.4) + s * 0.02, HD - 0.12 - 0.04 * math.sin(u * 19) * (1 - 0.3 * (z / 3)), z), shade(rgb('#7c2d24'), 0.85 + 0.15 * math.sin(u * 19))) for u in np.linspace(-1, 1, 27)])
        o = loft('curtain', rows, 180, around=False)
        if sum(f.normal.y * f.area for f in o.data.polygons) > 0: o.data.flip_normals()      # loft picks a side for an open sheet: both must face the room
        room.add(o)
    room.add(tube([(a - 0.55, HD - 0.12, 3.0), (b + 0.55, HD - 0.12, 3.0)], 0.018, brass, 8))
    bag = rgb('#22304f'); o = loft('bag', [[((x, 0.17 * k * math.cos(t) * (1.0), 0.16 + 0.16 * k * math.sin(t)), bag if abs(x) > 0.32 or abs(x) < 0.26 else rgb('#e8602c')) for t in (TAU * i / 16 for i in range(16))] for x, k in ((-0.46, 0.55), (-0.45, 0.85), (-0.4, 0.98), (-0.33, 1), (-0.31, 1.0), (-0.27, 1.0), (-0.25, 1), (0, 0.95), (0.25, 1), (0.27, 1), (0.31, 1), (0.33, 1), (0.4, 0.98), (0.45, 0.85), (0.46, 0.55))], 50); room.add(place(o, (-3.72, -2.35, 0), (0, 0, 1.35)))
    for x, y, z in BULBS: shade_lamp(room, x, y, z, rgb('#1f4636'), H - 0.02)


def empty(room):
    random.seed(9); shell(room, True); bench(room, -1.2, 0.9, rgb('#8d7557'))
    old = rgb('#bcbfae')                                                    # paler where things used to hang and stand
    for x0, x1, z0, z1 in ((CAB[0], CAB[1], 1.02, CABTOP), (2.55, 4.15, 1.22, 2.3)): room.box(x0, x1, HD - 0.002, HD, z0, z1, old, 'plaster', 0)
    for y0, y1, z0, z1 in ((0.75, 2.55, 1.2, 2.55), (-2.45, 0.2, 1.22, 2.5)): room.box(HW - 0.002, HW, y0, y1, z0, z1, old, 'plaster', 0)
    room.box(-HW, -HW + 0.002, PEGS[-1] - 0.3, PEGS[0] + 0.3, 1.8, 1.94, old, 'plaster', 0)
    for x, y, a in ((1.2, 1.7, 0.4), (1.4, 1.55, 1.2), (-2.6, 2.2, 0.1)): room.add(place(box(0.55, 0.1, 0.02, (0, 0, 0), rgb('#7d6a55'), 0.003, 1), (x, y, 0.0), (0, 0, a)), 'wood')
    room.add(tube([(0.1, 0.2, 2.5), (0.1, 0.2, H)], 0.006, rgb('#2a2622'), 5)); room.add(place(turned('holder', [(0.022, 0), (0.022, 0.05), (0.01, 0.06)], 12, 40), (0.1, 0.2, 2.45))); [setattr(v, 'color', (0.12, 0.1, 0.09, 1)) for v in room[-1].data.attributes['paint'].data]


KINDS = ['wood', 'floor', 'plaster', 'cork', 'plain']


def surface(kind):
    m = bpy.data.materials.new(kind); m.use_nodes = True; t = m.node_tree; b = t.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = 0.8; b.inputs['Specular IOR Level'].default_value = 0
    a = t.nodes.new('ShaderNodeVertexColor'); a.layer_name = 'paint'; g = t.nodes.new('ShaderNodeGamma'); g.inputs[1].default_value = 2.2; t.links.new(a.outputs[0], g.inputs[0]); col = g.outputs[0]
    if kind in SURF:
        SURF[kind].colorspace_settings.name = 'sRGB'; u = t.nodes.new('ShaderNodeUVMap'); u.uv_map = 'tile'; i = t.nodes.new('ShaderNodeTexImage'); i.image = SURF[kind]; x = t.nodes.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = 'MULTIPLY'; x.inputs['Factor'].default_value = 1
        t.links.new(u.outputs[0], i.inputs[0]); t.links.new(col, x.inputs['A']); t.links.new(i.outputs[0], x.inputs['B']); col = x.outputs['Result']
    t.links.new(col, b.inputs['Base Color']); return m


MATS = {k: surface(k) for k in KINDS}


def one(name, build):
    """Everything in the room as one shape with a place for each bit of it on the light picture."""
    room = Room(); build(room)
    for o in room: o.data.materials.clear(); [o.data.materials.append(MATS[k]) for k in KINDS]; o.data.polygons.foreach_set('material_index', [KINDS.index(o['kind'])] * len(o.data.polygons))
    o = joined(name, list(room)); bm = bmesh.new(); bm.from_mesh(o.data); hidden = []      # without what nobody can see: undersides against the floor, backs against the walls, the outside
    for f in bm.faces:
        c, n = f.calc_center_median(), f.normal
        if (n.z < -0.9 and c.z < 0.02) or (n.y > 0.9 and c.y > HD - 0.02) or (n.x < -0.9 and c.x < -HW + 0.02) or (n.x > 0.9 and c.x > HW - 0.02) or (abs(n.y) > 0.9 and abs(c.y) > HD + 0.25) or c.z > H + 0.05 or c.z < -0.02 or (abs(c.y) > HD - 0.001 and abs(n.x) > 0.9 and abs(c.x) > HW - 0.01) or (n.y < -0.9 and c.y < -HD + 0.001): hidden.append(f)
    bmesh.ops.delete(bm, geom=hidden, context='FACES'); bm.to_mesh(o.data); bm.free(); o.data.uv_layers.new(name='light'); o.data.uv_layers['light'].active = True
    bpy.context.view_layer.objects.active = o; o.select_set(True); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=math.radians(50), island_margin=0.0, area_weight=0.0)
    bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(rotate=True, margin_method='FRACTION', margin=0.0022, shape_method='AABB'); bpy.ops.object.mode_set(mode='OBJECT'); o.select_set(False); return o


def parts(o):
    """The room as five shapes, one to a surface."""
    me = o.data; out = {}; tile, light, paint = me.uv_layers['tile'].data, me.uv_layers['light'].data, me.attributes['paint'].data; me.calc_loop_triangles(); turn = lambda v: (v[0], v[2], -v[1])
    for k, kind in enumerate(KINDS):
        seen, pos, nor, col, uv, uv1, idx = {}, [], [], [], [], [], []
        for t in me.loop_triangles:
            if t.material_index != k: continue
            for l in t.loops:
                v = me.loops[l].vertex_index; m = me.corner_normals[l].vector; a, b = light[l].uv, tile[l].uv; key = (v, *(round(x * 20) for x in m), round(a[0], 5), round(a[1], 5))
                if key not in seen:
                    seen[key] = len(seen); pos += [round(x / 6 * 32767) for x in turn(me.vertices[v].co)]; nor += [round(x * 127) for x in turn(m)]; col += [round(clamp(x) * 255) for x in paint[v].color[:3]]; uv += [round(clamp(x, -7.9, 7.9) / 8 * 32767) for x in b]; uv1 += [round(clamp(x) * 65535) for x in a]
                idx.append(seen[key])
        if idx: print(o.name, kind, len(seen), 'corners', len(idx) // 3, 'triangles'); out[kind] = dict(size=6, position=b64('h', pos), normal=b64('b', nor), color=b64('B', col), uv=b64('h', uv), uv1=b64('H', uv1), index=b64('H' if len(seen) < 65536 else 'I', idx))
    return out


ROOMS = {'bare': one('bare', empty), 'full': one('full', furnished)}
note = "Made by blender/clubhouse_models.py; do not edit by hand."
for name, o in ROOMS.items():
    path = os.path.join(OUT, name + '.mjs')
    with open(path, 'w', encoding='utf-8', newline='\n') as f: f.write(f"// The Draft's clubhouse, {'before anything is in it' if name == 'bare' else 'furnished'}. {note}\n// Little-endian numbers in base64, as in trophy-models.mjs; uv: 16-bit, 32767 = 8 repeats of the surface; uv1: 16-bit, the place on the light picture.\nexport const ROOM = {json.dumps(parts(o))};\n")
    print('wrote', path, os.path.getsize(path) // 1024, 'KB')
with open(os.path.join(OUT, 'places.mjs'), 'w', encoding='utf-8', newline='\n') as f: f.write(f"// Where things are in the clubhouse, in Blender's metres (x across, y into the room, z up). {note}\nexport const SCALE = {json.dumps(SCALE)}, PEGS = {PEGS}, SHELVES = {SHELVES}, CABINET = {list(CAB)}, WINDOW = {list(WIN)}, BULBS = {[list(b) for b in BULBS]}, ROOM = {[HW, HD, H]};\n")


# ---------- the light ----------
def lights(which, bare):
    a, b, lo, hi = WIN; made = []
    def add(kind, at, power, to=None, **k):
        l = bpy.data.lights.new('l', kind); l.energy = power; [setattr(l, x, v) for x, v in k.items()]; o = bpy.data.objects.new('l', l); sc.collection.objects.link(o); o.location = at; made.append(o)
        if to: o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat('-Z', 'Y').to_euler()
    if which == 'sky': add('AREA', ((a + b) / 2, HD + 0.32, (lo + hi) / 2), 150, ((a + b) / 2, 0, (lo + hi) / 2 - 0.35), shape='RECTANGLE', size=b - a, size_y=hi - lo)
    elif which == 'sun': add('SUN', (0, 9, 9), 9, (-3.0, 0, 3.6), angle=0.02)
    elif bare: add('POINT', (0.1, 0.2, 2.38), 80, shadow_soft_size=0.045)
    else:
        for x, y, z in BULBS: add('POINT', (x, y, z + 0.02), 60, shadow_soft_size=0.05)
        for z in (*SHELVES[1:], CABTOP): add('AREA', ((CAB[0] + CAB[1]) / 2, CAB[2] + 0.09, z - 0.035), 34, ((CAB[0] + CAB[1]) / 2, CAB[2] + 0.22, 0), shape='RECTANGLE', size=2.4, size_y=0.03)
        add('POINT', (1.97, 1.26, 1.07), 7, shadow_soft_size=0.03)
        for y, w in ((1.65, 1.6), (-1.1, 2.2)): add('AREA', (HW - 0.42, y, 2.85), 34, (HW - 0.02, y, 1.8), shape='RECTANGLE', size=0.05, size_y=w)
        add('AREA', (3.35, HD - 0.42, 2.62), 24, (3.35, HD, 1.7), shape='RECTANGLE', size=1.5, size_y=0.05)
        add('AREA', (-HW + 0.75, -0.5, 2.75), 60, (-HW, -0.5, 1.5), shape='RECTANGLE', size=0.05, size_y=4.2)
    return made


def bake(o, which, samples):
    """The light that falls on every dot, bounces included, without the colour of what it falls on."""
    im = bpy.data.images.new(which, SIZE, SIZE, float_buffer=True); im.colorspace_settings.name = 'Non-Color'
    for m in MATS.values(): n = m.node_tree.nodes; x = n.get('target') or n.new('ShaderNodeTexImage'); x.name = 'target'; x.image = im; n.active = x
    for x in ROOMS.values(): x.hide_render = x is not o; x.hide_set(x is not o)
    front = box(2 * HW, 0.1, H, (0, -HD - 0.05, 0), rgb('#8f9d8c')); wear(front, metal('front', '#8f9d8c', 0.9, 0, False))      # the wall behind the reader, which sends light back
    made = lights(which, o.name == 'bare'); sc.cycles.samples = samples; sc.cycles.max_bounces = 8; sc.cycles.diffuse_bounces = 8; sc.cycles.sample_clamp_indirect = 8
    w = sc.world = sc.world or bpy.data.worlds.new('w'); w.use_nodes = True; w.node_tree.nodes['Background'].inputs[1].default_value = 0
    for x in bpy.context.selected_objects: x.select_set(False)
    o.data.uv_layers['light'].active = True; o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.bake(type='DIFFUSE', pass_filter={'DIRECT', 'INDIRECT'}, margin=6, margin_type='EXTEND')
    a = np.empty(SIZE * SIZE * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(SIZE, SIZE, 4)[::-1, :, :3] @ np.array([0.2126, 0.7152, 0.0722]); o.select_set(False)
    for x in (*made, front): bpy.data.objects.remove(x)
    return a


def ids(o):
    """Which island each dot belongs to, so that the smoothing never crosses an edge: the dots' places in the room and the way they face."""
    me = o.data; uv = me.uv_layers['light'].data; me.calc_loop_triangles(); face = np.zeros((SIZE, SIZE, 6), np.float32)
    for t in me.loop_triangles:
        q = np.array([uv[l].uv for l in t.loops]) * SIZE; p = np.array([me.vertices[v].co for v in t.vertices]); x0, y0 = np.floor(q.min(0)).astype(int); x1, y1 = np.ceil(q.max(0)).astype(int) + 1; y, x = np.mgrid[max(y0, 0):min(y1, SIZE), max(x0, 0):min(x1, SIZE)]; d = (q[1, 0] - q[0, 0]) * (q[2, 1] - q[0, 1]) - (q[2, 0] - q[0, 0]) * (q[1, 1] - q[0, 1])
        if abs(d) < 1e-9 or not x.size: continue
        u = ((x + 0.5 - q[0, 0]) * (q[2, 1] - q[0, 1]) - (q[2, 0] - q[0, 0]) * (y + 0.5 - q[0, 1])) / d; v = ((q[1, 0] - q[0, 0]) * (y + 0.5 - q[0, 1]) - (x + 0.5 - q[0, 0]) * (q[1, 1] - q[0, 1])) / d; e = 0.02; ok = (u >= -e) & (v >= -e) & (u + v <= 1 + e); face[y[ok], x[ok], :3] = p[0] + u[ok, None] * (p[1] - p[0]) + v[ok, None] * (p[2] - p[0]); face[y[ok], x[ok], 3:] = t.normal
    return face[::-1]


def calm(a, guide, reach=0.09, tone=0.35, rounds=3):
    """Takes the speckle out: each dot becomes the mean of its neighbours that lie on the same surface close by and are about as bright."""
    on = np.abs(guide[..., 3:]).sum(-1) > 0
    for k in range(rounds):
        step = 2 ** k; total = np.zeros_like(a); weight = np.zeros_like(a); r = reach * step
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                b = np.roll(a, (dy * step, dx * step), (0, 1)); g = np.roll(guide, (dy * step, dx * step), (0, 1)); d = ((g[..., :3] - guide[..., :3]) ** 2).sum(-1) / r ** 2; n = (g[..., 3:] * guide[..., 3:]).sum(-1)
                w = np.exp(-d) * (n > 0.9) * np.exp(-((np.sqrt(np.maximum(b, 0)) - np.sqrt(np.maximum(a, 0))) / (tone * 0.6 ** k * (0.12 + np.sqrt(np.maximum(a, 0))))) ** 2); total += w * b; weight += w
        a = np.where(on & (weight > 0), total / np.maximum(weight, 1e-9), a)
    return a


if 'light' in args:
    samples = int(args[args.index('light') + 1]) if len(args) > args.index('light') + 1 and args[args.index('light') + 1].isdigit() else 192
    for name, o in ROOMS.items():
        guide = ids(o)
        for which in SCALE:
            a = calm(bake(o, which, samples), guide); print(name, which, 'brightest', round(float(np.quantile(a, 0.999)), 2), 'middle', round(float(np.median(a[a > 0])), 3) if (a > 0).any() else 0)
            v = np.clip(a / SCALE[which], 0, 1); keep(f'{name}-{which}', np.where(v <= 0.0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - 0.055), 80)
