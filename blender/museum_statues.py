"""The bronze batter and bowler of The Long Room: plain figures, nobody's likeness. Used by museum_models.py."""
from museum_kit import *

noise3 = lambda P, s: (np.sin(P[:, 0] * 11.3 * s + 1.7 * np.sin(P[:, 1] * 7.1 * s)) + np.sin(P[:, 1] * 9.7 * s + 1.3 * np.sin(P[:, 2] * 8.3 * s)) + np.sin(P[:, 2] * 10.9 * s + 1.9 * np.sin(P[:, 0] * 6.7 * s))) / 3


def cloth(g, parts, folds, faces, voxel=0.012, by=4, weave=0.0):
    """One garment with creases. folds: (middle, how far, how deep, the way they repeat, how often per metre)."""
    P, F = blob(parts, voxel, by, faces); P = np.array(P); p, n, t, old = finish(P, F, 180); N = np.zeros_like(P); N[old] = n; d = np.zeros(len(P)); w = noise3(P, 1.0)
    for c, reach, deep, way, often in folds:
        q = P - np.array(c); way = np.array(way, float) / np.linalg.norm(way); fade = np.exp(-(q ** 2).sum(1) / (2 * reach * reach)); x = q @ way * often * math.pi + 2.3 * w + 1.1 * noise3(P, 2.1); d += deep * fade * ((1 - np.abs(np.sin(x))) ** 1.6 * 1.9 - 0.75)
    g.add(P + N * d[:, None], F, 80)


def head(g, c, turn, tilt=0.0, faces=1500):
    """A capped head: brow, nose, cheeks, jaw and ears, and no face in particular. Looks along +z before it is turned."""
    with g.at(*c, yaw=turn, pitch=tilt):
        E = lambda x, y, z, a, b, d, r=0, ax='x': egg((x, y, z), (a, b, d), r, ax)
        parts = [E(0, 0.02, -0.008, 0.077, 0.108, 0.098), E(0, -0.045, 0.026, 0.06, 0.062, 0.068), E(0, -0.092, 0.058, 0.028, 0.02, 0.026), E(0, 0.03, 0.074, 0.06, 0.013, 0.02), E(-0.04, -0.028, 0.06, 0.024, 0.026, 0.026), E(0.04, -0.028, 0.06, 0.024, 0.026, 0.026),
                 limb((0, 0.02, 0.09), (0, -0.02, 0.112), 0.0085, 0.0125), E(0.011, -0.027, 0.099, 0.009, 0.008, 0.01), E(-0.011, -0.027, 0.099, 0.009, 0.008, 0.01), E(0, -0.05, 0.087, 0.025, 0.0065, 0.011), E(0, -0.063, 0.084, 0.021, 0.0075, 0.011),
                 E(0.079, -0.008, -0.008, 0.011, 0.032, 0.02, 0.2), E(-0.079, -0.008, -0.008, 0.011, 0.032, 0.02, 0.2), limb((0, -0.2, -0.03), (0, -0.05, -0.02), 0.058, 0.055, seg=18), E(0, 0.0, -0.05, 0.07, 0.08, 0.055)]
        P, F = blob(parts, 0.0062, 2, faces); g.add(P, F, 80)
        rows = []                                                           # the cap: a soft crown and a peak
        for k in range(6): a = math.pi / 2 * k / 5; rows.append((math.cos(a) ** 0.8, math.sin(a)))
        n, V, F = 16, [], []
        for c1, s1 in rows:
            for i in range(n): a = TAU * i / n; V.append((0.093 * c1 * math.sin(a), 0.052 + 0.086 * s1 + 0.012 * math.cos(a) * (1 - s1), -0.008 + 0.114 * c1 * math.cos(a) + 0.01 * s1))
        for j in range(5):
            for i in range(n): m = (i + 1) % n; F.append((j * n + i, j * n + m, j * n + n + m, j * n + n + i))
        V, F = welded(V, F); g.add(V, F, 80); g.ball(0, 0.139, 0.002, 0.009, 8, 5)
        V, F, m = [], [], 12
        for q in ((0.0, 0.0), (0.5, -0.004), (1.0, -0.016), (1.0, -0.022), (0.5, -0.011), (0.0, -0.007)):
            for i in range(m + 1): a = lerp(-1.12, 1.12, i / m); V.append((math.sin(a) * (0.09 - 0.006 * q[0]), 0.062 + q[1] - 0.014 * math.sin(a) ** 2 * q[0], 0.092 * math.cos(a) + 0.075 * q[0] * math.cos(a * 1.3)))
        for j in range(5):
            for i in range(m): b = j * (m + 1) + i; F.append((b, b + m + 1, b + m + 2, b + 1))
        g.add(V, F, 50)


def boot(g, heel, toe, up=(0, 1, 0)):
    """From the heel to the toe, with a sole and spikes' worth of welt."""
    h, t, u = Vector(heel), Vector(toe), Vector(up); d = (t - h).normalized(); s = d.cross(u).normalized(); u = s.cross(d); l = (t - h).length; rows = []
    for x, w, y in ((-0.04, 0.02, 0.05), (-0.03, 0.032, 0.085), (0.02, 0.038, 0.105), (0.2 * l, 0.038, 0.1), (0.42 * l, 0.042, 0.075), (0.68 * l, 0.05, 0.055), (0.88 * l, 0.045, 0.047), (l, 0.03, 0.035), (l + 0.014, 0.014, 0.02)):
        rows.append([h + d * x + s * w * math.cos(a) + u * (0.022 + y * max(0, math.sin(a)) ** 0.75) for a in [math.pi * i / 10 for i in range(11)]])
    n = 11; V = [p for r in rows for p in r]; F = [(j * n + i, (j + 1) * n + i, (j + 1) * n + i + 1, j * n + i + 1) for j in range(len(rows) - 1) for i in range(n - 1)] + [tuple(range(n)), tuple((len(rows) - 1) * n + i for i in range(n))[::-1]]; g.add(V, F, 70)
    line = [(x, w) for x, w in ((-0.047, 0.012), (-0.034, 0.036), (0.02, 0.043), (0.3 * l, 0.04), (0.68 * l, 0.056), (0.9 * l, 0.05), (l + 0.012, 0.025))]; ring = [(x, w) for x, w in line] + [(x, -w) for x, w in line[::-1]]; V = [h + d * x + s * w + u * y for y in (0, 0.024) for x, w in ring]; m = len(ring)
    g.add(V, [(i, i + m, (i + 1) % m + m, (i + 1) % m) for i in range(m)] + [tuple(range(m)), tuple(range(m, 2 * m))[::-1]], 40)


def leg_pad(g, knee, foot, front, reach=0.2):
    """A batting pad: a shell round the shin with ribs, three rolls at the knee, a wing above, and straps behind."""
    k, f = Vector(knee), Vector(foot); d = (f - k).normalized(); o = Vector(front); o = (o - d * o.dot(d)).normalized(); s = d.cross(o); top = k - d * reach; long = (f - top).length; nu, nv, V, F = 22, 14, [], []
    at = lambda u, y, r: top + d * y * long + s * math.sin(u) * r * 0.95 + o * math.cos(u) * r
    for shell in (0, 1):
        for j in range(nv + 1):
            y = j / nv; knee_y = abs(y - reach / long)
            for i in range(nu + 1):
                u = lerp(-1.75, 1.75, i / nu); edge = max(0, abs(u) - 1.3); r = lerp(0.092, 0.074, y) + (0.012 if y < 0.33 else 0); wing = 1 - 0.22 * (y < 0.14) * abs(u / 1.75)
                if shell == 0: r += 0.011 * abs(math.cos(u * 4.5)) ** 0.7 * (1 if knee_y > 0.13 else 0) + (0.024 * abs(math.cos((y - reach / long) * long * math.pi / 0.066)) ** 0.8 if knee_y < 0.13 else 0) - 0.03 * edge
                else: r -= 0.012
                V.append(at(u * wing, y + (0.02 * u * u if j == 0 else 0), r))
    n = nu + 1; m = (nv + 1) * n
    for q in (0, m):
        for j in range(nv):
            for i in range(nu): b = q + j * n + i; F.append((b, b + 1, b + n + 1, b + n) if q else (b, b + n, b + n + 1, b + 1))
    for i in range(nu): F += [(i, i + 1, m + i + 1, m + i), (nv * n + i, m + nv * n + i, m + nv * n + i + 1, nv * n + i + 1)]
    for j in range(nv): a, b = j * n, j * n + nu; F += [(a, m + a, m + a + n, a + n), (b, b + n, m + b + n, m + b)]
    if (V[n * 5 + nu // 2] - at(0, 5 / nv, 0)).dot(o) < 0: F = [q[::-1] for q in F]
    p, nn, t, _ = finish(V, F, 60); c = np.array([tuple(at(0, 0.5, 0))]); F = F if np.sum((p - c) * nn) > 0 else [q[::-1] for q in F]; g.add(V, F, 60)
    for y in (0.16, 0.6, 0.86): g.tube([at(u, y, 0.083 - 0.012 * abs(math.sin(u)) if abs(u) > 2.2 else 0.083) for u in [math.pi + lerp(-1.5, 1.5, i / 9) for i in range(10)]], 0.0075, 5)


def fist(g, c, axis, out, r=0.05):
    """A gloved hand round a handle: four rolls and a thumb."""
    c, a, o = Vector(c), Vector(axis).normalized(), Vector(out); o = (o - a * o.dot(a)).normalized(); s = a.cross(o); parts = [egg(c + o * -0.012, (r * 0.72, r * 0.8, r * 0.72))]
    for i in range(4): q = c + a * (i - 1.5) * r * 0.47; parts.append(limb(q + s * r * 0.75 + o * 0.0, q + s * r * 0.1 + o * r * 0.86, r * 0.3, r * 0.28)); parts.append(limb(q + s * r * 0.1 + o * r * 0.86, q - s * r * 0.62 + o * r * 0.45, r * 0.28, r * 0.24))
    parts.append(limb(c - s * r * 0.55 - a * r * 0.4, c - s * r * 0.2 + a * r * 0.85 + o * r * 0.55, r * 0.3, r * 0.22)); P, F = blob(parts, 0.0055, 1, 420); g.add(P, F, 70)


def batter(g):
    """The end of a drive: weight on the bent front leg, hands high, the bat over the shoulder."""
    g.paint('#ffffff', 0.62, 1); knee, ankle, knee2, ankle2 = (0.44, 0.57, 0.05), (0.42, 0.13, 0.03), (-0.31, 0.55, 0.07), (-0.6, 0.2, 0.03)
    cloth(g, [limb((0.06, 0.96, 0.02), (-0.04, 0.93, 0.02), 0.135, 0.128, 0.9), limb((0.07, 0.9, 0.0), knee, 0.112, 0.085), limb(knee, ankle, 0.082, 0.072), limb((-0.08, 0.91, 0.02), knee2, 0.112, 0.083), limb(knee2, ankle2, 0.08, 0.07)],
          [(knee, 0.12, 0.012, (0.5, 0.8, 0), 14), (knee2, 0.12, 0.012, (-0.5, 0.8, 0), 14), ((0.02, 0.86, 0.02), 0.13, 0.013, (0.7, 0.5, 0.4), 13), ((0.25, 0.75, 0.05), 0.14, 0.007, (0.2, 0.3, 1), 11), ((-0.2, 0.75, 0.05), 0.14, 0.007, (0.2, 0.3, 1), 11), (ankle2, 0.09, 0.009, (-0.6, 0.7, 0), 17), (ankle, 0.08, 0.009, (0, 1, 0), 17)], 2300)
    cloth(g, [limb((0.0, 0.99, 0.01), (0.07, 1.15, 0.03), 0.138, 0.132, 0.86), egg((0.12, 1.29, 0.04), (0.172, 0.2, 0.128), -0.25), limb((0.03, 1.4, -0.1), (0.24, 1.43, 0.14), 0.073, 0.073), limb((0.25, 1.41, 0.12), (0.49, 1.455, 0.155), 0.075, 0.066), limb((0.03, 1.385, -0.08), (0.17, 1.27, 0.18), 0.077, 0.068), limb((0.14, 1.44, 0.04), (0.2, 1.47, 0.06), 0.075, 0.068)],
          [((0.02, 1.02, 0.02), 0.09, 0.013, (0.25, 1, 0.1), 16), ((0.16, 1.2, 0.05), 0.15, 0.011, (0.8, 0.7, 0.2), 10), ((0.36, 1.42, 0.14), 0.09, 0.01, (1, 0.2, 0.2), 16), ((0.1, 1.33, 0.05), 0.1, 0.011, (0.5, -0.5, 0.8), 14), ((0.2, 1.36, 0.1), 0.1, 0.01, (1, -0.6, 0.2), 13)], 2300)
    for a, b, c, r in (((0.46, 1.45, 0.15), (0.555, 1.47, 0.165), (0.655, 1.415, 0.31), 0.046), ((0.15, 1.285, 0.15), (0.21, 1.235, 0.235), (0.56, 1.335, 0.348), 0.047)): P, F = blob([limb(a, b, r, r), limb(b, c, r, 0.031), egg(Vector(b).lerp(Vector(c), 0.3), (0.05, 0.05, 0.05))], 0.009, 3, 380); g.add(P, F, 80)
    up = Vector((0.5, 0.86, -0.12)).normalized(); o = Vector((0.595, 1.265, 0.365)); face = Vector((0.35, 0, 0.94)); face = (face - up * face.dot(up)).normalized(); back = up.cross(face)
    fist(g, o + up * 0.16, up, (0.6, -0.2, 0.75)); fist(g, o + up * 0.065, up, (0.6, -0.2, 0.75)); head(g, (0.315, 1.655, 0.115), 1.2, 0.16)
    leg_pad(g, knee, (0.425, 0.12, 0.035), (1, 0.12, 0.12)); leg_pad(g, knee2, (-0.585, 0.2, 0.035), (0.75, 0.5, 0.25)); boot(g, (0.385, 0.0, 0.015), (0.61, 0.0, 0.08)); boot(g, (-0.665, 0.115, 0.02), (-0.535, -0.01, 0.075), (0.6, 0.75, 0))
    g.tube([o + up * t for t in (0, 0.012, 0.03, 0.2, 0.37)], [0.017, 0.023, 0.019, 0.018, 0.0175], 10); rows = []
    for t, w, e, k in ((0.345, 0.02, 0.012, 0.016), (0.365, 0.03, 0.013, 0.02), (0.385, 0.046, 0.015, 0.026), (0.42, 0.053, 0.017, 0.031), (0.6, 0.054, 0.021, 0.038), (0.78, 0.054, 0.026, 0.048), (0.88, 0.054, 0.024, 0.041), (0.94, 0.052, 0.018, 0.026), (0.957, 0.044, 0.014, 0.018)): rows.append([o + up * t + face * u * w + back * v for u, v in ((-1, -0.008), (-0.5, -0.0115), (0, -0.0125), (0.5, -0.0115), (1, -0.008), (1, e - 0.012), (0.45, (e + k) / 2 - 0.012), (0, k - 0.006), (-0.45, (e + k) / 2 - 0.012), (-1, e - 0.012))])
    n = 10; V = [p for q in rows for p in q]; g.add(V, [(i * n + j, i * n + (j + 1) % n, i * n + n + (j + 1) % n, i * n + n + j) for i in range(len(rows) - 1) for j in range(n)] + [tuple(range(n))[::-1], tuple(range((len(rows) - 1) * n, len(rows) * n))], 32)


def bowler(g):
    """The moment of letting go: the bowling arm high, the front leg braced, the other arm pulling down."""
    g.paint('#ffffff', 0.62, 1); knee, ankle, knee2, ankle2 = (0.34, 0.59, -0.07), (0.585, 0.14, -0.06), (-0.3, 0.6, 0.1), (-0.655, 0.35, 0.1)
    cloth(g, [limb((0.0, 0.98, -0.06), (0.0, 0.98, 0.06), 0.125, 0.125), limb((0.05, 0.94, -0.07), knee, 0.112, 0.082), limb(knee, ankle, 0.079, 0.075), limb((-0.05, 0.94, 0.08), knee2, 0.112, 0.082), limb(knee2, ankle2, 0.079, 0.072)],
          [(knee, 0.12, 0.013, (-0.5, 0.8, 0), 14), (knee2, 0.12, 0.013, (0.7, 0.5, 0), 14), ((0.0, 0.9, 0.0), 0.13, 0.014, (0.5, 0.7, 0.5), 13), ((0.2, 0.78, -0.07), 0.13, 0.008, (0.3, 0.2, 1), 11), ((-0.18, 0.78, 0.09), 0.13, 0.008, (0.3, -0.2, 1), 11), (ankle, 0.09, 0.011, (-0.4, 0.8, 0), 17), (ankle2, 0.09, 0.011, (-0.8, -0.4, 0), 17)], 2300)
    cloth(g, [limb((0.0, 1.0, 0), (0.0, 1.18, 0), 0.14, 0.134, 0.86, (1, 0, 0)), egg((0.005, 1.33, 0), (0.132, 0.2, 0.172)), limb((0.005, 1.445, -0.14), (0.005, 1.48, 0.15), 0.074, 0.074), limb((0.0, 1.46, 0.165), (0.018, 1.675, 0.2), 0.076, 0.065), limb((0.02, 1.45, -0.165), (0.2, 1.475, -0.25), 0.076, 0.066), limb((0.02, 1.47, 0.0), (0.04, 1.51, -0.01), 0.075, 0.068)],
          [((0.0, 1.03, 0.0), 0.09, 0.013, (0.1, 1, 0.3), 16), ((0.0, 1.22, 0.02), 0.15, 0.012, (0.2, 0.7, 0.7), 10), ((0.01, 1.56, 0.18), 0.09, 0.011, (0, 1, 0.2), 16), ((0.0, 1.4, 0.13), 0.09, 0.013, (0, 0.6, 0.8), 13), ((0.12, 1.46, -0.21), 0.08, 0.01, (1, 0, -0.5), 16)], 2300)
    for a, b, c, r in (((0.016, 1.65, 0.196), (0.03, 1.79, 0.218), (0.1, 2.05, 0.2), 0.046), ((0.18, 1.475, -0.242), (0.3, 1.49, -0.3), (0.445, 1.29, -0.243), 0.046)): P, F = blob([limb(a, b, r, r * 0.98), limb(b, c, r, 0.028), egg(Vector(b).lerp(Vector(c), 0.3), (0.047, 0.05, 0.047))], 0.009, 3, 380); g.add(P, F, 80)
    hand = [egg((0.118, 2.1, 0.2), (0.033, 0.045, 0.026))]; b = Vector((0.172, 2.178, 0.2))                                                   # fingers over the seam, the thumb beneath
    for q in (-0.024, -0.008, 0.012, 0.028): hand += [limb((0.118, 2.125, 0.2 + q), (0.135, 2.2 - abs(q) * 0.5, 0.2 + q * 1.1), 0.0105, 0.0095), limb((0.135, 2.2 - abs(q) * 0.5, 0.2 + q * 1.1), (0.172, 2.222 - abs(q) * 0.7, 0.2 + q * 0.9), 0.0095, 0.008)]
    hand.append(limb((0.13, 2.1, 0.215), (0.178, 2.134, 0.205), 0.0115, 0.009)); P, F = blob(hand, 0.0055, 1, 520); g.add(P, F, 80); g.ball(*b, 0.036, 16, 12); g.tube([b + Vector((0.0365 * math.cos(a), 0.0365 * math.sin(a), 0)) for a in [TAU * i / 20 for i in range(20)]], 0.0035, 5, closed=True)
    hand = [egg((0.462, 1.262, -0.237), (0.03, 0.044, 0.024), 0.5)]
    for q in (-0.022, -0.007, 0.008, 0.022): hand.append(limb((0.478, 1.235, -0.236 + q), (0.51, 1.165 + abs(q) * 0.6, -0.232 + q * 1.25), 0.0105, 0.0075))
    hand.append(limb((0.45, 1.25, -0.215), (0.462, 1.2, -0.198), 0.0115, 0.008)); P, F = blob(hand, 0.0055, 1, 420); g.add(P, F, 80)
    head(g, (0.085, 1.715, -0.035), 1.42, -0.02); boot(g, (0.565, 0.035, -0.06), (0.79, 0.085, -0.05), (-0.2, 1, 0)); boot(g, (-0.745, 0.3, 0.1), (-0.665, 0.075, 0.11), (0.9, 0.35, 0))
    g.tube([Vector((0.0, 1.012, 0)) + Vector((0.13 * math.cos(a), 0, 0.142 * math.sin(a))) for a in [TAU * i / 24 for i in range(24)]], 0.013, 6, closed=True)
