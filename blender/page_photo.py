"""Photographs a scene written by page_photo.mjs: draws its canvases with Pillow, then runs itself inside Blender (through run.py)."""
import json, math, os, sys

if 'bpy' not in sys.modules and '--' not in sys.argv:                       # outside Blender: the writing first
    import subprocess
    from PIL import Image, ImageColor, ImageDraw, ImageFont
    src, out = sys.argv[1:3]; d = json.load(open(src, encoding='utf-8')); FONT = 'C:/Windows/Fonts/' if os.name == 'nt' else ''

    def face(font):
        size = float(font.split('px')[0].split()[-1]); heavy = font.split()[0] in ('600', '700', 'bold'); slope = 'italic' in font; sans = 'sans' in font.lower(); hand = 'cursive' in font
        name = ('segoesc.ttf' if hand else ('arialbd.ttf' if heavy else 'arial.ttf') if sans else ('georgiaz.ttf' if slope else 'georgiab.ttf') if heavy else ('georgiai.ttf' if slope else 'georgia.ttf'))
        try: return ImageFont.truetype(FONT + name, size)
        except OSError: return ImageFont.load_default(size)

    def colour(c, alpha):
        if isinstance(c, dict): c = c['stops'][0][1] if c.get('stops') else '#000'
        if c.startswith('rgba('): v = [float(x) for x in c[5:-1].split(',')]; return (*(round(x) for x in v[:3]), round(255 * v[3] * alpha))
        r = ImageColor.getcolor(c, 'RGBA') if not c.startswith('rgb') or ',' in c else (0, 0, 0, 255); return (*r[:3], round(r[3] * alpha))
    for n, p in enumerate(d['pics']):
        if p.get('file'): p['png'] = p['file']; continue
        im = Image.new('RGBA', (p['width'], p['height'])); at = [(1, 0, 0, 1, 0, 0)]; path = []; pen = None
        def go(x, y): a, b, c, e, f, g = at[-1]; return (a * x + c * y + f, b * x + e * y + g)
        for f, a, s in p['ops']:
            layer = None
            def paint(draw):
                global im
                if s['globalAlpha'] < 1 or 'rgba' in str(s['fillStyle']) + str(s['strokeStyle']): l = Image.new('RGBA', im.size); draw(ImageDraw.Draw(l)); im = Image.alpha_composite(im, l)
                else: draw(ImageDraw.Draw(im))
            if f == 'save': at.append(at[-1])
            elif f == 'restore': at.pop()
            elif f in ('translate', 'rotate', 'scale'):
                A, B, C, E, X, Y = at[-1]; m = (1, 0, 0, 1, *a) if f == 'translate' else (math.cos(a[0]), math.sin(a[0]), -math.sin(a[0]), math.cos(a[0]), 0, 0) if f == 'rotate' else (a[0], 0, 0, a[-1], 0, 0)
                at[-1] = (A * m[0] + C * m[1], B * m[0] + E * m[1], A * m[2] + C * m[3], B * m[2] + E * m[3], A * m[4] + C * m[5] + X, B * m[4] + E * m[5] + Y)
            elif f in ('fillRect', 'strokeRect'):
                x, y, w, h = a; q = [go(x, y), go(x + w, y), go(x + w, y + h), go(x, y + h)]
                paint((lambda t: t.polygon(q, fill=colour(s['fillStyle'], s['globalAlpha']))) if f == 'fillRect' else (lambda t: t.line(q + q[:2], fill=colour(s['strokeStyle'], s['globalAlpha']), width=round(s['lineWidth']))))
            elif f == 'beginPath': path = []
            elif f == 'moveTo': path.append([go(*a)])
            elif f == 'lineTo': (path[-1] if path else path.append([]) or path[-1]).append(go(*a))
            elif f in ('quadraticCurveTo', 'bezierCurveTo'):
                p0 = path[-1][-1]; ctl = [go(*a[i:i + 2]) for i in range(0, len(a), 2)]
                for i in range(1, 13):
                    t = i / 12; q = [p0, *ctl]
                    while len(q) > 1: q = [((1 - t) * u[0] + t * v[0], (1 - t) * u[1] + t * v[1]) for u, v in zip(q, q[1:])]
                    path[-1].append(q[0])
            elif f in ('arc', 'ellipse'):
                x, y, rx = a[:3]; ry, t0, t1 = (rx, a[3], a[4]) if f == 'arc' else (a[3], a[5], a[6]); path.append([go(x + rx * math.cos(t0 + (t1 - t0) * i / 40), y + ry * math.sin(t0 + (t1 - t0) * i / 40)) for i in range(41)])
            elif f in ('rect', 'roundRect'): x, y, w, h = a[:4]; path.append([go(x, y), go(x + w, y), go(x + w, y + h), go(x, y + h), go(x, y)])
            elif f == 'closePath' and path: path[-1].append(path[-1][0])
            elif f == 'fill': paint(lambda t: [t.polygon(q, fill=colour(s['fillStyle'], s['globalAlpha'])) for q in path if len(q) > 2])
            elif f == 'stroke': paint(lambda t: [t.line(q, fill=colour(s['strokeStyle'], s['globalAlpha']), width=max(1, round(s['lineWidth'])), joint='curve') for q in path if len(q) > 1])
            elif f == 'fillText':
                k = {'center': 'm', 'left': 'l', 'right': 'r', 'start': 'l', 'end': 'r'}[s['textAlign']] + {'middle': 'm', 'alphabetic': 's', 'top': 'a', 'bottom': 'd'}.get(s['textBaseline'], 's'); A, B, C, E, X, Y = at[-1]; fnt = face(s['font'])
                if abs(B) < 1e-6 and abs(A - 1) < 1e-6: paint(lambda t: t.text(go(a[1], a[2]), str(a[0]), font=fnt, fill=colour(s['fillStyle'], s['globalAlpha']), anchor=k))
                else:
                    l = Image.new('RGBA', im.size); ImageDraw.Draw(l).text((im.width / 2, im.height / 2), str(a[0]), font=fnt, fill=colour(s['fillStyle'], s['globalAlpha']), anchor=k); x, y = go(a[1], a[2]); det = A * E - B * C
                    ia, ib, ic, ie = E / det, -C / det, -B / det, A / det; im = Image.alpha_composite(im, l.transform(im.size, Image.AFFINE, (ia, ib, im.width / 2 - ia * x - ib * y, ic, ie, im.height / 2 - ic * x - ie * y), Image.BICUBIC))
        p['png'] = f'{src}.{n}.png'; im.save(p['png']); p.pop('ops')
    json.dump(d, open(src, 'w', encoding='utf-8'))
    here = os.path.dirname(os.path.abspath(__file__)); r = subprocess.run([sys.executable, os.path.join(here, 'run.py'), os.path.join(here, 'page_photo.py'), src, out], capture_output=True, text=True, encoding='utf-8', errors='replace')
    for p in d['pics']:
        if not p.get('file'): os.remove(p['png'])
    print(r.stdout, r.stderr); sys.exit(r.returncode)

import bpy
import numpy as np
from mathutils import Matrix, Vector
src, out = sys.argv[sys.argv.index('--') + 1:][:2]; d = json.load(open(src, encoding='utf-8')); bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
Z = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1))); R = Z.to_3x3()
pics = [bpy.data.images.load(p['png']) for p in d['pics']]


def mat(e):
    m = bpy.data.materials.new(e['name']); m.use_nodes = True; t = m.node_tree; N = t.nodes; L = t.links.new; b = N['Principled BSDF']; a = N.new('ShaderNodeVertexColor'); a.layer_name = 'c'; col = a.outputs[0]; alpha = None
    def picture(p, layer):
        u = N.new('ShaderNodeUVMap'); u.uv_map = layer; k = N.new('ShaderNodeMapping'); k.inputs['Scale'].default_value = (*p['repeat'], 1); k.inputs['Location'].default_value = (*p['offset'], 0); i = N.new('ShaderNodeTexImage'); i.image = pics[p['k']]; L(u.outputs[0], k.inputs[0]); L(k.outputs[0], i.inputs[0]); return i
    def times(x, y):
        k = N.new('ShaderNodeMix'); k.data_type = 'RGBA'; k.blend_type = 'MULTIPLY'; k.inputs['Factor'].default_value = 1; L(x, k.inputs['A']); L(y, k.inputs['B']); return k.outputs['Result']
    if e['map'] and e['uv']:
        i = picture(e['map'], 'uv'); col = times(col, i.outputs[0]); alpha = i.outputs[1] if e['clear'] or e['cut'] else None
        if e['bump']: k = N.new('ShaderNodeBump'); k.inputs['Strength'].default_value = 0.35; k.inputs['Distance'].default_value = 0.004; L(i.outputs[0], k.inputs['Height']); L(k.outputs[0], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = max(e['rough'], 0.03); b.inputs['Metallic'].default_value = e['metal']; b.inputs['Alpha'].default_value = e['op']
    if alpha: L(alpha, b.inputs['Alpha'])
    if e['light'] and e['uv1']:                                             # light worked out beforehand: colour times light, seen as it is
        i = picture(e['light'], 'uv1'); k = N.new('ShaderNodeVectorMath'); k.operation = 'SCALE'; k.inputs['Scale'].default_value = e['lit'] / math.pi; L(times(col, i.outputs[0]), k.inputs[0]); L(k.outputs[0], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = 1; b.inputs['Base Color'].default_value = (0, 0, 0, 1)
    elif e['add']:
        g = N.new('ShaderNodeEmission'); s = N.new('ShaderNodeBsdfTransparent'); k = N.new('ShaderNodeAddShader'); L(col, g.inputs[0]); g.inputs[1].default_value = e['op']; L(g.outputs[0], k.inputs[0]); L(s.outputs[0], k.inputs[1]); L(k.outputs[0], N['Material Output'].inputs[0])
        if alpha: v = N.new('ShaderNodeMath'); v.operation = 'MULTIPLY'; v.inputs[1].default_value = e['op']; L(alpha, v.inputs[0]); L(v.outputs[0], g.inputs[1])
    elif e['flat']: b.inputs['Base Color'].default_value = (0, 0, 0, 1); b.inputs['Specular IOR Level'].default_value = 0; L(col, b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = 1
    else:
        L(col, b.inputs['Base Color'])
        if e['glow'] and max(e['glow']) > 0: b.inputs['Emission Color'].default_value = (*e['glow'], 1); b.inputs['Emission Strength'].default_value = 1
    return m


for e in d['list']:
    p = np.array(e['pos'], np.float64).reshape(-1, 3); n = np.array(e['nor']).reshape(-1, 3) if e['nor'] else None; idx = np.array(e['idx'] if e['idx'] else range(len(p))).reshape(-1, 3); col = np.array(e['col']).reshape(-1, 3) if e['col'] else np.ones_like(p); P, C, I, Q = [], [], [], []
    for k, (m, c) in enumerate(e['copies']):
        A = np.array(Z) @ np.array(m).reshape(4, 4).T; P.append(p @ A[:3, :3].T + A[:3, 3]); C.append(col * np.array(c)); I.append(idx + k * len(p))
        if n is not None: q = n @ np.linalg.inv(A[:3, :3]); Q.append(q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9))
    P = np.concatenate(P); C = np.concatenate(C); I = np.concatenate(I); me = bpy.data.meshes.new(e['name']); me.vertices.add(len(P)); me.vertices.foreach_set('co', P.ravel()); me.loops.add(I.size); me.loops.foreach_set('vertex_index', I.ravel().astype(np.int32)); me.polygons.add(len(I)); me.polygons.foreach_set('loop_start', np.arange(0, I.size, 3, dtype=np.int32)); me.update(calc_edges=True)
    a = me.color_attributes.new('c', 'FLOAT_COLOR', 'POINT'); a.data.foreach_set('color', np.c_[C, np.ones(len(C))].ravel())
    for k in ('uv', 'uv1'):
        if e[k]: u = np.tile(np.array(e[k]).reshape(-1, 2), (len(e['copies']), 1))[I.ravel()]; me.uv_layers.new(name=k).data.foreach_set('uv', u.ravel())
    if Q: me.polygons.foreach_set('use_smooth', np.ones(len(I), bool)); me.normals_split_custom_set_from_vertices(np.concatenate(Q).tolist())
    me.materials.append(mat(e)); o = bpy.data.objects.new(e['name'], me); sc.collection.objects.link(o)
    if e['add'] or e['op'] < 0.6: o.visible_shadow = o.visible_diffuse = o.visible_glossy = False
h = d['hall']; lin = lambda c: ((c + 0.055) / 1.055) ** 2.4 if c > 0.04 else c / 12.92; hall = [lin(int(h[i:i + 2], 16) / 255) * d['env'] for i in (1, 3, 5)]
W = bpy.data.worlds.new('w'); sc.world = W; W.use_nodes = True; amb = [0, 0, 0]
for l in d['lights']:
    if l['kind'] in ('AmbientLight', 'HemisphereLight'): g = l['ground'] or l['c']; amb = [x + (a + b) / 2 * l['k'] / math.pi for x, a, b in zip(amb, l['c'], g)]
W.node_tree.nodes['Background'].inputs[0].default_value = (*[a + b for a, b in zip(hall, amb)], 1)
for w, hh, x, y, z, power, *tint in d['panels']:                            # what metal mirrors in the page
    at = R @ Vector((x, y, z)); to = R @ Vector((0, 1, 0)); c = tint[0] if tint else '#ffffff'; me = bpy.data.meshes.new('panel'); me.from_pydata([(-w / 2, -hh / 2, 0), (w / 2, -hh / 2, 0), (w / 2, hh / 2, 0), (-w / 2, hh / 2, 0)], [], [(0, 1, 2, 3)]); o = bpy.data.objects.new('panel', me); sc.collection.objects.link(o); o.location = at * 3; o.scale = (3, 3, 3); o.rotation_euler = (to - at).to_track_quat('Z', 'Y').to_euler(); o.visible_camera = False
    m = bpy.data.materials.new('p'); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (0, 0, 0, 1); b.inputs['Emission Color'].default_value = (*[lin(int(c[i:i + 2], 16) / 255) for i in (1, 3, 5)], 1); b.inputs['Emission Strength'].default_value = power * d['env']; me.materials.append(m)
for l in d['lights']:
    if l['kind'] in ('AmbientLight', 'HemisphereLight'): continue
    kind = {'DirectionalLight': 'SUN', 'PointLight': 'POINT', 'SpotLight': 'SPOT'}[l['kind']]; q = bpy.data.lights.new('l', kind); q.color = l['c']; q.energy = l['k'] if kind == 'SUN' else l['k'] * 4 * math.pi
    if kind == 'SUN': q.angle = 0.05
    else: q.shadow_soft_size = 0.12
    if kind == 'SPOT': q.spot_size = 2 * l['angle']
    o = bpy.data.objects.new('l', q); sc.collection.objects.link(o); o.location = R @ Vector(l['at'])
    if l['to']: o.rotation_euler = (R @ (Vector(l['to']) - Vector(l['at']))).to_track_quat('-Z', 'Y').to_euler()
c = bpy.data.cameras.new('c'); o = bpy.data.objects.new('c', c); sc.collection.objects.link(o); sc.camera = o; c.sensor_fit = 'VERTICAL'; c.clip_end = 1000; c.clip_start = 0.02
sc.render.engine = 'CYCLES'
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from graphics import use
if not use(sc) and os.name == 'nt' and os.environ.get('BLENDER_GPU') != '0': sys.exit('No graphics chip: the owner wants no renders on the processor of this laptop.')
sc.cycles.samples = d['samples']; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 3; sc.cycles.transparent_max_bounces = 24; sc.render.resolution_x, sc.render.resolution_y = d['w'], d['h']
sc.view_settings.view_transform = 'Raw'; s = sc.render.image_settings; s.file_format = 'OPEN_EXR'; s.color_depth = '16'; tmp = src + '.exr'; sc.render.filepath = tmp;
for shot in [dict(cam=d['cam'], fov=d['fov'], out=out), *d.get('more', [])]:
    o.matrix_world = Z @ Matrix(np.array(shot['cam']).reshape(4, 4).T.tolist()); c.angle = math.radians(shot['fov']); out = shot['out']; bpy.ops.render.render(write_still=True)
    i = bpy.data.images.load(tmp); a = np.empty(d['w'] * d['h'] * 4, np.float32); i.pixels.foreach_get(a); a = a.reshape(d['h'], d['w'], 4)[..., :3].astype(np.float64) * d['exposure']
    if d['aces']:                                                               # three.js's ACESFilmicToneMapping
        A = np.array([[0.59719, 0.35458, 0.04823], [0.076, 0.90834, 0.01566], [0.0284, 0.13383, 0.83777]]); B = np.array([[1.60475, -0.53108, -0.07367], [-0.10208, 1.10813, -0.00605], [-0.00327, -0.07276, 1.07602]]); v = (a / 0.6) @ A.T; v = (v * (v + 0.0245786) - 0.000090537) / (v * (0.983729 * v + 0.4329510) + 0.238081); a = v @ B.T
    a = np.clip(a, 0, 1); a = np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055); r = bpy.data.images.new('out', d['w'], d['h']); r.colorspace_settings.name = 'Non-Color'; r.pixels.foreach_set(np.dstack([a, np.ones(a.shape[:2])]).astype(np.float32).ravel()); r.filepath_raw = out; r.file_format = 'PNG'; r.save(); os.remove(tmp)
