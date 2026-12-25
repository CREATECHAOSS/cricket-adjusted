"""Shapes and light for The Long Room, used by museum_models.py inside Blender.

Everything is made in the page's own space: metres, x to the right, y up, and a room runs from its entrance at z = 0 away along -z. Blender's up is z,
so meshes are turned (x, -z, y) as they go in. Colours are linear light, as in assets/museum-build.js.

A room's light is baked two ways. Big plain surfaces (walls, floor, ceiling) get a picture of the light that falls on them. Everything modelled gets the
light at each corner, measured by a tiny sensor a hair above the surface, so a corner that touches a wall doesn't turn the whole face black.
"""
import contextlib, math, os, sys
import bmesh, bpy, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from graphics import use
from mathutils import Matrix, Vector

TAU = 2 * math.pi
lerp = lambda a, b, t: a + (b - a) * t
clamp = lambda x, a=0.0, b=1.0: min(max(x, a), b)
smooth = lambda t: (lambda t: t * t * (3 - 2 * t))(clamp(t))
ink = lambda h, k=1.0: tuple(k * (int(h[i:i + 2], 16) / 255) ** 2.2 for i in (1, 3, 5)) if isinstance(h, str) else tuple(k * v for v in h)
mix = lambda a, b, t: tuple(lerp(p, q, clamp(t)) for p, q in zip(ink(a), ink(b)))
PLAIN, WOOD, PLANK, MARBLE, CLOTH, PLASTER, STONE, LEATHER = range(8)       # what a surface is made of: the page draws grain, veins and weave
SUM = lambda *a: tuple(sum(v) for v in zip(*a))


def finish(P, F, angle, C=None):
    """Splits a mesh where its faces meet more sharply than `angle` degrees: (points, normals, triangles, which old point each came from)."""
    me = bpy.data.meshes.new('t'); me.from_pydata([tuple(p) for p in P], [], [tuple(int(i) for i in f) for f in F]); me.validate()
    me.polygons.foreach_set('use_smooth', np.ones(len(me.polygons), bool)); me.set_sharp_from_angle(angle=math.radians(angle)); me.calc_loop_triangles()
    vi = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', vi); n = np.empty(len(me.loops) * 3, np.float32); me.corner_normals.foreach_get('vector', n); n = n.reshape(-1, 3)
    tri = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('loops', tri); bpy.data.meshes.remove(me)
    key = np.c_[vi, np.round(n * 24).astype(np.int32)]; _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); inv = inv.ravel()
    return np.asarray(P, float)[vi[first]], n[first].astype(float), inv[tri].reshape(-1, 3), vi[first]


class Geo:
    """A growing list of triangles with a colour and a finish at each corner."""
    def __init__(g): g.P, g.N, g.C, g.S, g.T, g.n, g.M, g.mirror = [], [], [], [], [], 0, np.eye(4), False; g.paint('#ffffff')
    def paint(g, c, gloss=0.2, metal=0.0, kind=PLAIN, glow=0.0): g.c, g.s = ink(c), (gloss, metal, kind, glow); return g

    @contextlib.contextmanager
    def at(g, x=0, y=0, z=0, yaw=0, k=1, pitch=0, roll=0):
        """Everything inside stands at (x, y, z), leant by roll (about z), then pitch (about x), then turned by yaw, k times as big (or [x, y, z] times)."""
        was = g.M; k = k if isinstance(k, (list, tuple)) else (k, k, k)
        rot = lambda a, i, j: (lambda m: (m.__setitem__((i, i), math.cos(a)), m.__setitem__((j, j), math.cos(a)), m.__setitem__((i, j), -math.sin(a)), m.__setitem__((j, i), math.sin(a)), m)[-1])(np.eye(4))
        T = np.eye(4); T[:3, 3] = (x, y, z); g.M = was @ T @ rot(yaw, 2, 0) @ rot(pitch, 1, 2) @ rot(roll, 0, 1) @ np.diag([*k, 1]); yield g; g.M = was

    def raw(g, P, N, T, C, S):
        A = g.M[:3, :3]; B = np.linalg.inv(A).T; n = N @ B.T; n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12; T = np.asarray(T)
        g.P.append(np.asarray(P) @ A.T + g.M[:3, 3]); g.N.append(n); g.T.append((T[:, ::-1] if np.linalg.det(A) < 0 else T) + g.n); g.C.append(C); g.S.append(S); g.n += len(P); return g

    def add(g, P, F, angle=35, C=None, cut=None):
        """A mesh in the current colour, or with a colour for each point. cut: {axis: length} slices long faces, so that light can change along them."""
        if cut: P, F = sliced(P, F, cut)
        p, n, t, old = finish(P, F, angle); c = np.asarray(C, float)[old] if C is not None and not cut else np.tile(g.c, (len(p), 1))
        return g.raw(p, n, t, c, np.tile(g.s, (len(p), 1)))

    def join(g, o, tint=(1, 1, 1)):
        P, N, C, S, T = o.arrays(); return g.raw(P, N, T, C * np.array(ink(tint)), S)

    def arrays(g):
        if not g.P: return np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 4)), np.zeros((0, 3), int)
        return np.concatenate(g.P), np.concatenate(g.N), np.concatenate(g.C), np.concatenate(g.S), np.concatenate(g.T)

    # ---------- shapes ----------
    def box(g, x, y, z, w, h, d, r=0.012, cut=None):
        """A box standing on (x, y, z), its middle, with edges rounded by r."""
        a, r = np.array([w / 2, h / 2, d / 2]), min(r, 0.45 * min(w, h, d)); V, I = [], {}
        for s in np.ndindex(2, 2, 2):
            q = np.array([2 * v - 1 for v in s])
            for k in range(3): I[(*s, k)] = len(V); m = a - r; m[k] = a[k]; V.append(q * m + [x, y + h / 2, z])
        F = []
        for k in range(3):                                                  # faces, then the rounded edges, then the corners
            i, j = (k + 1) % 3, (k + 2) % 3
            for s in (0, 1):
                f = [];
                for u, v in ((0, 0), (1, 0), (1, 1), (0, 1)): c = [0, 0, 0]; c[k], c[i], c[j] = s, u, v; f.append(I[(*c, k)])
                F.append(f if s else f[::-1])
            for u in (0, 1):
                for v in (0, 1):
                    c0, c1 = [0, 0, 0], [0, 0, 0]; c0[k], c0[i], c0[j] = 0, u, v; c1[k], c1[i], c1[j] = 1, u, v
                    f = [I[(*c0, i)], I[(*c1, i)], I[(*c1, j)], I[(*c0, j)]]; F.append(f if u != v else f[::-1])
        for s in np.ndindex(2, 2, 2): f = [I[(*s, k)] for k in range(3)]; F.append(f if sum(s) % 2 else f[::-1])
        return g.add(V, F, 50, cut=cut)

    def lathe(g, prof, seg=24, angle=38, a0=0.0, a1=TAU, flute=None):
        """Turned about the upright: prof is [(radius, height)], bottom first. flute(angle) can press the radius in."""
        full = abs(a1 - a0 - TAU) < 1e-6; n = seg if full else seg + 1; V, F = [], []
        for r, y in prof:
            for i in range(n): a = lerp(a0, a1, i / seg); q = r * (flute(a) if flute else 1); V.append((q * math.sin(a), y, q * math.cos(a)))
        for j in range(len(prof) - 1):
            for i in range(seg):
                p, q = j * n + i, j * n + (i + 1) % n; a, b = prof[j][0], prof[j + 1][0]
                F.append((p, q, q + n, p + n) if a > 1e-6 and b > 1e-6 else (p, q, q + n) if a > 1e-6 else (p, q + n, p + n))
        P, W = welded(V, F); return g.add(P, W, angle)

    def ball(g, x, y, z, r, seg=16, rings=10):
        r = r if isinstance(r, (list, tuple)) else (r, r, r)
        with g.at(x, y, z, k=r): g.lathe([(math.sin(math.pi * j / rings), -math.cos(math.pi * j / rings)) for j in range(rings + 1)], seg, 180)
        return g

    def sweep(g, prof, path, up=(0, 1, 0), closed=False, angle=35, cut=None, caps=True):
        """A moulding: prof [(out, up)] carried along a path that lies in a plane whose upright is `up`; `out` is to the right of the way it goes."""
        pts = [np.array(p, float) for p in path]; up = np.array(up, float)
        if cut:                                                             # more points on long straights
            long, m = [], len(pts)
            for i in range(m if closed else m - 1):
                a, b = pts[i], pts[(i + 1) % m]; k = max(1, math.ceil(np.linalg.norm(b - a) / cut)); long += [a + (b - a) * j / k for j in range(k)]
            pts = long + ([] if closed else [pts[-1]])
        m, V, F, k = len(pts), [], [], len(prof)
        for i, p in enumerate(pts):
            a = pts[i - 1] if closed or i else None; b = pts[(i + 1) % m] if closed or i < m - 1 else None
            t = [(q / np.linalg.norm(q)) for q in ([p - a] if a is not None else []) + ([b - p] if b is not None else [])]
            s = [np.cross(q, up) for q in t]; side = s[0] if len(s) == 1 else (s[0] + s[1]) / max(0.3, 1 + float(s[0] @ s[1]))
            for u, v in prof: V.append(p + side * u + up * v)
        for i in range(m if closed else m - 1):
            for j in range(k - 1): a, b = i * k, ((i + 1) % m) * k; F.append((a + j, b + j, b + j + 1, a + j + 1))
        if caps and not closed: F += [tuple(range(k)), tuple(range((m - 1) * k + k - 1, (m - 1) * k - 1, -1))]
        return g.add(V, F, angle)

    def tube(g, pts, r, seg=8, angle=60, caps=True, closed=False):
        """A round bar along any path, r thick (or one r for each point)."""
        Q = [Vector(p) for p in pts]; m = len(Q); rr = r if isinstance(r, (list, tuple)) else [r] * m; V, F, u = [], [], None
        for i, p in enumerate(Q):
            d = (Q[(i + 1) % m if closed else min(i + 1, m - 1)] - Q[(i - 1) % m if closed else max(i - 1, 0)]).normalized()
            if u is None: u = d.cross(Vector((0, 1, 0)) if abs(d.y) < 0.9 else Vector((1, 0, 0))).normalized()
            u = (u - d * u.dot(d)).normalized(); v = d.cross(u)
            for k in range(seg): a = TAU * k / seg; V.append(tuple(p + (u * math.cos(a) + v * math.sin(a)) * rr[i]))
        for i in range(m if closed else m - 1):
            for k in range(seg): a, b, n = i * seg, ((i + 1) % m) * seg, (k + 1) % seg; F.append((a + k, a + n, b + n, b + k))
        if caps and not closed: F += [tuple(range(seg))[::-1], tuple(range((m - 1) * seg, m * seg))]
        return g.add(V, F, angle)

    def plate(g, outline, d, holes=(), r=0.0, angle=35, cut=None):
        """A flat shape in x and y, d thick (its middle at z = 0), with holes in it; edges bevelled by r."""
        bm = bmesh.new(); E = []
        for ring in (outline, *holes): vs = [bm.verts.new((x, y, 0)) for x, y in ring]; E += [bm.edges.new((a, b)) for a, b in zip(vs, vs[1:] + vs[:1])]
        if holes: bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=E)
        else: bm.faces.new(list(bm.verts))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        for f in bm.faces:
            if f.normal.z < 0: f.normal_flip()
        out = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces)); moved = [e for e in out['geom'] if isinstance(e, bmesh.types.BMVert)]
        for v in moved: v.co.z += d / 2
        for v in bm.verts:
            if v not in set(moved) and v.co.z == 0: v.co.z = -d / 2
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        if r: bmesh.ops.bevel(bm, geom=[e for e in bm.edges if abs(e.calc_face_angle(0)) > 0.9 and abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-6], offset=r, segments=1, profile=0.5, affect='EDGES')
        bm.verts.index_update(); P = [tuple(v.co) for v in bm.verts]; F = [[v.index for v in f.verts] for f in bm.faces]; bm.free(); return g.add(P, F, angle, cut=cut)

    def sheet(g, p, u, v, nu=1, nv=1):
        P = [np.array(p) + np.array(u) * i / nu + np.array(v) * j / nv for j in range(nv + 1) for i in range(nu + 1)]; w = nu + 1
        return g.add(P, [(j * w + i, j * w + i + 1, (j + 1) * w + i + 1, (j + 1) * w + i) for j in range(nv) for i in range(nu)], 35)

    def words(g, text, size, d, x=0, y=0):
        """Raised letters, middle at (x, y), standing on z = 0 and d thick."""
        cu = bpy.data.curves.new('w', 'FONT'); cu.body = text; cu.size = size; cu.extrude = d / 2; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.resolution_u = 3
        o = bpy.data.objects.new('w', cu); bpy.context.scene.collection.objects.link(o); me = o.to_mesh(); P = [(v.co.x + x, v.co.y + y, v.co.z + d / 2) for v in me.vertices]; F = [tuple(f.vertices) for f in me.polygons]
        o.to_mesh_clear(); bpy.data.objects.remove(o); bpy.data.curves.remove(cu); return g.add(P, F, 35)


def sliced(P, F, cut):
    bm = bmesh.new(); vs = [bm.verts.new(p) for p in P]
    for f in F: bm.faces.new([vs[i] for i in f])
    A = np.array(P, float)
    for ax, step in cut.items():
        k = 'xyz'.index(ax); lo, hi = A[:, k].min(), A[:, k].max(); n = math.ceil((hi - lo) / step - 1e-6); no = [0, 0, 0]; no[k] = 1
        for i in range(1, n): co = [0, 0, 0]; co[k] = lerp(lo, hi, i / n); bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces], plane_co=co, plane_no=no, dist=1e-5)
    bm.verts.index_update(); out = [tuple(v.co) for v in bm.verts], [[v.index for v in f.verts] for f in bm.faces]; bm.free(); return out


def welded(V, F):
    """Points at one place made one, and faces that vanish left out."""
    A = np.round(np.array(V, float), 7); _, first, inv = np.unique(A, axis=0, return_index=True, return_inverse=True); inv = inv.ravel(); W = []
    for f in F:
        g = [];
        for i in f:
            if inv[i] not in g: g.append(int(inv[i]))
        if len(g) > 2: W.append(g)
    return A[first], W


def blob(parts, voxel=0.012, smooth_by=6, faces=5000):
    """One skin round many shapes, as in bronze: parts is [(points, faces)]. Blender's voxel remesh, smoothed, then thinned to `faces`."""
    P, F, n = [], [], 0
    for p, f in parts: P += [tuple(v) for v in p]; F += [tuple(int(i) + n for i in q) for q in f]; n = len(P)
    me = bpy.data.meshes.new('b'); me.from_pydata(P, [], F); o = bpy.data.objects.new('b', me); bpy.context.scene.collection.objects.link(o)
    a = o.modifiers.new('a', 'REMESH'); a.mode = 'VOXEL'; a.voxel_size = voxel
    if smooth_by: s = o.modifiers.new('s', 'SMOOTH'); s.iterations = smooth_by; s.factor = 0.5
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); full = len(e.data.polygons) * 2
    d = o.modifiers.new('d', 'DECIMATE'); d.ratio = min(1, faces / max(1, full)); e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); m = e.to_mesh()
    out = [tuple(v.co) for v in m.vertices], [tuple(f.vertices) for f in m.polygons]; e.to_mesh_clear(); bpy.data.objects.remove(o); bpy.data.meshes.remove(me); return out


def limb(a, b, r0, r1, flat=1.0, side=(0, 0, 1), seg=14):
    """A tapered bar with round ends, for blob(). flat < 1 thins it across `side`."""
    a, b = Vector(a), Vector(b); d = (b - a).normalized(); s = Vector(side); s = (s - d * s.dot(d)).normalized(); t = d.cross(s); V, F = [], []; rows = []
    for k in range(5): q = math.pi / 2 * k / 5; rows.append((a - d * r0 * math.cos(q), r0 * math.sin(q)))
    rows += [(a.lerp(b, k / 4), lerp(r0, r1, k / 4)) for k in range(5)]
    for k in range(4, -1, -1): q = math.pi / 2 * k / 5; rows.append((b + d * r1 * math.cos(q), r1 * math.sin(q)))
    for c, r in rows:
        r = max(r, 1e-4)
        for i in range(seg): w = TAU * i / seg; V.append(c + t * r * math.cos(w) + s * r * flat * math.sin(w))
    for j in range(len(rows) - 1):
        for i in range(seg): n = (i + 1) % seg; F.append((j * seg + i, j * seg + n, (j + 1) * seg + n, (j + 1) * seg + i))
    F += [tuple(range(seg))[::-1], tuple(range((len(rows) - 1) * seg, len(rows) * seg))]; return V, F


def egg(c, r, turn=0.0, axis='z', seg=18, rings=12):
    """A stretched ball for blob(), turned about an axis."""
    M = Matrix.Rotation(turn, 3, axis.upper()); V, F = [], []
    for j in range(1, rings):
        b = math.pi * j / rings
        for i in range(seg): w = TAU * i / seg; V.append(Vector(c) + M @ Vector((r[0] * math.sin(b) * math.cos(w), -r[1] * math.cos(b), r[2] * math.sin(b) * math.sin(w))))
    for j in range(rings - 2):
        for i in range(seg): n = (i + 1) % seg; F.append((j * seg + i, (j + 1) * seg + i, (j + 1) * seg + n, j * seg + n))
    F += [tuple(range(seg)), tuple(range((rings - 2) * seg, (rings - 1) * seg))[::-1]]; return V, F


def slab(a, b, side, wide, thick, seg=1):
    """A board from a to b, `wide` across `side` each way and `thick` through, for blob()."""
    a, b = Vector(a), Vector(b); d = (b - a).normalized(); s = Vector(side); s = (s - d * s.dot(d)).normalized(); t = d.cross(s)
    V = [p + s * u * wide + t * v * thick for p in (a, b) for u, v in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return V, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]


# ---------- a room ----------
class Room:
    """What a room holds. puts: pieces standing in it. flats: surfaces lit by a picture. glow: things that shine. Lamps are {p, c, r} for the page."""
    def __init__(r, id, w, h, long): r.id, r.w, r.h, r.long = id, w, h, long; r.puts, r.flats, r.glow, r.glass, r.lamps, r.halos, r.shafts, r.lights, r.sky, r.boost = [], [], Geo(), Geo(), [], [], [], [], (0, 0, 0), 1.0; r.own = Geo()
    def put(r, piece, x=0, y=0, z=0, yaw=0, k=1, tint=(1, 1, 1)): r.puts.append((piece, (x, y, z, yaw, *(k if isinstance(k, (list, tuple)) else (k, k, k))), ink(tint)))
    def flat(r, name, P, F, uv, size, c, gloss=0.1, metal=0.0, kind=PLAIN, role='plain', at=None, dense=1.0, angle=180):
        """role: 'floor', 'wall' (the page papers it; `at` gives each point's place on the paper in lengths of 2 m) or 'plain'. uv: 0 to 1 over a picture `size` metres big."""
        r.flats.append(dict(name=name, P=np.array(P, float), F=F, uv=np.array(uv, float), size=size, c=ink(c), s=(gloss, metal, kind, 0), role=role, at=np.array(at if at is not None else uv, float), dense=dense, angle=angle))
    def lamp(r, p, c, reach=3.0, halo=0.0, shine=True):                      # what the page needs to know: where highlights come from, and the glow round it
        if shine: r.lamps.append((*p, *c, reach))
        if halo: r.halos.append((*p, *c, halo))
    def light(r, kind, p, to, power, c=(1, 1, 1), size=0.1, spot=1.2, blend=0.6, size_y=None): r.lights.append((kind, p, to, power, c, size, spot, blend, size_y))


swap = lambda A: np.c_[A[:, 0], -A[:, 2], A[:, 1]]                          # the page's space to Blender's


def mesh(name, P, T, C=None, S=None, N=None):
    me = bpy.data.meshes.new(name); T = np.asarray(T, np.int32); me.vertices.add(len(P)); me.vertices.foreach_set('co', swap(np.asarray(P, float)).ravel().astype(np.float32)); me.loops.add(T.size); me.loops.foreach_set('vertex_index', T.ravel())
    me.polygons.add(len(T)); me.polygons.foreach_set('loop_start', np.arange(0, T.size, 3, dtype=np.int32)); me.update(calc_edges=True); me.polygons.foreach_set('use_smooth', np.ones(len(T), bool))
    if N is not None: me.normals_split_custom_set_from_vertices(swap(N).tolist())
    for k, A in (('c', C), ('s', S)):
        if A is not None: a = me.color_attributes.new(k, 'FLOAT_COLOR', 'POINT'); A = np.c_[A, np.ones(len(A))] if A.shape[1] == 3 else A; a.data.foreach_set('color', A.astype(np.float32).ravel())
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o


def material(name, glow=False, glass=False):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; b = t.nodes['Principled BSDF']; a = t.nodes.new('ShaderNodeVertexColor'); a.layer_name = 'c'
    if glass: b.inputs['Alpha'].default_value = 0.06; b.inputs['Roughness'].default_value = 0.02; return m
    if glow: b.inputs['Base Color'].default_value = (0, 0, 0, 1); t.links.new(a.outputs[0], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = 1; return m
    s = t.nodes.new('ShaderNodeVertexColor'); s.layer_name = 's'; q = t.nodes.new('ShaderNodeSeparateColor'); t.links.new(s.outputs[0], q.inputs[0]); r = t.nodes.new('ShaderNodeMath'); r.operation = 'SUBTRACT'; r.inputs[0].default_value = 0.92; k = t.nodes.new('ShaderNodeMath'); k.operation = 'MULTIPLY'; k.inputs[1].default_value = 0.8
    t.links.new(a.outputs[0], b.inputs['Base Color']); t.links.new(q.outputs[0], k.inputs[0]); t.links.new(k.outputs[0], r.inputs[1]); t.links.new(r.outputs[0], b.inputs['Roughness']); t.links.new(q.outputs[1], b.inputs['Metallic']); return m


def stage(room, extra=None):
    """The room as Blender objects. extra: the page's own exhibits (points, triangles, colours, finish), which cast shadows but are not kept."""
    sc = bpy.context.scene
    for o in list(sc.collection.objects): bpy.data.objects.remove(o)
    solid = Geo()
    for piece, (x, y, z, yaw, *k), tint in room.puts:
        with solid.at(x, y, z, yaw, k): solid.join(piece, tint)
    solid.join(room.own); M = {k: material(k, k == 'glow', k == 'glass') for k in ('solid', 'glow', 'glass')}; out = {'solid': solid.arrays()}
    P, N, C, S, T = out['solid']; o = mesh('solid', P, T, C, S, N); o.data.materials.append(M['solid']); out['o_solid'] = o
    if room.glow.P: P, N, C, S, T = room.glow.arrays(); o = mesh('glow', P, T, C * S[:, 3:4]); o.data.materials.append(M['glow']); o.visible_diffuse = o.visible_shadow = o.visible_transmission = False
    if room.glass.P: P, N, C, S, T = room.glass.arrays(); o = mesh('glass', P, T, C); o.data.materials.append(M['glass']); o.visible_diffuse = o.visible_shadow = False
    if extra is not None and len(extra[0]): o = mesh('extra', extra[0], extra[1], extra[2], extra[3]); o.data.materials.append(M['solid']); out['o_extra'] = o
    out['flats'] = []
    for f in room.flats:
        p, n, t, old = finish(f['P'], f['F'], f['angle']); q = dict(f, P=p, N=n, T=t, uv=f['uv'][old], at=f['at'][old]); C = np.tile(f['c'], (len(p), 1)); S = np.tile(f['s'], (len(p), 1)); o = mesh('flat ' + f['name'], p, t, C, S, n)
        m = material('flat ' + f['name']); o.data.materials.append(m); q['o'] = o; out['flats'].append(q)
    W = bpy.data.worlds.new('w'); sc.world = W; W.use_nodes = True; W.node_tree.nodes['Background'].inputs[0].default_value = (*room.sky, 1); W.node_tree.nodes['Background'].inputs[1].default_value = 1
    for kind, p, to, power, c, size, spot, blend, size_y in room.lights:
        l = bpy.data.lights.new('l', kind); l.energy = power; l.color = c; o = bpy.data.objects.new('l', l); sc.collection.objects.link(o); a, b = Vector((p[0], -p[2], p[1])), Vector((to[0], -to[2], to[1])); o.location = a; o.rotation_euler = (b - a).to_track_quat('-Z', 'Y').to_euler(); o.visible_camera = o.visible_glossy = False
        if kind == 'AREA':
            l.size = size
            if size_y: l.shape = 'RECTANGLE'; l.size_y = size_y
        elif kind == 'SUN': l.angle = size
        else: l.shadow_soft_size = size
        if kind == 'SPOT': l.spot_size = spot; l.spot_blend = blend
    return out


def engine(samples, bounces=5):
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; use(sc); sc.cycles.samples = samples; sc.cycles.use_adaptive_sampling = False; sc.cycles.max_bounces = bounces; sc.cycles.diffuse_bounces = bounces; sc.cycles.glossy_bounces = 2; sc.cycles.sample_clamp_indirect = 6
    sc.cycles.caustics_reflective = sc.cycles.caustics_refractive = False; sc.view_settings.view_transform = 'Raw'


def _bake(objs, target):
    b = bpy.context.scene.render.bake; b.use_pass_direct = b.use_pass_indirect = True; b.use_pass_color = False; b.margin = 6; b.target = target
    for o in bpy.context.scene.objects: o.select_set(False)
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]; bpy.ops.object.bake(type='DIFFUSE', target=target, margin=6, use_clear=True)


def feel(P, N, samples, reach=None):
    """The light that falls on each point P from the side N faces, by a tiny sensor there."""
    n = len(P); N = N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-9); a = np.where(np.abs(N[:, 1:2]) > 0.9, [[1.0, 0, 0]], [[0, 1.0, 0]]); u = np.cross(a, N); u /= np.linalg.norm(u, axis=1, keepdims=True); v = np.cross(N, u); k = 0.0012
    Q = np.stack([P + u * k, P - u * k / 2 + v * k * 0.87, P - u * k / 2 - v * k * 0.87], 1).reshape(-1, 3); o = mesh('sensor', Q, np.arange(3 * n).reshape(-1, 3), np.full((3 * n, 3), 0.8), np.zeros((3 * n, 4)))
    o.data.materials.append(material('sensor')); o.visible_diffuse = o.visible_glossy = o.visible_shadow = o.visible_transmission = o.visible_camera = False
    at = o.data.color_attributes.new('light', 'FLOAT_COLOR', 'POINT'); o.data.color_attributes.active_color = at; bpy.context.scene.cycles.samples = samples; _bake([o], 'VERTEX_COLORS')
    L = np.empty(12 * n, np.float32); o.data.color_attributes['light'].data.foreach_get('color', L); bpy.data.objects.remove(o); return L.reshape(n, 3, 4)[:, :, :3].mean(1)


def corners(arr):
    """Where to measure the light for each corner of a solid: a little above it, and a little in from its edge."""
    P, N, C, S, T = arr; mid = P[T].mean(1); s = np.zeros_like(P); w = np.zeros(len(P))
    for k in range(3): np.add.at(s, T[:, k], mid); np.add.at(w, T[:, k], 1)
    d = s / np.maximum(w, 1)[:, None] - P; l = np.linalg.norm(d, axis=1, keepdims=True); return P + d * np.minimum(0.3, 0.03 / np.maximum(l, 1e-6)) + N * 0.006


def shelves(items, wide):
    """Pictures packed on shelves, the tallest first: [(x, y)] and the height used."""
    order = sorted(range(len(items)), key=lambda i: -items[i][1]); at, x, y, row = [None] * len(items), 2, 2, 0
    for i in order:
        w, h = items[i]
        if x + w + 2 > wide: x, y, row = 2, y + row + 4, 0
        at[i] = (x, y); x += w + 4; row = max(row, h)
    return at, y + row + 2


def lightmap(flats, dense, samples, wide=1024):
    """One picture of the light on all the plain surfaces; sets each one's `rect` in it, in parts of the picture."""
    size = [(max(8, min(wide - 4, round(f['size'][0] * dense * f['dense']))), max(8, round(f['size'][1] * dense * f['dense']))) for f in flats]; at, used = shelves(size, wide); high = 4 * math.ceil(used / 4)
    img = bpy.data.images.new('light', wide, high, float_buffer=True); img.colorspace_settings.name = 'Non-Color'
    for f, (w, h), (x, y) in zip(flats, size, at):
        f['rect'] = ((x + 0.5) / wide, (y + 0.5) / high, (w - 1) / wide, (h - 1) / high); o = f['o']; me = o.data; l = me.uv_layers.new(name='light'); vi = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', vi); uv = f['uv'][vi] * [f['rect'][2], f['rect'][3]] + [f['rect'][0], f['rect'][1]]; l.data.foreach_set('uv', uv.astype(np.float32).ravel()); me.uv_layers.active = l
        t = me.materials[0].node_tree; n = t.nodes.new('ShaderNodeTexImage'); n.image = img; t.nodes.active = n
    bpy.context.scene.cycles.samples = samples; _bake([f['o'] for f in flats], 'IMAGE_TEXTURES'); A = np.empty(wide * high * 4, np.float32); img.pixels.foreach_get(A); return A.reshape(high, wide, 4)     # row 0 is the bottom


def shoot(eye, yaw, pitch, fov, w, h, samples, path, sphere=False):
    """A picture from the page's point of view, kept as raw light in an .exr file; museum_pack.py develops it."""
    sc = bpy.context.scene; c = bpy.data.cameras.new('c'); o = bpy.data.objects.new('c', c); sc.collection.objects.link(o); sc.camera = o; cp = math.cos(pitch); d = Vector((math.sin(yaw) * cp, math.cos(yaw) * cp, math.sin(pitch))); o.location = (eye[0], -eye[2], eye[1]); o.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler(); c.clip_start = 0.05; c.clip_end = 600
    if sphere: c.type = 'PANO'; c.panorama_type = 'EQUIRECTANGULAR'
    else: c.sensor_fit = 'VERTICAL'; c.angle = math.radians(fov)
    sc.cycles.samples = samples; sc.cycles.use_denoising = True; sc.render.resolution_x, sc.render.resolution_y = w, h; sc.render.resolution_percentage = 100; sc.render.image_settings.file_format = 'OPEN_EXR'; sc.render.image_settings.color_depth = '16'; sc.render.filepath = path; bpy.ops.render.render(write_still=True); bpy.data.objects.remove(o)
    img = bpy.data.images.load(path); A = np.empty(img.size[0] * img.size[1] * 4, np.float32); img.pixels.foreach_get(A); A = A.reshape(img.size[1], img.size[0], 4)[::-1, :, :3].astype(np.float16); np.save(path[:-4] + '.npy', A); bpy.data.images.remove(img)
