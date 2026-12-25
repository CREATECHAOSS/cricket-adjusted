"""The home page's film: a ball comes in, clips the top of off stump and the bails light up and fly, in slow motion.

    python blender/film.py wide|tall [--fast] [--frames 0,40,131]      renders what is missing, a dozen frames at a time
    then finish.py on each frame. Still to write: the script that joins the frames into WebM and MP4.

Each frame is drawn from its number alone, so it can stop anywhere and pick up again. Blender gets its turn through run.py, and lets go of
the queue between parts. Work files go to --out (default: the temp folder), never into the project.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
FRAMES, HIT = 132, 40                                           # 30 a second; the ball touches the stump on frame 40
SIZES = {'wide': (1280, 576), 'tall': (544, 864)}


def scene(shape):
    import math, random, bpy
    import bmesh
    from mathutils import Euler, Matrix, Quaternion, Vector
    import studio as S
    sc = S.new(); W, L = S.wood(), S.led(); glow = L.node_tree.nodes['Principled BSDF'].inputs['Emission Strength']
    off, mid, leg = (S.stump(x, [W, L]) for x in (-1, 0, 1)); b1, b2 = S.bail([W, L]), S.bail([W, L]); B = S.ball()
    for o in (b1, b2, B): o.rotation_mode = 'QUATERNION'
    S.floodlights(); far = S.far(((182, 96), (345, 90)) if shape == 'wide' else ((38, 88), (196, 96)))      # wide: no tower ever behind the heading
    spill = [S.light((x, -1.4, 6.3), (x, 0, 7.6), 0.5, 0, (1, 0.05, 0.02)) for x in (-0.6, 0.6)]     # the red the lamps throw on things near them

    touch, end = Vector((-1.29, -0.455, 6.98)), Vector((-1.62, -0.12, 7.42))
    lie = Quaternion((0, 1, 0), math.pi / 2)                    # a bail across the top of two stumps
    end_cam = Vector((-3.35, -9.0, 5.9))
    to_cam = end - end_cam; face = Matrix.Rotation(-0.3, 3, to_cam) @ Matrix.Rotation(math.atan2(-to_cam.y, -to_cam.x) - 0.02, 3, 'Z') @ Matrix.Rotation(0.5, 3, 'Y')
    face = face.to_quaternion(); upright = Euler((0, math.pi / 2, 0.16)).to_quaternion()                # the seam up, pointing at first slip
    # The spin that leaves the lettering nearest to where it ends up
    spin0 = min((math.radians(a) for a in range(0, 360, 5)), key=lambda a: (upright @ Quaternion((0, 0, 1), a)).rotation_difference(face).angle)
    met = upright @ Quaternion((0, 0, 1), spin0)

    rnd = random.Random(3); clay, chip = S.mat('clay', (0.42, 0.27, 0.15), 0.95), S.mat('chip', (0.75, 0.55, 0.32), 0.7)
    bits = []
    for i in range(520):
        d = rnd.random() ** 1.7; wide = rnd.gauss
        to = Vector((-1.2 + wide(0, 0.35 + 1.1 * d), -0.2 + wide(0.1, 0.4 + 0.9 * d), 7.15 + wide(0.12, 0.25 + 0.75 * d)))
        big = 0.004 + 0.018 * rnd.random() ** 4
        bits.append((to, big, Euler([rnd.random() * 6 for _ in range(3)]), Vector([rnd.gauss(0, 2.5) for _ in range(3)]), (1, 0.6 + rnd.random(), 0.5 + rnd.random() * 0.6) if i % 13 else (0.6, 0.5, 5), 1 if i % 13 == 0 else 0, rnd.random() * 0.12))
    dust = [None]

    def pose(t, only=False):
        """Everything's place at frame t (which can be a fraction)."""
        if t < HIT:
            p = t / HIT; k = 0.72 * (1 - p) ** 1.9 + 0.28 * (1 - p)
            at = touch + Vector((0.32, -5.3, -0.42)) * k + Vector((0, 0, 0.10)) * (k * (1 - k))
            q = met @ Quaternion((0, 0, 1), -7.5 * k)
        else:
            x = (t - HIT) / (FRAMES - 1 - HIT); s = 1 - (1 - x) ** 2.2; at = touch.lerp(end, s); q = met.slerp(face, s * s * (3 - 2 * s) * 0.6 + s * 0.4)
        B.location = at; B.rotation_quaternion = q
        if only: return
        x = max(0, (t - HIT) / (FRAMES - 1 - HIT)); s = 1 - (1 - x) ** 3.0; soft = 1 - (1 - x) ** 2.2
        off.rotation_euler = (-0.17 * soft, 0.012 * soft, 0.5 * soft); off.location = (-1, 0, 0.10 * s)
        mid.rotation_euler = (-0.012 * math.sin(min(x * 9, 6.28)) * (1 - x), 0, 0)
        for o, x0, go, axis, turn in ((b1, -0.5, (0.02, 0.35, 0.98), (0.25, 0.85, 0.45), -2.75), (b2, 0.5, (0.24, 0.15, 0.62), (0.75, 0.35, -0.55), 2.35)):
            o.location = Vector((x0, 0, S.TOP + 0.045)) + Vector(go) * s; o.rotation_quaternion = Quaternion(Vector(axis).normalized(), turn * s) @ lie
        on = t - HIT; g = 0 if on < 1 else min(1, on / 3) + 0.55 * math.exp(-((on - 4) / 3.0) ** 2)       # a flash, then a steady glow
        glow.default_value = 0.012 + 0.7 * g
        for l in spill: l.data.energy = 2.5 * g
        if dust[0]: bpy.data.objects.remove(dust[0]); dust[0] = None
        if t >= HIT:
            bm = bmesh.new()
            for to, size, r0, w, shape_, m, late in bits:
                q = max(0, min(1, (s - late) / (1 - late)))
                if q <= 0: continue
                p = touch + Vector((0.1, 0.1, 0.05)) + (to - touch) * q + Vector((0, 0, 0.25 * q * (1 - q)))
                M = Matrix.Translation(p) @ Euler([a + b * q for a, b in zip(r0, w)]).to_matrix().to_4x4() @ Matrix.Diagonal((*shape_, 1))
                n = len(bm.faces); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=size * (0.6 if m else 1), matrix=M)
                if m: bm.faces.ensure_lookup_table(); [setattr(f, 'material_index', 1) for f in bm.faces[n:]]
            dust[0] = S.done(bm, 'dust', [clay, chip])
        # The camera swings round and closes in as time slows
        e = t / (FRAMES - 1); e = e * e * (3 - 2 * e); a = math.radians(30 - 14.5 * e); far_ = 10.7 - 1.1 * e
        aim = Vector((-0.42, 0, 7.36)); loc = aim + Vector((-math.sin(a) * far_, -math.cos(a) * far_, -1.6 + 0.12 * e))
        focus = (Vector((-1.0, -0.1, 7.2)) - loc).length * (1 - e) + ((end - loc).length - 0.12) * e
        if shape == 'wide': S.camera(loc, aim, 7.6 - 0.75 * e, (-0.245, 0.015), 0.13, focus)
        else: S.camera(loc, aim, 4.3 - 0.5 * e, (0.0, 0.22), 0.13, focus)
    return S, sc, pose, B, far


def render(shape, out, fast, frames, big=False, lights=False):
    S, sc, pose, B, far = scene(shape); w, h = SIZES[shape]
    if big: w, h = w * 3 // 2, h * 3 // 2
    if fast: w, h = w // 2, h // 2
    S.setup(w, h, 20 if fast else 72, 0.06 if fast else 0.025); sc.render.use_motion_blur = False
    for t in frames:
        pose(t)
        if lights: S.lamps(os.path.join(out, f'{t:03d}'), far); continue
        if t < HIT + 1:                                         # the ball is quick on its way in: half a frame of blur
            for u in (-0.25, 0.25):
                pose(t + u, True); [B.keyframe_insert(k, frame=100 + (1 if u > 0 else -1)) for k in ('location', 'rotation_quaternion')]
            sc.frame_set(100); sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 1.0
        else: B.animation_data_clear(); pose(t); sc.render.use_motion_blur = False
        S.shoot(os.path.join(out, f'{t:03d}'), far)
        os.replace(os.path.join(out, f'{t:03d}.png'), os.path.join(out, f'fg-{t:03d}.png'))        # only a whole picture gets the name


if __name__ == '__main__':
    inside = '--' in sys.argv; args = sys.argv[sys.argv.index('--') + 1:] if inside else sys.argv[1:]
    import argparse, tempfile
    ap = argparse.ArgumentParser(); ap.add_argument('shape', choices=list(SIZES)); ap.add_argument('--fast', action='store_true'); ap.add_argument('--frames'); ap.add_argument('--out'); ap.add_argument('--big', action='store_true', help='half as big again, for the still picture'); ap.add_argument('--lights', action='store_true', help='only work out the far lights again'); ap.add_argument('--part', type=int, default=12); ap.add_argument('--need', default='1.5')
    a = ap.parse_args(args); out = os.path.join(a.out or os.path.join(tempfile.gettempdir(), 'cricket-film'), a.shape + ('-fast' if a.fast else '-big' if a.big else '')); os.makedirs(out, exist_ok=True)
    want = [int(f) for f in a.frames.split(',')] if a.frames else list(range(FRAMES))
    if inside: render(a.shape, out, a.fast, want, a.big, a.lights)
    elif a.lights: import subprocess; sys.exit(subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'run.py'), *sys.argv]).returncode)
    else:
        import subprocess, time
        left = lambda: [f for f in want if not os.path.exists(os.path.join(out, f'fg-{f:03d}.png'))]
        while left():
            part = left()[:a.part]; t0 = time.time()
            r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'run.py'), '--need', a.need, os.path.abspath(__file__), a.shape, '--out', os.path.dirname(out), '--frames', ','.join(map(str, part))] + (['--fast'] if a.fast else ['--big'] if a.big else []), capture_output=True, text=True)
            print(part[0], '-', part[-1], f'{time.time() - t0:.0f} s', '\n'.join((r.stdout + r.stderr).splitlines()[-12:]) if r.returncode else '', flush=True)
            if r.returncode and 'Still waiting' not in r.stdout + r.stderr: sys.exit(1)
            time.sleep(4)                                       # leave a gap for whoever is waiting
