"""Photographs a scene written by photo.mjs. See there."""
import bpy, json, sys, math, numpy as np
from mathutils import Matrix, Vector
src, out, w, h = sys.argv[sys.argv.index('--') + 1:]; d = json.load(open(src)); bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
Z = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
mats = {}
def mat(flat, op):
    k = (flat, op)
    if k in mats: return mats[k]
    m = bpy.data.materials.new('m'); m.use_nodes = True; t = m.node_tree; b = t.nodes['Principled BSDF']; a = t.nodes.new('ShaderNodeVertexColor'); a.layer_name = 'c'
    b.inputs['Roughness'].default_value = 0.7; b.inputs['Alpha'].default_value = op
    if flat: b.inputs['Base Color'].default_value = (0, 0, 0, 1); t.links.new(a.outputs[0], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = 1
    else: t.links.new(a.outputs[0], b.inputs['Base Color'])
    mats[k] = m; return m
for e in d['list']:
    p = np.array(e['pos'], np.float64).reshape(-1, 3); idx = np.array(e['idx'] if e['idx'] else range(len(p))).reshape(-1, 3); col = np.array(e['col']).reshape(-1, 3) if e['col'] else np.ones_like(p); P = []; C = []; I = []
    for k, (m, c) in enumerate(e['copies']):
        A = np.array(Z) @ np.array(m).reshape(4, 4).T; P.append(p @ A[:3, :3].T + A[:3, 3]); C.append(col * np.array(c)); I.append(idx + k * len(p))
    P = np.concatenate(P); C = np.concatenate(C); I = np.concatenate(I); me = bpy.data.meshes.new(e['name']); me.vertices.add(len(P)); me.vertices.foreach_set('co', P.ravel()); me.loops.add(I.size); me.loops.foreach_set('vertex_index', I.ravel().astype(np.int32)); me.polygons.add(len(I)); me.polygons.foreach_set('loop_start', np.arange(0, I.size, 3, dtype=np.int32)); me.update(calc_edges=True)
    me.polygons.foreach_set('use_smooth', np.ones(len(I), bool)); me.set_sharp_from_angle(angle=0.8); a = me.color_attributes.new('c', 'FLOAT_COLOR', 'POINT'); a.data.foreach_set('color', np.c_[np.clip(C, 0, 1), np.ones(len(C))].ravel()); me.materials.append(mat(e['flat'], e['op'])); sc.collection.objects.link(bpy.data.objects.new(e['name'], me))
W = bpy.data.worlds.new('w'); sc.world = W; W.use_nodes = True; W.node_tree.nodes['Background'].inputs[0].default_value = (0.35, 0.42, 0.62, 1); W.node_tree.nodes['Background'].inputs[1].default_value = 0.75
for loc, e in (((70, 90, -50), 3.0), ((-80, 90, 40), 1.8)):
    l = bpy.data.lights.new('s', 'SUN'); l.energy = e; l.angle = 0.03; o = bpy.data.objects.new('s', l); sc.collection.objects.link(o); v = Z.to_3x3() @ Vector(loc); o.rotation_euler = (-v).to_track_quat('-Z', 'Y').to_euler()
c = bpy.data.cameras.new('c'); o = bpy.data.objects.new('c', c); sc.collection.objects.link(o); sc.camera = o; o.matrix_world = Z @ Matrix(np.array(d['cam']).reshape(4, 4).T.tolist()); c.sensor_fit = 'VERTICAL'; c.angle = math.radians(d['fov']); c.clip_end = 1000
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 20; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 2; sc.render.threads_mode = 'FIXED'; sc.render.threads = 7; sc.render.resolution_x, sc.render.resolution_y = int(w), int(h); sc.view_settings.view_transform = 'Standard'; sc.render.filepath = out; bpy.ops.render.render(write_still=True)
