"""What is outside the window of the Draft's clubhouse, once for each part of the season: assets/clubhouse/view-*.webp.

    python blender/run.py blender/clubhouse_view.py [draft] [winter spring summer night autumn]

A made-up ground, seen from the clubhouse balcony. The camera stands where the reader does, and the page hangs the picture 12 m behind the
window, 20 m wide, so that it moves as a view does when you walk about the room.
"""
import math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
import bpy, numpy as np
from mathutils import Matrix, Vector

args = sys.argv[sys.argv.index('--') + 1:]; TAU = 2 * math.pi; OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'clubhouse')
TIMES = [a for a in args if a in ('winter', 'spring', 'summer', 'night', 'autumn')] or ['winter', 'spring', 'summer', 'night', 'autumn']; DRAFT = 'draft' in args
G = -1.6; MID = (0.6, 64.0); R = 60.0                                         # the ground's height below the clubhouse floor, its middle, its boundary
lin = lambda c: tuple((v / 12.92 if v < 0.04 else ((v + 0.055) / 1.055) ** 2.4) for v in (rgb(c) if isinstance(c, str) else c))

LOOK = {  # sky from the skyline up, sun: (colour, power, from), haze: (colour, distance), grass: (light, dark), leaves
    'winter': dict(sky=[('#d9dde0', 0), ('#c3ccd4', 0.12), ('#94a4b5', 0.6)], cloud=0.75, sun=('#fff0dd', 1.0, (-5, -2, 2.2)), haze=('#ccd3d8', 420), grass=('#9aa58f', '#87967d'), leaves=None, light=0.8),
    'spring': dict(sky=[('#e8eee9', 0), ('#a9cfe6', 0.1), ('#4f8fc9', 0.6)], cloud=0.5, sun=('#fff3dc', 3.4, (-4, -4, 4.5)), haze=('#cfe0ea', 1300), grass=('#86b852', '#6da344'), leaves=['#8fbf55', '#a7cc66', '#f3c9d3', '#fbe6ea', '#7fb04b'], light=0.9),
    'summer': dict(sky=[('#dcebf2', 0), ('#7fb8e3', 0.1), ('#2468b4', 0.6)], cloud=0.38, sun=('#fff4dd', 4.6, (-3, -4, 6)), haze=('#bcd6e8', 1500), grass=('#6fa03f', '#578a33'), leaves=['#3f7030', '#4d8038', '#355f2c', '#5b8d3e', '#476f2f'], light=0.95),
    'night': dict(sky=[('#3a3558', 0), ('#1b2147', 0.12), ('#070a1c', 0.6)], cloud=0.15, sun=('#8fa4e8', 0.08, (3, -2, 4)), haze=('#2a2a4a', 900), grass=('#6fa03f', '#578a33'), leaves=['#24452a', '#2d5230', '#1f3c27'], light=0.6),
    'autumn': dict(sky=[('#ffcf8a', 0), ('#f2b184', 0.05), ('#a8a6bf', 0.16), ('#5f7fb8', 0.5)], cloud=0.42, sun=('#ffb265', 4.6, (-7, 2.5, 2.0)), haze=('#f0c08c', 950), grass=('#8ea648', '#74903a'), leaves=['#c9682a', '#d98a2e', '#a8481f', '#e0a83c', '#8a5a26', '#b9772b'], light=0.75)}


def paint(name, colour=None, rough=0.9, glow=0, image=None, thin=False):
    """A surface that fades into the haze with distance. colour None: the shape's own paint."""
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; N, L = t.nodes, t.links.new; b = N['Principled BSDF']; b.inputs['Roughness'].default_value = rough; b.inputs['Specular IOR Level'].default_value = 0.2
    if image: i = N.new('ShaderNodeTexImage'); i.image = image; L(i.outputs[0], b.inputs['Base Color'])
    elif colour: b.inputs['Base Color'].default_value = (*lin(colour), 1)
    else: a = N.new('ShaderNodeVertexColor'); a.layer_name = 'paint'; g = N.new('ShaderNodeGamma'); g.inputs[1].default_value = 2.2; L(a.outputs[0], g.inputs[0]); L(g.outputs[0], b.inputs['Base Color'])
    if glow: b.inputs['Emission Color'].default_value = (*lin(colour or '#ffffff'), 1); b.inputs['Emission Strength'].default_value = glow
    out = b.outputs[0]
    if thin: s = N.new('ShaderNodeBsdfTranslucent'); x = N.new('ShaderNodeMixShader'); x.inputs[0].default_value = 0.35; L(g.outputs[0], s.inputs[0]); L(out, x.inputs[1]); L(s.outputs[0], x.inputs[2]); out = x.outputs[0]
    c, far = LOOK[TIME]['haze']; d = N.new('ShaderNodeCameraData'); e = N.new('ShaderNodeMath'); e.operation = 'MULTIPLY'; e.inputs[1].default_value = -1 / far; p = N.new('ShaderNodeMath'); p.operation = 'EXPONENT'; q = N.new('ShaderNodeMath'); q.operation = 'SUBTRACT'; q.inputs[0].default_value = 1
    h = N.new('ShaderNodeEmission'); h.inputs[0].default_value = (*lin(c), 1); x = N.new('ShaderNodeMixShader'); L(d.outputs['View Distance'], e.inputs[0]); L(e.outputs[0], p.inputs[0]); L(p.outputs[0], q.inputs[1]); L(q.outputs[0], x.inputs[0]); L(out, x.inputs[1]); L(h.outputs[0], x.inputs[2]); L(x.outputs[0], N['Material Output'].inputs[0]); return m


def sky():
    w = bpy.data.worlds.new('sky'); sc.world = w; w.use_nodes = True; t = w.node_tree; N, L = t.nodes, t.links.new; k = LOOK[TIME]
    g = N.new('ShaderNodeTexCoord'); s = N.new('ShaderNodeSeparateXYZ'); r = N.new('ShaderNodeValToRGB'); L(g.outputs['Generated'], s.inputs[0]); L(s.outputs[2], r.inputs[0]); e = r.color_ramp.elements
    while len(e) < len(k['sky']): e.new(0.5)
    for x, (c, at) in zip(e, k['sky']): x.position = at; x.color = (*lin(c), 1)
    # clouds: noise on a flat layer high above, so that they crowd towards the skyline
    d = N.new('ShaderNodeMath'); d.operation = 'MAXIMUM'; d.inputs[1].default_value = 0.02; L(s.outputs[2], d.inputs[0]); add = N.new('ShaderNodeMath'); add.inputs[1].default_value = 0.12; L(d.outputs[0], add.inputs[0]); v = N.new('ShaderNodeVectorMath'); v.operation = 'DIVIDE'; L(g.outputs['Generated'], v.inputs[0]); c3 = N.new('ShaderNodeCombineXYZ'); [L(add.outputs[0], c3.inputs[i]) for i in range(3)]; L(c3.outputs[0], v.inputs[1])
    n = N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 1.35; n.inputs['Detail'].default_value = 9; n.inputs['Roughness'].default_value = 0.56; L(v.outputs[0], n.inputs['Vector']); m = N.new('ShaderNodeMapRange'); lo = 0.68 - 0.34 * k['cloud']; m.inputs[1].default_value = lo; m.inputs[2].default_value = lo + 0.2; L(n.outputs[0], m.inputs[0])
    top = {'winter': '#e6e8ea', 'spring': '#ffffff', 'summer': '#ffffff', 'night': '#3b3a63', 'autumn': '#ffd3a6'}[TIME]; x = N.new('ShaderNodeMix'); x.data_type = 'RGBA'; fade = N.new('ShaderNodeMath'); fade.operation = 'MULTIPLY'; fade.inputs[1].default_value = 0.85; L(m.outputs[0], fade.inputs[0]); L(fade.outputs[0], x.inputs['Factor']); L(r.outputs[0], x.inputs['A']); x.inputs['B'].default_value = (*lin(top), 1); L(x.outputs['Result'], N['Background'].inputs[0]); N['Background'].inputs[1].default_value = k['light']


def field():
    n = 2048; y, x = np.mgrid[0:n, 0:n] / n * 160 - 80; a, b = (np.array(lin(c)) for c in LOOK[TIME]['grass']); r = np.hypot(x, y); rng = np.random.default_rng(2)
    turn = 0.5; along = x * math.cos(turn) + y * math.sin(turn); stripe = 0.5 + 0.5 * np.tanh(6 * np.sin(TAU * along / 11)); stripe = np.where(r < R, stripe, 0.35)
    c = a * stripe[..., None] + b * (1 - stripe[..., None]); c = c * (0.9 + 0.2 * rng.random((n, n, 1))); blot = np.kron(rng.random((64, 64)), np.ones((32, 32)))
    for _ in range(3): blot = (blot + np.roll(blot, 11, 0) + np.roll(blot, 11, 1) + np.roll(blot, -11, 0) + np.roll(blot, -11, 1)) / 5
    c *= (0.86 + 0.28 * blot)[..., None]
    px, py = x * math.cos(0.45) + y * math.sin(0.45), -x * math.sin(0.45) + y * math.cos(0.45); square = (abs(px) < 11) & (abs(py) < 11); c[square] = c[square] * np.array([1.1, 1.06, 0.95]); strip = (abs(px) < 1.5) & (abs(py) < 11); c[strip] = np.array(lin('#c9b083')) * (0.9 + 0.2 * rng.random((strip.sum(), 1)))
    if TIME == 'winter': c = c * 0.75 + np.array(lin('#e4e9ea')) * 0.25 * (0.6 + 0.8 * blot[..., None])
    im = bpy.data.images.new('grass', n, n, float_buffer=True); im.colorspace_settings.name = 'Linear Rec.709'; im.pixels.foreach_set(np.dstack([c, np.ones((n, n))]).astype(np.float32).ravel()); im.update()
    me = bpy.data.meshes.new('field'); me.from_pydata([(-80, -80, 0), (80, -80, 0), (80, 80, 0), (-80, 80, 0)], [], [(0, 1, 2, 3)]); uv = me.uv_layers.new().data
    for l, q in zip(uv, ((0, 0), (1, 0), (1, 1), (0, 1))): l.uv = q
    o = bpy.data.objects.new('field', me); sc.collection.objects.link(o); o.location = (*MID, G); wear(o, paint('grass', image=im))
    far = bpy.data.meshes.new('far'); far.from_pydata([(-900, -100, 0), (900, -100, 0), (900, 1500, 0), (-900, 1500, 0)], [], [(0, 1, 2, 3)]); o = bpy.data.objects.new('far', far); sc.collection.objects.link(o); o.location = (0, 0, G - 0.05); wear(o, paint('meadow', [v * 0.8 for v in rgb(LOOK[TIME]['grass'][1])]))
    ring = [(MID[0] + R * math.cos(a), MID[1] + R * math.sin(a), G + 0.12) for a in (TAU * i / 90 for i in range(91))]; wear(tube(ring, 0.14, n=6), paint('rope', '#f4f4f0')); wall = [(MID[0] + (R + 5) * math.cos(a), MID[1] + (R + 5) * math.sin(a)) for a in (TAU * i / 200 for i in range(200))]; white = paint('fence', '#eceae2')
    posts = []
    for i, (x, y) in enumerate(wall):
        if y < 20: continue
        a = TAU * i / 200; posts.append(place(box(0.12, 0.12, 1.1), (x, y, G), (0, 0, a)))
        for z in (0.35, 0.85): posts.append(place(box(0.05, TAU * (R + 5) / 200 * 1.02, 0.14), (x, y, G + z), (0, 0, a + math.pi / 200)))
    wear(joined('fence', posts), white)


def hills():
    rng = random.Random(8)
    for k, (d, h, c) in enumerate(((420, 26, 0.72), (640, 46, 0.6), (900, 74, 0.5))):
        ph = [rng.random() * 7 for _ in range(4)]; base = rgb(LOOK[TIME]['grass'][1]); rows = [[], []]
        for i in range(81): x = lerp(-700, 700, i / 80); z = h * (0.55 + 0.25 * math.sin(x / 130 + ph[0]) + 0.13 * math.sin(x / 57 + ph[1]) + 0.05 * math.sin(x / 21 + ph[2])); rows[0].append(((x, d, G), shade(base, c))); rows[1].append(((x, d + 60, G + z), shade(base, c)))
        wear(loft('hill', rows, 180, around=False), paint('hill'))


# ---------- trees: a trunk that forks, and a few thousand leaves on the outside of round clumps ----------
def tree(seed, tall=10, leaves=None, count=9000):
    rng = random.Random(seed); bits, tips = [], []; bark = rgb('#5b4a3c')
    def limb(p, d, long, r, deep):
        pts = [Vector(p)]; v = Vector(d).normalized()
        for _ in range(4): v = (v + Vector((rng.gauss(0, 0.13), rng.gauss(0, 0.13), rng.gauss(0.03, 0.08)))).normalized(); pts.append(pts[-1] + v * long / 4)
        bits.append(tube(pts, lambda t: r * (1 - 0.45 * t), bark, 6 if deep < 2 else 4, (False, True)))
        if deep >= (3 if leaves else 5): tips.append(pts[-1]); return
        if deep >= 2: tips.append(pts[2])
        for i in range(rng.choice((2, 3, 3)) if deep else 4): a = rng.random() * TAU; out = Vector((math.cos(a), math.sin(a), 0)); limb(pts[-1 if i < 2 else 3], v * 0.9 + out * rng.uniform(0.45, 0.95), long * rng.uniform(0.62, 0.8), r * 0.52, deep + 1)
    limb((0, 0, 0), (0, 0, 1), tall * 0.3, tall * 0.026, 0); wood = joined('wood', bits); 
    if not leaves: return wood, None
    n = count; tips = [t for t in tips if t.z > tall * 0.25]; v, f, c = [], [], []
    for i in range(n):
        t = tips[i % len(tips)]; d = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0.15, 0.8))).normalized(); q = t + d * tall * 0.115 * rng.uniform(0.6, 1.1); a = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, 1))).normalized(); b = a.cross(d + a * 0.1).normalized(); s = tall * rng.uniform(0.014, 0.026); k = len(v); v += [q - a * s, q + b * s * 0.7, q + a * s, q - b * s * 0.7]; f.append((k, k + 1, k + 2, k + 3)); c += [shade(rgb(rng.choice(leaves)), rng.uniform(0.75, 1.15) * (0.5 + 0.5 * clamp(d.z + 0.5)))] * 4
    me = bpy.data.meshes.new('leaves'); me.from_pydata([tuple(x) for x in v], [], f); p = me.attributes.new('paint', 'FLOAT_COLOR', 'POINT').data
    for x, y in zip(p, c): x.color = (*y, 1)
    o = bpy.data.objects.new('leaves', me); sc.collection.objects.link(o); return wood, o


def wood_and_leaves():
    rng = random.Random(4); l = LOOK[TIME]['leaves']; bark, leaf = paint('bark', rough=1), paint('leaf', thin=True) if l else None; kinds = []
    for i in range(5):
        some = l and ([l[2], l[3], l[3]] if TIME == 'spring' and i in (1, 3) else [l[i % len(l)], l[(i + 1) % len(l)]]); w, f = tree(20 + i, 10, some); wear(w, bark); f and wear(f, leaf); kinds.append((w, f)); w.location = (0, -400, 0)
        if f: f.location = (0, -400, 0)
    spots = [(rng.uniform(-150, 150), rng.uniform(138, 190), rng.uniform(1.0, 1.9)) for _ in range(80)] + [(x, 131 + 4 * math.sin(x), rng.uniform(0.8, 1.2)) for x in (-58, -47, -36, -9, 25, 38, 51, 64)] + [(s * (R + rng.uniform(9, 26)), rng.uniform(30, 125), rng.uniform(0.8, 1.4)) for s in (-1, 1) for _ in range(14)]
    for x, y, s in spots:
        a = rng.random() * TAU
        for o in kinds[rng.randrange(5)]:
            if o: q = bpy.data.objects.new('t', o.data); sc.collection.objects.link(q); q.location = (x, y, G); q.rotation_euler = (0, 0, a); q.scale = (s, s, s * rng.uniform(0.9, 1.1))
    if TIME == 'autumn':                                                    # fallen leaves inside the fence
        v, f, c = [], [], []
        for _ in range(9000): a = rng.uniform(0.15, math.pi - 0.15); r = R + 6 - abs(rng.gauss(0, 11)); x, y = MID[0] + r * math.cos(a), MID[1] + r * math.sin(a); s = 0.13; t = rng.random() * 3; k = len(v); v += [(x + s * math.cos(t + i * math.pi / 2), y + s * math.sin(t + i * math.pi / 2), G + 0.05) for i in range(4)]; f.append((k, k + 1, k + 2, k + 3)); c += [rgb(rng.choice(l))] * 4
        me = bpy.data.meshes.new('fallen'); me.from_pydata(v, [], f); p = me.attributes.new('paint', 'FLOAT_COLOR', 'POINT').data
        for x, y in zip(p, c): x.color = (*y, 1)
        o = bpy.data.objects.new('fallen', me); sc.collection.objects.link(o); wear(o, paint('fallen'))


# ---------- the pavilion opposite, the score box, the screens, the lights ----------
def buildings():
    wall, roof, dark, trim = rgb('#efe9da'), rgb('#7a3a2c'), rgb('#2c3236'), rgb('#3c6b52'); X, Y = -8, 133; B = []
    B += [box(30, 9, 4.2, (0, 0, 0), wall), box(12, 9.6, 7.4, (0, 0, 0), wall), box(31, 3.4, 0.5, (0, -5.6, 0), rgb('#b9ab92')), box(31, 3.6, 0.22, (0, -5.6, 3.5), roof)]
    for x in np.linspace(-15, 15, 13): B.append(box(0.24, 0.24, 3.1, (x, -7.1, 0.5), rgb('#ffffff')))
    B.append(box(31, 0.1, 0.12, (0, -7.1, 1.4), rgb('#ffffff')))
    def gable(w, d, z, h, over=0.7): return loft('roof', [[((sx * (w / 2 + over), -d / 2 - over, z), roof), ((sx * (w / 2 + over) * (0.86 if w > d else 1), 0, z + h), roof), ((sx * (w / 2 + over), d / 2 + over, z), roof)] for sx in (-1, 1)], 20)
    B += [gable(30, 9, 4.2, 2.6), place(gable(9.6, 12, 0, 3.2), (0, 0, 7.4), (0, 0, math.pi / 2)), box(1.7, 1.7, 2.0, (0, 0, 10.2), wall), loft('spire', [[((sx * 1.15, sy * 1.15, 12.2), trim) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [((sx * 0.03, sy * 0.03, 14.4), trim) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]], 20)]
    for x in (-13, -10.5, -8, 8, 10.5, 13): B.append(box(1.3, 0.1, 1.7, (x, -4.52, 1.3), dark))
    for x in (-3.6, 0, 3.6): B += [box(1.7, 0.1, 1.7, (x, -4.84, 5.0), dark), box(1.7, 0.1, 2.0, (x, -4.84, 0.9), dark)]
    B.append(place(turned('clock', [(0.62, 0, rgb('#ffffff')), (0.62, 0.1, rgb('#ffffff'))], 24), (0, -0.86, 11.3), (math.pi / 2, 0, 0))); B += [place(box(0.07, 0.04, 0.42, (0, 0, 0), dark), (0, -0.99, 11.3)), place(box(0.07, 0.04, 0.32, (0, 0, 0), dark), (0, -0.99, 11.3), (0, 1.9, 0))]
    wear(place(joined('pavilion', B), (X, Y, G)), paint('walls'))
    if TIME == 'night': wear(joined('lit', [place(box(w, 0.06, h, (x, -4.9 if abs(x) < 6 else -4.6, z)), (X, Y, G)) for x, z, w, h in [(x, 1.35, 1.15, 1.55) for x in (-13, -10.5, -8, 8, 10.5, 13)] + [(x, 5.05, 1.5, 1.5) for x in (-3.6, 0, 3.6)]]), paint('window', '#ffcf7a', glow=5))
    S = [box(8.5, 1.2, 5, (0, 0, 1.2), rgb('#1d2426')), box(9.2, 2, 0.4, (0, 0, 6.2), roof), box(8.7, 1, 1.2, (0, 0, 0), wall)]; r = random.Random(1)
    for row in range(3):
        for i in range(7):
            if row == 0 and i in (2, 4): continue
            S.append(box(0.62, 0.06, 0.95, (-3.3 + 1.1 * i, -0.64, 4.9 - 1.5 * row), rgb('#f2efe2')))
    wear(place(joined('score', S), (24, 131, G), (0, 0, -0.18)), paint('board', glow=0.0))
    for a, d in ((0.45 + math.pi / 2, 1), (0.45 - math.pi / 2, 1)): wear(place(joined('screen', [box(8, 0.2, 5, (0, 0, 0.7), WHITE), *[box(0.2, 1.4, 0.7, (x, 0, 0), dark) for x in (-3.4, 3.4)]]), (MID[0] + (R + 2.6) * math.cos(a), MID[1] + (R + 2.6) * math.sin(a), G), (0, 0, a + math.pi / 2)), paint('screen', '#f7f7f2'))
    # low banks of seats either side of the pavilion, with people when there is a match on
    rng = random.Random(3); seats, people = [], []
    for s in (-1, 1):
        for row in range(6):
            r = R + 8 + row * 1.0; run = [a for a in np.arange(0.20, 1.02, 1 / r) if True]
            seats.append(loft('step', [[((MID[0] + s * q * math.sin(a), MID[1] + q * math.cos(a), G + z), rgb('#9a9d9f')) for q, z in ((r, 0), (r, 0.45 * (row + 1)), (r + 1, 0.45 * (row + 1)), (r + 1, 0))] for a in np.linspace(0.18, 1.04, 30)], 30))
            if TIME in ('spring', 'summer', 'night'):
                for a in np.arange(0.2, 1.02, 0.62 / r):
                    if rng.random() < {'spring': 0.45, 'summer': 0.8, 'night': 0.95}[TIME]:
                        a += rng.uniform(-0.001, 0.001); c = rgb(rng.choice(['#e8602c'] * 5 + ['#f2efe6', '#d9b13b', '#3a6ea5', '#aa3344', '#2f3b4c', '#f2efe6', '#7fae5a'])); p = (MID[0] + s * (r + 0.5) * math.sin(a), MID[1] + (r + 0.5) * math.cos(a), G + 0.45 * (row + 1)); people += [box(0.42, 0.3, 0.75, p, c), place(box(0.22, 0.22, 0.26, c=rgb(rng.choice(['#b07a52', '#c99468', '#8a5a3a', '#e0b48c', '#6d4530']))), (p[0], p[1], p[2] + 0.78))]
    wear(joined('seats', seats), paint('seats')); people and wear(joined('people', people), paint('people'))
    flags = []
    for i in range(5): x = -30 + 11 * i; flags += [tube([(x, 141, G), (x, 141, G + 15)], 0.07, WHITE, 5), loft('flag', [[((x + 0.1 + u * 3.2, 141 + 0.25 * math.sin(u * 6 + i), G + z + 0.2 * math.sin(u * 5 + i)), rgb('#e8602c') if i % 2 == 0 else rgb('#f4efe2')) for u in np.linspace(0, 1, 9)] for z in (13.1, 14.8)], 180, around=False)]
    if TIME != 'winter': wear(joined('flags', flags), paint('flags'))
    if TIME == 'night':
        steel = paint('steel', '#7c8290'); lamps = paint('lamps', '#fff6e2', glow=70)
        for x, y in ((-40, 128), (42, 128), (-66, 60), (67, 60)):
            wear(tube([(x, y, G), (x, y, G + 33)], lambda t: 0.6 - 0.3 * t, n=8), steel); aim = math.atan2(MID[1] - y, MID[0] - x); wear(place(joined('rack', [box(0.4, 9, 6, (0, 0, 0))]), (x, y, G + 32), (0, 0.25, aim)), steel); wear(joined('bulbs', [place(turned('b', [(0.52, 0), (0.52, 0.1)], 12), (x, y, G + 32)) for _ in range(1)] + [place(place(turned('b', [(0.55, 0), (0.55, 0.08)], 12), (0.26, -3.7 + 1.48 * i, 0.8 + 1.45 * k), (0, math.pi / 2, 0)), (x, y, G + 32), (0, 0.25, aim)) for i in range(6) for k in range(4)]), lamps)
            l = bpy.data.lights.new('f', 'SPOT'); l.energy = 260000; l.spot_size = 1.5; l.spot_blend = 0.6; l.shadow_soft_size = 3; l.color = (1, 0.97, 0.9); o = bpy.data.objects.new('f', l); sc.collection.objects.link(o); o.location = (x, y, G + 34); o.rotation_euler = (Vector((*MID, G)) - Vector(o.location)).to_track_quat('-Z', 'Y').to_euler()


# ---------- a match, or the covers ----------
def player(at, face, kit, pose='stand', bat=False):
    skin = rgb(random.choice(['#b07a52', '#c99468', '#8a5a3a', '#e0b48c'])); k = rgb(kit); dark = rgb('#1c2850') if kit == '#e8602c' else rgb('#22252b'); low = {'stand': 0, 'crouch': 0.28, 'bowl': 0.02}[pose]; hip = 0.92 - low; fwd = -0.1 - 0.9 * low; B = []
    for s in (-1, 1): st = 0.14 + 0.5 * low; run = s * (0.3 if pose == 'bowl' else 0); B += [tube([(s * st, run, 0.05), (s * (st + 0.05 * low), run * 0.5 - 0.35 * low, hip * 0.52), (s * 0.09, 0, hip)], lambda t: 0.075 + 0.025 * t, dark, 7), box(0.1, 0.27, 0.08, (s * st, run - 0.05, 0), WHITE)]
    chest = (0, fwd * 0.6, hip + 0.5); B.append(tube([(0, 0, hip - 0.04), (0, fwd * 0.35, hip + 0.28), chest], lambda t: 0.15 + 0.04 * t, k, 9))
    hands = {'stand': [(0.3, -0.16, hip + 0.1), (-0.3, -0.16, hip + 0.1)], 'crouch': [(0.16, -0.5, hip + 0.06), (-0.16, -0.5, hip + 0.06)], 'bowl': [(0.25, -0.5, 1.75), (-0.25, 0.1, 2.05)]}[pose]
    if bat: hands = [(0.1, -0.35, 0.86), (0.02, -0.33, 0.95)]; B.append(place(box(0.11, 0.05, 0.8, c=rgb('#e2c48f')), (0.1, -0.36, 0.1), (0.25, 0.1, 0))); B += [box(0.17, 0.12, 0.55, (s * 0.14, -0.12, 0.1), WHITE) for s in (-1, 1)]
    for s, h in zip((1, -1), hands): sh = (s * 0.2, chest[1], chest[2] - 0.02); el = tuple(lerp(a, b, 0.5) + (0.07 * s if i == 0 else 0) for i, (a, b) in enumerate(zip(sh, h))); B += [tube([sh, el], 0.065, k, 7), tube([el, h], 0.045, skin, 6)]
    hd = (0, chest[1] - 0.04, chest[2] + 0.26); ball = turned('head', [(0.03, -0.13), (0.09, -0.09), (0.115, 0), (0.09, 0.09), (0.02, 0.125)], 10); B += [place(ball, hd), place(turned('cap', [(0.125, 0), (0.12, 0.08), (0.05, 0.145)], 10), hd), box(0.17, 0.12, 0.03, (hd[0], hd[1] - 0.14, hd[2] + 0.01), k)]
    for o, c in ((B[-3], skin), (B[-2], k)):
        for v in o.data.attributes['paint'].data: v.color = (*c, 1)
    return place(joined('man', B), (*at, G), (0, 0, face), 1.05)


def match():
    random.seed(5); c, s = math.cos(0.45), math.sin(0.45); on = lambda px, py: (MID[0] + px * c - py * s, MID[1] + px * s + py * c); men = []
    if TIME in ('spring', 'summer', 'night'):
        home, away = '#e8602c', '#2f6fb5'; look = lambda p, q: math.atan2(q[1] - p[1], q[0] - p[0]) + math.pi / 2; strike, other = on(0.5, -9.2), on(-0.9, 9.6)
        men.append(player(strike, look(strike, other), away, bat=True)); men.append(player(other, look(other, strike), away, bat=True)); b = on(-0.3, 7.4); men.append(player(b, look(b, strike), home, 'bowl')); k = on(0.2, -21); men.append(player(k, look(k, strike), home, 'crouch')); u = on(0, 14); men.append(player(u, look(u, strike), '#d8d2c0'))
        for px, py, p in ((3, -22, 'crouch'), (-24, -8, 'crouch'), (22, 4, 'crouch'), (-20, 16, 'crouch'), (19, 21, 'stand'), (44, -26, 'stand'), (-47, -18, 'stand'), (38, 36, 'stand'), (-30, 44, 'stand')): q = on(px, py); men.append(player(q, look(q, strike), home, p))
        for py in (-10.06, 10.06):
            for x in (-0.11, 0, 0.11): men.append(tube([(*on(x, py), G), (*on(x, py), G + 0.72)], 0.025, rgb('#f0d9a0'), 6))
        wear(joined('match', men), paint('match'))
    else:                                                                   # the covers over the pitch, the roller, a mower's shed door shut
        cover = [box(4.2, 24, 0.12, (0, 0, 0), rgb('#4d7fa3')), *[box(4.3, 0.2, 0.2, (0, y, 0.1), rgb('#d9dcdf')) for y in np.linspace(-11, 11, 7)]] if TIME == 'winter' else []
        roll = [place(turned('roll', [(0.55, -0.8), (0.55, 0.8)], 24), (0, 0, 0.55), (0, math.pi / 2, 0)), tube([(-0.85, 0, 0.55), (-0.85, -1.6, 1.1), (0.85, -1.6, 1.1), (0.85, 0, 0.55)], 0.05, n=6)]
        for o in roll:
            for v in o.data.attributes['paint'].data: v.color = (*rgb('#6a7278'), 1)
        at = on(7, -6); wear(place(joined('roll', roll), (*at, G), (0, 0, 0.8), 1.3), paint('iron'))
        if cover: at = on(0, 0); wear(place(joined('covers', cover), (*at, G), (0, 0, 0.45)), paint('covers', rough=0.5))


for TIME in TIMES:
    sc = begin(12 if DRAFT else 9); random.seed(1); k = LOOK[TIME]; sky(); field(); hills(); wood_and_leaves(); buildings(); match()
    c, power, at = k['sun']; l = bpy.data.lights.new('sun', 'SUN'); l.energy = power; l.color = lin(c); l.angle = 0.01 if TIME != 'winter' else 0.3; o = bpy.data.objects.new('sun', l); sc.collection.objects.link(o); o.rotation_euler = (-Vector(at)).to_track_quat('-Z', 'Y').to_euler()
    for x in bpy.data.materials: x.cycles.emission_sampling = 'NONE'
    v = sc.view_settings; v.view_transform = 'AgX'; v.look = 'AgX - Medium High Contrast'; v.exposure = {'winter': 0.35, 'night': 0.1}.get(TIME, 0.2)
    p = os.path.join(OUT, f'view-{TIME}'); sc.render.image_settings.file_format = 'WEBP'; sc.render.image_settings.quality = 74; sc.render.filter_size = 1.2
    w, h = (800, 450) if DRAFT else (1600, 900); snap(p + '.webp', (0.6, -3.05, 1.4), (0.6, 50, 1.4), 36 * 18.3 / 20, w, h, 16 if DRAFT else 72, 4); print(TIME, os.path.getsize(p + '.webp') // 1024, 'KB')
