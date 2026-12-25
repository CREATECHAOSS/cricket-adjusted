"""The Draft's cup, modelled in Blender and written to assets/trophy-models.mjs: a silver cup held in gold willow, because bats are made of
willow, with a cricket ball on its lid. Our own design; no real cup looks like it.

    python blender/run.py blender/trophy_models.py [picture.png] [draft]        (draft: only the picture)
"""
import math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
import bpy
from mathutils import Euler, Matrix, Vector

args = sys.argv[sys.argv.index('--') + 1:]
random.seed(8); sc = begin(); TAU = 2 * math.pi
GOLD, SILVER, WOOD = [], [], []

# ---------- the cup itself ----------
# Straight between BAND[0] and BAND[1], where assets/trophy.mjs lays the engraving on it.
BAND = (2.02, 2.5); LIP = 2.74
prof = spline([(0.1, 1.2), (0.16, 1.24), (0.32, 1.33), (0.52, 1.5), (0.67, 1.72), (0.745, 1.9)], 14)[:-1] + [(0.765, 1.97), (0.772, BAND[0]), (0.8, BAND[1]), (0.808, 2.55), (0.83, 2.63), (0.868, 2.7), (0.893, LIP - 0.012), (0.89, LIP), (0.872, LIP + 0.002), (0.84, 2.68), (0.79, 2.55)]
flute = lambda a, k: 1 + (0.03 * (abs(math.cos(a * 12)) ** 0.7 - 0.6) * smooth(min(k / 3, 1)) * smooth((13 - k) / 3) if k < 13 else 0)
SILVER.append(turned('bowl', prof, 96, 50, (False, False), flute))
for z, r, t in ((1.945, 0.757, 0.017), (2.575, 0.812, 0.013)):
    GOLD.append(turned('ring', [(r + t * math.cos(a), z + t * math.sin(a)) for a in (TAU * i / 6 for i in range(7))], 48, 180, (False, False)))
GOLD.append(turned('beads', [(0.905 + 0.016 * math.cos(a), LIP - 0.006 + 0.016 * math.sin(a)) for a in (TAU * i / 6 for i in range(7))], 64, 180, (False, False)))

# ---------- the lid and its ball ----------
lid = spline([(0.862, 2.755), (0.85, 2.79), (0.74, 2.86), (0.52, 2.945), (0.3, 3.02), (0.17, 3.09), (0.12, 3.15), (0.135, 3.2), (0.15, 3.215)], 20)
SILVER.append(turned('lid', lid, 96, 50, (False, True), lambda a, k: 1 + 0.05 * (abs(math.cos(a * 12)) ** 0.7 - 0.6) * smooth((k - 1.5) / 2.5) * smooth((15 - k) / 5)))
GOLD.append(turned('collar', [(0.12, 3.2), (0.165, 3.205), (0.175, 3.22), (0.165, 3.237), (0.12, 3.245)], 40, 60, (False, False)))
BALL = (3.44, 0.235)
seam = [-0.2, -0.165, -0.12, -0.075, -0.03, 0.03, 0.075, 0.12, 0.165, 0.2]; lats = [-1.45, -1.15, -0.88, -0.62, -0.4, *seam, 0.4, 0.62, 0.88, 1.15, 1.45]; rings = []
for la in lats:
    row = seam.index(la) if la in seam else -1; rings.append([])
    for i in range(48):
        a = TAU * i / 48; r = BALL[1] * (1 + 0.03 * math.exp(-(la / 0.19) ** 4) + 0 - (0.02 if row in (4, 5) else 0))
        rings[-1].append(((r * math.cos(la) * math.cos(a), r * math.cos(la) * math.sin(a), r * math.sin(la)), WHITE))
GOLD.append(place(loft('ball', rings, 70), (0, 0, BALL[0]), (0.62, 0.35, 0)))
for la in (-0.12, 0.12):                                                    # its stitches, in silver
    for i in range(44):
        a = TAU * (i + (la > 0) * 0.5) / 44; e = Vector((math.cos(la) * math.cos(a), math.cos(la) * math.sin(a), math.sin(la))); up = Vector((0, 0, 1)); go = (up * 0.8 + up.cross(e) * 0.6 * (1 if la > 0 else -1)).normalized()
        SILVER.append(place(tube([e * BALL[1] * 1.035 + go * k for k in (-0.015, 0, 0.015)], lambda t: 0.0062 * (1 - 0.6 * abs(2 * t - 1)), n=4), (0, 0, BALL[0]), (0.62, 0.35, 0)))

# ---------- willow: leaves, the plaited stem and the two branches that make the handles ----------
def leaf(length, wide, bend, fold=0.3, n=8, thick=0.012):
    """Long and narrow, creased down the middle; its stalk at the origin, pointing along +x with its face up."""
    rings = []
    for k in range(n):
        t = k / (n - 1); w = wide * max(math.sin(math.pi * min(t * 1.04, 1) ** 0.72), 0.0) ** 0.85 + 0.004; x = length * t; z = bend * t * t * length; th = thick * (1 - 0.7 * t)
        edge = w * (1 + 0.05 * math.sin(k * 2.4)); up = fold * w
        rings.append([((x, -edge, z + up), WHITE), ((x, -edge * 0.5, z + up * 0.36), WHITE), ((x, -0.006 - 0.04 * w, z + 0.002), WHITE), ((x, 0, z - 0.006), WHITE), ((x, 0.006 + 0.04 * w, z + 0.002), WHITE), ((x, edge * 0.5, z + up * 0.36), WHITE), ((x, edge, z + up), WHITE), ((x, edge * 0.5, z + up * 0.36 - th), WHITE), ((x, 0, z - 0.004 - th * 1.5), WHITE), ((x, -edge * 0.5, z + up * 0.36 - th), WHITE)])
    return loft('leaf', rings, 32)


def frame(o, at, along, face):
    """Points a leaf the way it should grow: x along, z towards face."""
    x = Vector(along).normalized(); y = Vector(face).cross(x).normalized(); z = x.cross(y)
    o.data.transform(Matrix.Translation(at) @ Matrix((x, y, z)).transposed().to_4x4()); o.data.update(); return o


def hugging(length, wide, a, start, n=9, off=0.012):
    """A leaf laid up the outside of the bowl at angle a, its tip curling away."""
    path = spline([(0.16, 1.235), (0.32, 1.33), (0.52, 1.5), (0.67, 1.72), (0.745, 1.9), (0.79, 2.02)], 60); rings = []
    for k in range(n):
        t = k / (n - 1); r, z = path[min(int(start + t * length), 59)]; r2, z2 = path[min(int(start + t * length) + 1, 59)]; out = off + 0.05 * t ** 5; w = wide * math.sin(math.pi * min(0.05 + t * 0.98, 1) ** 0.75) ** 0.85 + 0.004
        nr, nz = 0.75, -0.55 * (1 - t); q = math.hypot(nr, nz); nr, nz = nr / q, nz / q; ring = []
        for s, h in ((-1, 0.004), (-0.5, 0.02), (-0.06, 0.012), (0, 0.004), (0.06, 0.012), (0.5, 0.02), (1, 0.004), (0.5, -0.004), (0, -0.01), (-0.5, -0.004)):
            rr = r + nr * (out + h); b = a + s * w / max(rr, 0.2); ring.append(((rr * math.cos(b), rr * math.sin(b), z + nz * (out + h)), WHITE))
        rings.append(ring)
    return loft('leaf', rings, 32)


for i in range(12): GOLD.append(hugging(47 if i % 2 else 36, 0.13 if i % 2 else 0.115, TAU * (i + 0.5) / 12, 3, off=0.018 if i % 2 else 0.034))
for i in range(5):                                                          # the stem: five withies plaited round a silver core
    pts = []
    for k in range(27):
        t = k / 26; a = TAU * (i / 5 + 0.62 * t); r = 0.118 + 0.17 * (1 - t) ** 3.2 + 0.1 * t ** 5; pts.append((r * math.cos(a), r * math.sin(a), lerp(0.66, 1.29, t)))
    GOLD.append(tube(pts, lambda t: 0.052 - 0.016 * math.sin(math.pi * t), n=8))
SILVER.append(turned('core', [(0.2, 0.6), (0.13, 0.75), (0.095, 0.95), (0.1, 1.15), (0.17, 1.27)], 32, 180, (False, False)))
for i in range(5):
    a = TAU * (i / 5 + 0.36) ; GOLD.append(frame(leaf(0.36, 0.062, 0.3, 0.4), (0.13 * math.cos(a), 0.13 * math.sin(a), 0.98), (0.55 * math.cos(a + 0.5), 0.55 * math.sin(a + 0.5), 0.75), (math.cos(a), math.sin(a), -0.4)))

for side in (1, -1):
    path = spline([(0.7, 0, 1.79), (0.92, 0, 1.76), (1.15, 0, 1.92), (1.24, 0, 2.2), (1.17, 0, 2.5), (0.99, 0, 2.7), (0.905, 0, 2.64), (0.93, 0, 2.56)], 44)
    wind = [(side * x, 0.018 * math.sin(k * 0.7), z) for k, (x, y, z) in enumerate(path)]
    GOLD.append(tube(wind, lambda t: 0.043 - 0.017 * t, n=8))
    twine = []
    for k, (x, y, z) in enumerate(path[:36]):                               # a thinner shoot wound round it
        a = k * 0.62; d = Vector(path[k + 1]) - Vector(path[k]); d.normalize(); u = Vector((0, 1, 0)); v = d.cross(u); p = Vector((x, y, z)) + (u * math.cos(a) + v * math.sin(a)) * (0.05 - 0.017 * k / 43); twine.append((side * p.x, p.y, p.z))
    GOLD.append(tube(twine, lambda t: 0.016 * (1 - 0.4 * t), n=5))
    for j, (k, s, size) in enumerate(((6, 1, 0.34), (11, -1, 0.42), (16, 1, 0.48), (21, -1, 0.5), (26, 1, 0.48), (31, -1, 0.42), (36, 1, 0.34))):
        p, q = Vector(path[k]), Vector(path[min(k + 2, 43)]); d = (q - p).normalized(); out = Vector((d.z, 0, -d.x)); way = d * 0.85 + out * 0.5 + Vector((0, 0.42 * s, 0)); face = Vector((0, s, 0)) + out * 0.55 - d * 0.25
        m = lambda v: (side * v[0], v[1], v[2])
        GOLD.append(frame(leaf(size, 0.078, -0.3, 0.42), m(p), m(way), m(face)))

# ---------- the foot ----------
SILVER.append(turned('foot', [(0.6, 0.5), (0.6, 0.525), (0.585, 0.54), (0.52, 0.56), (0.44, 0.585), (0.33, 0.62), (0.245, 0.67), (0.2, 0.71), (0.17, 0.7)], 96, 40, (False, False), lambda a, k: 1 + (0.018 * (abs(math.cos(a * 16)) ** 0.7 - 0.5) if 3 <= k <= 6 else 0)))
GOLD.append(turned('ring', [(0.6 + 0.02 * math.cos(a), 0.515 + 0.02 * math.sin(a)) for a in (TAU * i / 6 for i in range(7))], 56, 180, (False, False)))

# ---------- the plinth: ebony, with room for the name; and the twelve-sided step that carries the plates, one for every title ----------
ebony = rgb('#ffffff')
WOOD.append(turned('plinth', [(0.6, 0.0), (0.76, 0.0), (0.765, 0.012), (0.765, 0.05), (0.74, 0.066), (0.727, 0.08), (0.727, 0.4), (0.74, 0.414), (0.752, 0.43), (0.748, 0.46), (0.7, 0.485), (0.62, 0.5), (0.5, 0.503)], 96, 30, (False, True)))
for z in (0.066, 0.414): GOLD.append(turned('wire', [(0.739 + 0.009 * math.cos(a), z + 0.009 * math.sin(a)) for a in (TAU * i / 6 for i in range(7))], 56, 180, (False, False)))

step = [turned('step', [(0.8, -0.4), (0.985, -0.4), (0.99, -0.385), (0.99, -0.35), (0.95, -0.33), (0.94, -0.32), (0.94, -0.06), (0.95, -0.05), (0.96, -0.02), (0.955, -0.006), (0.945, 0.0), (0.7, 0.0)], 12, 25, (False, True))]
for x in step: place(x, turn=(0, 0, TAU / 24 - math.pi / 2))              # a flat side to the front
W = 0.94 * math.cos(TAU / 24)                                               # how far the flat sides are from the middle


def plate():
    """A small shield, 0.4 by 0.2, facing the front."""
    w, h = 0.2, 0.1; out = [(-w, h * 0.72), (-w * 0.9, h), (0, h * 1.12), (w * 0.9, h), (w, h * 0.72), (w, -h * 0.72), (w * 0.9, -h), (0, -h * 1.12), (-w * 0.9, -h), (-w, -h * 0.72)]
    return loft('plate', [[((x * k, -y, z * k), WHITE) for x, z in out] for k, y in ((1, 0), (1, 0.007), (0.965, 0.012), (0.93, 0.009))], 20, (False, True))


gold, silver, wood, step, plate = joined('gold', GOLD), joined('silver', SILVER), joined('wood', WOOD), joined('step', step), plate()
if 'draft' not in args:
    for o in (gold, silver, wood): shaded(o, 0.85, 0.35, False)
    for x in sc.objects: x.hide_render = False
    shaded(step, 0.5, 0.3); shaded(plate, 0.2, 0.1)
    sets = {}
    for o in (gold, silver, wood, step, plate): sets[o.name] = pack(o)
    write(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'trophy-models.mjs'), 'The Draft\'s cup in assets/trophy.mjs. Made by blender/trophy_models.py; do not edit by hand.', sets)
    small = {}
    for o, k in ((gold, 0.2), (silver, 0.11), (wood, 0.14)):               # for the clubhouse cabinet, where there may be twenty
        x = copy(o); x.name = 'small_' + o.name; m = x.modifiers.new('d', 'DECIMATE'); m.ratio = k; bpy.context.view_layer.objects.active = x; x.select_set(True); bpy.ops.object.modifier_apply(modifier='d'); x.select_set(False); small[x.name] = pack(x); bpy.data.objects.remove(x)
    write(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'cup-models.mjs'), 'The Draft\'s cup made small, for the cabinet in assets/clubhouse.mjs. Made by blender/trophy_models.py; do not edit by hand.', small)

if args and args[0].endswith('.png'):
    for x in sc.objects: x.hide_render = False
    wear(gold, metal('g', '#f3b640', 0.16)); wear(silver, metal('s', '#e8ebf0', 0.12)); wear(wood, metal('w', '#1b1210', 0.25, 0)); wear(step, metal('w2', '#1b1210', 0.25, 0)); wear(plate, metal('p', '#e8ebf0', 0.25))
    for i in range(1, 12):
        x = copy(plate); x.data.transform(Matrix.Rotation(TAU * i / 12, 4, 'Z') @ Matrix.Translation((0, -W, -0.19)))
    plate.data.transform(Matrix.Translation((0, -W, -0.19)))
    w = sc.world = bpy.data.worlds.new('sky'); w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (0.16, 0.12, 0.1, 1)
    lamp((-5, -4, 5), 900, 3, (0, 0, 1.6)); lamp((5, -3, 3), 500, 2.5, (0, 0, 1.6), (1, 0.85, 0.65)); lamp((0, 5, 4), 700, 3, (0, 0, 2), (0.7, 0.8, 1)); lamp((0, -6, 1), 120, 4, (0, 0, 1.6)); lamp((0, 0, 8), 400, 3, (0, 0, 0))
    fl = turned('floor', [(9, -0.402), (0.01, -0.401)], 48); wear(fl, metal('f', '#2a1c18', 0.35, 0, False))
    big = 'big' in args
    snap(os.path.abspath(args[0]), (2.2, -8.6, 2.9), (0, 0, 1.5), 62, *((960, 1080) if big else (560, 630)), 64 if big else 28)
