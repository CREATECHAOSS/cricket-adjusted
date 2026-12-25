"""Shared by blender/clubhouse_models.py and blender/trophy_models.py: rings joined into shapes, light baked into their colours, and packing
them as base64 for the page. Blender's up is z and its front is -y; the page's up is y and its front is +z.
"""
import base64, math, os, random, struct, sys
import bmesh, bpy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from graphics import use
from mathutils import Vector

lerp = lambda a, b, t: a + (b - a) * t
clamp = lambda x, a=0.0, b=1.0: min(max(x, a), b)
smooth = lambda t: (lambda t: t * t * (3 - 2 * t))(clamp(t))
rgb = lambda h: [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
mix = lambda a, b, t: [lerp(p, q, clamp(t)) for p, q in zip(a, b)]
shade = lambda c, k: [clamp(v * k) for v in c]
WHITE = [1.0, 1.0, 1.0]


def begin():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; sc.cycles.samples = 48
    if not use(sc) and os.name == 'nt' and os.environ.get('BLENDER_GPU') != '0': sys.exit('No graphics chip: the owner wants no renders on the processor of this laptop. BLENDER_GPU=0 does it all the same.')
    return sc


def mesh(name, bm, sharp=40):
    bmesh.ops.triangulate(bm, faces=bm.faces)
    for f in bm.faces: f.smooth = True
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); me.set_sharp_from_angle(angle=math.radians(sharp))
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    return o


def loft(name, rings, sharp=40, caps=(True, True), around=True):
    """rings: lists of ((x, y, z), colour), the same number in each, joined up in order. around: each ring closes on itself."""
    bm = bmesh.new(); paint = bm.verts.layers.float_color.new('paint')
    def vert(p, c):
        v = bm.verts.new(p); v[paint] = (*c, 1); return v
    vs = [[vert(p, c) for p, c in r] for r in rings]
    for a, b in zip(vs, vs[1:]):
        for i in range(len(a) - (0 if around else 1)):
            j = (i + 1) % len(a); bm.faces.new((a[i], a[j], b[j], b[i]))
    for k, r in ((0, vs[0]), (-1, vs[-1])):
        if around and caps[k]:
            mid = vert([sum(v.co[i] for v in r) / len(r) for i in range(3)], r[0][paint][:3])
            for i in range(len(r)): bm.faces.new((r[i], r[(i + 1) % len(r)], mid))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return mesh(name, bm, sharp)


def turned(name, prof, seg, sharp=40, caps=(True, True), wave=None):
    """Turned on a lathe. prof: (radius, z, colour) or (radius, z), from the bottom up. wave(angle, k) scales the radius of ring k."""
    return loft(name, [[((r * w * math.cos(a), r * w * math.sin(a), z), c[0] if c else WHITE) for i in range(seg) for a in [2 * math.pi * i / seg] for w in [wave(a, k) if wave else 1]] for k, (r, z, *c) in enumerate(prof)], sharp, caps)


def spline(points, n):
    """n points evenly along a smooth curve through the given ones (Catmull-Rom); any number of coordinates."""
    P = [points[0], *points, points[-1]]; out = []
    for i in range(1, len(P) - 2):
        for k in range(12):
            t = k / 12; out.append([0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3) for a, b, c, d in zip(P[i - 1], P[i], P[i + 1], P[i + 2])])
    out.append(list(points[-1])); run = [0]
    for a, b in zip(out, out[1:]): run.append(run[-1] + math.dist(a, b))
    res = []; j = 0
    for i in range(n):
        s = run[-1] * i / (n - 1)
        while j < len(run) - 2 and run[j + 1] < s: j += 1
        t = (s - run[j]) / max(run[j + 1] - run[j], 1e-9); res.append([lerp(a, b, t) for a, b in zip(out[j], out[j + 1])])
    return res


def tube(points, r, c=WHITE, n=8, caps=(True, True), sharp=180):
    """r: a radius, or a function of how far along (0 to 1). The rings don't twist."""
    P = [Vector(p[:3]) for p in points]; rings = []; u = None
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        u = (d.cross(Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((0, 1, 0))) if u is None else u - d * u.dot(d)).normalized(); v = d.cross(u); k = r(i / (len(P) - 1)) if callable(r) else r
        rings.append([(tuple(p + (u * math.cos(a) + v * math.sin(a)) * k), c) for a in (2 * math.pi * q / n for q in range(n))])
    return loft('tube', rings, sharp, caps)


def box(w, d, h, at=(0, 0, 0), c=WHITE, bevel=0.0, steps=2):
    """w across, d deep, h tall, standing on `at`."""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts: v.co = (v.co.x * w + at[0], v.co.y * d + at[1], (v.co.z + 0.5) * h + at[2])
    if bevel: bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=steps, profile=0.5, affect='EDGES')
    paint = bm.verts.layers.float_color.new('paint')
    for v in bm.verts: v[paint] = (*c, 1)
    return mesh('box', bm, 35)


def joined(name, parts):
    for x in bpy.context.selected_objects: x.select_set(False)
    for o in parts: o.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    if len(parts) > 1: bpy.ops.object.join()
    parts[0].name = name; parts[0].select_set(False)
    return parts[0]


def place(o, at=(0, 0, 0), turn=(0, 0, 0), size=1):
    """Moves the shape itself, not its frame."""
    from mathutils import Euler, Matrix
    o.data.transform(Matrix.Translation(at) @ Euler(turn).to_matrix().to_4x4() @ Matrix.Scale(size, 4)); o.data.update(); return o


def copy(o):
    x = o.copy(); x.data = o.data.copy(); bpy.context.scene.collection.objects.link(x); return x


def shaded(o, depth, reach=0.6, alone=True):
    """Darkens each corner by how much of its surroundings is hidden: by the shape itself, or by everything there."""
    sc = bpy.context.scene
    if alone:
        for x in sc.objects: x.hide_render = x is not o
    a = o.data.color_attributes.new('ao', 'FLOAT_COLOR', 'POINT'); o.data.color_attributes.active_color = a
    if not o.data.materials: o.data.materials.append(bpy.data.materials.new(o.name))
    sc.world = sc.world or bpy.data.worlds.new('w'); sc.world.light_settings.distance = reach
    for x in bpy.context.selected_objects: x.select_set(False)
    o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.bake(type='AO', target='VERTEX_COLORS'); o.select_set(False)
    paint, ao = o.data.attributes['paint'].data, o.data.attributes['ao'].data
    for p, q in zip(paint, ao): p.color = (*shade(p.color[:3], lerp(1, clamp(q.color[0]), depth)), 1)
    o.data.attributes.remove(o.data.attributes['ao'])
    return o


def b64(kind, l): return base64.b64encode(struct.pack(f'<{len(l)}{kind}', *l)).decode()


def pack(o, uv=None):
    """uv: names of the texture layers to write as well, as 16-bit numbers from 0 to 1 (or -4 to 4 for one called 'tile')."""
    me = o.data; paint = me.attributes['paint'].data; big = max(abs(c) for v in me.vertices for c in v.co)
    seen, pos, nor, col, idx, maps = {}, [], [], [], [], {k: [] for k in uv or ()}
    turn = lambda v: (v[0], v[2], -v[1])
    layers = {k: me.uv_layers[k].data for k in maps}
    for t in me.loop_triangles:
        for l in t.loops:
            v = me.loops[l].vertex_index; n = me.corner_normals[l].vector; st = tuple(round(c, 5) for k in maps for c in layers[k][l].uv)
            key = (v, *(round(c * 20) for c in n), *st)
            if key not in seen:
                seen[key] = len(seen)
                pos += [round(c / big * 32767) for c in turn(me.vertices[v].co)]; nor += [round(c * 127) for c in turn(n)]; col += [round(clamp(c) * 255) for c in paint[v].color[:3]]
                for k in maps: maps[k] += [round(clamp(c) * 65535) for c in layers[k][l].uv]
            idx.append(seen[key])
    print(f'{o.name}: {len(seen)} corners, {len(idx) // 3} triangles')
    return dict(size=round(big, 5), position=b64('h', pos), normal=b64('b', nor), color=b64('B', col), index=b64('H' if len(seen) < 65536 else 'I', idx), **{k: b64('H', v) for k, v in maps.items()})


def write(path, note, models):
    import json, os
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(f'// {note}\n// Little-endian numbers in base64: position (16-bit, 32767 = size metres), normal (8-bit), color (8-bit sRGB), index (16-bit).\nexport const MODELS = {{\n')
        for k, v in models.items(): f.write(f'  {k}: {json.dumps(v)},\n')
        f.write('};\n')
    print('wrote', path, os.path.getsize(path) // 1024, 'KB')


# ---------- pictures, to check by eye ----------
def metal(name, colour, rough, metallic=1.0, painted=True):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; b = t.nodes['Principled BSDF']; b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metallic
    if painted:
        a = t.nodes.new('ShaderNodeVertexColor'); a.layer_name = 'paint'; g = t.nodes.new('ShaderNodeGamma'); g.inputs[1].default_value = 2.2; x = t.nodes.new('ShaderNodeMix'); x.data_type = 'RGBA'; x.blend_type = 'MULTIPLY'; x.inputs['Factor'].default_value = 1
        t.links.new(a.outputs[0], g.inputs[0]); t.links.new(g.outputs[0], x.inputs['A']); x.inputs['B'].default_value = (*[c ** 2.2 for c in rgb(colour)], 1); t.links.new(x.outputs['Result'], b.inputs['Base Color'])
    else: b.inputs['Base Color'].default_value = (*[c ** 2.2 for c in rgb(colour)], 1)
    return m


def wear(o, m): o.data.materials.clear(); o.data.materials.append(m); return o


def lamp(at, power, size=2, to=(0, 0, 0), colour=(1, 1, 1)):
    l = bpy.data.lights.new('l', 'AREA'); l.energy = power; l.size = size; l.color = colour; o = bpy.data.objects.new('l', l); bpy.context.scene.collection.objects.link(o); o.location = at; o.rotation_euler = (Vector(to) - Vector(at)).to_track_quat('-Z', 'Y').to_euler(); return o


def snap(path, eye, to, lens=50, w=640, h=360, samples=24, bounces=6):
    sc = bpy.context.scene
    c = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(c); sc.camera = c; c.location = eye; c.rotation_euler = (Vector(to) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler(); c.data.lens = lens
    sc.cycles.samples = samples; sc.cycles.use_denoising = True; sc.cycles.max_bounces = bounces; sc.render.resolution_x, sc.render.resolution_y = w, h; sc.render.filepath = path; bpy.ops.render.render(write_still=True)
