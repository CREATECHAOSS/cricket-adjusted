"""The family of pictures for the home page's cards and for shared links: one night, one light, one lens, a different thing in each.

    python blender/artwork.py [name ...] [--fast] [--card] [--out DIR]

Without --card a picture is 1440x810 for assets/pics; with it 1200x630, the thing on the right and room for words on the left, for
scripts/share_cards.py. Writes DIR/<name>[-card].png, finished. Everything is modelled here from numbers. Nothing shows a real person,
a maker's mark or a real match, and the Mystery Cricketer's picture says nothing about who it is.
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
TAU = 2 * math.pi


def scenes():
    import random
    import bmesh, bpy
    from mathutils import Euler, Matrix, Quaternion, Vector
    import studio as S
    V, Z = Vector, 7.0                                          # things float or stand about 70 cm up, where the light is
    TABLE = 6.0

    def put(o, at, turn=(0, 0, 0)): o.location = at; o.rotation_euler = turn; return o
    def facing(o, at, tilt=0.35, turn=-0.25, cam=(-2.9, -9.2, 5.6)):          # a ball with its lettering to the camera
        v = V(at) - V(cam); o.location = at
        o.rotation_euler = (Matrix.Rotation(-tilt, 3, v) @ Matrix.Rotation(math.atan2(-v.y, -v.x) + turn, 3, 'Z') @ Matrix.Rotation(0.45, 3, 'Y')).to_euler()
        return o

    def table(z=TABLE, far=5.5, col=(0.02, 0.026, 0.045), rough=0.16):
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation((0, far - 20, z - 0.5)) @ Matrix.Diagonal((80, 40, 1, 1)))
        m = S.mat('table', col, rough, coat=0.6); n = S.Nodes(m); c, g = n('TexCoord'), n('TexNoise', Scale=1.1, Detail=8); n.join(c, 'Object', g, 'Vector'); n.bump(g, 0, 0.05)
        t = S.done(bm, 'table', [m]); rnd = random.Random(4); bm = [bmesh.new() for _ in range(3)]
        for i in range(60):                                     # lamps that only the shine on the table can see
            bmesh.ops.create_circle(bm[i % 3], cap_ends=True, segments=20, radius=rnd.uniform(0.5, 1), matrix=Matrix.Translation((rnd.uniform(-34, 40), 46, z + 1 + rnd.random() * 11)) @ Matrix.Rotation(math.pi / 2, 4, 'X'))
        for b, c in zip(bm, ((1, 0.66, 0.36), (0.42, 0.62, 1), (0.9, 0.95, 1))): o = S.done(b, 'glint', [S.mat('glint', emit=c, power=9)]); o.visible_camera = o.visible_diffuse = o.visible_shadow = False
        return t

    def motes(centre, spread, n, mats, size=0.018, seed=3, long_=0):
        rnd = random.Random(seed); bm = bmesh.new()
        for i in range(n):
            d = rnd.random() ** 1.6; p = V(centre) + V([rnd.gauss(0, (0.25 + d) * s) for s in spread]); k = len(bm.faces)
            bmesh.ops.create_icosphere(bm, subdivisions=1, radius=size * (0.2 + rnd.random() ** 3), matrix=Matrix.Translation(p) @ Euler([rnd.random() * 6 for _ in range(3)]).to_matrix().to_4x4() @ Matrix.Diagonal((1, 0.6 + rnd.random(), 0.5 + rnd.random() * 0.6 + (long_ if i % 5 == 0 else 0), 1)))
            bm.faces.ensure_lookup_table()
            for f in bm.faces[k:]: f.material_index = i % len(mats)
        return S.done(bm, 'motes', mats)

    def willow(old=False):
        m = S.mat('willow', (0.8, 0.62, 0.4), 0.5, coat=0.12); n = S.Nodes(m); c = n('TexCoord'); mp = n('Mapping', Scale=(11, 1.5, 0.16)); g = n('TexNoise', Scale=1.6, Detail=5, Distortion=0.25)
        n.join(c, 'Object', mp, 0); n.join(mp, 0, g, 'Vector')
        r = n.ramp(*(((0.4, (0.2, 0.09, 0.035)), (0.62, (0.42, 0.22, 0.09))) if old else ((0.40, (0.46, 0.24, 0.09)), (0.46, (0.78, 0.51, 0.25)), (0.66, (0.86, 0.62, 0.34)))))
        n.join(g, 0, r, 0); spot = n('TexNoise', Scale=1.5, Detail=3, Roughness=0.6); n.join(c, 'Object', spot, 'Vector'); k = n.ramp((0.60, (0, 0, 0)), (0.72, (0.5, 0.5, 0.5))); n.join(spot, 0, k, 0)
        x = n.t.nodes.new('ShaderNodeMixRGB'); x.inputs[2].default_value = (0.36, 0.06, 0.04, 1); n.join(k, 0, x, 0); n.join(r, 0, x, 1); n.join(x, 0, n.b, 'Base Color'); n.bump(g, 0, 0.1)          # red marks where balls have been
        return m

    def bat(old=False):
        """Toe at z = 0, the face to -y, 8.6 long."""
        bm = bmesh.new(); N, C = 60, 18; rings = []
        for i in range(N + 1):
            t = i / N; z = 5.75 * t; half = 0.54 * (1 - 0.10 * max(0, 1 - t / 0.05) ** 2) * (1 if t < 0.9 else 1 - 0.68 * ((t - 0.9) / 0.1) ** 1.6)
            swell = math.exp(-((t - 0.32) / 0.27) ** 2); toe = 1 - 0.5 * max(0, 1 - t / 0.06) ** 2; edge, spine = (0.2 if old else 0.31) * toe, (0.36 if old else 0.40 + 0.27 * swell) * toe; ring = []
            for j in range(C): u = 2 * j / (C - 1) - 1; ring.append((u * half, -0.16 * (1 - 0.3 * u * u - 0.55 * max(0, abs(u) - 0.86) / 0.14), z))
            for j in range(C): u = 1 - 2 * j / (C - 1); ring.append((u * half * (1 - 0.03 * (abs(u) > 0.95)), -0.10 + edge * (1 - 0.5 * max(0, abs(u) - 0.86) / 0.14) + (spine - edge) * (1 - abs(u)) ** 1.35, z))
            rings.append([bm.verts.new(p) for p in ring])
        for a, b in zip(rings, rings[1:]):
            for j in range(len(a)): bm.faces.new((a[j], a[(j + 1) % len(a)], b[(j + 1) % len(a)], b[j]))
        bm.faces.new(rings[0]); bm.faces.new(rings[-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        for f in bm.faces: f.smooth = True
        o = S.done(bm, 'bat', [willow(old)]); o.data.set_sharp_from_angle(angle=math.radians(50)); n = 90
        grip = S.mat('grip', (0.30, 0.2, 0.11) if old else (0.02, 0.03, 0.07), 0.6)
        S.lathe('handle', [(0.17, 5.4, 0)] + [((0.215 if i % 2 else 0.195), 5.7 + 2.85 * i / n, 0) for i in range(n)] + [(0.24, 8.56, 0), (0.24, 8.62, 0), (0.15, 8.68, 0)], [grip]).parent = o
        return o

    def colour(name, c, worn=None): return S.leather(name, c, worn or [min(1, 1.35 * x + 0.04) for x in c])
    white = lambda: S.ball(colour('white', (0.72, 0.70, 0.64), (0.55, 0.52, 0.45)), S.thread('green', (0.05, 0.16, 0.10)), S.mat('ink', (0.03, 0.05, 0.12), 0.5))

    # ---------- the pictures: each returns what to look at, how wide the picture is there, and anything unusual ----------
    def last_over():
        """The middle of the bat."""
        b = bat(); up = V((0.62, 0.1, 0.78)).normalized(); face = V((0.62, -0.62, -0.42)); face = (face - up * face.dot(up)).normalized()          # swung up to the right, the face turned half to the camera
        M = Matrix((face.cross(up) * -1, -face, up)).transposed(); M.col[0] = M.col[1].cross(M.col[2]); b.rotation_euler = M.to_euler(); mid = V((-0.35, 0, 6.95)); b.location = mid - M @ V((0.0, -0.16, 1.75))
        o = S.ball(); facing(o, mid + face * 0.345, 0.5, -0.2); o.scale = (1, 1, 1)
        motes(mid + face * 0.2, (0.55, 0.4, 0.55), 420, [S.mat('chalk', (0.8, 0.72, 0.6), 0.9), S.mat('red', (0.4, 0.04, 0.03), 0.8)], 0.02, long_=2)
        return (0.05, 0, 7.05), 4.7, {}

    def draft():
        """The toss: a gold coin in the air over the stumps."""
        m = S.mat('coin', (0.92, 0.48, 0.11), 0.34, 1); edge = [(0.0, -0.05, 0)] + [(0.94, -0.05, 0), (0.95, -0.075, 0), (1.0, -0.075, 0), (1.03, -0.05, 0), (1.03, 0.05, 0), (1.0, 0.075, 0), (0.95, 0.075, 0), (0.94, 0.05, 0), (0, 0.05, 0)]
        c = S.lathe('coin', edge, [m], 160); c.data.set_sharp_from_angle(angle=math.radians(30)); parts = bmesh.new()
        box = lambda x, y, w, h, z=0.055: bmesh.ops.create_cube(parts, size=1, matrix=Matrix.Translation((x, y, z)) @ Matrix.Diagonal((w, h, 0.07, 1)))
        for x in (-0.24, 0, 0.24): box(x, -0.1, 0.085, 0.95)
        box(-0.12, 0.41, 0.2, 0.05); box(0.12, 0.41, 0.2, 0.05); box(0, -0.6, 0.95, 0.035)
        for i in range(56): bmesh.ops.create_icosphere(parts, subdivisions=2, radius=0.022, matrix=Matrix.Translation((0.86 * math.cos(TAU * i / 56), 0.86 * math.sin(TAU * i / 56), 0.055)))
        for i in range(150): a = TAU * i / 150; bmesh.ops.create_cube(parts, size=1, matrix=Matrix.Rotation(a, 4, 'Z') @ Matrix.Translation((1.03, 0, 0)) @ Matrix.Diagonal((0.03, 0.018, 0.09, 1)))
        p = S.done(parts, 'relief', [m]); mod = p.modifiers.new('round', 'BEVEL'); mod.width = 0.012; mod.segments = 2; p.parent = c
        put(c, (0.05, 0, 7.45), (1.18, 0.42, -0.62)); W, L = S.wood(), S.led(power=0.7)
        for x in (-1, 0, 1): s = S.stump(x + 2.4, [W, L]); s.location.y = 8; s.location.z = -0.35
        for x in (-0.5, 0.5): b = S.bail([W, L]); put(b, (x + 2.4, 8, S.TOP - 0.30), (0, math.pi / 2, 0))
        motes((0, 0, 7.2), (1.3, 0.8, 0.9), 160, [m], 0.012); return (0.1, 0, 7.2), 5.0, {}

    def auction():
        """The hammer coming down, a paddle still up behind it."""
        table(); D = S.wood('dark', (0.10, 0.03, 0.012), (0.34, 0.12, 0.045), (4, 4, 1.2), 0.22, 0.8); g = S.mat('brass', (0.95, 0.6, 0.22), 0.22, 1)
        head = [(0.42, -0.95, 0), (0.5, -0.9, 0), (0.52, -0.7, 0), (0.46, -0.62, 1), (0.47, -0.56, 1), (0.47, -0.44, 1), (0.46, -0.38, 0), (0.55, -0.3, 0), (0.58, 0, 0), (0.55, 0.3, 0), (0.46, 0.38, 1), (0.47, 0.44, 1), (0.47, 0.56, 1), (0.46, 0.62, 0), (0.52, 0.7, 0), (0.5, 0.9, 0), (0.42, 0.95, 0)]
        h = S.lathe('head', head, [D, g], 96); s = S.lathe('handle', [(0.1, 0.4, 0), (0.12, 0.7, 0), (0.1, 1.0, 0), (0.13, 2.4, 0), (0.17, 3.3, 0), (0.15, 3.7, 0), (0.19, 3.8, 1), (0.19, 3.9, 1), (0.1, 4.0, 0)], [D, g]); s.rotation_euler = (0, math.pi / 2, 0); s.parent = h
        put(h, (-0.35, 0, TABLE + 1.62), (0.10, -0.42, -0.35)); S.lathe('block', [(0.95, 0, 0), (1.0, 0.06, 0), (1.0, 0.16, 1), (1.0, 0.22, 0), (0.9, 0.34, 0), (0.85, 0.36, 0)], [D, g], 96).location = (-0.9, 0.05, TABLE)
        pm, up = S.mat('paddle', (0.07, 0.11, 0.26), 0.5), S.mat('up', (1, 0.42, 0.16), 0.5, emit=(1, 0.36, 0.12), power=0.35); ink = S.mat('ink', (0.9, 0.92, 1), 0.6)
        for i, (x, y, z) in enumerate(((-3.6, 6, 0.6), (-1.6, 7.5, 0.5), (0.7, 7, 0.4), (2.9, 6.2, 1.35), (4.6, 7.4, 0.5))):
            p = S.lathe('paddle', [(0.78, -0.04, 0), (0.8, 0, 0), (0.78, 0.04, 0)], [up if i == 3 else pm], 64); put(p, (x, y, TABLE + z + 0.5), (math.pi / 2, 0, 0.2 - 0.05 * x)); bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation((0, -1.4, 0)) @ Matrix.Diagonal((0.2, 1.7, 0.07, 1))); S.done(bm, 'stick', [up if i == 3 else pm]).parent = p
            t = S.link(bpy.data.objects.new('n', S.flat(str(i + 3), 1.0))); t.data.materials.append(ink); t.parent = p; t.location = (0, 0, 0.06)
        return (0.35, 0, 7.3), 6.3, dict(up=0.95)

    def replay():
        """Six balls, an over; one of them is about to be something else."""
        table(); skin, st, g = S.leather(), S.thread(), S.gold()
        for i in range(6):
            x = (i - 2.5) * 0.98
            if i == 3: continue
            facing(S.ball(skin, st, g, ()), (x, 0.0, TABLE + S.R), 0.3 + 0.35 * i, 0.4 * i)
        hot = S.mat('changed', (1, 0.55, 0.16), 0.18, 1, coat=0.3, emit=(1, 0.35, 0.08), power=0.16); b = S.ball(hot, S.mat('t', (1, 0.86, 0.6), 0.5, emit=(1, 0.6, 0.3), power=1.6), g, ()); facing(b, (0.49, 0, TABLE + 1.36), 0.55, 0.2)
        bm = bmesh.new(); bmesh.ops.create_circle(bm, cap_ends=True, segments=64, radius=0.30, matrix=Matrix.Translation((0.49, 0, TABLE + 0.004))); S.done(bm, 'place', [S.mat('place', emit=(1, 0.42, 0.14), power=3)])
        l = bpy.data.lights.new('l', 'POINT'); l.energy = 60; l.color = (1, 0.5, 0.2); l.shadow_soft_size = 0.2; S.link(bpy.data.objects.new('l', l)).location = (0.49, -0.1, TABLE + 0.6)
        motes((0.49, 0, TABLE + 0.75), (0.22, 0.2, 0.45), 130, [S.mat('spark', emit=(1, 0.5, 0.2), power=5)], 0.012); return (-0.12, 0, 6.8), 6.9, dict(up=1.0)

    def timeless():
        """An hourglass whose frame is six stumps, and whose sand is red leather."""
        table(); W = S.wood('old', (0.13, 0.05, 0.02), (0.42, 0.22, 0.1), (6, 6, 0.8), 0.3, 0.6); g = S.mat('brass', (0.95, 0.62, 0.25), 0.25, 1); base = TABLE
        plate = lambda z: S.lathe('plate', [(1.0, z, 0), (1.06, z + 0.05, 0), (1.06, z + 0.09, 1), (1.06, z + 0.14, 0), (1.0, z + 0.2, 0), (0.9, z + 0.22, 0)], [W, g], 96)
        plate(base); plate(base + 2.62)
        for i in range(4): a = TAU * (i + 0.5) / 4 + 0.2; p = S.lathe('post', [(0.06, 0, 0), (0.075, 0.1, 0), (0.065, 0.2, 1), (0.065, 0.26, 0), (0.075, 0.32, 0), (0.075, 2.1, 0), (0.065, 2.16, 1), (0.065, 2.22, 0), (0.075, 2.28, 0), (0.06, 2.42, 0)], [W, g]); p.location = (0.88 * math.cos(a), 0.88 * math.sin(a), base + 0.21)
        half = lambda t: 0.045 + 0.62 * math.sin(min(1, abs(t) * 1.28) * math.pi / 2) ** 1.5 * (1 if abs(t) < 0.8 else math.sqrt(max(0.02, 1 - ((abs(t) - 0.8) / 0.2) ** 2 * 0.62)))
        N = 70; mid = base + 1.42; tall = 1.2; out = [(half(2 * i / N - 1), mid + tall * (2 * i / N - 1), 0) for i in range(N + 1)]; glass = S.mat('glass', (1, 1, 1), 0.0, glass=1); glass.node_tree.nodes['Principled BSDF'].inputs['IOR'].default_value = 1.45
        bm = bmesh.new(); R = [[bm.verts.new((r * math.cos(TAU * j / 96), r * math.sin(TAU * j / 96), z)) for j in range(96)] for r, z, _ in out + [(max(r - 0.03, 0.02), z, 0) for r, z, _ in out[::-1]]]; R.append(R[0])
        for a, b in zip(R, R[1:]):
            for j in range(96): f = bm.faces.new((a[j], a[(j + 1) % 96], b[(j + 1) % 96], b[j])); f.smooth = True
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces); S.done(bm, 'glass', [glass])
        sand = S.mat('sand', (0.42, 0.02, 0.018), 0.85, emit=(0.5, 0.01, 0.01), power=0.05); n = S.Nodes(sand); c, v = n('TexCoord'), n('TexNoise', Scale=60, Detail=4); n.join(c, 'Object', v, 'Vector'); n.bump(v, 0, 0.7, 0.03); ins = lambda z: half((z - mid) / tall) - 0.036
        low = [(max(ins(mid - tall + 0.03 + 0.42 * i / 12), 0.01), mid - tall + 0.03 + 0.42 * i / 12, 0) for i in range(13)]; r0 = low[-1][0]; S.lathe('low', low + [(r0 * (1 - k), low[-1][1] + 0.34 * k ** 0.9, 0) for k in (0.2, 0.4, 0.6, 0.8, 0.95, 1)], [sand], 96)
        top = [(max(ins(mid + 0.01 + 0.6 * i / 16), 0.008), mid + 0.01 + 0.6 * i / 16, 0) for i in range(17)]; r0 = top[-1][0]; S.lathe('top', top + [(r0 * (1 - k), top[-1][1] - 0.22 * k, 0) for k in (0.3, 0.6, 0.85, 1)], [sand], 96)
        S.lathe('stream', [(0.014, mid - tall + 0.7, 0), (0.012, mid + 0.02, 0)], [sand], 12); facing(S.ball(colour('aged', (0.12, 0.012, 0.01), (0.30, 0.12, 0.07)), S.thread('t', (0.5, 0.4, 0.26)), words=()), (1.75, -0.35, TABLE + S.R), 0.9, 0.3)
        put(S.bail([S.wood(), S.led(power=0.0)]), (-1.55, -0.7, TABLE + 0.085), (math.pi / 2, 0, 1.15)); return (0.15, 0, 7.42), 6.3, dict(up=0.7, bounces=12)

    def mystery():
        """A ball stamped with a question mark, nearly in the dark."""
        b = S.ball(words=()); S.stamp(b, '?', 0.40, 0.66, S.mat('foil', (1, 0.68, 0.25), 0.3, 1, emit=(1, 0.5, 0.12), power=0.5)); facing(b, (0, 0, 7.0), 0.22, 0.0)
        for l in [o for o in bpy.context.scene.objects if o.type == 'LIGHT'][:1]: l.data.energy *= 0.16
        motes((0, 0, 7), (0.9, 0.7, 0.6), 90, [S.mat('m', (0.6, 0.6, 0.7), 0.9)], 0.007); return (0, 0, 7.0), 2.2, dict(towers=((60, 100),))

    def tests():
        """An old ball on an old bat."""
        table(); b = bat(True); put(b, (-3.0, 0.9, TABLE + 0.40), (0, 0, 0)); b.rotation_euler = Matrix(((0.18, 0.0, 0.984), (-0.984, 0.0, 0.18), (0, -1, 0))).to_euler()
        facing(S.ball(colour('used', (0.20, 0.008, 0.008), (0.34, 0.14, 0.09))), (0.1, 0.55, TABLE + 0.40 + 0.16 + S.R), 0.35, -0.05)
        W = S.wood()
        for k, (x, y, a) in enumerate(((1.75, -0.5, 0.5), (2.5, 0.1, -0.35))): put(S.bail([W, W]), (x, y, TABLE + 0.085), (math.pi / 2, 0, a))
        return (0.3, 0, 6.9), 4.3, dict(up=1.4)

    def white_ball():
        """The white ball through the bails."""
        W, L = S.wood(), S.led(power=0.7)
        for x, lean in ((-1, 0), (0, -0.2), (1, 0)): S.stump(x, [W, L]).rotation_euler = (lean, 0.02 * (lean != 0), 0)
        put(S.bail([W, L]), (-0.62, 0.1, 7.95), (0.9, 0.7, 0.3)); put(S.bail([W, L]), (0.95, 0.2, 7.8), (0.5, 2.1, -0.4)); facing(white(), (0.12, -0.55, 7.38), 0.55, -0.1)
        motes((0.1, -0.2, 7.3), (0.9, 0.6, 0.6), 320, [S.mat('clay', (0.42, 0.27, 0.15), 0.95)], 0.017, long_=2); return (0.1, 0, 7.35), 4.4, {}

    def leagues():
        """Eleven leagues, eleven colours, one line."""
        table(far=16); st = S.thread()
        for i, c in enumerate(((0.55, 0.05, 0.03), (0.02, 0.09, 0.40), (0.72, 0.36, 0.02), (0.02, 0.26, 0.15), (0.30, 0.03, 0.30), (0.62, 0.60, 0.55), (0.02, 0.28, 0.40), (0.62, 0.14, 0.02), (0.10, 0.10, 0.12), (0.40, 0.46, 0.04), (0.50, 0.04, 0.17))):
            facing(S.ball(colour(f'c{i}', c), st, S.gold(), ()), (-1.25 + i * 0.62, -1.6 + i * 1.05, TABLE + S.R), 0.5 + 0.5 * i, 0.7 * i)
        return (0.05, 0, 6.65), 4.9, dict(up=1.5, focus=8.5, blur=0.62, card=(1.5, -0.25, 0.0))

    def nerds():
        """A ball taken apart: leather, twine, cork."""
        axis = (Euler((0, 0, 0.0)).to_matrix() @ V((1, 0, 0.0))).normalized(); big = 1.9
        def shell(r, thick, mt, x, side):
            bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=96, v_segments=64, radius=r * big, matrix=Matrix.Rotation(math.pi / 2, 4, 'Y')); bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, 0), plane_no=(-side, 0, 0), clear_outer=True)
            for f in bm.faces: f.smooth = True
            o = S.done(bm, 'shell', mt); m = o.modifiers.new('thick', 'SOLIDIFY'); m.thickness = thick * big; m.offset = -1; m.material_offset_rim = len(mt) - 1; o.location = (x, 0, 7.15); return o
        inside = S.mat('inside', (0.55, 0.36, 0.2), 0.9); red = S.leather(); st = S.thread()
        twine = S.mat('twine', (0.72, 0.56, 0.34), 0.85, sheen=0.3); n = S.Nodes(twine); c = n('TexCoord'); w = n.t.nodes.new('ShaderNodeTexWave'); w.wave_type = 'BANDS'; w.bands_direction = 'DIAGONAL'; w.inputs['Scale'].default_value = 30; w.inputs['Distortion'].default_value = 1.6; n.join(c, 'Object', w, 'Vector'); r = n.ramp((0.1, (0.34, 0.2, 0.09)), (0.7, (0.82, 0.68, 0.45))); n.join(w, 0, r, 0); n.join(r, 0, n.b, 'Base Color'); n.bump(w, 0, 0.8, 0.03)
        cork = S.mat('cork', (0.5, 0.28, 0.12), 0.9); n = S.Nodes(cork); c, v = n('TexCoord'), n('TexVoronoi', Scale=11); n.join(c, 'Object', v, 'Vector'); r = n.ramp((0.05, (0.16, 0.07, 0.03)), (0.35, (0.52, 0.25, 0.08)), (0.8, (0.66, 0.36, 0.14))); n.join(v, 'Distance', r, 0); n.join(r, 0, n.b, 'Base Color'); n.bump(v, 'Distance', 0.5, 0.03)
        for side, x in ((1, 1.75), (-1, -1.75)):
            o = shell(0.36, 0.035, [red, inside], x, side); o.data.materials[0] = red; bm = bmesh.new()
            for row, zz in enumerate((0.022, 0.052, 0.083)):
                rr = math.sqrt(0.36 ** 2 - zz * zz) * 1.012 * big
                for i in range(84): bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1, matrix=Matrix.Rotation(TAU * (i + 0.5 * (row % 2)) / 84, 4, 'X') @ Matrix.Translation((side * zz * big, 0, rr)) @ Matrix.Rotation(0.55 if row % 2 else -0.55, 4, 'Z') @ Matrix.Diagonal((0.0125 * big, 0.0062 * big, 0.0062 * big, 1)))
            for f in bm.faces: f.smooth = True
            S.done(bm, 'stitches', [st]).parent = o
            shell(0.29, 0.07, [twine, twine], side * 0.95, side)
        bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=48, radius=0.2 * big)
        for f in bm.faces: f.smooth = True
        S.done(bm, 'core', [cork]).location = (0, 0, 7.15); return (0, 0, 7.15), 6.0, dict(cam=(-4.2, -8.6), towers=((300, 100),), card=(1.75, -0.19, -0.11))

    def icon():
        """The ball alone, for a phone's home screen: scripts/icons.py cuts it to size."""
        facing(S.ball(words=()), (0, 0, 7.0), 0.62, 0.0); return (0, 0, 7.0), 1.02, dict(towers=(), size=(768, 768), crowd=0)

    return S, {'last-over': last_over, 'draft': draft, 'auction': auction, 'replay': replay, 'timeless': timeless, 'mystery': mystery, 'tests': tests, 'white-ball': white_ball, 'leagues': leagues, 'nerds': nerds, 'icon': icon}


def render(names, out, fast, card):
    from mathutils import Vector
    S, all_ = scenes()
    for name in names or [n for n in all_ if n != 'icon']:
        sc = S.new(); S.floodlights(); at, width, k = all_[name](); w, h = k.get('size') or ((1200, 630) if card else (1440, 810)); at = Vector(at); up = k.get('up', -1.45); cx, cy = k.get('cam', (-2.7, -9.2)); loc = at + Vector((cx, cy, up))
        w, h = (w * 4 // 10, h * 4 // 10) if fast else (w, h)
        if card: width *= k.get('card', (1.42,))[0]
        S.camera(loc, at, width, (k.get('card', (1.42, -0.21, 0.02))[1:]) if card else (0, 0), 0.026 * k.get('blur', 1) * width / (k.get('card', (1.42,))[0] if card else 1), k.get('focus') or (at - loc).length - 0.25)
        S.setup(w, h, 28 if fast else 128, 0.06 if fast else 0.02); sc.cycles.max_bounces = k.get('bounces', 6); sc.cycles.transmission_bounces = k.get('bounces', 6); sc.cycles.film_transparent_glass = True
        tilt = -up / (at - loc).length * 420; lift = loc.z + tilt - 60                          # the stands sit in the lower half however the camera is tipped
        towers = k.get('towers', ((190, 96), (330, 88)) if card else ((22, 92), (262, 96)))
        far = [((x, y, z + lift), r, c, p) for (x, y, z), r, c, p in S.far(towers, seed=sum(map(ord, name)), crowd=k.get('crowd', 1))]
        S.shoot(os.path.join(out, name + ('-card' if card else '') + '-fg'), far, stand_z=72 + lift, grass_z=-60 + lift)


if __name__ == '__main__':
    import argparse
    inside = '--' in sys.argv; args = sys.argv[sys.argv.index('--') + 1:] if inside else sys.argv[1:]
    ap = argparse.ArgumentParser(); ap.add_argument('names', nargs='*'); ap.add_argument('--fast', action='store_true'); ap.add_argument('--card', action='store_true'); ap.add_argument('--out', default='.refresh/art')
    a = ap.parse_args(args); a.out = os.path.abspath(a.out); os.makedirs(a.out, exist_ok=True)
    if inside: render(a.names, a.out, a.fast, a.card)
    else:
        import subprocess
        here = os.path.dirname(os.path.abspath(__file__)); r = subprocess.run([sys.executable, os.path.join(here, 'run.py'), os.path.abspath(__file__), *args])
        if r.returncode: sys.exit(r.returncode)
        from finish import finish, save
        import glob
        end = '-card-fg.png' if a.card else '-fg.png'
        for p in glob.glob(os.path.join(a.out, '*' + end)):
            name = os.path.basename(p)[:-7]
            if a.card != name.endswith('-card') or (a.names and name.replace('-card', '') not in a.names): continue
            save(finish(p, p[:-4] + '.json'), os.path.join(a.out, name + '.png'))
