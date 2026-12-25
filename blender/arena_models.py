"""The stadium round the 3D ground, modelled and lit in Blender and written to assets/arena-models.mjs.

Run from the project folder (about a minute, no window):
    python blender/run.py blender/arena_models.py [quick]

The ground is invented: no real stadium is copied. It is built from numbers, in parts:
    bay     one of the 24 slices of the bowl: seats, stairs, a tunnel, boxes, the wall outside, the roof with its truss, mast and cables
    extras  what stands in one place: the pavilion, the dugouts, the roller, the covers, the sight screens
    tower   a floodlight; screen: the frame of a big screen
Blender works out how the floodlights, the lamps and the light off the grass fall on every corner, and that light is baked into the
colours, so the page draws it all without lights or shadows. The bays round a quarter of the ground are lit one by one; the other
quarters are their mirror images. `quick` uses little light, to check shapes.

Corners of a bay are written as (angle, distance from the middle, height). On the roof and the masts they are places along the roof
instead, because it sweeps up at the sides: `place()` here and in assets/arena.mjs must agree (scripts/test_stadium.mjs checks).
"""
import base64, json, math, os, struct, sys
import bpy
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from graphics import use

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
QUICK = 'quick' in args
BAYS, W = 24, math.tau / 24
TIERS, ROWS = [(72, 2.2, 88, 13), (91, 17, 109, 32)], (13, 15)              # as in assets/stadium-plan.mjs
AISLE, HOLE, TUNNEL = 0.9, 1.9, ((5, 8), (4, 7))                            # half an aisle; half a tunnel, and the rows it takes out
TOP = 2.0                                                                   # the brightest colour that can be written
lerp = lambda a, b, t: a + (b - a) * t
clamp = lambda x, a=0.0, b=1.0: min(max(x, a), b)
smooth = lambda t: (lambda t: t * t * (3 - 2 * t))(clamp(t))
lin = lambda v: v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
rgb = lambda h: np.array([lin(int(h[i:i + 2], 16) / 255) for i in (1, 3, 5)])

CONCRETE, PALE, DARK, STEEL, WHITE = rgb('#8d93a3'), rgb('#b9bdc9'), rgb('#2a3048'), rgb('#c3cad8'), rgb('#f2f1ea')
SEAT, SEAT2, NAVY, BRICK, SLATE = rgb('#22479f'), rgb('#e27a3f'), rgb('#1c2a57'), rgb('#a4573f'), rgb('#4b566e')
WARM, COOL, LAMP, FIN = rgb('#ffbf73'), rgb('#bcd4ff'), rgb('#fff1cf'), rgb('#6f8dff')

# ---------- where a corner is ----------
BAY, ROOF, MAST, POLE = 0, 1, 2, 3


def sweep(A):
    """0 at the two ends, where the big screens stand; 1 at the sides, where the roof is longest and highest."""
    return smooth((abs(math.sin(A)) - 0.2) / 0.8)


def place(kind, A, p, q):
    """(distance from the middle, height) of a corner at angle A."""
    if kind == BAY: return p, q
    k = sweep(A)
    if kind == ROOF:                                                        # p: 0 at the back of the roof to 1 at its edge over the seats; q: above it or below
        return lerp(113, lerp(108.5, 91.5, k), p), lerp(38 + 3 * k, lerp(40, 49.5, k), p) + 1.6 * k * math.sin(math.pi * p) + q * (0.3 + 0.7 * k)
    r, y = lerp(114, 114.6 + 5 * k, p), lerp(36.4, 43.5 + 24 * k, p)          # p: 0 at the foot of the mast to 1 at its top
    return (r, y + q) if kind == MAST else (r + q, y)


def world(kind, A, c):
    r, y = place(kind, A + c[0], c[1], c[2]); return (math.sin(A + c[0]) * r, y, math.cos(A + c[0]) * r)


# ---------- faces ----------
# A face: corners [(kind, (x, y, z)), ...], a colour (or one for each corner), how much it shines by itself, and who sees it.
BASE, FINE, COARSE = 0, 1, 2                                                # everybody; computers only; phones only


class Part:
    def __init__(self, name, polar): self.name, self.polar, self.faces = name, polar, []

    def flat(self, k, c):                                                   # a corner in metres, near enough to see which way a face looks
        if not self.polar: return np.array(c, float)
        r, y = place(k, math.pi / 2 + c[0], c[1], c[2]); return np.array([c[0] * r, y, r])

    def face(self, pts, col, look, glow=0.0, group=BASE, kind=BAY, soft=0):
        ks = kind if isinstance(kind, (list, tuple)) else [kind] * len(pts)
        P = [self.flat(k, p) for k, p in zip(ks, pts)]; n = np.cross(P[1] - P[0], P[2] - P[0]) + (np.cross(P[2] - P[0], P[3] - P[0]) if len(P) > 3 else 0)
        order = list(range(len(pts)))
        if np.dot(n, look) < 0: order.reverse()
        cols = col if isinstance(col, list) else [col] * len(pts)
        self.faces.append(dict(p=[tuple(map(float, pts[i])) for i in order], k=[ks[i] for i in order], c=[np.asarray(cols[i], float) for i in order], glow=glow, group=group, soft=soft))

    def strip(self, cuts, f, col, look, **o):
        """A band across the bay. cuts(r) are places across in metres; f(s) gives its two corners [(s, r, y), (s, r, y)] there."""
        lo, hi = f(0)
        A, B = [(s / lo[0], *lo) for s in cuts(lo[0])], [(s / hi[0], *hi) for s in cuts(hi[0])]
        for i in range(len(A) - 1): self.face([A[i], A[i + 1], B[i + 1], B[i]], col[i] if isinstance(col, list) else col, look, **o)

    def tube(self, a, b, w, col, kind=BAY, glow=0.0, group=BASE, across=None, caps=False):
        """A square bar from a to b. The cross-section is laid out in the two directions of `across`, in the part's own coordinates."""
        global SOFT
        SOFT += 1
        ks = kind if isinstance(kind, tuple) else (kind, kind)
        u, v = across or ((w / 100, 0, 0), (0, 0, w)) if self.polar else across or bars(np.subtract(b, a), w)
        ends = [[tuple(np.add(p, np.add(np.multiply(u, i), np.multiply(v, j)))) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for p in (a, b)]
        mid = (self.flat(ks[0], a) + self.flat(ks[1], b)) / 2
        for i in range(4):
            j = (i + 1) % 4; q = [ends[0][i], ends[0][j], ends[1][j], ends[1][i]]; k = [ks[0], ks[0], ks[1], ks[1]]
            out = sum(self.flat(m, x) for m, x in zip(k, q)) / 4 - mid
            self.face(q, col, out, glow, group, k, SOFT)
        if caps:
            d = self.flat(ks[1], b) - self.flat(ks[0], a)
            self.face(ends[0], col, -d, glow, group, ks[0]); self.face(ends[1], col, d, glow, group, ks[1])

    def box(self, lo, hi, col, sides='xXyYzZ', glow=0.0, group=BASE, turn=0.0, at=(0, 0, 0), tilt=0.0):
        """A box between two corners. Capitals are the far sides. turn is about the vertical, tilt leans it back; both about `at`."""
        x, y, z = zip(lo, hi); c, s, ct, st = math.cos(turn), math.sin(turn), math.cos(tilt), math.sin(tilt)
        def go(p):
            p = (p[0], p[1] * ct - p[2] * st, p[1] * st + p[2] * ct); return (p[0] * c + p[2] * s + at[0], p[1] + at[1], p[2] * c - p[0] * s + at[2])
        vec = lambda p: np.subtract(go(p), at)
        for ch in sides:
            i = 'xyz'.index(ch.lower()); far = ch.isupper(); v = [x, y, z][i][far]; j, k = [m for m in range(3) if m != i]; B = [x, y, z]
            q = []
            for m, n in ((0, 0), (1, 0), (1, 1), (0, 1)):
                p = [0, 0, 0]; p[i] = v; p[j] = B[j][m]; p[k] = B[k][n]; q.append(p)
            d = [0, 0, 0]; d[i] = 1 if far else -1
            self.face([self.back(go(p)) for p in q], col, self.look(at, vec(d)), glow, group)

    # boxes are laid out in page metres; a polar part turns them into angle and distance
    def back(self, p): return (math.atan2(p[0], p[2]), math.hypot(p[0], p[2]), p[1]) if self.polar else p
    def look(self, at, d): return d


SOFT = 0


def bars(d, w):
    d = d / np.linalg.norm(d); u = np.cross(d, (0, 1, 0) if abs(d[1]) < 0.9 else (1, 0, 0)); u /= np.linalg.norm(u)
    return tuple(u * w), tuple(np.cross(d, u) * w)


# ---------- a bay ----------
def bay():
    P = Part('bay', True); IN, OUT, UP, DOWN = (0, 0, -1), (0, 0, 1), (0, 1, 0), (0, -1, 0)
    full = lambda n: lambda r: [lerp(-W * r / 2, W * r / 2, i / n) for i in range(n + 1)]
    half = lambda r: W * r / 2 - AISLE
    cuts = lambda r: [-half(r), -HOLE, HOLE, half(r)]
    sides = lambda s: lambda r: sorted((s * half(r), s * W * r / 2))
    band = lambda r0, y0, r1, y1, col, look, n=4, **o: P.strip(full(n), lambda s: [(r0, y0), (r1, y1)], col, look, **o)

    # from the boards to the front row
    band(69.45, 1.38, 69.95, 1.38, PALE, UP); band(69.95, 0, 69.95, 1.38, DARK, OUT)
    band(69.5, 0.03, 72, 0.03, rgb('#4a4f63'), UP)
    band(72, 0, 72, 1.5, NAVY, IN); band(72, 1.5, 72, 2.25, rgb('#d9dce4'), IN); band(72, 2.25, 72.2, 2.25, WHITE, UP)
    band(72.02, 2.98, 72.02, 3.06, STEEL, IN, glow=0.35)                     # a handrail
    for t, (r0, y0, r1, y1) in enumerate(TIERS):
        n = ROWS[t]; pit = (r1 - r0) / n; up = (y1 - y0) / (n - 1); va, vb = TUNNEL[t]
        R = lambda i: r0 + pit * i
        Y = lambda i: y0 + up * i
        for i in range(n):
            hole = va <= i <= vb; tint = SEAT2 if i in ((n - 1, n - 2) if t else (0, 1)) else SEAT
            keep = lambda q: [q[0], q[2]] if hole else q
            def row(lo, hi, col, look, **o):
                a, b = cuts(lo[0]), cuts(hi[0])
                for j in (0, 1, 2):
                    if j == 1 and hole: continue
                    P.face([(a[j] / lo[0], *lo), (a[j + 1] / lo[0], *lo), (b[j + 1] / hi[0], *hi), (b[j] / hi[0], *hi)], col, look, **o)
            if i:                                                            # the step up from the row in front
                if not (i == vb + 1): row((R(i), Y(i - 1)), (R(i), Y(i)), CONCRETE * 0.8, IN)
                else:
                    a = cuts(R(i))
                    for j in (0, 2): P.face([(a[j] / R(i), R(i), Y(i - 1)), (a[j + 1] / R(i), R(i), Y(i - 1)), (a[j + 1] / R(i), R(i), Y(i)), (a[j] / R(i), R(i), Y(i))], CONCRETE * 0.8, IN)
            row((R(i), Y(i)), (R(i + 1), Y(i)), CONCRETE, UP)
            row((R(i) + pit * 0.74, Y(i) + 0.34), (R(i) + pit * 0.86, Y(i) + 0.84), tint, IN)         # the backs of the seats
            row((R(i) + pit * 0.36, Y(i) + 0.36), (R(i) + pit * 0.74, Y(i) + 0.33), tint * 0.9, UP, group=FINE)
            row((R(i) + pit * 0.80, Y(i) + 0.34), (R(i) + pit * 0.90, Y(i) + 0.84), tint * 0.6, OUT, group=FINE)
            for s in (-1, 1):                                                # half an aisle at each side
                c = sides(s); low, high = Y(i), Y(i) + up / 2; m = R(i) + pit / 2; step = rgb('#b5b19c')
                if i: P.strip(c, lambda _: [(R(i), Y(i) - up / 2), (R(i), Y(i))], step, IN, group=FINE); P.strip(c, lambda _: [(R(i), Y(i) - up), (R(i), Y(i))], step * 0.8, IN, group=COARSE)
                P.strip(c, lambda _: [(R(i), low), (m, low)], CONCRETE, UP, group=FINE); P.strip(c, lambda _: [(m, low), (m, high)], step, IN, group=FINE)
                P.strip(c, lambda _: [(m, high), (R(i + 1), high)], CONCRETE, UP, group=FINE); P.strip(c, lambda _: [(R(i), low), (R(i + 1), low)], CONCRETE, UP, group=COARSE)
        # the tunnel people come in by
        fr, br, fy = R(va), R(vb + 1), Y(va)
        S = lambda s, r, y: (s / r, r, y)
        P.face([S(-HOLE, fr, fy), S(HOLE, fr, fy), S(HOLE, br, fy), S(-HOLE, br, fy)], PALE, UP)
        for s in (-1, 1):
            for i in range(va, vb + 1): P.face([S(s * HOLE, R(i), fy), S(s * HOLE, R(i + 1), fy), S(s * HOLE, R(i + 1), Y(i) + 0.95), S(s * HOLE, R(i), Y(i) + 0.95)], CONCRETE, (-s, 0, 0))
            for i in range(va, vb + 1): P.face([S(s * (HOLE + 0.16), R(i), Y(i)), S(s * (HOLE + 0.16), R(i + 1), Y(i)), S(s * (HOLE + 0.16), R(i + 1), Y(i) + 0.95), S(s * (HOLE + 0.16), R(i), Y(i) + 0.95)], CONCRETE, (s, 0, 0), group=FINE)
            P.face([S(s * HOLE, br, fy), S(s * 1.35, br, fy), S(s * 1.35, br, fy + 2.7), S(s * HOLE, br, fy + 2.7)], PALE, IN)
        top = Y(vb + 1) + 0.9
        P.face([S(-HOLE, br, fy + 2.7), S(HOLE, br, fy + 2.7), S(HOLE, br, top), S(-HOLE, br, top)], PALE, IN)
        P.face([S(-HOLE - 0.16, br - 0.02, top), S(HOLE + 0.16, br - 0.02, top), S(HOLE + 0.16, br + 0.18, top), S(-HOLE - 0.16, br + 0.18, top)], WHITE, UP)
        P.face([S(-0.9, br - 0.04, fy + 2.85), S(0.9, br - 0.04, fy + 2.85), S(0.9, br - 0.04, fy + 3.25), S(-0.9, br - 0.04, fy + 3.25)], COOL, IN, glow=1.1)
        d = br + 1.9
        P.face([S(-1.35, d, fy), S(1.35, d, fy), S(1.35, d, fy + 2.7), S(-1.35, d, fy + 2.7)], [WARM * 0.35, WARM * 0.35, WARM, WARM], IN, glow=0.75)
        for s in (-1, 1): P.face([S(s * 1.35, br, fy), S(s * 1.35, d, fy), S(s * 1.35, d, fy + 2.7), S(s * 1.35, br, fy + 2.7)], [WARM * 0.2, WARM * 0.4, WARM * 0.9, WARM * 0.4], (-s, 0, 0), glow=0.6)
        P.face([S(-1.35, br, fy), S(1.35, br, fy), S(1.35, d, fy), S(-1.35, d, fy)], [WARM * 0.2, WARM * 0.2, WARM * 0.5, WARM * 0.5], UP, glow=0.6)

    # between the tiers: a walkway, and boxes with their lights on under the front of the upper tier
    band(88, 13, 90.3, 13, PALE, UP, 3); band(90.3, 13, 90.3, 13.45, SLATE, IN, 3)
    band(92.9, 13, 92.9, 15.6, [[WARM * 0.45] * 2 + [WARM * 1.0] * 2 if i % 3 else [WARM * 0.3] * 2 + [WARM * 0.7] * 2 for i in range(6)], IN, 6, glow=0.95)
    band(90.3, 13.3, 92.9, 13.3, WARM * 0.45, UP, 3, glow=0.6); band(90.3, 15.6, 92.9, 15.6, WARM * 0.8, DOWN, 3, glow=0.6)
    for i in range(7):                                                       # the walls between boxes, and the window bars
        s = lerp(-W / 2, W / 2, i / 6)
        P.face([(s, 90.3, 13.3), (s, 92.9, 13.3), (s, 92.9, 15.6), (s, 90.3, 15.6)], WARM * 0.45, (-1 if i > 3 else 1, 0, 0), glow=0.5)
        P.tube((s, 90.28, 13.4), (s, 90.28, 15.6), 0.09, DARK, across=((0.09 / 90, 0, 0), (0, 0.09, 0)))
        if i < 6: P.tube((s + W / 12, 90.28, 13.4), (s + W / 12, 90.28, 15.6), 0.04, DARK, across=((0.04 / 90, 0, 0), (0, 0.04, 0)), group=FINE)
    band(90.24, 14.3, 90.24, 14.38, STEEL, IN, 3, glow=0.3)
    band(89.6, 15.6, 90.3, 15.6, CONCRETE, DOWN); band(89.6, 15.6, 89.6, 18.1, NAVY, IN); band(89.6, 18.1, 89.9, 18.1, WHITE, UP); band(89.9, 17, 89.9, 18.1, CONCRETE, OUT)
    band(89.9, 17, 91, 17, PALE, UP)

    # behind the top row, and the wall outside
    band(109, 32, 112, 32, PALE, UP); band(112, 32, 112, 33.1, SLATE, IN)
    band(112, 33.1, 112, 35.5, [[COOL * 0.55, COOL * 0.55, COOL * 0.9, COOL * 0.9]] * 4, IN, glow=0.5); band(112, 35.5, 112, 36.4, SLATE, IN); band(112, 36.4, 114, 36.4, PALE, UP)
    for i in range(9): s = lerp(-W / 2, W / 2, i / 8); P.tube((s, 111.95, 33.1), (s, 111.95, 35.5), 0.08, DARK, across=((0.08 / 112, 0, 0), (0, 0.08, 0)), group=FINE)
    for lv, (y0, y1) in enumerate(((0, 6), (6, 13), (13, 20.5), (20.5, 28.5), (28.5, 36.4))):
        band(114, y1 - 1.3, 114, y1, PALE, OUT); band(113.2, y1 - 1.3, 114, y1 - 1.3, CONCRETE, DOWN)
        lit = WARM if lv in (0, 2, 4) else COOL * 0.8
        band(113.2, y0, 113.2, y1 - 1.3, [[lit * 0.25, lit * 0.25, lit * 0.8, lit * 0.8] if (i + lv) % 3 else [lit * 0.1, lit * 0.1, lit * 0.3, lit * 0.3] for i in range(4)], OUT, glow=0.75); band(113.2, y0, 114, y0, CONCRETE, UP)
    for i in range(4):                                                       # tall fins with a line of light
        s = lerp(-W / 2, W / 2, (i + 0.5) / 4)
        for e in (-1, 1): P.face([(s + e * 0.0016, 114, 0), (s + e * 0.0016, 116.2, 3), (s + e * 0.0016, 117.2, 35), (s + e * 0.0016, 114, 36.4)], PALE, (e, 0, 0))
        P.face([(s - 0.0016, 116.2, 3), (s + 0.0016, 116.2, 3), (s + 0.0016, 117.2, 35), (s - 0.0016, 117.2, 35)], [FIN * 0.5, FIN * 0.5, FIN * 1.3, FIN * 1.3], OUT, glow=1.2)
    band(114, 0.05, 134, 0.05, rgb('#5a6072'), UP, 2); band(134, 0.05, 134, -0.6, CONCRETE, OUT, 2)

    # the roof: a skin with clear panels along its edge, on a steel truss that hangs from a mast
    U, N = [0, 0.2, 0.4, 0.6, 0.8, 1], 4
    for i, (a, b) in enumerate(zip(U, U[1:])):
        for j in range(N):
            s, e = lerp(-W / 2, W / 2, j / N), lerp(-W / 2, W / 2, (j + 1) / N); clear = i == 4
            P.face([(s, a, 0.3), (e, a, 0.3), (e, b, 0.3), (s, b, 0.3)], rgb('#dfe5ee') if not clear else rgb('#f3f7ff'), UP, kind=ROOF, glow=0.12 if clear else 0)
            P.face([(s, a, 0), (e, a, 0), (e, b, 0), (s, b, 0)], rgb('#dcdfe6' if (i + j) % 2 else '#cfd3dd') if not clear else rgb('#e9f1ff'), DOWN, kind=ROOF, glow=0.22 if clear else 0)
    for j in range(N):
        s, e = lerp(-W / 2, W / 2, j / N), lerp(-W / 2, W / 2, (j + 1) / N)
        P.face([(s, 1, -0.75), (e, 1, -0.75), (e, 1, -0.1), (s, 1, -0.1)], NAVY, IN, kind=ROOF)
        P.face([(s, 1.002, -0.12), (e, 1.002, -0.12), (e, 1.002, 0.32), (s, 1.002, 0.32)], LAMP * 1.6, IN, glow=1, kind=ROOF)
        P.face([(s, 1, -0.75), (e, 1, -0.75), (e, 0.975, -0.75), (s, 0.975, -0.75)], NAVY, DOWN, kind=ROOF)
        P.face([(s, 0, 0), (e, 0, 0), (e, 0, 0.3), (s, 0, 0.3)], PALE, OUT, kind=ROOF)
        m = (s + e) / 2                                                      # lamps under the edge
        P.face([(m - 0.006, 0.955, -0.55), (m + 0.006, 0.955, -0.55), (m + 0.006, 0.915, -0.4), (m - 0.006, 0.915, -0.4)], LAMP * 1.8, DOWN, glow=1, kind=ROOF)
    rad = lambda w: ((w / 100, 0, 0), (0, 0, w))
    ring = lambda w: ((0, w / 21, 0), (0, 0, w))
    deep = lambda u: -(0.7 + 2.6 * (1 - u) ** 0.8)
    n = 7
    for i in range(n):
        a, b = i / n * 0.97, (i + 1) / n * 0.97
        P.tube((0, a, deep(a)), (0, b, deep(b)), 0.17, STEEL, ROOF, across=rad(0.17))
        P.tube((0, a, deep(a)), (0, (a + b) / 2, -0.1), 0.1, STEEL, ROOF, across=rad(0.1), group=BASE if i % 2 else FINE)
        P.tube((0, (a + b) / 2, -0.1), (0, b, deep(b)), 0.1, STEEL, ROOF, across=rad(0.1), group=FINE)
    for u, w in ((0.33, 0.12), (0.62, 0.12), (0.86, 0.14)):                  # beams along the roof
        for s in (-1, 1): P.tube((0, u, -0.45), (s * W / 2, u, -0.45), w, STEEL, ROOF, across=ring(w))
    for s in (-1, 1):                                                        # and a light truss between the big ones
        P.tube((s * W / 2, 0.05, -0.7), (s * W / 2, 0.95, -0.5), 0.09, STEEL, ROOF, across=rad(0.09), group=FINE)
        for j in range(4): P.tube((s * W / 2 * j / 4, 0.86, -0.45), (s * W / 2 * (j + 0.5) / 4, 0.95, -0.7), 0.07, STEEL, ROOF, across=ring(0.07), group=FINE); P.tube((s * W / 2 * (j + 0.5) / 4, 0.95, -0.7), (s * W / 2 * (j + 1) / 4, 0.86, -0.45), 0.07, STEEL, ROOF, across=ring(0.07), group=FINE)
    P.tube((0, 0, 0), (0, 1, 0), 0.5, WHITE, POLE, across=((0.5 / 114, 0, 0), (0, 0, 0.5)))
    P.tube((0, 110.5, 32), (0, 113.4, 40.6), 0.3, WHITE, across=((0.3 / 112, 0, 0), (0, 0.3, 0)))
    P.tube((0, 128, 0), (0, 1, -0.6), 0.16, WHITE, (BAY, MAST), across=((0.0014, 0, 0), (0, 0, 0.18)))
    for u, w in ((0.97, 0.1), (0.62, 0.1), (0.3, 0.08)): P.tube((0, 1, -0.5), (0, u, 0.3), w, STEEL, (MAST, ROOF), across=rad(w), glow=0.12)
    P.face([(-0.006, 1.0, 0.2), (0.006, 1.0, 0.2), (0.006, 1.0, 0.9), (-0.006, 1.0, 0.9)], rgb('#ff5a46') * 1.5, IN, glow=1, kind=MAST)
    return P


# ---------- what stands in one place ----------
def extras():
    P = Part('extras', False)
    X = lambda A, s, r, y: (math.sin(A) * r + math.cos(A) * s, y, math.cos(A) * r - math.sin(A) * s)      # s metres across at angle A
    curve = lambda A, s, r, y: (math.sin(A + s / r) * r, y, math.cos(A + s / r) * r)
    def quad(A, pts, col, look, at=curve, **o):
        t = np.array([math.cos(A), 0, -math.sin(A)]); out = np.array([math.sin(A), 0, math.cos(A)])
        P.face([at(A, *p) for p in pts], col, t * look[0] + np.array([0, look[1], 0]) + out * look[2], **o)
    IN, OUT, UP, DOWN = (0, 0, -1), (0, 0, 1), (0, 1, 0), (0, -1, 0)
    def wall(A, r, s0, s1, y0, y1, col, look=IN, n=1, **o):
        for i in range(n): quad(A, [(lerp(s0, s1, i / n), r, y0), (lerp(s0, s1, (i + 1) / n), r, y0), (lerp(s0, s1, (i + 1) / n), r, y1), (lerp(s0, s1, i / n), r, y1)], col, look, **o)
    def floor(A, s0, s1, r0, r1, y, col, look=UP, n=1, y1=None, **o):
        for i in range(n): quad(A, [(lerp(s0, s1, i / n), r0, y), (lerp(s0, s1, (i + 1) / n), r0, y), (lerp(s0, s1, (i + 1) / n), r1, y if y1 is None else y1), (lerp(s0, s1, i / n), r1, y if y1 is None else y1)], col, look, **o)
    def block(A, s0, s1, r0, r1, y0, y1, col, n=1, top=True, **o):
        wall(A, r0, s0, s1, y0, y1, col, IN, n, **o); wall(A, r1, s0, s1, y0, y1, col, OUT, n, **o)
        for s, d in ((s0, -1), (s1, 1)): quad(A, [(s, r0, y0), (s, r1, y0), (s, r1, y1), (s, r0, y1)], col, (d, 0, 0), **o)
        if top: floor(A, s0, s1, r0, r1, y1, col, UP, n, **o)
    PAV = 1.5 * math.pi

    # the pavilion: the players' balcony, over the last two rows of the lower tier
    H, cream, red = 15.5, rgb('#efe6d0'), BRICK
    r0, r1, fy = 85.4, 90.25, 13.05
    floor(PAV, -H, H, r0, r1, fy, rgb('#9a7a58'), UP, 6); wall(PAV, r0, -H, H, 10.6, fy, cream, IN, 6); floor(PAV, -H, H, r0, r0 + 2, 10.6, cream * 0.7, DOWN, 6)
    for s in (-H, H): quad(PAV, [(s, r0, 10.6), (s, r1, 10.6), (s, r1, fy), (s, r0, fy)], cream, (math.copysign(1, s), 0, 0))
    wall(PAV, r0, -H, H, fy + 1.02, fy + 1.12, WHITE, IN, 6); floor(PAV, -H, H, r0, r0 + 0.14, fy + 1.12, WHITE, UP, 6)
    n = 62
    for i in range(n): s = lerp(-H, H, (i + 0.5) / n); wall(PAV, r0 + 0.02, s - 0.055, s + 0.055, fy, fy + 1.02, WHITE, IN, group=BASE if i % 2 else FINE)
    for i in range(7):                                                       # posts, and warm rooms behind tall windows
        s = lerp(-H, H, i / 6); block(PAV, s - 0.16, s + 0.16, r0 + 0.1, r0 + 0.42, fy, 15.6, WHITE, top=False)
        if i < 6:
            m = s + H / 6; wall(PAV, r1 - 0.06, s + 0.3, 2 * m - s - 0.3, fy, 15.6, [WARM * 0.8, WARM * 0.8, WARM * 1.25, WARM * 1.25], IN, 1, glow=1.05)
            for k in (-1.2, 0, 1.2): wall(PAV, r1 - 0.12, m + k - 0.05, m + k + 0.05, fy, 15.6, WHITE, IN)
            wall(PAV, r1 - 0.11, s + 0.3, 2 * m - s - 0.3, fy + 1.75, fy + 1.85, WHITE, IN)
            for k in range(4):                                               # chairs
                c = m - 1.8 + k * 1.2; block(PAV, c - 0.3, c + 0.3, 87.6, 88.1, fy, fy + 0.5, WHITE); wall(PAV, 88.12, c - 0.3, c + 0.3, fy + 0.5, fy + 1.15, WHITE, IN); wall(PAV, 88.16, c - 0.3, c + 0.3, fy + 0.5, fy + 1.15, WHITE, OUT, group=FINE)
        wall(PAV, r1 - 0.08, s - 0.3, s + 0.3, fy, 15.6, red, IN)

    # its long room, behind the top row
    r, hw, y0, y1 = 109.6, 25.5, 32, 38.6
    n = 11; pane = 2 * hw / n
    for i in range(n):
        a = -hw + i * pane; mid = a + pane / 2; w = pane / 2 - 0.62
        for lo, hi in ((a, mid - w), (mid + w, a + pane)): wall(PAV, r, lo, hi, y0, y1, red)
        wall(PAV, r, mid - w, mid + w, y0, y0 + 0.7, red); arc = [(mid + w * math.cos(t), y0 + 4.6 + w * 0.8 * math.sin(t)) for t in (math.pi * k / 6 for k in range(7))]
        for (s0, h0), (s1, h1) in zip(arc, arc[1:]):
            quad(PAV, [(s0, r, h0), (s1, r, h1), (s1, r, y1), (s0, r, y1)], red, IN); quad(PAV, [(s0, r + 0.5, y0 + 4.6), (s1, r + 0.5, y0 + 4.6), (s1, r + 0.5, h1), (s0, r + 0.5, h0)], WARM * 1.1, IN, glow=1.05)
            quad(PAV, [(s0, r - 0.06, h0), (s1, r - 0.06, h1), (mid + (s1 - mid) * 1.14, r - 0.06, h1 + 0.22), (mid + (s0 - mid) * 1.14, r - 0.06, h0 + 0.22)], cream, IN)
        wall(PAV, r + 0.5, mid - w, mid + w, y0 + 0.7, y0 + 4.6, [WARM * 0.75, WARM * 0.75, WARM * 1.1, WARM * 1.1], IN, glow=1.05)
        for k in (-0.34, 0.34): wall(PAV, r + 0.44, mid + k * w * 1.0 - 0.05, mid + k * w + 0.05, y0 + 0.7, y0 + 5.2, WHITE, IN)
        for h in (2.2, 3.5): wall(PAV, r + 0.43, mid - w, mid + w, y0 + h, y0 + h + 0.09, WHITE, IN)
        block(PAV, a - 0.22, a + 0.22, r - 0.28, r, y0, y1, cream, top=False)
    block(PAV, hw - 0.22, hw + 0.22, r - 0.28, r, y0, y1, cream, top=False)
    block(PAV, -hw - 0.4, hw + 0.4, r - 0.55, r + 3, y1, y1 + 0.55, cream, 10); floor(PAV, -hw - 0.4, hw + 0.4, r - 0.55, r, y1, cream * 0.7, DOWN, 10)
    for s in (-hw, hw): quad(PAV, [(s, r, y0), (s, 113, y0), (s, 113, y1), (s, r, y1)], red, (math.copysign(1, s), 0, 0))
    g = 7.2                                                                  # a gable over the middle, with a round window
    quad(PAV, [(-g, r - 0.5, y1 + 0.55), (g, r - 0.5, y1 + 0.55), (0, r - 0.5, y1 + 3.7)], cream, IN)
    for s in (-1, 1): quad(PAV, [(s * (g + 0.5), r - 0.7, y1 + 0.5), (0, r - 0.7, y1 + 4.1), (0, r + 3, y1 + 4.1), (s * (g + 0.5), r + 3, y1 + 0.5)], SLATE, (s, 1, 0)); quad(PAV, [(s * (g + 0.5), r - 0.7, y1 + 0.5), (0, r - 0.7, y1 + 4.1), (0, r - 0.7, y1 + 3.65), (s * (g - 0.3), r - 0.7, y1 + 0.5)], WHITE, IN)
    disc = lambda s, r_, y, R, col, n=12, look=IN, **o: [quad(PAV, [(s, r_, y), (s + R * math.sin(math.tau * i / n), r_, y + R * math.cos(math.tau * i / n)), (s + R * math.sin(math.tau * (i + 1) / n), r_, y + R * math.cos(math.tau * (i + 1) / n))], col, look, **o) for i in range(n)]
    disc(0, r - 0.55, y1 + 1.75, 0.85, WARM * 1.2, glow=1)
    # its clock tower, outside, through the gap behind the roof
    c, t = 122.0, 3.6
    for look, pts in ((IN, [(-t, c - t), (t, c - t)]), (OUT, [(-t, c + t), (t, c + t)]), ((-1, 0, 0), [(-t, c - t), (-t, c + t)]), ((1, 0, 0), [(t, c - t), (t, c + t)])):
        (s0, a0), (s1, a1) = pts; side = lambda y0_, y1_, col, k=1.0, **o: quad(PAV, [(s0 * k, c + (a0 - c) * k, y0_), (s1 * k, c + (a1 - c) * k, y0_), (s1 * k, c + (a1 - c) * k, y1_), (s0 * k, c + (a0 - c) * k, y1_)], col, look, X, **o)
        for lo, hi, col, k in ((0, 30, red, 1), (30, 31.2, cream, 1.08), (31.2, 52, red, 1), (52, 53.2, cream, 1.12), (53.2, 61.5, red, 1), (61.5, 62.8, cream, 1.15)): side(lo, hi, col, k)
        at = lambda u, y, k: ((lerp(s0, s1, u)) * k, c + (lerp(a0, a1, u) - c) * k, y)
        for u0 in (0.24, 0.6): quad(PAV, [at(u0, 40, 1.01), at(u0 + 0.16, 40, 1.01), at(u0 + 0.16, 49, 1.01), at(u0, 49, 1.01)], WARM, look, X, glow=0.9)
        n = 16; dial = lambda R, a_: at(0.5 + R * math.sin(a_) / (2 * t), 57.3 + R * math.cos(a_), 1.0)
        for i in range(n): quad(PAV, [(p[0], p[1], p[2]) if False else at(0.5 + q[0] / (2 * t), 57.3 + q[1], 1.02) for q in ((0, 0), (3.1 * math.sin(math.tau * i / n), 3.1 * math.cos(math.tau * i / n)), (3.1 * math.sin(math.tau * (i + 1) / n), 3.1 * math.cos(math.tau * (i + 1) / n)))], rgb('#fff6dd') * 1.05, look, X, glow=1)
        for i in range(12):
            a_ = math.tau * i / 12; e = 0.13; q = [(2.25, -e), (2.25, e), (2.85, e), (2.85, -e)]
            quad(PAV, [at(0.5 + (R * math.sin(a_) + d * math.cos(a_)) / (2 * t), 57.3 + R * math.cos(a_) - d * math.sin(a_), 1.03) for R, d in q], DARK, look, X, glow=0.2)
        for a_, L, e in ((math.tau * 10.15 / 12, 1.6, 0.17), (math.tau * 9 / 60, 2.4, 0.12)):       # nine minutes past ten
            a_ = a_ if look != OUT and look != (1, 0, 0) else -a_
            quad(PAV, [at(0.5 + (R * math.sin(a_) + d * math.cos(a_)) / (2 * t), 57.3 + R * math.cos(a_) - d * math.sin(a_), 1.04) for R, d in ((-0.4, -e), (-0.4, e), (L, e), (L, -e))], DARK, look, X, glow=0.2)
        quad(PAV, [at(0, 62.8, 1.15), at(1, 62.8, 1.15), (0, c, 71)], SLATE * 1.3, tuple(np.add(look, (0, 0.6, 0))), X)
    P.tube(X(PAV, 0, c, 70.6), X(PAV, 0, c, 77), 0.1, WHITE)

    # the way down to the middle: white fences each side of the aisle
    for s in (-1, 1):
        for i in range(1, 11):
            pit, up = 16 / 13, 10.8 / 12; ra, rb = 72 + pit * i, 72 + pit * (i + 1); ya = 2.2 + up * i
            quad(PAV, [(s * 1.0, ra, ya + 0.95), (s * 1.0, rb, ya + up + 0.95), (s * 1.0, rb, ya + up + 1.08), (s * 1.0, ra, ya + 1.08)], WHITE, (s, 0, 0)); quad(PAV, [(s * 0.98, ra, ya + 0.95), (s * 0.98, rb, ya + up + 0.95), (s * 0.98, rb, ya + up + 1.08), (s * 0.98, ra, ya + 1.08)], WHITE, (-s, 0, 0))
            for k in (0.2, 0.7): m = lerp(ra, rb, k); h = lerp(ya, ya + up, k); P.tube(curve(PAV, s, m, ya), curve(PAV, s, m, h + 1), 0.05, WHITE, group=FINE)
        P.tube(curve(PAV, s * 1.1, 72, 0), curve(PAV, s * 1.1, 72, 3.6), 0.12, WHITE, caps=True)

    # two dugouts: a bench under a curved clear roof
    for side in (-1, 1):
        A = PAV + side * 13.5 / 71; L = 5.2; team = SEAT2 if side < 0 else SEAT
        block(A, -L, L, 70.15, 71.9, 0.03, 0.22, PALE, 3)
        prof = [(71.9, 0.2), (71.95, 1.5), (71.7, 2.35), (71.1, 2.75), (70.35, 2.8)]
        for (ra, ya), (rb, yb) in zip(prof, prof[1:]):
            for i in range(4):
                s0, s1 = lerp(-L, L, i / 4), lerp(-L, L, (i + 1) / 4); q = [(s0, ra, ya), (s1, ra, ya), (s1, rb, yb), (s0, rb, yb)]; look = np.array([0, rb * 0 - (ra - rb) * 0 + (71.0 - (ra + rb) / 2) * 0 - 0, 0])
                inward = (0, 1.4 - (ya + yb) / 2, 71 - (ra + rb) / 2 - 0.3); quad(A, q, rgb('#8fb4d8'), inward, glow=0.15); quad(A, q, rgb('#8fb4d8'), tuple(-v for v in inward))
            for i in range(5): s = lerp(-L, L, i / 4); P.tube(curve(A, s, ra - 0.02, ya), curve(A, s, rb - 0.02, yb), 0.05, WHITE)
        for i in range(10):
            s = lerp(-L, L, (i + 0.5) / 10); block(A, s - 0.36, s + 0.36, 71.0, 71.5, 0.22, 0.75, team); wall(A, 71.5, s - 0.36, s + 0.36, 0.75, 1.5, team); wall(A, 71.56, s - 0.36, s + 0.36, 0.75, 1.5, team, OUT, group=FINE)
        wall(A, 70.36, -L, L, 2.7, 2.86, WHITE, IN, 3, glow=0.4)

    # sight screens: black slats in a frame on wheels
    for A in (0, math.pi):
        out = lambda s, r_, y: X(A, s, r_, y)
        for i in range(8): y = 0.55 + i * 0.73; quad(A, [(-7.4, 70.5, y), (7.4, 70.5, y), (7.4, 70.5, y + 0.66), (-7.4, 70.5, y + 0.66)], rgb('#0f121b'), IN, X)
        quad(A, [(-7.4, 70.56, 0.5), (7.4, 70.56, 0.5), (7.4, 70.56, 6.4), (-7.4, 70.56, 6.4)], rgb('#0b0d14'), IN, X); quad(A, [(-7.4, 70.7, 0.5), (7.4, 70.7, 0.5), (7.4, 70.7, 6.4), (-7.4, 70.7, 6.4)], rgb('#1a1e2b'), OUT, X)
        for s in (-7.5, 7.5): P.tube(out(s, 70.6, 0.3), out(s, 70.6, 6.5), 0.09, rgb('#23283a'))
        for y in (0.45, 6.45): P.tube(out(-7.5, 70.6, y), out(7.5, 70.6, y), 0.09, rgb('#23283a'))
        for s in (-5.5, -1.8, 1.8, 5.5):
            P.tube(out(s, 70.75, 5.4), out(s, 71.8, 0.3), 0.06, rgb('#23283a'))
            for i in range(8): a, b = math.tau * i / 8, math.tau * (i + 1) / 8; quad(A, [(s, 70.42, 0.3), (s + 0.3 * math.sin(a), 70.42, 0.3 + 0.3 * math.cos(a)), (s + 0.3 * math.sin(b), 70.42, 0.3 + 0.3 * math.cos(b))], rgb('#2a2f40'), IN, X)
        # the seats behind them are covered up
        for i in range(6): y = 2.2 + 0.9 * i + 0.95; ra = 72.1 + 16 / 13 * i; floor(A, -8.2, 8.2, ra, ra + 16 / 13, y, rgb('#22305e' if i % 2 else '#1a2549'), UP, 4, y + 0.9)
        wall(A, 72.1, -8.2, 8.2, 2.2, 3.15, rgb('#161c2f'), IN, 4)

    # the heavy roller, the covers on their wheels, and the ropes' trolley
    A = 0.9; drum = lambda s0, s1, r_, y, R, col, n=14: [quad(A, [(s0, r_ + R * math.sin(a), y + R * math.cos(a)), (s1, r_ + R * math.sin(a), y + R * math.cos(a)), (s1, r_ + R * math.sin(b), y + R * math.cos(b)), (s0, r_ + R * math.sin(b), y + R * math.cos(b))], col if i % 7 else col * 0.7, (0, math.cos((a + b) / 2), math.sin((a + b) / 2)), X) for i in range(n) for a, b in [(math.tau * i / n, math.tau * (i + 1) / n)]] + [quad(A, [(s, r_, y), (s, r_ + R * math.sin(math.tau * i / n), y + R * math.cos(math.tau * i / n)), (s, r_ + R * math.sin(math.tau * (i + 1) / n), y + R * math.cos(math.tau * (i + 1) / n))], col * 0.8, (d, 0, 0), X) for s, d in ((s0, -1), (s1, 1)) for i in range(n)]
    drum(-1.1, 1.1, 70.75, 0.75, 0.72, rgb('#8f9399')); block(A, -1.3, -1.15, 70.3, 71.4, 0.5, 1.1, rgb('#2f7a46')); block(A, 1.15, 1.3, 70.3, 71.4, 0.5, 1.1, rgb('#2f7a46')); block(A, -1.3, 1.3, 71.25, 71.6, 0.9, 1.15, rgb('#2f7a46'))
    for A in (0.62, 0.7, -0.66, -0.74, 2.45, 3.75):
        L = 2.4; prof = [(69.98, 0.55), (70.3, 1.35), (70.9, 1.62), (71.5, 1.35), (71.85, 0.55)]
        for (ra, ya), (rb, yb) in zip(prof, prof[1:]): quad(A, [(-L, ra, ya), (L, ra, ya), (L, rb, yb), (-L, rb, yb)], rgb('#e8edf2'), (0, 1, ((ra + rb) / 2 - 70.9)), X)
        for s in (-1, 1): quad(A, [(s * L, 69.98, 0.55), (s * L, 70.9, 1.62), (s * L, 71.85, 0.55)], rgb('#c9d2da'), (s, 0, 0), X)
        block(A, -L, L, 70.0, 71.8, 0.3, 0.55, rgb('#3b4256'))
    return P


def tower():
    """A floodlight: a lattice mast and a head of lamps, looking along +z from the middle of its head's height, 69 m up."""
    P = Part('tower', False); H, n = 62.0, 9; wide = lambda t: lerp(3.1, 1.15, t ** 0.8)
    levels = [H * (1 - (1 - i / n) ** 1.25) for i in range(n + 1)]
    corner = lambda y, i: ((-1 if i in (0, 3) else 1) * wide(y / H), y, (-1 if i < 2 else 1) * wide(y / H))
    for a, b in zip(levels, levels[1:]):
        for i in range(4):
            j = (i + 1) % 4; P.tube(corner(a, i), corner(b, i), 0.24, STEEL); P.tube(corner(b, i), corner(b, j), 0.1, STEEL)
            P.tube(corner(a, i), corner(b, j), 0.1, STEEL); P.tube(corner(a, j), corner(b, i), 0.1, STEEL, group=FINE)
    for y in (22.0, 44.0): P.box((-2.9, y, -2.9), (2.9, y + 0.25, 2.9), SLATE)
    tilt = 0.5; at = (0, 69, 0); c, s = math.cos(tilt), math.sin(tilt)
    go = lambda x, y, z: (x, 69 + y * c - z * s, y * s + z * c)
    lookf = lambda d: (d[0], d[1] * c - d[2] * s, d[1] * s + d[2] * c)
    def quad(p, col, d, **o): P.face([go(*q) for q in p], col, lookf(d), **o)
    def bar(a, b, w, col, **o): P.tube(go(*a), go(*b), w, col, **o)
    X, Y = 8.6, 5.2
    quad([(-X, -Y, -0.5), (X, -Y, -0.5), (X, Y, -0.5), (-X, Y, -0.5)], SLATE, (0, 0, -1)); quad([(-X, -Y, -0.4), (X, -Y, -0.4), (X, Y, -0.4), (-X, Y, -0.4)], DARK, (0, 0, 1))
    for y in (-Y, -Y / 2, 0, Y / 2, Y): bar((-X, y, -0.7), (X, y, -0.7), 0.14, STEEL)
    for x in (-X, -X / 2, 0, X / 2, X): bar((x, -Y, -0.75), (x, Y, -0.75), 0.16, STEEL)
    for i in range(4): x = lerp(-X, X, i / 3); bar((x * 0.98, -Y, -0.8), (x * 0.3, -Y - 4, -2.2), 0.14, STEEL)
    quad([(-X, -Y - 0.1, 0.9), (X, -Y - 0.1, 0.9), (X, -Y - 0.1, -0.5), (-X, -Y - 0.1, -0.5)], SLATE, (0, 1, 0)); bar((-X, -Y + 0.9, 0.9), (X, -Y + 0.9, 0.9), 0.05, STEEL)
    for i in range(8):
        for j in range(5):                                                   # forty lamps, each in its own shade
            x, y, R = (i - 3.5) * 2.1, (j - 2) * 2.05, 0.92; k = 8
            ring = lambda r_, z: [(x + r_ * math.sin(math.tau * (m + 0.5) / k), y + r_ * math.cos(math.tau * (m + 0.5) / k), z) for m in range(k)]
            a, b, d = ring(R, 0.55), ring(R * 0.62, -0.3), ring(R * 0.8, 0.12)
            for m in range(k):
                q = (m + 1) % k; mid = np.subtract(np.add(a[m], a[q]), (2 * x, 2 * y, 0))
                quad([a[m], a[q], b[q], b[m]], PALE, (mid[0], mid[1], 0), group=FINE); quad([a[m], a[q], d[q], d[m]], LAMP, (-mid[0], -mid[1], 0.3), glow=0.55, group=FINE)
                if m < k - 2: quad([d[0], d[m + 1], d[m + 2]], rgb('#fffdf4') * 2.0, (0, 0, 1), glow=1)
    return P


def screen():
    """The frame of a big screen at the +z end. The page puts the picture in it: 33 by 16.5 metres at height 52.4, 108.2 from the middle."""
    P = Part('screen', False); X, lo, hi, z = 17.4, 43.4, 61.4, 108.35
    P.box((-X, lo, z), (X, hi, 110), rgb('#151b2c'))
    for a, b in (((-X, lo - 0.5, z - 0.5), (X, lo + 0.45, z + 1)), ((-X, hi - 0.45, z - 0.5), (X, hi + 0.5, z + 1)), ((-X - 0.6, lo - 0.5, z - 0.5), (-X + 0.75, hi + 0.5, z + 1)), ((X - 0.75, lo - 0.5, z - 0.5), (X + 0.6, hi + 0.5, z + 1))): P.box(a, b, rgb('#3a4560'))
    P.box((-X, hi + 0.5, z - 0.2), (X, hi + 0.62, z + 0.2), FIN * 1.5, glow=1, sides='zYZ')
    for s in (-1, 1):
        for i, x in enumerate((5.5, 15.5)):
            P.tube((s * x, 32, 111), (s * x, hi, 111.2), 0.34, STEEL); P.tube((s * x, 32, 114.4), (s * x, hi - 4, 111.4), 0.26, STEEL)
            for j in range(6): a, b = lerp(33, hi - 5, j / 6), lerp(33, hi - 5, (j + 1) / 6); P.tube((s * x, a, 111 if j % 2 else lerp(114.4, 111.6, j / 6)), (s * x, b, lerp(114.4, 111.6, (j + 1) / 6) if j % 2 else 111), 0.12, STEEL)
        for j in range(8): P.box((s * (X + 1.7) - 0.65, 58.6 - j * 1.15, 107.3 + 0.05 * j * j * 0.3), (s * (X + 1.7) + 0.65, 59.6 - j * 1.15, 108.5 + 0.05 * j * j * 0.3), rgb('#20263a'))      # loudspeakers
        P.tube((s * (X + 1.7), 60.4, 108), (s * X, 60.4, 109), 0.12, STEEL)
    for j in range(5): a, b = lerp(-15.5, 15.5, j / 5), lerp(-15.5, 15.5, (j + 1) / 5); P.tube((a, 34 if j % 2 else 43, 111), (b, 43 if j % 2 else 34, 111), 0.14, STEEL)
    P.box((-X, lo - 0.75, z - 1.9), (X, lo - 0.6, z - 0.4), SLATE); P.tube((-X, lo + 0.3, z - 1.9), (X, lo + 0.3, z - 1.9), 0.05, STEEL)
    return P


# ---------- light ----------
FLIP = np.array(((1, 0, 0), (0, 0, -1), (0, 1, 0)), float)                   # the page's axes to Blender's


def corners(part, A=0.0, turn=None):
    """Every face's corners in page metres."""
    out = []
    for f in part.faces:
        P = np.array([world(k, A, p) for k, p in zip(f['k'], f['p'])]) if part.polar else np.array(f['p'])
        out.append(P if turn is None else P @ turn.T)
    return out


def mesh(name, polys, cols=None, glows=None):
    n = [len(p) for p in polys]; V = np.concatenate(polys) @ FLIP.T; me = bpy.data.meshes.new(name)
    me.vertices.add(len(V)); me.vertices.foreach_set('co', V.astype('f').ravel()); me.loops.add(len(V)); me.loops.foreach_set('vertex_index', np.arange(len(V), dtype='i'))
    me.polygons.add(len(n)); me.polygons.foreach_set('loop_start', np.concatenate([[0], np.cumsum(n)[:-1]]).astype('i')); me.update(calc_edges=True)
    if cols is not None:
        for key, C in (('albedo', cols), ('glow', glows)): me.color_attributes.new(key, 'FLOAT_COLOR', 'POINT').data.foreach_set('color', np.c_[np.concatenate(C), np.ones(len(V))].astype('f').ravel())
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o


def material(name, emit):
    m = bpy.data.materials.new(name); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); out = t.nodes.new('ShaderNodeOutputMaterial'); d = t.nodes.new('ShaderNodeBsdfDiffuse')
    if not emit: t.links.new(d.outputs[0], out.inputs[0]); return m
    a, e, add, g = t.nodes.new('ShaderNodeVertexColor'), t.nodes.new('ShaderNodeEmission'), t.nodes.new('ShaderNodeAddShader'), t.nodes.new('ShaderNodeVertexColor'); a.layer_name, g.layer_name = 'albedo', 'glow'
    t.links.new(a.outputs[0], d.inputs[0]); t.links.new(g.outputs[0], e.inputs[0]); e.inputs[1].default_value = 0.8
    t.links.new(d.outputs[0], add.inputs[0]); t.links.new(e.outputs[0], add.inputs[1]); t.links.new(add.outputs[0], out.inputs[0]); return m


ry = lambda a: np.array(((math.cos(a), 0, math.sin(a)), (0, 1, 0), (-math.sin(a), 0, math.cos(a))))
TOWERS = [math.radians(d) for d in (45, 135, 225, 315)]
stand = lambda A: (ry(A + math.pi), np.array((math.sin(A) * 124, 0, math.cos(A) * 124)))


def light_up(parts):
    """The light on each face's corners, by Blender: for the bay once for each place in a quarter, for the others where they stand."""
    from mathutils import Vector
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
    sc.render.engine = 'CYCLES'; use(sc); sc.cycles.samples = 24 if QUICK else 90; sc.cycles.max_bounces = sc.cycles.diffuse_bounces = 1 if QUICK else 3
    b, x, t, s = parts; polys, cols, glows = [], [], []
    def stood(part, A=0.0, turn=None, move=None, mirror=False):
        for f, P in zip(part.faces, corners(part, A, turn)):
            if f['group'] == COARSE: continue
            polys.append(P if move is None else P + move); c = np.array(f['c']); cols.append(c * (1 if f['glow'] == 0 else 0.4)); glows.append(c * f['glow'])
    for i in range(BAYS): stood(b, (i + 0.5) * W)
    stood(x); stood(s); stood(s, 0, ry(math.pi))
    for A in TOWERS: stood(t, 0, *stand(A))
    solid = mesh('solid', polys, cols, glows); solid.data.materials.append(material('solid', True))
    g = np.linspace(0, math.tau, 65)[:-1]; grass = mesh('grass', [np.c_[np.sin(g) * 69.5, 0 * g, np.cos(g) * 69.5][::1], np.c_[np.sin(g) * 700, 0 * g - 0.6, np.cos(g) * 700]], [np.tile([0.075, 0.27, 0.045], (64, 1)), np.tile([0.02, 0.03, 0.05], (64, 1))], [np.zeros((64, 3))] * 2)
    grass.data.materials.append(solid.data.materials[0])

    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (0.2, 0.24, 0.5, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 0.55
    for A in TOWERS:
        l = bpy.data.lights.new('l', 'AREA'); l.shape = 'RECTANGLE'; l.size, l.size_y = 17, 10; l.energy = 215000; l.color = (1, 0.96, 0.88); l.spread = math.radians(150); o = bpy.data.objects.new('l', l); sc.collection.objects.link(o)
        p = Vector(FLIP @ np.array((math.sin(A) * 122.6, 69, math.cos(A) * 122.6))); o.location = p; o.rotation_euler = (Vector((0, 0, 4)) - p).to_track_quat('-Z', 'Y').to_euler()

    # what is measured: each face, drawn in a little from its edges and lifted off its own surface, so corners aren't lost in the dark where walls meet
    jobs = [(b, corners(b, (i + 0.5) * W)) for i in range(BAYS // 4)] + [(x, corners(x)), (t, [P @ stand(TOWERS[0])[0].T + stand(TOWERS[0])[1] for P in corners(t)]), (s, corners(s))]
    pts = []
    for _, faces in jobs:
        for P in faces:
            n = np.cross(P[1] - P[0], P[2] - P[0]); n = n / (np.linalg.norm(n) + 1e-9); pts.append(P + (P.mean(0) - P) * 0.16 + n * 0.03)
    probe = mesh('probe', pts); probe.data.materials.append(material('probe', False)); probe.data.color_attributes.new('light', 'FLOAT_COLOR', 'POINT'); probe.data.color_attributes.active_color = probe.data.color_attributes['light']
    probe.visible_diffuse = probe.visible_shadow = probe.visible_glossy = probe.visible_transmission = False
    probe.select_set(True); bpy.context.view_layer.objects.active = probe
    bk = sc.render.bake; bk.use_pass_direct = bk.use_pass_indirect = True; bk.use_pass_color = False
    bpy.ops.object.bake(type='DIFFUSE', target='VERTEX_COLORS', pass_filter={'DIRECT', 'INDIRECT'})
    L = np.empty(len(probe.data.vertices) * 4, 'f'); probe.data.color_attributes['light'].data.foreach_get('color', L); L = L.reshape(-1, 4)[:, :3].astype(float); out, i = [], 0
    for part, faces in jobs:
        n = sum(len(P) for P in faces); out.append(L[i:i + n]); i += n
    print('light: middle', np.percentile(L, [5, 25, 50, 75, 95]).round(3))
    return np.stack(out[:BAYS // 4], 1), out[-3][:, None], out[-2][:, None], out[-1][:, None]      # corners x places x rgb


# ---------- writing it down ----------
srgb = lambda c: np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055)
b64 = lambda a: base64.b64encode(a.tobytes()).decode()


def pack(part, L):
    """Corners that share a place, a colour and a direction become one. Order: phones only, everybody, computers only."""
    i, rows, faces = 0, {}, []
    P3 = [np.array([part.flat(k, p) for k, p in zip(f['k'], f['p'])]) for f in part.faces]
    for f, P in zip(part.faces, P3):
        n = np.cross(P[1] - P[0], P[2] - P[0]); n = n / (np.linalg.norm(n) + 1e-9); ids = []
        for j in range(len(P)):
            key = (f['group'], f['k'][j], *(round(v * 400) for v in P[j]), *(round(v * 200) for v in f['c'][j]), f['soft'] or tuple(round(v * 3) for v in n), f['glow'])
            r = rows.setdefault(key, dict(k=f['k'][j], p=f['p'][j], c=f['c'][j], glow=f['glow'], g=f['group'], L=[])); r['L'].append(L[i]); ids.append(key); i += 1
        faces.append((f['group'], ids))
    order = sorted(rows, key=lambda q: ({COARSE: 0, BASE: 1, FINE: 2}[q[0]], q[1])); where = {q: i for i, q in enumerate(order)}
    pos, kind = np.array([rows[q]['p'] for q in order]), np.array([rows[q]['k'] for q in order], 'u1'); light = np.array([np.mean(rows[q]['L'], 0) for q in order])
    c, glow = np.array([rows[q]['c'] for q in order]), np.array([rows[q]['glow'] for q in order])[:, None]; mean = light.mean(1)
    col = c * mean * np.where(glow > 0.4, 0.15, 1) + c * glow; grey = lambda v: v @ np.array([0.25, 0.6, 0.15])
    vary = np.where(glow > 0.4, 1, grey(light) / np.maximum(grey(mean)[:, None], 1e-6))
    tri = []; counts = {}
    for g in (COARSE, BASE, FINE):
        for q in (f[1] for f in faces if f[0] == g):
            for j in range(1, len(q) - 1): tri.append((where[q[0]], where[q[j]], where[q[j + 1]]))
        counts[g] = len(tri) * 3
    scale = np.abs(pos).max(0); out = dict(size=[round(float(v), 6) for v in scale], position=b64(np.round(pos / scale * 32767).astype('<i2')), color=b64(np.round(np.clip(srgb(np.clip(col / TOP, 0, 1)), 0, 1) * 255).astype('u1')), index=b64(np.array(tri, '<u2').ravel()),
        coarse=counts[COARSE], base=counts[BASE], fine=counts[FINE])
    if part.polar: out |= dict(kind=b64(kind), light=b64(np.round(np.clip(vary, 0, 2) * 127).astype('u1')))
    assert len(order) < 65536
    print(f'{part.name}: {len(order)} corners; triangles: phone {counts[BASE] // 3}, computer {(counts[FINE] - counts[COARSE]) // 3}; brightest {np.percentile(col, 99):.2f}; {sum(len(v) for v in out.values() if isinstance(v, str)) // 1024} KB')
    return out


def seat_light(L, part):
    """How bright each row is, at five places across each bay of a quarter: the crowd is lit by it."""
    P = [f for f in part.faces]; pts, val, i = [], [], 0
    for f in P:
        for j in range(len(f['p'])):
            if f['k'][j] == BAY and f['glow'] == 0 and f['group'] == BASE and (np.allclose(f['c'][j], SEAT) or np.allclose(f['c'][j], SEAT2)): pts.append((f['p'][j][0] * f['p'][j][1], min(f['p'], key=lambda q: q[2])[2] - 0.34)); val.append(L[i])
            i += 1
    pts, val = np.array(pts), np.array(val) * 0.85; out = []
    for t, (r0, y0, r1, y1) in enumerate(TIERS):
        for row in range(ROWS[t]):
            y = lerp(y0, y1, row / (ROWS[t] - 1)); near = np.abs(pts[:, 1] - y) < 0.3
            for q in range(5):
                s = lerp(-0.8, 0.8, q / 4) * W * lerp(r0, r1, row / ROWS[t]) / 2; w = np.exp(-((pts[near, 0] - s) / 3) ** 2) + 1e-6; out.append((val[near] * w[:, None, None]).sum(0) / w.sum())
    return np.array(out)


def main():
    parts = [bay(), extras(), tower(), screen()]; lights = light_up(parts); out = {p.name: pack(p, L) for p, L in zip(parts, lights)}
    seats = seat_light(lights[0], parts[0]); out['bay']['seats'] = b64(np.round(np.clip(seats / TOP, 0, 1) * 255).astype('u1'))
    check = [[k, round(A, 3), p, q, *[round(v, 3) for v in place(k, A, p, q)]] for k, p, q in ((0, 80, 7), (1, 0, 0), (1, 0.5, -2), (1, 1, 0.3), (2, 1, 0.5), (3, 0.4, 0.5)) for A in (0.05, 0.6, 1.2, 4.7)]
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'arena-models.mjs')
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('// The stadium round the 3D ground, with its light. Made by blender/arena_models.py; do not edit by hand. assets/arena.mjs reads it.\n')
        f.write(f'export const TOP = {TOP}, CHECK = {json.dumps(check)};\nexport const ARENA = {{\n')
        for k, v in out.items(): f.write(f'  {k}: {json.dumps(v)},\n')
        f.write('};\n')
    import gzip; raw = open(path, 'rb').read(); print('wrote', path, len(raw) // 1024, 'KB,', len(gzip.compress(raw)) // 1024, 'KB zipped')


main()
