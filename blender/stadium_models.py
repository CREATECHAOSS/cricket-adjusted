"""The bat, ball, stumps, bails and players' kit of the 3D ground, modelled in Blender and written to assets/stadium-models.mjs.

Run from the project folder (about 15 seconds, no window):
    blender -b --factory-startup --addons cycles -P blender/stadium_models.py -- [picture.png]

Shapes and colours are made here from numbers; nothing is copied from a real maker's bat or ball. Blender rounds and joins the shapes and
works out how much light reaches each corner (ambient occlusion), which is baked into the colours, so the page needs no pictures.
Blender's up is z and its front is -y; the page's up is y and its front is +z.
"""
import base64, json, math, os, random, struct, sys
import bmesh, bpy

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
random.seed(5)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 48
sc.render.threads_mode = 'FIXED'; sc.render.threads = 6
lerp = lambda a, b, t: a + (b - a) * t
clamp = lambda x, a=0.0, b=1.0: min(max(x, a), b)
smooth = lambda t: (lambda t: t * t * (3 - 2 * t))(clamp(t))
rgb = lambda h: [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
mix = lambda a, b, t: [lerp(p, q, clamp(t)) for p, q in zip(a, b)]
shade = lambda c, k: [clamp(v * k) for v in c]


def loft(name, rings, sharp=40, caps=(True, True)):
    """rings: lists of ((x, y, z), colour), the same number in each, joined up in order."""
    bm = bmesh.new(); paint = bm.verts.layers.float_color.new('paint')
    def vert(p, c):
        v = bm.verts.new(p); v[paint] = (*c, 1); return v
    vs = [[vert(p, c) for p, c in r] for r in rings]
    for a, b in zip(vs, vs[1:]):
        for i in range(len(a)):
            j = (i + 1) % len(a); bm.faces.new((a[i], a[j], b[j], b[i]))
    for k, r in ((0, vs[0]), (-1, vs[-1])):
        if caps[k]:
            mid = vert([sum(v.co[i] for v in r) / len(r) for i in range(3)], r[0][paint][:3])
            for i in range(len(r)): bm.faces.new((r[i], r[(i + 1) % len(r)], mid))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bmesh.ops.triangulate(bm, faces=bm.faces)
    for f in bm.faces: f.smooth = True
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.set_sharp_from_angle(angle=math.radians(sharp))
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    return o


def turned(name, prof, seg, sharp=40, grain=0.0, caps=(True, True)):
    """Turned on a lathe. prof: (radius, z, colour), from the bottom up; grain darkens some of the strips up the side."""
    tone = [1 - grain * random.random() for _ in range(seg)]
    return loft(name, [[((r * math.cos(a), r * math.sin(a), z), shade(c, tone[i])) for i in range(seg) for a in [2 * math.pi * i / seg]] for r, z, c in prof], sharp, caps)


# ---------- the bat: 0.86 m, the hands at the middle of the handle, the face to the front ----------
def bat():
    willow, cane, grip = rgb('#e9cf9f'), rgb('#c99a5e'), rgb('#23262e')
    TOP, SHOULDER, TOE, N = 0.12, -0.17, -0.74, 22
    lines = [1.0, 0.86, 1.02, 0.9, 1.0, 0.84, 1.03, 0.9, 1.0]                # the grain on the face
    rings, cols = [], len(lines)
    def ring(half, face, edge, spine, z, paint):
        out = []
        for i in range(cols):                                               # the face, very slightly rounded
            u = 2 * i / (cols - 1) - 1; out.append(((u * half, -face * (1 - 0.22 * u * u), z), paint(lines[i], u, True)))
        for i in range(cols):                                               # the back, up to the spine and down again
            u = 1 - 2 * i / (cols - 1); h = edge + (spine - edge) * (1 - abs(u)) ** 1.35; out.append(((u * half * (1.0 if abs(u) < 1 else 1.0), -face * 0.78 + h, z), paint(lines[::-1][i], u, False)))
        return out
    for k in range(N + 1):
        t = (k / N) ** 0.9; z = lerp(SHOULDER, TOE, t)
        half = 0.056 * lerp(0.36, 1, smooth(t / 0.085) ** 0.6) * (1 - 0.16 * clamp((t - 0.965) / 0.035) ** 2)
        swell = math.exp(-((t - 0.68) / 0.27) ** 2); toe = 1 - 0.45 * clamp((t - 0.93) / 0.07) ** 2
        def paint(g, u, front, t=t):
            c = shade(willow, g if front else 0.5 + 0.5 * g)
            if front: c = mix(c, cane, 1 if abs(u) < 0.42 * (1 - t / 0.2) else 0)            # the handle's wedge let into the blade
            return mix(c, rgb('#a9814f'), 0.75 * clamp((t - 0.95) / 0.05))                   # the toe, worn darker
        rings.append(ring(half, 0.017, lerp(0.016, 0.034, smooth(t * 1.6)) * toe, lerp(0.034, 0.074, swell) * toe, z, paint))
    blade = loft('blade', rings, 50)
    prof = [(0.0195, SHOULDER - 0.02, cane), (0.0195, SHOULDER + 0.012, cane), (0.0225, SHOULDER + 0.016, grip)]
    steps = 16
    for i in range(1, steps): prof.append((0.0215 if i % 2 else 0.0235, lerp(SHOULDER + 0.016, TOP - 0.012, i / steps), shade(grip, 1.5 if i % 2 == 0 else 0.8)))
    prof += [(0.0255, TOP - 0.01, grip), (0.0255, TOP - 0.002, grip), (0.018, TOP, shade(grip, 1.3))]
    handle = turned('handle', prof, 10, 60)
    for o in (blade, handle): o.select_set(True)
    bpy.context.view_layer.objects.active = blade; bpy.ops.object.join(); blade.name = 'bat'; blade.select_set(False)
    return blade


# ---------- the ball: radius 1, the seam round its middle ----------
def ball():
    white, thread, dirt, SEG = rgb('#fbfaf4'), rgb('#2c6e49'), rgb('#cdbf9f'), 80
    seam = [-0.21, -0.17, -0.125, -0.08, -0.035, 0.035, 0.08, 0.125, 0.17, 0.21]
    lats = [-1.47, -1.2, -0.95, -0.72, -0.5, -0.34] + seam + [0.34, 0.5, 0.72, 0.95, 1.2, 1.47]
    spots = [([random.gauss(0, 1) for _ in range(3)], random.uniform(0.25, 0.5)) for _ in range(9)]
    rings = []
    for la in lats:
        row = seam.index(la) if la in seam else -1; ring = []
        for i in range(SEG):
            a = 2 * math.pi * i / SEG; p = [math.cos(la) * math.cos(a), math.cos(la) * math.sin(a), math.sin(la)]
            r, c = 1 + 0.03 * math.exp(-(la / 0.2) ** 4), white
            for q, w in spots:
                n = math.sqrt(sum(v * v for v in q)); d = math.acos(clamp(sum(x * y for x, y in zip(p, q)) / n, -1, 1)); c = mix(c, dirt, 0.55 * smooth(1 - d / w))
            if row in (1, 3, 6, 8) and (i + (row > 4)) % 2: r += 0.028; c = thread         # a stitch, standing proud
            elif row in (4, 5): c = shade(white, 0.8)                                       # where the two halves meet
            ring.append(([v * r for v in p], c))
        rings.append(ring)
    return loft('ball', rings, 80)


# ---------- a stump and its light, a bail and its light: drawn 1.3 times life size, like the players ----------
def stump():
    ash, dark = rgb('#e8c17c'), rgb('#b98a4a')
    R, H = 0.032, 0.46
    prof = [(R * 0.35, -H, dark), (R, -H + 0.03, dark), (R, -0.2, ash), (R, 0.2, ash), (R, 0.262, ash), (R * 0.86, 0.268, dark)]
    low = turned('stump_low', prof, 12, 35, 0.2, (True, False))
    prof = [(R * 0.86, 0.352, dark), (R, 0.358, ash), (R, 0.385, ash), (R * 0.88, 0.391, dark), (R * 0.88, 0.399, dark), (R, 0.405, ash), (R, 0.436, ash), (R * 0.86, 0.45, ash), (R * 0.5, 0.459, shade(ash, 0.9))]
    top = turned('stump_top', prof, 12, 35, 0.2, (False, True))
    for o in (low, top): o.select_set(True)
    bpy.context.view_layer.objects.active = low; bpy.ops.object.join(); low.name = 'stump'; low.select_set(False)
    return low, turned('light', [(R * 0.86, 0.268, [1, 1, 1]), (R * 1.03, 0.276, [1, 1, 1]), (R * 1.03, 0.344, [1, 1, 1]), (R * 0.86, 0.352, [1, 1, 1])], 12, 35, 0, (False, False))


def bail():
    ash = rgb('#d9ad68')
    prof = [(0.009, -0.08, ash), (0.0105, -0.076, ash), (0.0105, -0.05, ash), (0.019, -0.046, ash), (0.019, -0.037, ash), (0.013, -0.034, ash), (0.0195, -0.012, [1, 1, 1]), (0.0195, 0.012, [1, 1, 1]), (0.013, 0.034, ash), (0.019, 0.037, ash), (0.019, 0.046, ash), (0.0105, 0.05, ash), (0.0105, 0.076, ash), (0.009, 0.08, ash)]
    o = turned('bail', prof, 8, 35)
    for v in o.data.vertices: v.co = (v.co.z, v.co.y, -v.co.x)               # laid flat, along x
    o.data.update()
    return o


# ---------- the players, in parts that assets/stadium.mjs puts on each pose ----------
# "Unit" parts are stretched to fit: 0 to 1 up the page's y, and about 1 to each side. The rest are in metres round the middle of the head.
# White takes the team's colour (or the skin's); darker shades stay darker.
G = lambda v: [v, v, v]


def joined(name, parts):
    for o in parts: o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    if len(parts) > 1: bpy.ops.object.join()
    parts[0].name = name; parts[0].select_set(False)
    return parts[0]


def oval(w, d, z, c, n=14, power=2.0, turn=0):
    """A ring w wide and d deep; power over 2 squares it off. c: a colour, or a function of the angle (0 is the front)."""
    out = []
    for i in range(n):
        a = 2 * math.pi * (i + turn) / n; x, y = math.sin(a), -math.cos(a)
        k = (abs(x) ** power + abs(y) ** power) ** (-1 / power)
        out.append(((x * w * k, y * d * k, z), c(a) if callable(c) else c))
    return out


def torso():
    side = lambda a: G(0.62 if abs(abs(math.sin(a)) - 1) < 0.12 else 1)      # darker panels under the arms
    rows = [(0.66, 0.8, 0.07, G(0.3)), (0.82, 0.97, 0.1, G(0.3)), (0.82, 0.97, 0.13, side), (0.82, 0.96, 0.25, side), (0.93, 1.05, 0.5, side), (1.02, 1.1, 0.68, G(1)), (1.13, 1.0, 0.82, G(1)), (1.08, 0.82, 0.92, G(1)), (0.62, 0.66, 1.0, G(1)), (0.36, 0.55, 1.02, G(0.4)), (0.33, 0.5, 1.1, G(0.4))]
    return loft('torso', [oval(w, d, z, c, 16, 2.5) for w, d, z, c in rows], 50)


def limb():
    return loft('limb', [oval(w, w, z, G(c), 8) for z, w, c in ((-0.09, 0.35, 0.85), (-0.03, 0.72, 0.9), (0.06, 0.8, 1), (0.4, 0.88, 1), (0.68, 1.04, 1), (0.93, 1, 1), (1.03, 0.78, 0.9), (1.09, 0.4, 0.85))], 180)


def head():
    N, rings = 20, []
    for k in range(1, 14):
        v = math.pi * k / 14; z = -math.cos(v); ring = []
        for i in range(N):
            a = 2 * math.pi * i / N; front = math.cos(a); r = math.sin(v)
            x, y = math.sin(a) * r * 0.098, -front * r * 0.118
            if z < 0: x *= 1 + 0.18 * z; y *= 1 + 0.08 * z                    # a jaw
            c = G(1)
            if i in (0,) and -0.35 < z < 0.1: y -= 0.02 * (1 - (z - 0.1) / -0.45 * -0.4)      # a nose
            if i in (2, N - 2) and 0.05 < z < 0.3: c = G(0.3)               # eyes in shadow
            if i in (0, 1, N - 1) and -0.62 < z < -0.42: c = [0.86, 0.7, 0.7]
            if i in (5, N - 5) and -0.25 < z < 0.25: x *= 1.17              # ears
            if z > 0.62 - 0.12 * front or (front < -0.05 and z > -0.35): c = G(0.13)          # hair
            ring.append(((x, y, z * 0.135), c))
        rings.append(ring)
    return loft('head', rings, 180)


def dome(name, w, d, top, rim, n, steps, c, sharp=60):
    """A cap's crown: rim(a) is how low it comes at each angle."""
    rings = []
    for k in range(steps, -1, -1):
        s = max(k / steps, 0.04); ring = []
        for i in range(n):
            a = 2 * math.pi * i / n; lo = rim(a); u = math.sin(s * math.pi / 2) ** 0.72; h = lerp(lo, top, math.cos(s * math.pi / 2))
            ring.append(((math.sin(a) * w * u, -math.cos(a) * d * u, h), c(a, s) if callable(c) else c))
        rings.append(ring)
    return loft(name, rings, sharp, (False, True))


def peak(w, d, reach, z, drop, c, thick=0.008, span=1.15, n=9):
    """The brim at the front: two curved sheets a little apart."""
    rings = []
    for t, dz in ((0, 0), (0.5, 0), (1, 0), (1, -thick), (0, -thick)):
        rings.append([((math.sin(a) * (w + 0.12 * reach * t), -math.cos(a) * d - reach * t * math.cos(a * 1.25), z + dz - drop * t - 0.02 * (a / span) ** 2), c) for a in (lerp(-span, span, i / (n - 1)) for i in range(n))])
    bm = bmesh.new(); paint = bm.verts.layers.float_color.new('paint'); vs = []
    for row in rings:
        vs.append([])
        for p, col in row: v = bm.verts.new(p); v[paint] = (*col, 1); vs[-1].append(v)
    for a, b in zip(vs, vs[1:]):
        for i in range(n - 1): bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bmesh.ops.triangulate(bm, faces=bm.faces)
    if sum(f.normal.z * (1 if f.calc_center_median().z > z - drop * 0.5 - thick * 0.5 else 0) for f in bm.faces) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
    for f in bm.faces: f.smooth = True
    me = bpy.data.meshes.new('peak'); bm.to_mesh(me); bm.free(); me.set_sharp_from_angle(angle=0.7)
    o = bpy.data.objects.new('peak', me); sc.collection.objects.link(o); return o


def tube(points, r, c, n=5):
    from mathutils import Vector
    P = [Vector(p) for p in points]; rings = []
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized(); u = d.cross(Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((0, 1, 0))).normalized(); v = d.cross(u)
        rings.append([(tuple(p + (u * math.cos(a) + v * math.sin(a)) * r), c) for a in (2 * math.pi * k / n for k in range(n))])
    return loft('tube', rings, 180)


def helmet():
    rim = lambda a: lerp(0.03, -0.075, smooth((1 - math.cos(a)) / 1.1))
    vent = lambda a, s: G(0.45) if abs(a - math.pi) > 2.55 and 0.35 < s < 0.7 and abs(math.sin(a)) > 0.18 else G(1)
    parts = [dome('helmet', 0.128, 0.15, 0.158, rim, 22, 7, vent), peak(0.126, 0.142, 0.062, 0.04, 0.012, G(0.85))]
    for z, reach in ((-0.012, 0.178), (-0.045, 0.184), (-0.078, 0.182), (-0.108, 0.17)):    # the grille
        parts.append(tube([(math.sin(a) * 0.132, -math.cos(a) * reach if abs(a) < 1.2 else -math.cos(a) * reach, z) for a in (lerp(-1.45, 1.45, i / 10) for i in range(11))], 0.0042, G(0.16), 4))
    for a in (-1.05, 0, 1.05): parts.append(tube([(math.sin(a) * 0.132, -math.cos(a) * k, z) for z, k in ((0.03, 0.17), (-0.045, 0.186), (-0.108, 0.172))], 0.0042, G(0.16), 4))
    return joined('helmet', parts)


def cap():
    seam = lambda a, s: G(0.8) if round(a / (math.pi / 3), 3) % 1 < 0.05 else G(1)
    return joined('cap', [dome('cap', 0.112, 0.132, 0.165, lambda a: 0.052, 18, 5, seam), peak(0.106, 0.118, 0.085, 0.07, 0.022, G(0.75))])


def hat():
    rows = [(0.24, 0.25, 0.03, G(0.9)), (0.24, 0.25, 0.038, G(1)), (0.125, 0.145, 0.058, G(1)), (0.122, 0.142, 0.064, G(0.2)), (0.12, 0.14, 0.09, G(0.2)), (0.119, 0.139, 0.096, G(1)), (0.11, 0.13, 0.15, G(1)), (0.075, 0.095, 0.172, G(0.95))]
    return loft('hat', [oval(w, d, z, c, 18) for w, d, z, c in rows], 50)


def shoe():
    # y of the page runs heel to toe and its z points at the ground, so here z is forwards and y is up
    rows = [(0.55, 0.3, -0.02, 1), (0.72, 0.95, 0.04, 1), (0.74, 1.05, 0.2, 1), (0.72, 0.75, 0.42, 1), (0.86, 0.3, 0.62, 1), (0.92, 0.05, 0.8, 1), (0.74, -0.15, 0.95, 1), (0.4, -0.4, 1.02, 1)]
    rings = []
    for w, up, z, _ in rows:
        top = [((math.cos(a) * w, lerp(-0.62, up, math.sin(a) ** 0.8 if math.sin(a) > 0 else 0), z), G(0.55) if 0.3 < z < 0.6 and 0.9 < a < 2.3 else G(1)) for a in (math.pi * i / 8 for i in range(9))]
        rings.append(top + [((-w * 1.08, -0.66, z), G(0.35)), ((-w * 1.05, -1.0, z), G(0.3)), ((w * 1.05, -1.0, z), G(0.3)), ((w * 1.08, -0.66, z), G(0.35))])
    return loft('shoe', rings, 45)


def pad():
    cols = [-1, -0.72, -0.68, -0.36, -0.32, 0, 0.04, 0.36, 0.4, 0.72, 0.76, 1]
    rings = []
    for z, w, out in ((0, 0.86, 0.5), (0.03, 0.95, 0.62), (0.25, 0.95, 0.7), (0.54, 1.0, 0.75), (0.56, 1.02, 0.6), (0.58, 1.05, 0.95), (0.64, 1.06, 1.08), (0.645, 1.05, 0.7), (0.655, 1.06, 1.1), (0.72, 1.06, 1.14), (0.725, 1.05, 0.75), (0.735, 1.05, 1.02), (0.8, 1.02, 0.95), (0.82, 1.0, 0.7), (0.97, 0.95, 0.62), (1, 0.85, 0.5)):
        ring = [((x * w, -(out * (1 - 0.55 * x * x) - (0.13 if i % 2 == 0 and 0 < i < 11 and (z < 0.56 or z > 0.8) else 0)), z), G(0.68 if (i % 2 == 0 and 0 < i < 11 and (z < 0.56 or z > 0.8)) or out in (0.6, 0.7, 0.75) and 0.55 < z < 0.83 else 1)) for i, x in enumerate(cols)]
        rings.append(ring + [((w * 0.96, 0.55, z), G(0.8)), ((w * 0.55, 0.85, z), G(0.35 if 0.2 < z < 0.35 or 0.45 < z < 0.56 else 0.7)), ((-w * 0.55, 0.85, z), G(0.35 if 0.2 < z < 0.35 or 0.45 < z < 0.56 else 0.7)), ((-w * 0.96, 0.55, z), G(0.8))])
    return loft('pad', rings, 40)


def glove():
    rings = []                                                              # fingers wrapped round a handle: a stack of rolls
    for i in range(4):
        z = i / 4
        for t, k in ((0.02, 0.8), (0.07, 1.0), (0.18, 1.0), (0.23, 0.8)): rings.append(oval(k * (1 - 0.05 * i), k * (1 - 0.05 * i), z + t, lambda a, k=k: G(0.6) if k < 0.9 else G(1), 10, 2.6))
    return loft('glove', rings, 60)


def bake(o, depth):
    """Darken each corner by how much of its surroundings the shape itself hides."""
    for x in sc.objects: x.hide_render = x is not o
    a = o.data.color_attributes.new('ao', 'FLOAT_COLOR', 'POINT'); o.data.color_attributes.active_color = a
    if not o.data.materials: o.data.materials.append(bpy.data.materials.new(o.name))
    sc.world = sc.world or bpy.data.worlds.new('w'); sc.world.light_settings.distance = 0.6
    o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.bake(type='AO', target='VERTEX_COLORS')
    o.select_set(False)
    paint, ao = o.data.attributes['paint'].data, o.data.attributes['ao'].data
    for p, q in zip(paint, ao): p.color = (*shade(p.color[:3], lerp(1, clamp(q.color[0]), depth)), 1)


def pack(o):
    me = o.data; paint = me.attributes['paint'].data; big = max(abs(c) for v in me.vertices for c in v.co)
    seen, pos, nor, col, idx = {}, [], [], [], []
    turn = lambda v: (v[0], v[2], -v[1])
    for t in me.loop_triangles:
        for l in t.loops:
            v = me.loops[l].vertex_index; n = me.corner_normals[l].vector
            key = (v, *(round(c * 20) for c in n))
            if key not in seen:
                seen[key] = len(seen)
                pos += [round(c / big * 32767) for c in turn(me.vertices[v].co)]; nor += [round(c * 127) for c in turn(n)]; col += [round(clamp(c) * 255) for c in paint[v].color[:3]]
            idx.append(seen[key])
    b = lambda f, l: base64.b64encode(struct.pack(f'<{len(l)}{f}', *l)).decode()
    print(f'{o.name}: {len(seen)} corners, {len(idx) // 3} triangles')
    return dict(size=round(big, 5), position=b('h', pos), normal=b('b', nor), color=b('B', col), index=b('H', idx))


made = [bat(), ball(), *stump(), bail()]
kit = [torso(), limb(), head(), helmet(), cap(), hat(), shoe(), pad(), glove()]
for o in made + kit:
    if o.name not in ('light', 'limb'): bake(o, 0.35 if o.name == 'ball' else 0.6)
out = {o.name: pack(o) for o in made + kit}
path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'stadium-models.mjs')
with open(path, 'w', encoding='utf-8', newline='\n') as f:
    f.write('// The bat, ball, stump, its light, the bail and the players\' parts in assets/stadium.mjs. Made by blender/stadium_models.py; do not edit by hand.\n')
    f.write('// Little-endian numbers in base64: position (16-bit, 32767 = size metres), normal (8-bit), color (8-bit sRGB), index (16-bit).\nexport const MODELS = {\n')
    for k, v in out.items(): f.write(f'  {k}: {json.dumps(v)},\n')
    f.write('};\n')
print('wrote', path, os.path.getsize(path) // 1024, 'KB')

if args:                                                                    # a picture of all of them, to check by eye
    from mathutils import Vector
    for o in sc.objects: o.hide_render = False
    for o in made + kit:
        o.data.materials.clear(); m = bpy.data.materials.new('p'); m.use_nodes = True; t = m.node_tree; b = t.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = 0.55
        a = t.nodes.new('ShaderNodeVertexColor'); a.layer_name = 'paint'; g = t.nodes.new('ShaderNodeGamma'); g.inputs[1].default_value = 2.2
        t.links.new(a.outputs[0], g.inputs[0]); t.links.new(g.outputs[0], b.inputs['Base Color']); o.data.materials.append(m)
    for o in made + kit: o.location.z = -50
    row = [(o, 0.34 / max(max(o.dimensions), 1e-6)) for o in (made[0], made[1], made[2], made[4])] + [(o, 0.34 / max(o.dimensions)) for o in kit]
    for i, (o, k) in enumerate(row):
        for j, yaw in enumerate((0.6, math.pi + 0.6)):
            x = o if j == 0 else bpy.data.objects.new('copy', o.data)
            if j: sc.collection.objects.link(x)
            x.scale = (k,) * 3; mid = sum((Vector(c) for c in o.bound_box), Vector()) / 8 * k; x.rotation_euler = (0.25 if o.name != 'shoe' else 1.9, 0, yaw)
            x.location = Vector(((i % 7 - 3) * 0.42, 0, 0.62 - (i // 7) * 0.84 - j * 0.42)) - x.rotation_euler.to_matrix() @ mid
    w = sc.world; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (0.1, 0.13, 0.2, 1)
    for loc, e in (((-2.5, -3, 3), 190), ((3, -2.5, 1), 70)):
        l = bpy.data.lights.new('l', 'AREA'); l.energy = e; l.size = 1; x = bpy.data.objects.new('l', l); sc.collection.objects.link(x); x.location = loc; x.rotation_euler = (-Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(c); sc.camera = c; c.location = (0, -7, 0); c.rotation_euler = (math.pi / 2, 0, 0); c.data.lens = 82
    sc.cycles.samples = 24; sc.cycles.use_denoising = True; sc.render.resolution_x, sc.render.resolution_y = 1400, 860; sc.render.filepath = os.path.abspath(args[0]); bpy.ops.render.render(write_still=True)
