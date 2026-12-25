"""Photographs a file from arena_photo.mjs the way three.js would draw it. See there. arena_photo.py a.bin a.png [b.bin b.png ...] width height"""
import bpy, json, math, os, struct, sys
import numpy as np
from mathutils import Matrix
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from graphics import use
*jobs, w, h = sys.argv[sys.argv.index('--') + 1:]; w, h = int(w), int(h); HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Z = np.array(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)), float)


def frac(x): return x - np.floor(x)
def hash2(x, y): x, y = frac(x * .1031), frac(y * .1030); d = x * (y + 33.33) + y * (x + 33.33); x, y = x + d, y + d; return frac((x + y) * x * 7.13)
def soft(x, y):
    i, j = np.floor(x), np.floor(y); f, g = x - i, y - j; f, g = f * f * (3 - 2 * f), g * g * (3 - 2 * g); m = lambda a, b, t: a + (b - a) * t
    return m(m(hash2(i, j), hash2(i + 1, j), f), m(hash2(i, j + 1), hash2(i + 1, j + 1), f), g)
def step(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def turf(c, x, y):                                                          # the same sums as turf() in assets/arena.mjs
    wide = np.hypot(np.abs(np.gradient(x, axis=1)) + np.abs(np.gradient(x, axis=0)), np.abs(np.gradient(y, axis=1)) + np.abs(np.gradient(y, axis=0))); near, mid = np.clip(1 - wide * 9, 0, 1), np.clip(1 - wide * 1.2, 0, 1); ex, ey = abs(x), abs(y); strip = (ex < 1.525) & (ey < 11.3)
    patchy, grain, fine = soft(x * .16, y * .16) * .6 + soft(x * .55, y * .55) * .4, soft(x * 4.7, y * 4.7), soft(x * 46, y * 17); mix = lambda c, v, t: c + (np.array(v) - c) * t[..., None]
    k = soft(x * 5, y * 5) * .7; cracks = step(.045, 0, abs(soft(x * 2.6 + k, y * 1.7 + k) - .5)) * step(1.35, .5, ex); feet = step(1, .2, np.hypot((ex - .55) * 1.5, (ey - 9.3) * .75)) * (.55 + .45 * grain); length = step(2.6, .4, abs(ey - 4.4)) * soft(x * 2.3, y * 2.3)
    p = c * (.86 + .16 * patchy + .1 * (grain - .5) * mid + .14 * (fine - .5) * near)[..., None] * (1 - .26 * cracks * mid)[..., None]; p = mix(p, (.36 * 1.2, .24 * 1.2, .13 * 1.2), .5 * feet + .12 * length)
    g = c * (.84 + .3 * patchy + .16 * (grain - .5) * mid + .42 * (fine - .5) * near)[..., None]; g[..., 0] *= 1 + .35 * (soft(x * .31 + 9, y * .31 + 9) - .5)
    worn = step(1, 0, np.hypot((x + .9) * .62, (y + 14.5) * .12)) + step(1, 0, np.hypot((x - .9) * .62, (y - 14.5) * .14)) + step(1.2, 0, ex - 1.5) * step(1.5, 0, ey - 11) * .5
    return np.where(strip[..., None], p, mix(g, (.33 * 1.2, .27 * 1.2, .12 * 1.2), np.clip(worn, 0, 1) * .42 * (.4 + .6 * grain)))


def sky(d):
    lin = lambda s: np.array([(v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4) for v in (int(s[i:i + 2], 16) / 255 for i in (1, 3, 5))]); stops = [(-.05, '#e08a5c'), (.06, '#b2577a'), (.17, '#4f3b86'), (.36, '#1a2357'), (1, '#070c22')]
    y = np.clip(d[..., 1], -.05, 1); c = np.stack([np.interp(y, [s[0] for s in stops], [lin(s[1])[k] for s in stops]) for k in range(3)], -1); west = .62 + .38 * np.maximum(d[..., 2], 0); c = c * (west + (1 - west) * np.clip(y * 3, 0, 1))[..., None]
    q = d[..., [0, 2]] / (np.maximum(d[..., 1:2], 0) + .12); n = soft(q[..., 0] * 1.1, q[..., 1] * 2.6) * .5 + soft(q[..., 0] * 2.7 + 4, q[..., 1] * 6.1 + 4) * .3 + soft(q[..., 0] * 6.3 + 9, q[..., 1] * 13 + 9) * .2; cloud = step(.5, .82, n) * step(.01, .1, d[..., 1]) * step(.75, .2, d[..., 1])
    t = step(.05, .4, d[..., 1])[..., None]; return c + (np.array((.62, .2, .22)) * (1 - t) + np.array((.09, .08, .2)) * t - c) * (cloud * .6)[..., None]


def aces(c):                                                                # three.js's ACESFilmicToneMapping, exposure 1.15
    a = np.array(((.59719, .35458, .04823), (.07600, .90834, .01566), (.02840, .13383, .83777))); b = np.array(((1.60475, -.53108, -.07367), (-.10208, 1.10813, -.00605), (-.00327, -.07276, 1.07602))); c = c * 1.15 / .6 @ a.T
    return np.clip((c * (c + .0245786) - .000090537) / (c * (.983729 * c + .4329510) + .238081) @ b.T, 0, 1)


def nodes(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); out = t.nodes.new('ShaderNodeOutputMaterial'); e = t.nodes.new('ShaderNodeEmission'); clear = t.nodes.new('ShaderNodeBsdfTransparent'); mix = t.nodes.new('ShaderNodeMixShader'); sw = t.nodes.new('ShaderNodeMix'); sw.data_type = 'RGBA'; sw.name = 'switch'; sw.inputs[0].default_value = 0
    t.links.new(clear.outputs[0], mix.inputs[1]); t.links.new(e.outputs[0], mix.inputs[2]); t.links.new(mix.outputs[0], out.inputs[0]); t.links.new(sw.outputs[2], e.inputs[0])
    geo, sep, com, cam, add = (t.nodes.new('ShaderNode' + k) for k in ('NewGeometry', 'SeparateXYZ', 'CombineColor', 'CameraData', 'Math')); t.links.new(geo.outputs['Position'], sep.inputs[0]); t.links.new(sep.outputs[0], com.inputs[0]); t.links.new(sep.outputs[1], com.inputs[1])
    div = t.nodes.new('ShaderNodeMath'); div.operation = 'DIVIDE'; div.inputs[1].default_value = 2000; t.links.new(cam.outputs['View Distance'], div.inputs[0]); t.links.new(div.outputs[0], add.inputs[0]); t.links.new(add.outputs[0], com.inputs[2]); t.links.new(com.outputs[0], sw.inputs[7])
    return m, t, mix, sw, add


def shoot(src, dst):
    raw = open(src, 'rb').read(); n = struct.unpack('<I', raw[:4])[0]; H = json.loads(raw[4:4 + n]); at = 4 + n
    def take(k, c):
        nonlocal at; a = np.frombuffer(raw, '<f4', k * c, at).reshape(k, c); at += k * c * 4; return a
    pos, col, cards, corner = take(H['n'], 3), take(H['n'], 5).copy(), take(H['cards'], 9), take(H['cards'] * 4, 3)
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
    def mesh(name, P, k, layers):
        me = bpy.data.meshes.new(name); me.vertices.add(len(P)); me.vertices.foreach_set('co', (P @ Z[:3, :3].T).astype('f').ravel()); me.loops.add(len(P)); me.loops.foreach_set('vertex_index', np.arange(len(P), dtype='i')); me.polygons.add(len(P) // k); me.polygons.foreach_set('loop_start', np.arange(0, len(P), k, dtype='i')); me.update(calc_edges=True)
        for key, C in layers.items(): me.color_attributes.new(key, 'FLOAT_COLOR', 'POINT').data.foreach_set('color', C.astype('f').ravel())
        o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o
    kind = col[:, 4] // 10; side = np.floor(col[:, 4] / 10); ident = col[:, 4] - 10 * side
    # one-sided faces seen from behind aren't drawn: they are dropped here, by the way their corners turn as the camera sees them
    tri = pos.reshape(-1, 3, 3); eye = np.array(H['cam'][12:15]); away = np.einsum('ij,ij->i', np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), eye - tri[:, 0]); s3 = side[::3]; keep = np.repeat((s3 == 1) | ((s3 == 0) & (away > 0)) | ((s3 == 2) & (away < 0)), 3); pos, col, ident = pos[keep], col[keep], ident[keep]
    o = mesh('all', pos, 3, dict(c=np.c_[col[:, :3], np.ones(len(col))], k=np.c_[col[:, 3], ident / 10, ident, ident * 0 + 1])); m, t, mix, sw, add = nodes('all'); a, b = t.nodes.new('ShaderNodeVertexColor'), t.nodes.new('ShaderNodeVertexColor'); a.layer_name, b.layer_name = 'c', 'k'; sp = t.nodes.new('ShaderNodeSeparateColor')
    t.links.new(a.outputs[0], sw.inputs[6]); t.links.new(b.outputs[0], sp.inputs[0]); t.links.new(sp.outputs[0], mix.inputs[0]); t.links.new(sp.outputs[2], add.inputs[1]); o.data.materials.append(m); mats = [m]
    if len(cards):
        rep = lambda x: np.repeat(np.c_[x, np.ones(len(x))], 4, 0); o = mesh('cards', corner, 4, dict(shirt=rep(cards[:, 2:5]), skin=rep(cards[:, 5:8]), rest=rep(cards[:, 8:9] * np.array([[.8, .86, 1]])))); uv = o.data.uv_layers.new(name='uv'); U = np.tile([[0, 0], [1, 0], [1, 1], [0, 1]], (len(cards), 1)); C = np.repeat(cards[:, :2], 4, 0); uv.data.foreach_set('uv', np.c_[(C[:, 0] + U[:, 0]) / 8, 1 - (C[:, 1] + 1 - U[:, 1]) / 6].astype('f').ravel())
        m, t, mix, sw, add = nodes('cards'); im = t.nodes.new('ShaderNodeTexImage'); im.image = bpy.data.images.load(os.path.join(HERE, 'assets', 'arena-crowd.webp')); im.image.colorspace_settings.name = 'Non-Color'; im.image.alpha_mode = 'CHANNEL_PACKED'; sp = t.nodes.new('ShaderNodeSeparateColor'); t.links.new(im.outputs[0], sp.inputs[0])
        def math_(op, x, y): k = t.nodes.new('ShaderNodeMath'); k.operation = op; [t.links.new(v, k.inputs[i]) if hasattr(v, 'links') else setattr(k.inputs[i], 'default_value', v) for i, v in enumerate((x, y))]; return k.outputs[0]
        def vec(op, x, y): k = t.nodes.new('ShaderNodeVectorMath'); k.operation = op; t.links.new(x, k.inputs[0]); t.links.new(y, k.inputs[3 if op == 'SCALE' else 1]); return k.outputs[0]
        layer = lambda n_: (lambda k: (setattr(k, 'layer_name', n_), k.outputs[0])[1])(t.nodes.new('ShaderNodeVertexColor')); r = math_('POWER', sp.outputs[0], 2.2); rest = math_('MAXIMUM', math_('SUBTRACT', math_('SUBTRACT', 1.0, sp.outputs[1]), sp.outputs[2]), 0.0)
        c = vec('SCALE', vec('ADD', vec('ADD', vec('SCALE', layer('shirt'), sp.outputs[1]), vec('SCALE', layer('skin'), sp.outputs[2])), vec('SCALE', layer('rest'), rest)), r); t.links.new(c, sw.inputs[6]); t.links.new(math_('GREATER_THAN', im.outputs[1], .42), mix.inputs[0]); add.inputs[1].default_value = 0; o.data.materials.append(m); mats.append(m)
    cd = bpy.data.cameras.new('c'); o = bpy.data.objects.new('c', cd); sc.collection.objects.link(o); sc.camera = o; cm = np.array(H['cam']).reshape(4, 4).T; o.matrix_world = Matrix((Z @ cm).tolist()); cd.sensor_fit = 'VERTICAL'; cd.angle = math.radians(H['fov']); cd.clip_end = 2000
    sc.world = bpy.data.worlds.new('w'); sc.render.engine = 'CYCLES'; use(sc); sc.cycles.use_denoising = False; sc.cycles.max_bounces = 0; sc.cycles.transparent_max_bounces = 24; sc.render.film_transparent = True; sc.render.resolution_x, sc.render.resolution_y = w, h; sc.view_settings.view_transform = 'Raw'; sc.render.image_settings.file_format = 'OPEN_EXR'; sc.render.image_settings.color_mode = 'RGBA'; sc.render.image_settings.color_depth = '32'; got = []
    for k, spp in ((0, 14), (1, 1)):
        for m in mats: m.node_tree.nodes['switch'].inputs[0].default_value = k
        if k: sc.cycles.pixel_filter_type = 'BOX'; sc.cycles.filter_width = .01
        else: sc.cycles.pixel_filter_type = 'BOX'; sc.cycles.filter_width = 1
        sc.cycles.samples = spp; p = dst + '.exr'; sc.render.filepath = p; bpy.ops.render.render(write_still=True); im = bpy.data.images.load(p, check_existing=False); im.colorspace_settings.name = 'Non-Color'; got.append(np.array(im.pixels[:], 'f').reshape(h, w, 4)[::-1].astype(float)); os.remove(p)
    C, G = got; tan = math.tan(math.radians(H['fov']) / 2); yy, xx = np.mgrid[1 - 1 / h:-1 + 1 / h:h * 1j, -1 + 1 / w:1 - 1 / w:w * 1j]; d = np.stack([xx * tan * w / h, yy * tan, -np.ones_like(xx)], -1); d /= np.linalg.norm(d, axis=-1, keepdims=True); d = d @ cm[:3, :3].T
    what = np.floor(G[..., 2] + 1e-6); dist = np.where(G[..., 3] > .5, (G[..., 2] - what) * 2000, 1e9); col_ = C[..., :3] / np.maximum(C[..., 3:], 1e-3); green = what == 2
    if green.any(): col_ = np.where(green[..., None], turf(col_, np.where(green, G[..., 0], 0), np.where(green, -G[..., 1], 0)), col_)
    final = np.where((what == 1)[..., None], np.clip(col_, 0, 1), aces(col_)); final = final * C[..., 3:] + sky(d) * (1 - C[..., 3:])
    inv = np.linalg.inv(cm)
    for x, z in H['towers']:
        p = inv @ np.array([x * .98, 68.8, z * .98, 1])
        if p[2] < -1: r = 29 / (-p[2] * tan) * h / 2; q = np.hypot((xx - p[0] / (-p[2] * tan * w / h)) * w / 2, (yy - p[1] / (-p[2] * tan)) * h / 2) / r; g = np.interp(q, [0, .18, .5, 1], [1, .42, .1, 0]) * .75 * (dist > -p[2] - 14); final += g[..., None] * np.array([.74, .81, 1])
    s = np.clip(final, 0, 1); s = np.where(s <= .0031308, s * 12.92, 1.055 * np.maximum(s, 1e-9) ** (1 / 2.4) - .055); im = bpy.data.images.new('o', w, h); im.colorspace_settings.name = 'Non-Color'; im.pixels.foreach_set(np.concatenate([s[::-1], np.ones((h, w, 1))], 2).astype('f').ravel()); im.filepath_raw = dst; im.file_format = 'PNG'; im.save(); print('wrote', dst)


for a, b in zip(jobs[::2], jobs[1::2]): shoot(a, b)
