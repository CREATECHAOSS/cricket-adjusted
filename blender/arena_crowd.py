"""The crowd of the 3D ground: eight little people in eight poses, modelled and photographed in Blender for assets/arena-crowd.webp.

    python blender/run.py blender/arena_crowd.py raw.npz      (Blender: a few seconds)
    python blender/arena_crowd.py raw.npz                     (Python with Pillow: writes the picture)

Each cell of the sheet is one person, 1.7 m wide and 2.75 m high, feet at the bottom. Rows: sitting, clapping, on their feet, on their feet
again, sitting from behind, on their feet from behind, standing about, standing about from behind. It isn't in real colours: red is how bright a dot is, green says it takes the colour
of the shirt, blue that it takes the colour of the skin. assets/arena.mjs gives every seat a shirt, a skin and the light where it is.
"""
import math, sys
COLS, ROWS, CW, CH, WIDE, HIGH = 8, 8, 80, 128, 1.7, 2.75


def picture(src):
    import numpy as np; from PIL import Image; from pathlib import Path
    d = np.load(src); shade, mask = d['shade'].astype(float), d['mask'].astype(float); a = mask[..., 3:]
    lum = shade[..., :1] / np.maximum(shade[..., 3:], 1e-3); m = mask[..., :3] / np.maximum(a, 1e-3); im = np.concatenate([np.clip(lum, 0, 1) ** (1 / 2.2), m[..., 1:2], m[..., 2:3]], 2)
    w = a.copy(); im *= w
    for _ in range(9):                                                      # colour spreads out past the edges, so none bleeds in when it is drawn small
        p, q = np.pad(im, ((1, 1), (1, 1), (0, 0))), np.pad(w, ((1, 1), (1, 1), (0, 0))); s = sum(np.roll(p, v, (0, 1)) for v in ((0, 1), (0, -1), (1, 0), (-1, 0)))[1:-1, 1:-1]; n = sum(np.roll(q, v, (0, 1)) for v in ((0, 1), (0, -1), (1, 0), (-1, 0)))[1:-1, 1:-1]
        new = (w < 0.02) & (n > 0); im = np.where(new, s / np.maximum(n, 1e-6) * 0.05, im); w = np.where(new, 0.05, w)
    im = im / np.maximum(w, 1e-6); big = Image.fromarray((np.clip(np.concatenate([im, np.where(a > 0.02, a, 0)], 2), 0, 1) * 255).round().astype('uint8'), 'RGBA')
    out = Path(__file__).resolve().parent.parent / 'assets' / 'arena-crowd.webp'
    rgb, al = big.convert('RGB').resize((COLS * CW, ROWS * CH), Image.BOX), big.getchannel('A').resize((COLS * CW, ROWS * CH), Image.BOX); rgb.putalpha(al)
    rgb.save(out, quality=72, method=6, alpha_quality=80, exact=True); print('wrote', out, out.stat().st_size // 1024, 'KB')
    g = np.asarray(rgb).astype(float) / 255; L = g[..., :1] ** 2.2; c = L * (g[..., 1:2] * np.array([.9, .28, .08]) + g[..., 2:3] * np.array([.55, .28, .16]) + np.clip(1 - g[..., 1:2] - g[..., 2:3], 0, 1) * np.array([.6, .65, .8])); c = c * g[..., 3:] + .12 * (1 - g[..., 3:])
    Image.fromarray((np.clip(c, 0, 1) ** (1 / 2.2) * 255).astype('uint8')).resize((COLS * CW * 2, ROWS * CH * 2)).save(src.replace('.npz', '.png'))


try: import bpy
except ImportError: picture(sys.argv[1]); sys.exit()
import numpy as np
from mathutils import Vector
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from graphics import use
out = sys.argv[sys.argv.index('--') + 1]
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene


def mat(name, albedo, flat):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); o = t.nodes.new('ShaderNodeOutputMaterial'); d = t.nodes.new('ShaderNodeBsdfDiffuse'); e = t.nodes.new('ShaderNodeEmission'); mix = t.nodes.new('ShaderNodeMixShader')
    d.inputs[0].default_value = (albedo,) * 3 + (1,); e.inputs[0].default_value = (*flat, 1); mix.name = 'mix'; mix.inputs[0].default_value = 0; t.links.new(d.outputs[0], mix.inputs[1]); t.links.new(e.outputs[0], mix.inputs[2]); t.links.new(mix.outputs[0], o.inputs[0]); return m


SHIRT, SKIN, HAIR, CLOTH, PALE, SHOE = mat('shirt', 0.85, (0, 1, 0)), mat('skin', 0.85, (0, 0, 1)), mat('hair', 0.035, (0, 0, 0)), mat('cloth', 0.13, (0, 0, 0)), mat('pale', 0.6, (0, 0, 0)), mat('shoe', 0.3, (0, 0, 0))
DARKSHIRT, STRIPE = mat('dark', 0.45, (0, 1, 0)), mat('stripe', 0.8, (0, 0, 0))


def add(me, m, at=(0, 0, 0), scale=(1, 1, 1), turn=None):
    o = bpy.data.objects.new('o', me); sc.collection.objects.link(o); o.data = me; o.location = at; o.scale = scale
    if turn is not None: o.rotation_mode = 'QUATERNION'; o.rotation_quaternion = turn
    o.data.materials.clear(); o.data.materials.append(m); return o


def ball_():
    import bmesh; b = bmesh.new(); bmesh.ops.create_uvsphere(b, u_segments=16, v_segments=10, radius=1); me = bpy.data.meshes.new('ball'); b.to_mesh(me); b.free(); me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); return me


def cone(r0, r1):
    import bmesh; b = bmesh.new(); bmesh.ops.create_cone(b, segments=14, radius1=r0, radius2=r1, depth=1, cap_ends=True); me = bpy.data.meshes.new('cone'); b.to_mesh(me); b.free(); me.polygons.foreach_set('use_smooth', [len(p.vertices) == 4 for p in me.polygons]); return me


lerp_ = lambda a, b, t: a + (b - a) * t


class Person:
    """x to the person's left as seen from the front (the right of the picture), y away from the camera, z up. Real metres, drawn 1.15 times life size."""
    def __init__(self, col, row, kind):
        self.o = Vector(((col + 0.5) * WIDE, 0, (ROWS - 1 - row) * HIGH + 0.02)); self.k = 1.15 * kind.get('tall', 1); self.kind = kind; self.back = row in (4, 5, 7); self.idle = row > 5
        self.pose(row)

    def at(self, p): x, y, z = p; return self.o + Vector((-x if self.back else x, -y if self.back else y, z)) * self.k
    def limb(self, a, b, r0, r1, m, flat=None):
        a, b = self.at(a), self.at(b); d = b - a; q = d.to_track_quat('Z', 'Y'); add(cone(r0 * self.k, r1 * self.k), m, (a + b) / 2, (1, flat or 1, d.length), q if flat is None else None)
        if flat: return
        for p, r in ((a, r0), (b, r1)): self.blob_(p, (r,) * 3, m)
    def blob_(self, p, r, m): add(ball_(), m, p, [v * self.k for v in r])
    def blob(self, p, r, m): self.blob_(self.at(p), r, m)

    def pose(self, row):
        K = self.kind; sit = row in (0, 1, 4); w = K.get('wide', 1); lean = K.get('lean', 0) + (-0.1 if row == 1 else 0); turn = K.get('turn', 0) * (0.05 if not self.back else 0)
        hip, chest = (0.5, 1.0) if sit else (0.92, 1.42); low = K.get('legs', CLOTH); up = {2: 0.06, 3: 0.16}.get(row, 0) if not sit else 0
        hip += up; chest += up; X = K.get('sway', 0) * (0 if sit else 0.06)
        for s in (-1, 1):
            if sit: h, k, f = (s * 0.1, 0, hip), (s * 0.13, -0.42, hip + 0.02), (s * 0.13, -0.42, 0.07)
            else: h, k, f = (s * 0.1, 0, hip), (s * 0.12, -0.05 if row != 3 else -0.14, hip - 0.42), (s * 0.13, 0.02 if row != 3 else 0.1, up * 0.8 + 0.07)
            self.limb(h, k, 0.085 * w, 0.065, low); self.limb(k, f, 0.062, 0.045, low); self.blob((f[0], f[1] - 0.06, f[2] - 0.03), (0.05, 0.12, 0.04), SHOE)
        for t in range(12):                                                  # the body, a stack of ovals from hips to shoulders
            u = t / 11; z = hip - 0.03 + (chest - hip + 0.05) * u; r = 0.165 + 0.035 * math.sin(u * 2.4); self.blob((X * u, lean * u, z), (r * w * (0.92 if u > 0.9 else 1), 0.115 * w, 0.12 if u < 0.9 else 0.085), K.get('shirt', SHIRT))
        if K.get('band'): z = lerp_(hip, chest, 0.62); self.limb((X * 0.6, lean * 0.6, z), (X * 0.6, lean * 0.6, z + 0.09), 0.21 * w, 0.212 * w, STRIPE, 0.62)
        neck = (X, lean, chest + 0.1); head = (X * 1.2 + turn, lean * 1.25 - 0.02, chest + 0.27)
        self.limb((X, lean, chest + 0.02), neck, 0.055, 0.05, SKIN); self.blob(head, (0.088, 0.1, 0.12), SKIN)
        hx, hy, hz = head; back = 0.035; style = K.get('hair', 'short')
        if style != 'bald': self.blob((hx, hy + back, hz + (0.035 if style != 'cap' else -0.02)), (0.096, 0.1, 0.112 if style != 'cap' else 0.09), HAIR)
        if style == 'long': self.blob((hx, hy + 0.055, hz - 0.08), (0.105, 0.065, 0.17), HAIR)
        if style == 'bun': self.blob((hx, hy + 0.06, hz + 0.14), (0.05, 0.05, 0.05), HAIR)
        if style == 'cap': self.blob((hx, hy + 0.01, hz + 0.06), (0.108, 0.13, 0.09), SHIRT); self.blob((hx, hy - 0.11, hz + 0.055), (0.075, 0.08, 0.014), DARKSHIRT)
        if style == 'hat': self.blob((hx, hy, hz + 0.05), (0.19, 0.2, 0.018), PALE); self.blob((hx, hy, hz + 0.09), (0.103, 0.11, 0.075), PALE)
        if not self.back:
            for s in (-1, 1): self.blob((hx + s * 0.034, hy - 0.088, hz + 0.012), (0.014, 0.012, 0.012), HAIR)
            if not (sit or self.idle) or row == 1: self.blob((hx, hy - 0.09, hz - 0.055), (0.03, 0.015, 0.02 if row != 1 else 0.01), HAIR)       # shouting
            if K.get('beard'): self.blob((hx, hy - 0.045, hz - 0.075), (0.07, 0.065, 0.05), HAIR)
        arms = {0: K['sit'], 1: K.get('clap', CLAP), 2: K['up'], 3: K['up2'], 4: K['sit'], 5: K['up'], 6: K.get('stand', SIDE), 7: K.get('stand', SIDE)}[row]
        for s, (el, ha) in zip((-1, 1), arms):
            sh = (s * 0.19 * w + X, lean, chest - 0.01); el = (s * el[0] + X, el[1] + lean, chest + el[2]); ha = (s * ha[0] + X, ha[1] + lean, chest + ha[2])
            mid = tuple(a * 0.35 + b * 0.65 for a, b in zip(sh, el)); long = K.get('sleeves')
            self.limb(sh, mid if not long else el, 0.062, 0.058, K.get('shirt', SHIRT)); self.limb(mid, el, 0.044, 0.04, SKIN if not long else SHIRT); self.limb(el, ha, 0.04 if not long else 0.045, 0.032 if not long else 0.042, SKIN if not long else SHIRT); self.blob(ha, (0.045, 0.04, 0.055), SKIN)
        tips = [tuple((s * h[0] + X, h[1] + lean, chest + h[2])) for s, (_, h) in zip((-1, 1), arms)]
        thing = None if self.idle else K.get('holds')
        if thing == 'flag' and not sit:
            a = tips[1]; top = (a[0] + 0.1, a[1], a[2] + 0.3); self.limb((a[0] - 0.05, a[1], a[2] - 0.2), top, 0.012, 0.012, PALE); self.cloth(top, -0.72, 0.4, 0.05 if row == 2 else -0.06)
        if thing == 'scarf' and not sit: a, b = tips; self.limb((a[0] - 0.06, a[1] - 0.02, a[2]), (b[0] + 0.06, b[1] - 0.02, b[2]), 0.055, 0.055, SHIRT); [self.limb((p[0] + s * 0.07, p[1], p[2]), (p[0] + s * 0.09, p[1], p[2] - 0.28), 0.05, 0.05, DARKSHIRT) for s, p in ((-1, a), (1, b))]
        if thing == 'sign' and not sit:
            self.board(tips, 0.34)
        if thing == 'phone' and row in (0, 4): self.blob((tips[1][0], tips[1][1] - 0.03, tips[1][2] + 0.07), (0.028, 0.01, 0.055), PALE)
        if thing == 'cup' and sit: p = tips[0]; self.limb((p[0], p[1] - 0.05, p[2] - 0.02), (p[0], p[1] - 0.05, p[2] + 0.09), 0.03, 0.038, PALE)

    def board(self, ends, h):
        a, b = ends; x0, x1 = min(a[0], b[0]) - 0.08, max(a[0], b[0]) + 0.08; z = a[2]; y = a[1] - 0.04; self.sheet([(x0, y, z - 0.03), (x1, y, z - 0.03), (x1, y, z + h), (x0, y, z + h)], PALE)
        for k in (0.25, 0.55): self.sheet([(x0 + 0.06, y - 0.01, z + h * k), (x1 - 0.06, y - 0.01, z + h * k), (x1 - 0.06, y - 0.01, z + h * (k + 0.17)), (x0 + 0.06, y - 0.01, z + h * (k + 0.17))], SHIRT)

    def sheet(self, pts, m):
        me = bpy.data.meshes.new('s'); me.from_pydata([self.at(p) for p in pts], [], [tuple(range(len(pts)))]); add(me, m)

    def cloth(self, top, wide, high, wave):
        n = 8; V, F = [], []
        for i in range(n + 1):
            u = i / n; y = wave * math.sin(u * 5) * 1.5
            for j in (0, 0.5, 1): V.append(self.at((top[0] + wide * u, top[1] + y - 0.02, top[2] - high * j - 0.06 * u + 0.02 * math.sin(u * 6))))
        me = bpy.data.meshes.new('f'); quads = [(3 * i + j, 3 * i + j + 1, 3 * i + j + 4, 3 * i + j + 3) for i in range(n) for j in (0, 1)]; me.from_pydata(V, [], quads); me.polygons.foreach_set('use_smooth', [True] * len(quads))
        o = add(me, SHIRT); me.materials.append(STRIPE)
        for i, p in enumerate(me.polygons): p.material_index = 0 if i % 2 == 0 else (1 if i // 2 % 8 < 3 else 0)


# arms: (elbow, hand) for each side: outwards, towards us, up from the shoulders
LAP = [((0.25, -0.08, -0.28), (0.1, -0.34, -0.36))] * 2
SIDE = [((0.25, 0.03, -0.28), (0.235, -0.07, -0.54))] * 2
HIPS = [((0.36, 0.04, -0.22), (0.19, -0.05, -0.4))] * 2
CLAP = [((0.27, -0.16, -0.24), (0.035, -0.34, -0.04))] * 2
FOLD = [((0.26, -0.1, -0.26), (-0.1, -0.2, -0.2)), ((0.26, -0.12, -0.24), (-0.08, -0.24, -0.15))]
VEE = [((0.36, -0.02, 0.2), (0.44, -0.04, 0.5))] * 2
HIGH_ = [((0.27, -0.03, 0.27), (0.19, -0.05, 0.56))] * 2
HOLD = [((0.3, -0.05, 0.16), (0.24, -0.08, 0.38))] * 2
FIST = [((0.34, -0.14, -0.12), (0.26, -0.3, 0.1)), ((0.29, -0.04, 0.26), (0.24, -0.08, 0.55))]
FIST2 = FIST[::-1]
HEAD = [((0.36, -0.04, 0.14), (0.12, -0.02, 0.32))] * 2
PHONE = [((0.25, -0.1, -0.27), (0.1, -0.3, -0.34)), ((0.24, -0.22, -0.16), (0.1, -0.36, 0.14))]
CHIN = [((0.25, -0.1, -0.27), (0.12, -0.32, -0.34)), ((0.2, -0.28, -0.24), (0.06, -0.2, 0.08))]
KINDS = [
    dict(sit=LAP, up=VEE, up2=HIGH_, hair='short', legs=CLOTH, beard=True),
    dict(sit=PHONE, up=FIST, up2=VEE, hair='long', holds='phone', wide=0.88, turn=1, stand=PHONE),
    dict(sit=FOLD, up=VEE, up2=FIST2, hair='cap', wide=1.12, band=4, stand=FOLD),
    dict(sit=LAP, up=HOLD, up2=HOLD, hair='short', holds='flag', turn=-1),
    dict(sit=CHIN, up=FIST2, up2=VEE, hair='hat', wide=1.05, stand=HIPS, sleeves=True, lean=-0.06, legs=SHOE),
    dict(sit=LAP, up=VEE, up2=VEE, hair='bun', holds='scarf', wide=0.86, tall=0.94),
    dict(sit=CLAP, up=HIGH_, up2=VEE, hair='cap', tall=0.74, wide=0.95, turn=1, sway=1),
    dict(sit=FOLD, up=HOLD, up2=HOLD, hair='bald', holds='sign', wide=1.08, stand=FOLD, legs=SHOE),
]
for r in range(ROWS):
    for c, k in enumerate(KINDS): Person(c, r, k)

cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = 'ORTHO'; cam.data.ortho_scale = max(COLS * WIDE, ROWS * HIGH); cam.location = (COLS * WIDE / 2, -20, ROWS * HIGH / 2); cam.rotation_euler = (math.pi / 2, 0, 0)
W = bpy.data.worlds.new('w'); sc.world = W; W.use_nodes = True; W.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1); W.node_tree.nodes['Background'].inputs[1].default_value = 0.35
for v, e in (((-0.7, -1, 1.2), 2.0), ((1, -0.6, 0.9), 1.1), ((0.2, 1, 0.8), 0.7)):
    l = bpy.data.lights.new('s', 'SUN'); l.energy = e; l.angle = 0.2; o = bpy.data.objects.new('s', l); sc.collection.objects.link(o); o.rotation_euler = Vector(v).to_track_quat('Z', 'Y').to_euler()
# two sides of the sheet are scaled alike by hand: a cell is WIDE by HIGH metres but CW by CH dots
sc.render.resolution_x, sc.render.resolution_y = COLS * CW * 3, ROWS * CH * 3; sc.render.pixel_aspect_x = 1; sc.render.pixel_aspect_y = (HIGH / CH) / (WIDE / CW)
sc.render.engine = 'CYCLES'; use(sc); sc.cycles.samples = 24; sc.cycles.use_denoising = False; sc.cycles.max_bounces = 2; sc.render.film_transparent = True; sc.view_settings.view_transform = 'Raw'
sc.render.image_settings.file_format = 'OPEN_EXR'; sc.render.image_settings.color_mode = 'RGBA'; got = {}
for name, flat in (('shade', 0), ('mask', 1)):
    for m in bpy.data.materials: m.node_tree.nodes['mix'].inputs[0].default_value = flat
    if flat: sc.cycles.samples = 12; sc.cycles.max_bounces = 0
    p = out + '.' + name + '.exr'; sc.render.filepath = p; bpy.ops.render.render(write_still=True); im = bpy.data.images.load(p); im.colorspace_settings.name = 'Non-Color'; got[name] = np.array(im.pixels[:], 'f').reshape(im.size[1], im.size[0], 4)[::-1].astype('f2'); os.remove(p)
np.savez_compressed(out, **got); print('sheet', got['shade'].shape, got['shade'][..., 0].max())
