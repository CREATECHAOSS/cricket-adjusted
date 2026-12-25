# The instant a ball clips the top of off stump, at night. 1 unit = 10 cm. Run: blender -b --factory-startup -P bowled.py -- W H SAMPLES OUT
import bpy, bmesh, math, random, sys
from mathutils import Vector, Matrix, Euler
W, H, S, OUT = (sys.argv[sys.argv.index('--') + 1:] + [None] * 4)[:4]
W, H, S = int(W), int(H), int(S)
random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
def link(o): sc.collection.objects.link(o); return o
def mat(name, base=(1, 1, 1), rough=0.5, metal=0, coat=0, emit=None, power=0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF'].inputs
    b['Base Color'].default_value = (*base, 1); b['Roughness'].default_value = rough; b['Metallic'].default_value = metal; b['Coat Weight'].default_value = coat
    if emit: b['Emission Color'].default_value = (*emit, 1); b['Emission Strength'].default_value = power
    return m
def nodes(m): t = m.node_tree; return t, t.nodes['Principled BSDF'], (lambda k, **v: (lambda n: ([setattr(n, a, b) for a, b in v.items()], n)[1])(t.nodes.new(k)))
def lathe(name, prof, mats, seg=48):                        # prof: (radius, z, material of the band above)
    bm = bmesh.new(); rings = [[bm.verts.new((max(r, 1e-4) * math.cos(a), max(r, 1e-4) * math.sin(a), z)) for a in (2 * math.pi * i / seg for i in range(seg))] for r, z, _ in prof]
    for k in range(len(rings) - 1):
        for i in range(seg):
            f = bm.faces.new((rings[k][i], rings[k][(i + 1) % seg], rings[k + 1][(i + 1) % seg], rings[k + 1][i])); f.material_index = prof[k][2]; f.smooth = True
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(m)
    return link(bpy.data.objects.new(name, me))

# ---------- materials ----------
leather = mat('leather', (0.23, 0.006, 0.008), 0.32, coat=0.5)
t, b, N = nodes(leather)
co = N('ShaderNodeTexCoord'); grain = N('ShaderNodeTexVoronoi'); grain.inputs['Scale'].default_value = 34
scuff = N('ShaderNodeTexNoise'); scuff.inputs['Scale'].default_value = 5; scuff.inputs['Detail'].default_value = 9; scuff.inputs['Roughness'].default_value = 0.72
ramp = N('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].position = 0.56; ramp.color_ramp.elements[0].color = (0.25, 0.006, 0.009, 1); ramp.color_ramp.elements[1].position = 0.74; ramp.color_ramp.elements[1].color = (0.36, 0.1, 0.07, 1)
bump = N('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.16; bump.inputs['Distance'].default_value = 0.01
rr = N('ShaderNodeMapRange'); rr.inputs['From Min'].default_value = 0.4; rr.inputs['From Max'].default_value = 0.75; rr.inputs['To Min'].default_value = 0.26; rr.inputs['To Max'].default_value = 0.62
for n in (grain, scuff): t.links.new(co.outputs['Object'], n.inputs['Vector'])
t.links.new(scuff.outputs['Fac'] if 'Fac' in scuff.outputs else scuff.outputs[0], ramp.inputs[0]); t.links.new(scuff.outputs[0], rr.inputs['Value']); t.links.new(rr.outputs[0], b.inputs['Roughness'])
t.links.new(ramp.outputs[0], b.inputs['Base Color']); t.links.new(grain.outputs['Distance'], bump.inputs['Height']); t.links.new(bump.outputs[0], b.inputs['Normal'])
thread = mat('thread', (0.78, 0.72, 0.58), 0.75); gold = mat('gold', (1, 0.66, 0.22), 0.38, 1, emit=(1, 0.55, 0.15), power=0.12)
wood = mat('wood', (0.6, 0.4, 0.2), 0.42, coat=0.35)
t, b, N = nodes(wood)
co = N('ShaderNodeTexCoord'); mp = N('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (9, 9, 0.55); n1 = N('ShaderNodeTexNoise'); n1.inputs['Scale'].default_value = 2.2; n1.inputs['Detail'].default_value = 7; n1.inputs['Distortion'].default_value = 0.7
ramp = N('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].position = 0.34; ramp.color_ramp.elements[0].color = (0.33, 0.17, 0.07, 1); ramp.color_ramp.elements[1].position = 0.66; ramp.color_ramp.elements[1].color = (0.74, 0.52, 0.29, 1)
t.links.new(co.outputs['Object'], mp.inputs[0]); t.links.new(mp.outputs[0], n1.inputs['Vector']); t.links.new(n1.outputs[0], ramp.inputs[0]); t.links.new(ramp.outputs[0], b.inputs['Base Color'])
led = mat('led', (0.5, 0.006, 0.003), 0.3, emit=(1, 0.006, 0.002), power=0.95); clay = mat('clay', (0.42, 0.27, 0.15), 0.95)

# ---------- the ball ----------
R = 0.36
bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=128, v_segments=96, radius=R)
for v in bm.verts:                                          # the seam stands a little proud
    v.co *= 1 + 0.02 * math.exp(-(v.co.z / 0.075) ** 4)
for f in bm.faces: f.smooth = True
me = bpy.data.meshes.new('ball'); bm.to_mesh(me); bm.free(); me.materials.append(leather); me.materials.append(thread); me.materials.append(gold)
ball = link(bpy.data.objects.new('ball', me))
bm = bmesh.new()
for row, z in enumerate((-0.083, -0.052, -0.02, 0.02, 0.052, 0.083)):
    n = 84; r = math.sqrt(R * R - z * z) * 1.021
    for i in range(n):
        a = 2 * math.pi * (i + 0.5 * (row % 2)) / n
        M = Matrix.Rotation(a, 4, 'Z') @ Matrix.Translation((r, 0, z)) @ Matrix.Rotation((0.55 if row % 2 else -0.55), 4, 'X') @ Matrix.Diagonal((0.0062, 0.0125, 0.0062, 1))
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1, matrix=M)
for f in bm.faces: f.smooth = True
me = bpy.data.meshes.new('stitches'); bm.to_mesh(me); bm.free(); me.materials.append(thread)
st = link(bpy.data.objects.new('stitches', me)); st.parent = ball
def stamp(text, size, lat):                                 # gold letters wrapped on to the leather
    c = bpy.data.curves.new(text, 'FONT'); c.body = text; c.size = size; c.align_x = 'CENTER'; c.align_y = 'CENTER'; c.resolution_u = 6; c.space_character = 1.08
    o = link(bpy.data.objects.new(text, c)); bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(o)
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=bm.faces)
    for _ in range(2): bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 0.02], cuts=1)
    for v in bm.verts:
        la = lat + v.co.y / R; lo = v.co.x / (R * math.cos(la)); r = R * 1.004; v.co = (r * math.cos(la) * math.cos(lo), r * math.cos(la) * math.sin(lo), r * math.sin(la))
    bm.to_mesh(me); bm.free(); me.materials.clear(); me.materials.append(gold); o = link(bpy.data.objects.new(text, me)); o.parent = ball
stamp('CRICKET,', 0.092, 0.83); stamp('ADJUSTED', 0.092, 0.55)

# ---------- stumps and bails ----------
prof = [(0.17, 0, 0), (0.18, 0.1, 0), (0.18, 6.1, 0), (0.165, 6.13, 0), (0.165, 6.17, 0), (0.18, 6.2, 1), (0.18, 6.62, 0), (0.165, 6.65, 0), (0.165, 6.69, 0), (0.18, 6.72, 0), (0.18, 6.98, 0), (0.165, 7.05, 0), (0.12, 7.1, 0), (0.05, 7.115, 0)]
def stump(x, lean=(0, 0), up=0):
    o = lathe('stump', prof, [wood, led]); o.location = (x, 0, up); o.rotation_euler = (lean[0], lean[1], random.random() * 0) ; return o
stump(-1.0, (-0.24, -0.15), 0.12); stump(0); stump(1.0)      # off stump goes back; the batter is a right-hander seen from the bowler's end
bp = [(0.045, -0.545, 0), (0.05, -0.5, 0), (0.05, -0.36, 0), (0.085, -0.33, 0), (0.085, -0.28, 0), (0.062, -0.25, 1), (0.085, 0, 1), (0.062, 0.25, 0), (0.085, 0.28, 0), (0.085, 0.33, 0), (0.05, 0.36, 0), (0.05, 0.545, 0)]
for loc, rot in (((-0.42, 0.35, 8.1), (0.75, 1.2, 0.5)), ((0.72, 0.2, 7.78), (0.45, 1.95, -0.9))):
    o = lathe('bail', bp, [wood, led], 32); o.location = loc; o.rotation_euler = rot
ball.location = (-1.52, -0.28, 7.33); view = Vector((-1.52, -0.28, 7.33)) - Vector((-3.1, -9.2, 5.75)); ball.rotation_euler = (Matrix.Rotation(-0.3, 3, view) @ Matrix.Rotation(math.atan2(-view.y, -view.x) - 0.3, 3, 'Z') @ Matrix.Rotation(0.5, 3, 'Y')).to_euler()

# ---------- bits of pitch in the air ----------
bm = bmesh.new()
for i in range(420):
    d = random.random() ** 1.7; p = Vector((-1.25 + random.gauss(0, 0.3 + 1.0 * d), -0.1 + random.gauss(0, 0.4 + 0.9 * d), 7.2 + random.gauss(0.1, 0.25 + 0.75 * d)))
    s = 0.004 + 0.018 * random.random() ** 4
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=s, matrix=Matrix.Translation(p) @ Euler([random.random() * 6 for _ in range(3)]).to_matrix().to_4x4() @ Matrix.Diagonal((1, 0.6 + random.random(), 0.5 + random.random() * 0.6, 1)))
me = bpy.data.meshes.new('dust'); bm.to_mesh(me); bm.free(); me.materials.append(clay); link(bpy.data.objects.new('dust', me))

# ---------- the ground at night, far out of focus ----------
def lamps(name, pts, r, col, power):
    bm = bmesh.new()
    for p in pts: bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r * (0.6 + 0.8 * random.random()), matrix=Matrix.Translation(p))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.materials.append(mat(name, emit=col, power=power)); link(bpy.data.objects.new(name, me))
for x, z in ((38, 88), (196, 96)):
    lamps(f'tower{x}', [(x + i * 8.5 - 8, 420, z + j * 8.5 - 4) for i in range(4) for j in range(3)], 0.75, (0.86, 0.93, 1), 230)
for col, k in (((1, 0.62, 0.3), 85), ((0.45, 0.62, 1), 70), ((1, 0.2, 0.16), 30)):
    lamps(f'crowd{k}{col[2]}', [(random.uniform(-40, 290), 420 + random.uniform(-20, 40), random.uniform(0, 1) ** 0.8 * 66) for _ in range(k)], 0.4, col, 34)
stand = lathe('stand', [(1, 0, 0), (1, 1, 0)], [mat('stand', (0.02, 0.03, 0.06), 0.9)], 4); stand.scale = (900, 1, 100); stand.location = (0, 480, -4)
w = bpy.data.worlds.new('night'); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes['Background'].inputs; bg[0].default_value = (0.012, 0.022, 0.06, 1); bg[1].default_value = 1
def light(loc, at, size, power, col):
    l = bpy.data.lights.new('l', 'AREA'); l.size = size; l.energy = power; l.color = col; o = link(bpy.data.objects.new('l', l)); o.location = loc; o.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
light((-9, -9, 15), (-1, 0, 7), 3, 1500, (1, 0.96, 0.9)); light((9, 8, 14), (0, 0, 7), 3, 2600, (0.72, 0.84, 1)); light((-8, 9, 11), (-1, 0, 7), 2, 1700, (0.8, 0.9, 1)); light((3, -12, 5), (0, 0, 7), 6, 260, (1, 0.85, 0.7))

cam = bpy.data.cameras.new('cam'); co = link(bpy.data.objects.new('cam', cam)); sc.camera = co
co.location = (-3.1, -9.2, 5.75); aim = Vector((-0.42, 0, 7.12)); co.rotation_euler = (aim - co.location).to_track_quat('-Z', 'Y').to_euler()
cam.lens = 70; cam.dof.use_dof = True; cam.dof.focus_distance = (Vector(ball.location) - co.location).length - 0.3; cam.dof.aperture_fstop = 0.33; cam.dof.aperture_blades = 0

sc.render.engine = 'CYCLES'; c = sc.cycles; c.device = 'CPU'; c.samples = S; c.use_denoising = True; c.max_bounces = 5; c.use_adaptive_sampling = True; c.adaptive_threshold = 0.03
sc.render.threads_mode = 'FIXED'; sc.render.threads = 7
sc.render.resolution_x = W; sc.render.resolution_y = H; sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
sc.render.filepath = OUT; bpy.ops.render.render(write_still=True)

# A light copy of the ball for the website: 3D shape only, as one .glb file.
for o in list(sc.objects):
    if o is not ball and o.parent is not ball: bpy.data.objects.remove(o)
ball.location = (0, 0, 0); ball.rotation_euler = (0, 0, 0)
for o in sc.objects:
    m = o.modifiers.new('less', 'DECIMATE'); m.ratio = {'ball': 0.25, 'stitches': 0.3}.get(o.name, 0.6)
bpy.ops.export_scene.gltf(filepath=OUT.replace('.png', '.glb'), export_apply=True, export_format='GLB')
d = bpy.context.evaluated_depsgraph_get(); print('TRIANGLES', sum(sum(len(p.vertices) - 2 for p in o.evaluated_get(d).to_mesh().polygons) for o in sc.objects))
