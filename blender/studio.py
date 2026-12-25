"""The things every Blender picture and film here is made of: leather, wood and light, a ball, stumps and bails, and one night sky.

Used by film.py. 1 unit = 10 cm, up is z, the bowler is at -y. A scene is rendered with nothing behind it, and the far
lights are written beside the picture as points; finish.py paints them as discs of light, which is quicker than Blender and never flickers.
"""
import json, math, os, random
import bmesh, bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Matrix, Vector

R = 0.36                                                        # the ball
TOP = 7.115                                                     # the top of a stump


def new(seed=7):
    random.seed(seed); bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene; w = bpy.data.worlds.new('night'); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes['Background'].inputs; bg[0].default_value = (0.012, 0.022, 0.06, 1); bg[1].default_value = 1.2
    return sc


def link(o): bpy.context.scene.collection.objects.link(o); return o


def mat(name, base=(1, 1, 1), rough=0.5, metal=0, coat=0, emit=None, power=0, sheen=0, glass=0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF'].inputs
    for k, v in {'Base Color': (*base, 1), 'Roughness': rough, 'Metallic': metal, 'Coat Weight': coat, 'Sheen Weight': sheen, 'Transmission Weight': glass}.items(): b[k].default_value = v
    if emit: b['Emission Color'].default_value = (*emit, 1); b['Emission Strength'].default_value = power
    return m


class Nodes:
    """Shorthand for a material's nodes: n('TexNoise', Scale=5) makes one, n.join(a, 0, b, 'Vector') joins two."""
    def __init__(self, m): self.t = m.node_tree; self.b = self.t.nodes['Principled BSDF']
    def __call__(self, kind, **k):
        n = self.t.nodes.new('ShaderNode' + kind)
        for a, v in k.items(): n.inputs[a.replace('_', ' ')].default_value = v
        return n
    def join(self, a, out, b, into): self.t.links.new(a.outputs[out], b.inputs[into])
    def ramp(self, *stops):
        n = self.t.nodes.new('ShaderNodeValToRGB'); e = n.color_ramp.elements
        while len(e) < len(stops): e.new(0.5)
        for s, (p, c) in zip(e, stops): s.position = p; s.color = (*c, 1)
        return n
    def bump(self, src, out, strength, distance=0.01):
        n = self('Bump', Strength=strength, Distance=distance); self.join(src, out, n, 'Height'); self.join(n, 0, self.b, 'Normal'); return n


def leather(name='leather', dark=(0.25, 0.006, 0.009), worn=(0.36, 0.1, 0.07)):
    m = mat(name, dark, 0.32, coat=0.5); n = Nodes(m)
    co, grain, scuff = n('TexCoord'), n('TexVoronoi', Scale=34), n('TexNoise', Scale=5, Detail=9, Roughness=0.72)
    n.join(co, 'Object', grain, 'Vector'); n.join(co, 'Object', scuff, 'Vector')
    ramp = n.ramp((0.56, dark), (0.74, worn)); n.join(scuff, 0, ramp, 0); n.join(ramp, 0, n.b, 'Base Color')
    rough = n('MapRange'); [setattr(rough.inputs[k], 'default_value', v) for k, v in (('From Min', 0.4), ('From Max', 0.75), ('To Min', 0.26), ('To Max', 0.62))]
    n.join(scuff, 0, rough, 'Value'); n.join(rough, 0, n.b, 'Roughness'); n.bump(grain, 'Distance', 0.16)
    return m


def wood(name='wood', dark=(0.33, 0.17, 0.07), pale=(0.74, 0.52, 0.29), scale=(9, 9, 0.55), rough=0.42, coat=0.35):
    m = mat(name, pale, rough, coat=coat); n = Nodes(m)
    co, mp, g = n('TexCoord'), n('Mapping', Scale=scale), n('TexNoise', Scale=2.2, Detail=7, Distortion=0.7)
    n.join(co, 'Object', mp, 0); n.join(mp, 0, g, 'Vector'); ramp = n.ramp((0.34, dark), (0.66, pale)); n.join(g, 0, ramp, 0); n.join(ramp, 0, n.b, 'Base Color')
    n.bump(g, 0, 0.08)
    return m


def led(name='led', power=0.95): return mat(name, (0.5, 0.006, 0.003), 0.3, coat=0.4, emit=(1, 0.006, 0.002), power=power)
def thread(name='thread', c=(0.78, 0.72, 0.58)): return mat(name, c, 0.75)
def gold(name='gold'): return mat(name, (1, 0.66, 0.22), 0.38, 1, emit=(1, 0.55, 0.15), power=0.12)


def lathe(name, prof, mats, seg=64):
    """Turned on a lathe. prof: (radius, z, which material the band above has), from the bottom up."""
    bm = bmesh.new(); rings = [[bm.verts.new((max(r, 1e-4) * math.cos(a), max(r, 1e-4) * math.sin(a), z)) for a in (2 * math.pi * i / seg for i in range(seg))] for r, z, _ in prof]
    for k in range(len(rings) - 1):
        for i in range(seg):
            f = bm.faces.new((rings[k][i], rings[k][(i + 1) % seg], rings[k + 1][(i + 1) % seg], rings[k + 1][i])); f.material_index = prof[k][2]; f.smooth = True
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    return done(bm, name, mats)


def done(bm, name, mats):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(m)
    return link(bpy.data.objects.new(name, me))


def ball(skin=None, stitch=None, foil=None, words=('CRICKET,', 'ADJUSTED')):
    skin, stitch, foil = skin or leather(), stitch or thread(), foil or gold()
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=128, v_segments=96, radius=R)
    for v in bm.verts: v.co *= 1 + 0.02 * math.exp(-(v.co.z / 0.075) ** 4)       # the seam stands a little proud
    for f in bm.faces: f.smooth = True
    o = done(bm, 'ball', [skin])
    bm = bmesh.new()
    for row, z in enumerate((-0.083, -0.052, -0.02, 0.02, 0.052, 0.083)):
        n = 84; r = math.sqrt(R * R - z * z) * 1.021
        for i in range(n):
            M = Matrix.Rotation(2 * math.pi * (i + 0.5 * (row % 2)) / n, 4, 'Z') @ Matrix.Translation((r, 0, z)) @ Matrix.Rotation((0.55 if row % 2 else -0.55), 4, 'X') @ Matrix.Diagonal((0.0062, 0.0125, 0.0062, 1))
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1, matrix=M)
    for f in bm.faces: f.smooth = True
    done(bm, 'stitches', [stitch]).parent = o
    for i, w in enumerate(words): stamp(o, w, 0.092, 0.83 - 0.28 * i, foil)
    return o


def flat(text, size, font=None, align='CENTER', depth=0.0):
    """Letters as a mesh, lying flat."""
    c = bpy.data.curves.new(text, 'FONT'); c.body = text; c.size = size; c.align_x = align; c.align_y = 'CENTER'; c.resolution_u = 6; c.space_character = 1.08; c.extrude = depth
    if font: c.font = bpy.data.fonts.load(font)
    o = link(bpy.data.objects.new(text, c)); bpy.context.view_layer.update()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(o)
    return me


def stamp(on, text, size, lat, foil):                           # gold letters wrapped on to the leather
    me = flat(text, size); bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.triangulate(bm, faces=bm.faces)
    for _ in range(2): bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 0.02], cuts=1)
    for v in bm.verts:
        la = lat + v.co.y / R; lo = v.co.x / (R * math.cos(la)); r = R * 1.004; v.co = (r * math.cos(la) * math.cos(lo), r * math.cos(la) * math.sin(lo), r * math.sin(la))
    o = done(bm, text, [foil]); o.parent = on
    return o


STUMP = [(0.17, 0, 0), (0.18, 0.1, 0), (0.18, 6.1, 0), (0.165, 6.13, 0), (0.165, 6.17, 0), (0.18, 6.2, 1), (0.18, 6.62, 0), (0.165, 6.65, 0), (0.165, 6.69, 0), (0.18, 6.72, 0), (0.18, 6.98, 0), (0.165, 7.05, 0), (0.12, 7.1, 0), (0.05, TOP, 0)]
BAIL = [(0.045, -0.545, 0), (0.05, -0.5, 0), (0.05, -0.36, 0), (0.085, -0.33, 0), (0.085, -0.28, 0), (0.062, -0.25, 1), (0.085, 0, 1), (0.062, 0.25, 0), (0.085, 0.28, 0), (0.085, 0.33, 0), (0.05, 0.36, 0), (0.05, 0.545, 0)]
def stump(x, mats): o = lathe('stump', STUMP, mats); o.location = (x, 0, 0); return o
def bail(mats): return lathe('bail', BAIL, mats, 40)


def light(loc, at, size, power, col):
    l = bpy.data.lights.new('light', 'AREA'); l.size = size; l.energy = power; l.color = col
    o = link(bpy.data.objects.new('light', l)); o.location = loc; o.rotation_euler = (Vector(at) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return o


def floodlights(at=(0, 0, 7), k=1):
    """The family's light: a warm lamp in front and cold ones behind, so every edge is drawn in light against the dark."""
    x, y, z = at
    for loc, size, power, col in (((-9, -9, 8), 3, 1500, (1, 0.96, 0.9)), ((9, 8, 7), 3, 2600, (0.72, 0.84, 1)), ((-8, 9, 4), 2, 1700, (0.8, 0.9, 1)), ((3, -12, -2), 6, 260, (1, 0.85, 0.7))):
        light((x + loc[0], y + loc[1], z + loc[2]), at, size, power * k, col)


def camera(loc, at, width, shift=(0, 0), blur=0.13, focus=None):
    """width: how wide the picture is, in units, at the thing it looks at. blur: the radius of the lens opening, in units."""
    sc = bpy.context.scene; o = sc.camera
    if not o: o = link(bpy.data.objects.new('camera', bpy.data.cameras.new('camera'))); sc.camera = o
    loc, at = Vector(loc), Vector(at); o.location = loc; o.rotation_euler = (at - loc).to_track_quat('-Z', 'Y').to_euler()
    c = o.data; c.sensor_fit = 'HORIZONTAL'; c.lens = 36 * (at - loc).length / width; c.shift_x, c.shift_y = shift; c.clip_end = 3000
    c.dof.use_dof = blur > 0; c.dof.focus_distance = focus or (at - loc).length; c.dof.aperture_fstop = max(c.lens / 2000 / max(blur, 1e-6), 0.01)
    return o


def graphics():
    """Turn on the computer's graphics chip if Cycles can use it and BLENDER_GPU=1 asks for it (blender/run.py passes it on)."""
    if os.environ.get('BLENDER_GPU') != '1': return False
    p = bpy.context.preferences.addons['cycles'].preferences
    for kind in ('ONEAPI', 'OPTIX', 'CUDA', 'HIP'):
        try: found = [d for d in p.get_devices_for_type(kind) if d.type == kind]
        except Exception: continue
        if found:
            p.compute_device_type = kind
            for d in p.devices: d.use = d.type == kind
            print('GRAPHICS', [d.name for d in found]); return True
    print('GRAPHICS none'); return False


def setup(w, h, samples, noise=0.03):
    sc = bpy.context.scene; r = sc.render; r.engine = 'CYCLES'; c = sc.cycles
    c.device = 'GPU' if graphics() else 'CPU'; c.samples = samples; c.use_denoising = True; c.max_bounces = 5; c.use_adaptive_sampling = True; c.adaptive_threshold = noise
    r.threads_mode = 'FIXED'; r.threads = 7; r.resolution_x = w; r.resolution_y = h; r.film_transparent = True; r.use_persistent_data = True
    r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGBA'; r.image_settings.color_depth = '16'
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'


# ---------- the ground at night, a long way behind: points of light, painted by finish.py ----------
def far(towers=((38, 88), (196, 96)), seed=11, crowd=1.0, across=(-330, 420)):
    """(where, how big, colour, how bright): the lamps of the light towers, then phones and faces in the stands."""
    rnd = random.Random(seed); out = []
    for x, z in towers:
        for i in range(4):
            for j in range(3): out.append(((x + i * 8.5 - 8, 420, z + j * 8.5 - 4), rnd.uniform(0.9, 1.05), (0.88, 0.94, 1), rnd.uniform(0.75, 1.1)))
    for col, k in (((1, 0.68, 0.38), 200), ((0.45, 0.64, 1), 170), ((1, 0.25, 0.2), 60)):
        for _ in range(int(k * crowd)): out.append(((rnd.uniform(*across), 420 + rnd.uniform(-20, 40), rnd.random() ** 0.8 * 66), rnd.uniform(0.75, 1.1), col, rnd.uniform(0.18, 0.5)))
    return out


def shoot(path, points, disc=1.0, **more):
    """Render path.png, and write path.json beside it."""
    lamps(path, points, disc, **more); bpy.context.scene.render.filepath = f'{path}.png'; bpy.ops.render.render(write_still=True)


def lamps(path, points, disc=1.0, stand_z=72, grass_z=0, **more):
    """Write path.json for finish.py: where the far lights are in the picture, and how big a disc each makes."""
    sc = bpy.context.scene; cam = sc.camera; r = sc.render; bpy.context.view_layer.update()
    c = cam.data; radius = disc * c.lens / 2000 / c.dof.aperture_fstop / c.dof.focus_distance * r.resolution_x * c.lens / 36
    seen = []
    for p, size, col, power in points:
        v = world_to_camera_view(sc, cam, Vector(p))
        if v.z > 0: seen.append([round(v.x * r.resolution_x, 2), round((1 - v.y) * r.resolution_y, 2), round(size * radius, 2), *col, round(power, 3)])
    level = lambda z: round((1 - world_to_camera_view(sc, cam, Vector((cam.location.x + (Vector(cam.matrix_world.col[2][:3]).x * -420), 420, z))).y) * r.resolution_y, 1)
    json.dump({'lights': seen, 'stand': level(stand_z), 'grass': level(grass_z), 'radius': radius, **more}, open(f'{path}.json', 'w'))
