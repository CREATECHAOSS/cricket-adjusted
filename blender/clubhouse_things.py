"""What comes and goes in the Draft's clubhouse with the career: shirts, caps, the record bat and ball, the letter and so on.
Written to assets/clubhouse/things.mjs.

    python blender/run.py blender/clubhouse_things.py [picture.png] [draft]

The shirt is cut from two flat pieces and hung up by Blender's cloth simulation, so its folds are real ones.
"""
import math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
import bpy, bmesh, numpy as np
from mathutils import Matrix, Vector

args = sys.argv[sys.argv.index('--') + 1:]; sc = begin(); random.seed(6); TAU = 2 * math.pi
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); G = lambda v: [v, v, v]


def tint(o, c):
    for v in o.data.attributes['paint'].data: v.color = (*c, 1)
    return o


# ---------- the shirt: 0.62 m tall, its back to the front, its collar at the origin ----------
def shirt():
    out = [(0.075, 0.0), (0.17, -0.03), (0.225, -0.055), (0.38, -0.2), (0.31, -0.29), (0.225, -0.215), (0.222, -0.4), (0.232, -0.62)]      # half its outline, from the collar round to the hem
    edge = [(x, z) for x, z in out] + [(-x, z) for x, z in reversed(out)]; n = 0.016
    def inside(x, z):
        hit = False
        for (x0, z0), (x1, z1) in zip(edge, edge[1:] + edge[:1]):
            if (z0 > z) != (z1 > z) and x < (x1 - x0) * (z - z0) / (z1 - z0) + x0: hit = not hit
        return hit
    def pull(x, z):                                                         # a dot just outside goes to the nearest place on the outline
        best = None
        for (x0, z0), (x1, z1) in zip(edge, edge[1:] + edge[:1]):
            d = (x1 - x0) ** 2 + (z1 - z0) ** 2; t = clamp(((x - x0) * (x1 - x0) + (z - z0) * (z1 - z0)) / d); p = (x0 + t * (x1 - x0), z0 + t * (z1 - z0)); q = math.dist(p, (x, z))
            if best is None or q < best[0]: best = (q, p)
        return best
    grid = {}
    for i in range(-26, 27):
        for k in range(0, 42):
            x, z = i * n, -k * n; d, p = pull(x, z)
            if inside(x, z) or d < n * 0.74: grid[i, k] = (p if d < n * 0.74 else (x, z), d < n * 0.74)
    bm = bmesh.new(); vs = {}
    for (i, k), ((x, z), rim) in grid.items():
        for s in (0, 1):
            if s and rim and not (z < -0.605 or abs(x) < 0.07 and z > -0.02): vs[i, k, 1] = vs[i, k, 0]; continue      # sewn together everywhere but the neck and the hem
            vs[i, k, s] = bm.verts.new((x, (-0.012 if s == 0 else 0.012) * (0.4 if rim else 1), z))
    for (i, k) in grid:
        q = [(i, k), (i + 1, k), (i + 1, k + 1), (i, k + 1)]
        if all(c in grid for c in q):
            for s in (0, 1):
                f = [vs[(*c, s)] for c in q]
                if len(set(f)) == 4 and not all(grid[c][1] and s and vs[(*c, 0)] is vs[(*c, 1)] for c in q): bm.faces.new(f if s else f[::-1])
    for v in [v for v in bm.verts if not v.link_faces]: bm.verts.remove(v)
    me = bpy.data.meshes.new('shirt'); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new('shirt', me); sc.collection.objects.link(o)
    flat = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', flat); flat = flat.reshape(-1, 3)
    pin = o.vertex_groups.new(name='pin'); pin.add([v.index for v in me.vertices if abs(v.co.x) < 0.235 and v.co.z > -0.028 - 0.2 * max(0, abs(v.co.x) - 0.075)], 1, 'REPLACE')      # it hangs from its shoulders, as on a hanger
    # the wall behind and the peg
    wall = box(2, 0.05, 2, (0, 0.05, -1.4)); wall.modifiers.new('c', 'COLLISION'); wall.collision.thickness_outer = 0.004
    peg = tube([(0, 0.06, -0.012), (0, -0.0, -0.01)], 0.011, n=8); peg.modifiers.new('c', 'COLLISION'); peg.collision.thickness_outer = 0.003
    m = o.modifiers.new('cloth', 'CLOTH'); c = m.settings; c.quality = 8; c.mass = 0.18; c.tension_stiffness = 18; c.compression_stiffness = 18; c.shear_stiffness = 6; c.bending_stiffness = 0.35; c.vertex_group_mass = 'pin'; c.air_damping = 1.5
    m.collision_settings.use_self_collision = True; m.collision_settings.self_distance_min = 0.004; m.collision_settings.distance_min = 0.004; c.effector_weights.gravity = 1; c.use_pressure = True; c.uniform_pressure_force = 0.9; c.shrink_min = -0.07
    m.point_cache.frame_start = 1; m.point_cache.frame_end = 70
    for f in range(1, 71): sc.frame_set(f)
    done = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); o.modifiers.clear(); o.data = done; bpy.data.objects.remove(wall); bpy.data.objects.remove(peg)
    uv = done.uv_layers.new(name='uv').data; paint = done.attributes.new('paint', 'FLOAT_COLOR', 'POINT').data
    for l in done.loops: x, y, z = flat[l.vertex_index]; uv[l.index].uv = ((x + 0.39) / 0.78, (z + 0.7) / 0.78)
    for i, p in enumerate(paint): p.color = (1, 1, 1, 1)
    m = o.modifiers.new('s', 'SUBSURF'); m.levels = 1; m.render_levels = 1; m = o.modifiers.new('t', 'SMOOTH'); m.factor = 0.5; m.iterations = 4
    m = o.modifiers.new('d', 'DECIMATE'); m.ratio = 0.3
    done = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); o.modifiers.clear(); o.data = done
    done.polygons.foreach_set('use_smooth', [True] * len(done.polygons)); print('shirt spans', [round(x, 2) for x in o.dimensions]); return o


# ---------- a cap with six panels, on its side of the shelf: its middle at the origin, the peak to the front ----------
def cap():
    rings = []; N = 36; crown = spline([(0.0915, 0, 0), (0.094, 0, 0.03), (0.088, 0, 0.07), (0.064, 0, 0.103), (0.03, 0, 0.12), (0.006, 0, 0.124)], 13)
    for k, (r, _, z) in enumerate(crown): rings.append([((math.sin(a) * r * (1 - 0.018 * (abs(math.cos(3 * a)) > 0.985)), -math.cos(a) * r * 1.12 * (1 - 0.018 * (abs(math.cos(3 * a)) > 0.985)), z), G(0.72 if abs(math.cos(3 * a)) > 0.985 else 1) if k > 1 else G(0.9)) for a in (TAU * i / N for i in range(N))])
    parts = [loft('cap', rings, 60, (False, True)), place(turned('button', [(0.012, 0), (0.013, 0.004), (0.008, 0.01), (0.001, 0.012)], 12, 80), (0, 0, 0.122))]
    tint(parts[1], G(0.8)); brim = []
    for t, dz in ((0, 0), (0.35, 0), (0.7, 0), (0.95, 0), (1, -0.002), (0.95, -0.005), (0.5, -0.005), (0, -0.005)):
        brim.append([((math.sin(a) * (0.0915 + 0.012 * t), -math.cos(a) * 0.1025 - 0.075 * t * max(math.cos(a * 1.18), 0) ** 0.8, 0.012 + dz - 0.012 * t - 0.022 * (abs(a) / 1.2) ** 2 * (0.3 + t)), G(0.62 if t in (0.35, 0.7) else 0.85)) for a in (lerp(-1.25, 1.25, i / 18) for i in range(19))])
    parts.append(loft('peak', brim, 60, around=False)); return joined('cap', parts)


def badge():
    """A round badge, 1 m across, facing the front; the page writes on it."""
    return loft('badge', [[((r * math.sin(a), -y, r * math.cos(a)), WHITE) for a in (TAU * i / 32 for i in range(32))] for r, y in ((0.5, 0), (0.5, 0.05), (0.46, 0.07), (0.43, 0.05))], 30, (False, True))


# ---------- the record bat, 0.86 m, hanging face to the front by its handle; the ball on a turned stand; a shield; a small plate ----------
def bat():
    willow, cane, grip = rgb('#e2c48f'), rgb('#c0905a'), rgb('#7a1f1a'); rings = []; N = 20; cols = 7; lines = [1.0, 0.9, 1.02, 0.94, 1.0, 0.89, 1.02]
    for k in range(N + 1):
        t = k / N; z = lerp(-0.29, -0.86, t); half = 0.054 * lerp(0.4, 1, smooth(t / 0.1) ** 0.6) * (1 - 0.2 * clamp((t - 0.96) / 0.04) ** 2); swell = math.exp(-((t - 0.68) / 0.27) ** 2); toe = 1 - 0.45 * clamp((t - 0.93) / 0.07) ** 2; ring = []
        red = [0.75 * math.exp(-((u / 0.5) ** 2) - ((t - 0.62) / 0.13) ** 2) * (0.6 + 0.4 * math.sin(k * 2.3 + i * 1.7)) for i in range(cols) for u in [2 * i / (cols - 1) - 1]]
        for i in range(cols): u = 2 * i / (cols - 1) - 1; ring.append(((u * half, -0.017 * (1 - 0.22 * u * u), z), mix(mix(shade(willow, lines[i]), cane, 1 if abs(u) < 0.42 * (1 - t / 0.2) else 0), rgb('#8a3526'), red[i] * 0.55)))
        for i in range(cols): u = 1 - 2 * i / (cols - 1); h = lerp(0.016, 0.034, smooth(t * 1.6)) * toe; h += (lerp(0.034, 0.072, swell) * toe - h) * (1 - abs(u)) ** 1.35; ring.append(((u * half, -0.013 + h, z), shade(willow, 0.9)))
        rings.append(ring)
    prof = [(0.0195, -0.31, cane), (0.0195, -0.285, cane), (0.022, -0.28, grip)] + [(0.021 if i % 2 else 0.0232, lerp(-0.28, -0.012, i / 14), shade(grip, 1.4 if i % 2 == 0 else 0.7)) for i in range(1, 14)] + [(0.025, -0.01, grip), (0.024, -0.002, grip), (0.012, 0, shade(grip, 1.2))]
    return joined('bat', [loft('blade', rings, 50), turned('handle', prof, 12, 60)])


def ball():
    hide, thread, SEG = rgb('#8e1a16'), rgb('#efe3c8'), 60; seam = [-0.21, -0.165, -0.12, -0.04, 0.04, 0.12, 0.165, 0.21]; lats = [-1.45, -1.15, -0.85, -0.55, -0.35, *seam, 0.35, 0.55, 0.85, 1.15, 1.45]; rings = []
    for la in lats:
        row = seam.index(la) if la in seam else -1
        rings.append([]); 
        for i in range(SEG):
            a = TAU * i / SEG; r = 0.036 * (1 + 0.03 * math.exp(-(la / 0.2) ** 4)); c = hide
            if row in (1, 2, 5, 6) and (i + (row > 4)) % 2: r *= 1.02; c = thread
            elif row in (3, 4): c = shade(hide, 0.75)
            rings[-1].append(((r * math.cos(la) * math.cos(a), r * math.cos(la) * math.sin(a), r * math.sin(la)), c))
    return place(loft('ball', rings, 80), turn=(0.5, 0.45, 0))


def stand(): return tint(turned('stand', [(0.055, 0), (0.057, 0.006), (0.05, 0.014), (0.025, 0.02), (0.014, 0.035), (0.013, 0.055), (0.02, 0.066), (0.026, 0.072), (0.022, 0.071)], 28, 40, (True, True)), rgb('#5b341b'))


def shield():
    pts = [(-0.5, 0.5), (0, 0.56), (0.5, 0.5), (0.5, 0.0), (0.42, -0.28), (0.24, -0.46), (0, -0.6), (-0.24, -0.46), (-0.42, -0.28), (-0.5, 0.0)]
    return tint(loft('shield', [[((x * k, -y, z * k), WHITE) for x, z in pts] for k, y in ((1, 0), (1, 0.05), (0.93, 0.085), (0.88, 0.085))], 25, (False, True)), rgb('#6a3c1f'))


# ---------- on the desk: a letter with its seal, the envelope, a crumpled one, a pen, books, a mug, and the box for a sacked manager ----------
def sheet(w, d, curl, name, noise=0.0, n=14):
    rings = []; bumps = [(random.uniform(-w, w) / 2, random.uniform(-d, d) / 2, random.uniform(-1, 1), random.uniform(0.02, 0.06)) for _ in range(26)]
    for j in range(n + 1):
        v = j / n - 0.5; rings.append([])
        for i in range(n + 1):
            u = i / n - 0.5; z = 0.002 + curl * (abs(2 * u) ** 3 * (0.5 + v) + abs(2 * v) ** 4 * 0.5); 
            if noise: z += noise * (1 + sum(k * max(0, 1 - math.dist((u * w, v * d), (a, b)) / r) for a, b, k, r in bumps))
            rings[-1].append(((u * w, v * d, z), WHITE))
    o = loft(name, rings, 180 if not noise else 18, around=False); uv = o.data.uv_layers.new(name='uv').data
    for l in o.data.loops: c = o.data.vertices[l.vertex_index].co; uv[l.index].uv = (c.x / w + 0.5, c.y / d + 0.5)
    return o


def seal():
    n = 26; edge = [0.016 * (1 + 0.1 * math.sin(3 * a + 1) + 0.06 * math.sin(7 * a)) for a in (TAU * i / n for i in range(n))]
    return loft('seal', [[((edge[i] * k * math.cos(TAU * i / n), edge[i] * k * math.sin(TAU * i / n), z), WHITE) for i in range(n)] for k, z in ((1, 0), (1.02, 0.002), (0.9, 0.004), (0.7, 0.0042), (0.62, 0.003), (0.3, 0.003))], 60, (False, True))


def clutter():
    out = []; y = 0; at = (-0.6, 0.12)
    for w, d, h, c, a in ((0.2, 0.28, 0.035, '#6e1f1c', 0.1), (0.19, 0.27, 0.028, '#24394f', -0.05), (0.17, 0.24, 0.03, '#2f5a43', 0.2)):
        out.append(place(joined('book', [box(w, d, h, c=rgb(c), bevel=0.003, steps=1), box(w - 0.012, d + 0.001, h - 0.01, (0.008, 0, 0.005), rgb('#e8dcc0'))]), (*at, y), (0, 0, a))); y += h
    pot = turned('pot', [(0.036, 0), (0.038, 0.004), (0.036, 0.095), (0.033, 0.095), (0.032, 0.01)], 20, 40, (True, True)); tint(pot, rgb('#3b2a20')); out.append(place(pot, (0.32, 0.2, 0)))
    for i, c in enumerate(('#c9a24a', '#22304f', '#7a1f1a')): a = 1 + i * 2.1; out.append(tube([(0.32 + 0.01 * math.cos(a), 0.2 + 0.01 * math.sin(a), 0.01), (0.32 + 0.04 * math.cos(a), 0.2 + 0.04 * math.sin(a), 0.16)], 0.004, rgb(c), 6))
    mug = turned('mug', [(0.036, 0), (0.04, 0.004), (0.041, 0.088), (0.037, 0.09), (0.035, 0.075), (0.001, 0.072)], 24, 45, (True, False)); tint(mug, rgb('#e9e2d2')); out.append(place(mug, (-0.3, 0.2, 0))); out.append(tube([(-0.262, 0.2, 0.07), (-0.235, 0.2, 0.07), (-0.228, 0.2, 0.045), (-0.24, 0.2, 0.022), (-0.262, 0.2, 0.02)], 0.005, rgb('#e9e2d2'), 7))
    out.append(place(tube([(0, 0, 0.006), (0.07, 0, 0.007), (0.13, 0, 0.006)], lambda t: 0.0055 - 0.004 * max(0, (t - 0.8) / 0.2), rgb('#1a1a1e'), 8), (0.02, -0.12, 0), (0, 0, 0.5))); return joined('clutter', out)


def carton():
    c = rgb('#b98f5e'); w, d, h, t = 0.42, 0.3, 0.26, 0.006; out = [box(w, d, t, c=shade(c, 0.7))]
    for s in (-1, 1): out += [box(w, t, h, (0, s * d / 2, 0), c), box(t, d, h, (s * w / 2, 0, 0), c)]
    for s in (-1, 1): out += [place(box(w, 0.13, t, (0, s * 0.065, 0), shade(c, 1.08)), (0, s * d / 2, h), (s * -0.7, 0, 0)), place(box(0.14, d, t, (s * 0.07, 0, 0), shade(c, 1.05)), (s * w / 2, 0, h), (0, s * 0.8, 0))]
    out += [place(box(0.03, 0.2, 0.28, c=rgb('#24394f')), (-0.1, 0, 0.05), (0, 0.15, 0.1)), place(box(0.025, 0.2, 0.26, c=rgb('#6e1f1c')), (-0.05, 0.01, 0.05), (0, 0.1, 0.05)), place(tint(turned('trophy', [(0.03, 0), (0.03, 0.02), (0.01, 0.04), (0.01, 0.1), (0.04, 0.16), (0.045, 0.2), (0.04, 0.2)], 16, 40), rgb('#c9a24a')), (0.08, 0.03, 0.13), (0.2, 0.25, 0))]
    out.append(tube([(0.12, -0.06, 0.1), (0.15, -0.07, 0.3), (0.19, -0.05, 0.42)], 0.012, rgb('#7a1f1a'), 8)); return joined('carton', out)


def plinth():
    """What the cup stands on while you hold it: 0.9 m tall."""
    c, d = rgb('#5b341b'), rgb('#8a5428'); out = [box(0.5, 0.5, 0.08, (0, 0, 0), shade(c, 0.85), 0.008), box(0.4, 0.4, 0.76, (0, 0, 0.08), c, 0.006), box(0.5, 0.5, 0.06, (0, 0, 0.84), d, 0.014)]
    for a in range(4): out.append(place(box(0.28, 0.02, 0.58, (0, -0.2, 0.17), d, 0.008), turn=(0, 0, a * math.pi / 2)))
    return joined('plinth', out)


MADE = [shirt(), cap(), badge(), bat(), ball(), stand(), shield(), sheet(0.21, 0.297, 0.004, 'letter'), sheet(0.21, 0.297, 0.006, 'crumpled', 0.009, 26), sheet(0.22, 0.11, 0.001, 'envelope', n=4), seal(), clutter(), carton(), plinth()]
for o in MADE: shaded(o, 0.75, 0.25 if o.name in ('shirt', 'plinth', 'carton') else 0.08)
if 'draft' not in args:
    sets = {}
    for o in MADE: sets[o.name] = pack(o, ['uv'] if 'uv' in o.data.uv_layers else None)
    write(os.path.join(ROOT, 'assets', 'clubhouse', 'things.mjs'), 'What comes and goes in the Draft\'s clubhouse. Made by blender/clubhouse_things.py; do not edit by hand. uv: 16-bit, 0 to 1.', sets)
if args and args[0].endswith('.png'):
    for i, o in enumerate(MADE):
        o.hide_render = False; wear(o, metal('m', '#e8602c' if o.name in ('shirt', 'cap') else '#ffffff', 0.7, 0)); big = max(o.dimensions); k = 0.8 / big; mid = sum((Vector(c) for c in o.bound_box), Vector()) / 8
        flat = o.name in ('letter', 'crumpled', 'envelope', 'seal', 'clutter', 'carton', 'ball', 'cap'); m = Matrix.Rotation(-0.75 if flat else 0.0, 4, 'X') @ Matrix.Rotation(0.35, 4, 'Z') @ Matrix.Scale(k, 4) @ Matrix.Translation(-mid); m = Matrix.Rotation(0.75 if flat else 0, 4, 'X') @ Matrix.Rotation(0.35, 4, 'Z') @ Matrix.Scale(k, 4) @ Matrix.Translation(-mid); o.matrix_world = Matrix.Translation(((i % 5 - 2) * 0.95, 0, 1 - (i // 5) * 0.95)) @ m
    w = sc.world; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (0.22, 0.25, 0.3, 1); lamp((-3, -4, 4), 420, 1.5); lamp((4, -3, 1), 120, 2)
    snap(os.path.abspath(args[0]), (0, -9, 0.05), (0, 0, 0.05), 62, 1280, 800, 24)
