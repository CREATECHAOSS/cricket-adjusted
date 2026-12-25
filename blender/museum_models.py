"""The Long Room, modelled and lit in Blender: writes a raw file for each room, which museum_pack.py turns into the site's files.

    python blender/run.py blender/museum_models.py OUT ROOM [look=eye,yaw,pitch;...] [size=640x360] [samples=24] [cost=20] [bake=1]
    node blender/museum_plan.mjs OUT       first: the page's own exhibits, for their shadows
    python blender/museum_pack.py OUT      last: writes assets/museum/

ROOM is a room's id (1877 ... 2021), or several with commas, or `pieces` for the shapes that the page places itself. A look is x,y,z,yaw,pitch,fov in the
room, z counted from its entrance. Every shape is made here from numbers; nothing copies a real object, maker, trophy or person.
"""
import json, math, os, random, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from museum_kit import *
import museum_statues

DOOR, UP, LONG = dict(w=3.4, h=3.7, deep=0.9), 1.16, 28.0
SIZES = {'1877': (15, 5.6), '1902': (14.4, 6.6), '1920': (16, 7.2), '1946': (16.4, 5.8), '1971': (16, 6), '1996': (16.8, 7), '2021': (17, 9)}
PLACES = dict(bat=(-4.7, 5, 0.62), scales=(4.7, 5.6, 0.72), batter=(-4.9, 12.6, 0.86), bowler=(4.9, 12.6, 0.86), tower=(-4.8, 20, 0.92), balls=(4.8, 20, 1.25), own=(5, 25, 1.2))
OAK, BRASS, IRON = '#5a3319', '#d9a441', '#1b1c1e'
roll = random.Random(1877)
TAKEN = {}


def piece(f):
    """A shape made once and kept: piece functions fill a Geo."""
    def get(*a, **k):
        key = (f.__name__, a, tuple(sorted(k.items())))
        k = {a: round(v, 4) if isinstance(v, float) else v for a, v in k.items()}
        if key not in TAKEN: g = Geo(); f(g, *a, **k); g.name = '-'.join([f.__name__, *map(str, a), *map(str, k.values())]); TAKEN[key] = g
        return TAKEN[key]
    return get


batter, bowler = piece(museum_statues.batter), piece(museum_statues.bowler)


@piece
def plinth(g, r, h, style):
    """A turned stand. The top is flat at height h."""
    m = {'1877': ('#3f2413', 0.45, WOOD, BRASS), '1902': ('#efe8d8', 0.6, MARBLE, '#c89b45'), '1920': ('#0f0d0c', 0.9, MARBLE, '#e6b85a'), '1946': ('#c99a62', 0.35, PLANK, '#b98a44'), '1971': ('#f2ead8', 0.7, PLAIN, '#d8963c'), '1996': ('#ffffff', 0.55, PLAIN, '#9fb0c0'), '2021': ('#1c2833', 0.5, PLAIN, '#8fa6ba')}[style]
    g.paint(m[0], m[1], 0, m[2])
    if style in ('1877', '1902', '1920'):
        g.lathe([(r * 1.14, 0), (r * 1.14, 0.075), (r * 1.11, 0.095), (r * 1.05, 0.11), (r, 0.17), (r, h - 0.13), (r * 1.03, h - 0.095), (r * 1.075, h - 0.07), (r * 1.08, h - 0.025), (r * 1.065, h), (0, h)], 36, 30, flute=(lambda a: 1) if style != '1920' else None)
        g.paint(m[3], 0.8, 1).tube([(r * 1.012 * math.sin(a), 0.17, r * 1.012 * math.cos(a)) for a in [TAU * i / 32 for i in range(32)]], 0.011, 5, closed=True).tube([(r * 1.012 * math.sin(a), h - 0.135, r * 1.012 * math.cos(a)) for a in [TAU * i / 32 for i in range(32)]], 0.009, 5, closed=True)
        if style == '1920' and h > 0.35:
            for i in range(28): a = TAU * i / 28; g.at; g.tube([(r * 1.004 * math.sin(a), 0.19, r * 1.004 * math.cos(a)), (r * 1.004 * math.sin(a), h - 0.15, r * 1.004 * math.cos(a))], 0.008, 5)
    else:
        g.lathe([(r * 0.94, 0), (r * 0.94, 0.05), (r * 1.05, 0.055), (r * 1.06, 0.075), (r * 1.06, h - 0.02), (r * 1.045, h), (0, h)], 48, 30); g.paint(m[3], 0.8, 1).lathe([(r * 0.95, 0.0), (r * 0.955, 0.05)], 48)


@piece
def rope(g, metal, cloth, span):
    """Two posts and the rope between them, `span` apart."""
    post(g, metal, 0, -span / 2); post(g, metal, 0, span / 2); g.paint(cloth, 0.12, 0, CLOTH).tube([(0, 0.86 - 0.24 * math.sin(math.pi * i / 14), lerp(-span / 2 + 0.03, span / 2 - 0.03, i / 14)) for i in range(15)], 0.021, 9)


def post(g, metal, x, z):
    with g.at(x, 0, z): g.paint(metal, 0.85, 1).lathe([(0.15, 0), (0.15, 0.012), (0.13, 0.026), (0.05, 0.045), (0.021, 0.07), (0.02, 0.8), (0.03, 0.815), (0.03, 0.89), (0.02, 0.905), (0.018, 0.92), (0.034, 0.945), (0.036, 0.965), (0.022, 0.99), (0, 0.995)], 20)


# ---------- what every room is built from ----------
def shell(r, T, roof=True, wall_top=None, dado=True):
    """Floor, papered walls with the doorways left out, and the frames round the doors."""
    X, L, D, h = r.w / 2, r.long, DOOR, wall_top or r.h; r.T = T
    r.flat('floor', [(-X, 0, 0), (X, 0, 0), (X, 0, -L), (-X, 0, -L)], [(0, 1, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], (r.w, L), T['floor'], T.get('shine', 0.4) * 0.8, role='floor')
    for s in (-1, 1):
        q = [(-X, UP, 0), (-X, UP, -L), (-X, h, -L), (-X, h, 0)] if s < 0 else [(X, UP, -L), (X, UP, 0), (X, h, 0), (X, h, -L)]
        r.flat('left' if s < 0 else 'right', q, [(0, 1, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], (L, h - UP), T['wall'], 0.05, role='wall', at=[(0, 0), (L / 2, 0), (L / 2, (h - UP) / 2), (0, (h - UP) / 2)])
    for z, to in ((0, -1), (-L, 1)):
        xs, ys = [-X, -D['w'] / 2, D['w'] / 2, X], [0, D['h'], h]; V, U, A, F = [], [], [], []
        for y in ys:
            for x in xs: V.append((x, y, z)); U.append(((x + X) / r.w if to > 0 else (X - x) / r.w, y / h)); A.append((x / 2, y / 2))
        for i, j in ((0, 0), (2, 0), (0, 1), (1, 1), (2, 1)): f = (j * 4 + i, j * 4 + i + 1, j * 4 + i + 5, j * 4 + i + 4); F.append(f if to > 0 else f[::-1])
        r.flat('far' if to > 0 else 'near', V, F, U, (r.w, h), T['wall'], 0.05, role='wall', at=A)
        doorcase(r, T, z, to)
    if r.h >= 5: frame(r, T)


def ways(r, out=0.0, gap=0.36):
    """The two runs round the walls from door to door, the room on their right."""
    X, L, d = r.w / 2 - out, r.long, DOOR['w'] / 2 + gap; return [(-d, -out), (-X, -out), (-X, -L + out), (-d, -L + out)], [(d, -L + out), (X, -L + out), (X, -out), (d, -out)]


def run(r, prof, y=0, cut=0.6, gap=0.36, g=None):
    for w in ways(r, 0, gap): (g or r.own).sweep(prof, [(x, y, z) for x, z in w], cut=cut)


def round_top(r, prof, y, cut=0.8): X, L = r.w / 2, r.long; r.own.sweep(prof, [(-X, y, 0), (-X, y, -L), (X, y, -L), (X, y, 0)], closed=True, cut=cut)


def doorcase(r, T, z, to):
    g, D = r.own, DOOR; a, h = D['w'] / 2, D['h']; g.paint(T['trim'], T.get('trim_gloss', 0.4), T.get('trim_metal', 0), T.get('trim_kind', PLAIN)); prof = [(0, 0.0), (0, 0.05), (0.03, 0.07), (0.05, 0.055), (0.2, 0.075), (0.23, 0.1), (0.29, 0.1), (0.3, 0.06), (0.3, 0)]
    path = [(-a, 0.34, z), (-a, h, z), (a, h, z), (a, 0.34, z)]; path = path if to > 0 else path[::-1]                                         # out runs away from the opening
    g.sweep([(u, v) for u, v in prof][::1], path[::-1], up=(0, 0, to), cut=0.5)
    for s in (-1, 1): g.box(s * (a + 0.17), 0, z + to * 0.06, 0.37, 0.34, 0.15, 0.02); g.box(s * (a + 0.17), h + 0.3, z + to * 0.05, 0.34, 0.1, 0.12, 0.015)
    if to > 0:                                                              # the depth of the wall
        d = D['deep']
        for s in (-1, 1):
            x = s * a; g.sheet((x, 0, z) if s < 0 else (x, 0, z - d), (0, 0, -d if s < 0 else d), (0, h, 0), 3, 8)
            for y0, y1 in ((0.45, 1.25), (1.4, 2.5), (2.65, 3.5)): g.box(x - s * 0.012, y0, z - d / 2, 0.05, y1 - y0, d - 0.24, 0.02)
        g.sheet((-a, h, z - d), (2 * a, 0, 0), (0, 0, d), 6, 3); g.paint(T.get('sill', T['trim']), 0.5, 0, T.get('sill_kind', MARBLE)).sheet((-a, 0.004, z), (2 * a, 0, 0), (0, 0, -d), 6, 3)


def frame(r, T):
    """Round the scoreboard over the way out, as assets/museum-build.js hangs it."""
    g, z = r.own, -r.long; w, y = 5.4, DOOR['h'] + 0.62; h = min(1.75, r.h - y - 0.3); g.paint(T.get('back', '#14100c'), 0.3).box(0, y - 0.02, z + 0.115, w + 0.04, h + 0.04, 0.228, 0.004); g.paint(T['trim'], 0.45, T.get('trim_metal', 0), T.get('trim_kind', PLAIN))
    path = [(-w / 2, y, z + 0.2), (w / 2, y, z + 0.2), (w / 2, y + h, z + 0.2), (-w / 2, y + h, z + 0.2)]; g.sweep([(0, 0), (0, 0.045), (0.02, 0.06), (0.05, 0.065), (0.06, 0.085), (0.1, 0.09), (0.12, 0.05), (0.12, -0.2)], path, up=(0, 0, 1), closed=True)


def stands(r, style, cloth=None, ropes=True):
    """The stands under the exhibits, the two statues and the ropes in front of them."""
    T = r.T
    for k, h in (('bat', 0.34), ('scales', 0.4), ('batter', 0.72), ('bowler', 0.72), ('tower', 0.3)): x, s, q = PLACES[k]; r.put(plinth(q, h, style), x, 0, -s)
    bx, bs, _ = PLACES['batter']; r.put(batter(), bx - 0.12 * math.cos(0.5), 0.72, -bs, 0.35, 1.18, T['bronze']); bx, bs, _ = PLACES['bowler']; r.put(bowler(), bx, 0.72, -bs, math.pi - 0.5, 1.18, T['bronze'])
    if ropes:
        for k in ('batter', 'bowler'):
            x, s, _ = PLACES[k]; q = -1 if x > 0 else 1
            for a in (-0.62, 0.62): b = a; r.put(rope(T['metal'], cloth or '#7a1420', 1.62), x + q * 1.42 * math.cos(b), 0, -s + 1.42 * math.sin(b), -b * q)


# ---------- 1877 to 1901: a pavilion by gaslight ----------
@piece
def gasolier(g):
    """Five curled arms, a tulip shade on each; hangs from (0, 0), the lights 1.45 m below. Glass and flames are separate."""
    g.paint(BRASS, 0.85, 1); g.lathe([(0, -1.72), (0.035, -1.66), (0.02, -1.62), (0.085, -1.5), (0.09, -1.45), (0.03, -1.34), (0.028, -1.1), (0.05, -1.05), (0.022, -1.0), (0.018, -0.1), (0.11, -0.03), (0.13, 0)], 10)
    for i in range(5):
        with g.at(yaw=TAU * i / 5):
            pts = [(0, -1.45 + 0.02, 0.07)]; pts = [(0, -1.44, 0.06), (0, -1.53, 0.16), (0, -1.56, 0.27), (0, -1.52, 0.38), (0, -1.44, 0.43), (0, -1.37, 0.43)]; g.tube(curve(pts, 8), 0.0135, 5)
            g.tube([(0, -1.4 + 0.05 * math.sin(a) * (1 - a / 14), 0.2 + 0.055 * math.cos(a) * (1 - a / 14)) for a in [i * 1.0 for i in range(9)]], [lerp(0.01, 0.004, i / 8) for i in range(9)], 4)
            with g.at(0, -1.37, 0.43): g.lathe([(0.012, 0), (0.05, 0.018), (0.014, 0.03), (0.012, 0.06)], 7)


def beam(r, at, to, power, c=(1, 0.82, 0.6), wide=0.62, size=0.12, page=True):
    """A hidden lamp aimed at something: its pool of light is in the bake."""
    r.light('SPOT', at, to, power, c, size, wide, 0.7)
    if page: r.lamp(at, tuple(v * 0.9 for v in c), 3.0)


def aims(r, power, c, y=None, page=True):
    """One lamp for each exhibit, from the middle of the room, high up."""
    y = y or r.h - 0.5
    for k, up, w in (('bat', 1.5, 0.75), ('scales', 1.6, 0.8), ('batter', 1.8, 0.66), ('bowler', 1.9, 0.66), ('tower', 1.3, 0.75), ('balls', 1.8, 0.8), ('own', 1.0, 0.9)): x, s, _ = PLACES[k]; beam(r, (x * 0.42, y, -s + 2.2), (x, up, -s), power, c, w, page=page)
    beam(r, (0, y, -12.6), (0, 0, -12.61), power * 0.8, c, 1.15, page=page)


def curve(pts, n):
    """A smooth line through points."""
    P = [Vector(p) for p in pts]; P = [P[0] * 2 - P[1], *P, P[-1] * 2 - P[-2]]; out = []
    for i in range(n + 1):
        t = i / n * (len(pts) - 1); k = min(int(t), len(pts) - 2); t -= k; a, b, c, d = P[k:k + 4]; out.append(tuple(0.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)))
    return out


def tulip(glass, x, y, z): 
    with glass.at(x, y, z): glass.paint('#ffffff').lathe([(0.03, 0), (0.06, 0.015), (0.082, 0.05), (0.086, 0.09), (0.075, 0.13), (0.085, 0.165), (0.105, 0.185)], 12, 180)


def flame(glow, x, y, z, k=1, c=(1, 0.66, 0.28), e=5):
    with glow.at(x, y, z, k=k): glow.paint(c, 0, 0, 0, e).lathe([(0, 0), (0.021, 0.035), (0.013, 0.085), (0, 0.13)], 7, 180)


@piece
def panel(g, w, h, c, kind, d=0.05):
    """A raised and fielded panel, w by h, its foot at y = 0, standing out from z = 0."""
    a, b = w / 2, h; prof = [(0, 0), (0, 0.035), (-0.012, 0.045), (-0.03, 0.045), (-0.045, 0.02), (-0.055, 0.012), (-0.09, 0.03), (-0.1, 0.032)]; g.paint(c, 0.35, 0, kind)
    V, F = [], []
    for o, z in ((-0.0, 0), (0.0, 0.04), (0.014, 0.05), (0.034, 0.05), (0.05, 0.018), (0.06, 0.014), (0.105, 0.04)): V += [(-a + o, o, z), (a - o, o, z), (a - o, b - o, z), (-a + o, b - o, z)]
    for i in range(6): F += [(4 * i + j, 4 * i + (j + 1) % 4, 4 * i + 4 + (j + 1) % 4, 4 * i + 4 + j) for j in range(4)]
    F.append((24, 25, 26, 27)); g.add([(x, y, z * d / 0.05) for x, y, z in V], F, 20)


def dado(r, T, pitch=1.0, start=1.5, y0=0.24, y1=1.08, c=None, kind=WOOD):
    """Panels along the walls below the paper, one for each year, and on the end walls."""
    X, L = r.w / 2, r.long; g = r.own; c = c or T['low']; p = panel(pitch - 0.12, y1 - y0, c, kind)
    for s in (-1, 1): g.paint(c, 0.32, 0, kind); g.sheet((s * (X - 0.02), 0, 0 if s < 0 else -L), (0, 0, -L if s < 0 else L), (0, UP, 0), 56, 4)
    for i in range(-1, 26):
        z = -start - i * pitch - pitch / 2
        for s in (-1, 1): r.put(p, s * (X - 0.02), y0, z, math.pi / 2 if s < 0 else -math.pi / 2)
    a = DOOR['w'] / 2 + 0.36; w = X - a; n = max(1, round(w / pitch)); q = panel(round(w / n - 0.12, 3), y1 - y0, c, kind)
    for z, to in ((0, -1), (-L, 1)):
        for s in (-1, 1):
            g.paint(c, 0.32, 0, kind); g.sheet((min(s * a, s * X), 0, z + to * 0.02) if to > 0 else (max(s * a, s * X), 0, z + to * 0.02), (w * to, 0, 0), (0, UP, 0), 10, 4)
            for i in range(n): r.put(q, s * (a + (i + 0.5) * w / n), y0, z + to * 0.02, 0 if to > 0 else math.pi)


@piece
def fireplace(g):
    """A marble chimneypiece and an iron grate, the back against z = 0. The fire is separate."""
    g.paint('#e8e2d6', 0.6, 0, MARBLE)
    for s in (-1, 1):
        g.box(s * 0.98, 0, 0.14, 0.4, 0.2, 0.3, 0.015); g.box(s * 0.98, 0.2, 0.13, 0.34, 1.0, 0.24, 0.012); g.plate([(s * 0.98 - 0.1, 0.32), (s * 0.98 + 0.1, 0.32), (s * 0.98 + 0.1, 1.08), (s * 0.98 - 0.1, 1.08)], 0.54, r=0.012)
        with g.at(s * 0.98, 1.2, 0.0): g.sweep([(0, 0), (0.0, 0.0), (0.03, 0.04), (0.05, 0.1), (0.13, 0.16), (0.15, 0.24), (0.0, 0.24)], [(-0.17, 0, 0.25), (0.17, 0, 0.25)][::-1])
    g.box(0, 1.2, 0.13, 2.3, 0.24, 0.25, 0.012); g.sweep([(0, 0), (0.05, 0.03), (0.07, 0.05), (0.14, 0.07), (0.16, 0.1), (0.16, 0.14), (0, 0.14)], [(1.2, 1.42, 0.0), (1.2, 1.42, 0.27), (-1.2, 1.42, 0.27), (-1.2, 1.42, 0.0)][::1]); g.box(0, 1.55, 0.2, 2.72, 0.045, 0.46, 0.012)
    arc = [(-0.44, 0), *[(-0.44 * math.cos(a), 0.52 + 0.3 * math.sin(a)) for a in [math.pi * i / 16 for i in range(17)]], (0.44, 0)]; g.paint('#1d2026', 0.55, 0.6)
    with g.at(0, 0, 0.1): g.plate([(-0.82, 0), (-0.82, 1.2), (0.82, 1.2), (0.82, 0)][::-1], 0.06, r=0); 
    with g.at(0, 0.0, 0.135): g.sweep([(0, 0), (0, 0.05), (0.05, 0.06), (0.07, 0.02), (0.07, 0)], [(x, y, 0) for x, y in arc], up=(0, 0, 1))
    g.paint('#050505', 0.0); 
    with g.at(0, 0, 0.131): g.plate([(x * 0.99, y) for x, y in arc][::-1], 0.012)
    g.paint('#16181b', 0.5, 0.7); g.box(0, 0.2, 0.28, 0.8, 0.03, 0.24, 0.008)
    for i in range(9): g.tube([(-0.36 + 0.09 * i, 0.2, 0.39), (-0.36 + 0.09 * i, 0.36, 0.4)], 0.009, 6)
    g.tube([(-0.39, 0.36, 0.4), (0.39, 0.36, 0.4)], 0.013, 8); g.paint('#17110d', 0.1)
    for i in range(16): g.ball(-0.32 + 0.64 * ((i * 7) % 16) / 15, 0.25 + 0.05 * (i % 3), 0.24 + 0.1 * ((i * 5) % 7) / 6, (0.06, 0.04, 0.05), 8, 6)
    g.paint('#30302f', 0.3, 0, STONE).box(0, 0, 0.62, 2.5, 0.05, 0.66, 0.01); g.paint(BRASS, 0.85, 1); g.tube(curve([(-1.05, 0.2, 0.36), (-1.05, 0.2, 0.86), (1.05, 0.2, 0.86), (1.05, 0.2, 0.36)], 3) if 0 else [(-1.08, 0.2, 0.36), (-1.08, 0.2, 0.86), (1.08, 0.2, 0.86), (1.08, 0.2, 0.36)], 0.017, 8)
    for i in range(23): x = -1.08 + 2.16 * i / 22; g.tube([(x, 0.05, 0.86), (x, 0.2, 0.86)], 0.007, 6)


@piece
def longcase(g):
    """The pavilion clock: tall case, brass face. The page draws the hands. The dial's middle is at (0, 2.02, 0.262)."""
    g.paint('#5b2d14', 0.5, 0, WOOD); g.box(0, 0, 0.17, 0.62, 0.12, 0.36, 0.015); g.box(0, 0.12, 0.16, 0.56, 0.5, 0.31, 0.01); g.box(0, 0.62, 0.16, 0.6, 0.06, 0.35, 0.02); g.box(0, 0.68, 0.15, 0.4, 0.98, 0.25, 0.01); g.box(0, 1.66, 0.16, 0.6, 0.07, 0.35, 0.02); g.box(0, 1.73, 0.12, 0.54, 0.6, 0.24, 0.01)
    with g.at(0, 0.16, 0.315): g.join(panel(0.44, 0.42, '#5b2d14', WOOD))
    with g.at(0, 0.74, 0.275): g.plate([(-0.14, 0), (0.14, 0), (0.14, 0.72), *[(0.14 * math.cos(a), 0.72 + 0.1 * math.sin(a)) for a in [math.pi * i / 10 for i in range(1, 10)]], (-0.14, 0.72)], 0.03, r=0.008)
    for s in (-1, 1):
        with g.at(s * 0.25, 1.75, 0.27): g.lathe([(0.03, 0), (0.03, 0.03), (0.018, 0.05), (0.02, 0.28), (0.018, 0.5), (0.03, 0.52), (0.03, 0.55)], 12)
        with g.at(s * 0.24, 2.44, 0.17): g.paint(BRASS, 0.85, 1).lathe([(0.02, 0), (0.035, 0.03), (0.02, 0.055), (0.012, 0.08), (0, 0.13)], 12); g.paint('#5b2d14', 0.5, 0, WOOD)
    g.box(0, 2.33, 0.16, 0.66, 0.06, 0.36, 0.02); g.plate([(-0.3, 2.39), (0.3, 2.39), (0.3, 2.43), (0.1, 2.5), (0.05, 2.58), (-0.05, 2.58), (-0.1, 2.5), (-0.3, 2.43)], 0.56, r=0.01)
    with g.at(0, 2.59, 0.17): g.paint(BRASS, 0.85, 1).lathe([(0.025, 0), (0.04, 0.035), (0.024, 0.065), (0.013, 0.1), (0, 0.18)], 12)
    with g.at(0, 2.02, 0.245, pitch=math.pi / 2): g.paint('#f1ead6', 0.45).lathe([(0.205, 0.012), (0, 0.012)], 40); g.paint(BRASS, 0.85, 1).lathe([(0.24, 0), (0.24, 0.02), (0.225, 0.03), (0.205, 0.02), (0.205, 0.01)], 40)
    g.paint('#20160e', 0.2)
    for i in range(12):
        a = TAU * i / 12
        with g.at(0.17 * math.sin(a), 2.02 + 0.17 * math.cos(a), 0.262, roll=-a): g.box(0, -0.02, 0, 0.012 if i % 3 else 0.022, 0.04, 0.004, 0.001)


@piece
def palm(g, pot, seed=3, leaves=11, tall=1.0):
    """A parlour palm in a glazed pot."""
    q = random.Random(seed); g.paint(pot, 0.75).lathe([(0.17, 0), (0.19, 0.02), (0.19, 0.05), (0.17, 0.07), (0.2, 0.16), (0.25, 0.3), (0.265, 0.4), (0.24, 0.46), (0.27, 0.49), (0.285, 0.51), (0.27, 0.53), (0.24, 0.51)], 28); g.paint('#1c130c', 0.05).lathe([(0.245, 0.5), (0, 0.51)], 20)
    for i in range(leaves):
        a, up, l = i * 2.4 + q.uniform(-0.2, 0.2), lerp(0.55, 1.25, (i % 5) / 4), q.uniform(0.75, 1.05) * tall
        stem = curve([(0.02, 0.5, 0.02), (0, 0.5 + up * 0.45 * l, 0.12), (0, 0.55 + up * 0.8 * l, 0.36 * l), (0, 0.5 + up * 0.72 * l, 0.78 * l), (0, 0.4 + up * 0.45 * l, 1.02 * l)], 14)
        with g.at(yaw=a):
            g.paint('#3c5a22', 0.35).tube(stem, [lerp(0.011, 0.003, j / 14) for j in range(15)], 4); V, F, C = [], [], []
            for j in range(4, 14):                                          # leaflets, two to a joint, folded down the middle
                p, t = Vector(stem[j]), (Vector(stem[min(j + 1, 14)]) - Vector(stem[j - 1])).normalized(); w = 0.3 * l * math.sin(math.pi * (j - 2.5) / 13.5) + 0.03
                for s in (-1, 1): b = len(V); d = (Vector((s, -0.25, 0)) + t * 0.75).normalized(); n = t.cross(Vector((s, 0, 0))) * 0; m = p + d * w * 0.45 + Vector((0, 0.02, 0)); e = p + d * w + Vector((0, -0.06 * w / 0.3, 0)); k = t * 0.019; V += [p, m - k, e, m + k]; F += [(b, b + 1, b + 2, b + 3) if s > 0 else (b + 3, b + 2, b + 1, b)]; c = mix('#2c4f1f', '#5d8436', q.random()); C += [mix(c, '#0f1f0c', 0.5), c, c, c]
            P2 = V + [v - Vector((0, 0.0015, 0)) for v in V]; n = len(V); g.s = (0.4, 0, 0, 0); g.add(P2, F + [tuple(n + i for i in f[::-1]) for f in F], 180, C + C)


@piece
def bench(g, leather, wood, metal, w=1.9):
    """A buttoned leather bench on turned legs."""
    g.paint(wood, 0.45, 0, WOOD); g.box(0, 0.27, 0, w, 0.07, 0.5, 0.012)
    for x in (-w / 2 + 0.08, 0, w / 2 - 0.08):
        for z in (-0.19, 0.19):
            with g.at(x, 0, z): g.lathe([(0.02, 0), (0.026, 0.03), (0.018, 0.06), (0.026, 0.12), (0.034, 0.18), (0.022, 0.21), (0.034, 0.235), (0.034, 0.28)], 12)
    nx, nz = 40, 8; V, F = [], []                                          # the seat, dipped at each button
    for j in range(nz + 1):
        for i in range(nx + 1):
            u, v = i / nx * 2 - 1, j / nz * 2 - 1; e = (1 - abs(u) ** 14) * (1 - abs(v) ** 6); a, b = (u + 1) * 5, (v + 1) * 1.5; k = 1
            k = 0.5 + 0.5 * abs(math.sin(math.pi * (a + b) / 1)) ** 0.45 * abs(math.sin(math.pi * (a - b) / 1)) ** 0.45; V.append((u * (w / 2 + 0.01), 0.35 + 0.11 * e ** 0.5 * (0.62 + 0.38 * k), v * 0.26))
    for j in range(nz):
        for i in range(nx): k = j * (nx + 1) + i; F.append((k + nx + 1, k + nx + 2, k + 1, k))
    g.paint(leather, 0.42, 0, LEATHER).add(V, F, 60); g.box(0, 0.33, 0, w + 0.02, 0.05, 0.52, 0.02); g.paint(metal, 0.8, 1)
    for i in range(int(w / 0.09)): x = -w / 2 + 0.03 + i * 0.09; g.ball(x, 0.352, 0.262, 0.012, 5, 2)


@piece
def boss(g, c, gold):
    """Hangs where two beams cross, from y = 0 down."""
    g.paint(c, 0.4, 0, WOOD).lathe([(0, -0.24), (0.05, -0.2), (0.035, -0.17), (0.12, -0.1), (0.15, -0.05), (0.18, 0)], 10); g.paint(gold, 0.8, 1).ball(0, -0.25, 0, 0.026, 6, 4)


@piece
def corbel(g, c):
    """Carries a beam: 0.26 wide, out 0.55 from the wall at z = 0, its top at y = 0."""
    g.paint(c, 0.4, 0, WOOD)
    s = [(0, 0), (0.55, 0), (0.55, -0.07), (0.5, -0.09), (0.46, -0.15), (0.36, -0.2), (0.26, -0.21), (0.2, -0.26), (0.18, -0.36), (0.12, -0.46), (0.05, -0.52), (0, -0.53)]
    with g.at(yaw=-math.pi / 2): g.plate(s[::-1], 0.2, r=0.015)
    for x in (-0.055, 0.055): g.tube([(x, y, z + 0.004) for z, y in s[2:]], 0.014, 6)


def gaslight():
    """1877: dark oak, green damask, brass."""
    T = dict(wall='#35564a', low='#54392a', trim='#74533a', trim_kind=WOOD, floor='#7a5a40', shine=0.5, metal=BRASS, bronze='#d9a86a', back='#24140b', sill='#3a2414', sill_kind=WOOD)
    r = Room('1877', 15, 5.6, LONG); shell(r, T); g, X, h, L = r.own, r.w / 2, r.h, r.long
    r.flat('ceiling', [(-X, h, -L), (X, h, -L), (X, h, 0), (-X, h, 0)], [(0, 1, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], (r.w, L), '#a08a62', 0.05, 0, PLASTER, dense=0.8)
    dado(r, T); g.paint(T['trim'], 0.42, 0, WOOD)
    run(r, [(0, 0), (0.09, 0), (0.09, 0.14), (0.075, 0.17), (0.05, 0.19), (0.045, 0.22), (0, 0.24)]); run(r, [(0, 0), (0.05, 0.005), (0.065, 0.03), (0.11, 0.045), (0.12, 0.07), (0.105, 0.09), (0.05, 0.1), (0, 0.1)], 1.1)
    round_top(r, [(0, -0.62), (0.03, -0.6), (0.03, -0.42), (0.06, -0.4), (0.075, -0.36), (0.075, -0.32), (0.13, -0.27), (0.16, -0.2), (0.24, -0.14), (0.26, -0.08), (0.26, 0)], h)
    prof = [(-0.15, 0), (-0.15, -0.2), (-0.12, -0.24), (-0.1, -0.25), (-0.1, -0.32), (0.1, -0.32), (0.1, -0.25), (0.12, -0.24), (0.15, -0.2), (0.15, 0)]
    zs = [-L * (i + 0.5) / 8 for i in range(8)]
    for z in zs: g.sweep(prof, [(-X, h, z), (X, h, z)], cut=0.7); [r.put(corbel(T['trim']), s * X, h - 0.31, z, -s * math.pi / 2) for s in (-1, 1)]
    small = [(a * 0.72, b * 0.7) for a, b in prof]
    for x in (-X / 2, 0, X / 2):
        g.sweep(small, [(x, h, 0), (x, h, -L)], cut=0.7); [r.put(boss(T['trim'], BRASS), x, h - 0.3, z) for z in zs]
    for k in range(len(zs) + 1):                                            # a plaster flower in each bay
        z = 0.5 * ((zs[k - 1] if k else 0) + (zs[k] if k < 8 else -L))
        for x in (-X * 0.75, -X / 4, X / 4, X * 0.75): r.put(rosette('#c9b184'), x, h, z)
    for z in (-3.5, -10.5, -17.5, -24.5):
        for x in (-3.1, 3.1):
            r.put(gasolier(), x, h, z)
            for i in range(5): a = TAU * i / 5; q = (x + 0.43 * math.sin(a), h - 1.31, z + 0.43 * math.cos(a)); tulip(r.glass, q[0], q[1] - 0.03, q[2]); flame(r.glow, *q)
            r.light('POINT', (x, h - 1.2, z), (x, 0, z), 330, (1, 0.77, 0.53), 0.3); r.lamp((x, h - 1.22, z), (1.45, 1.0, 0.6), 2.7, 1.5)
    aims(r, 1000, (1, 0.87, 0.68)); r.expo = 1.7; r.sky = (0.05, 0.043, 0.035); stands(r, '1877', '#6d1220'); r.put(fireplace(), -4.9, 0, -L + 0.02); r.put(longcase(), 3.1, 0, -L + 0.1); r.put(mantel_clock(), -4.9, 1.595, -L + 0.24)
    for i in range(9): flame(r.glow, -4.9 + 0.075 * (i - 4), 0.3 + 0.02 * (i % 2), -L + 0.3, 1.1 + 0.8 * ((i * 5) % 4) / 3, (1, 0.45, 0.12), 3)
    r.light('AREA', (-4.9, 0.45, -L + 0.45), (-4.9, 0.2, -L + 3), 90, (1, 0.42, 0.14), 0.7, size_y=0.4); r.lamp((-4.9, 0.4, -L + 0.4), (0.9, 0.4, 0.12), 1.5, 1.3)
    for x, s in ((-6.8, 0.85), (6.8, 0.85), (-6.85, 27.2), (6.75, 22.4)): r.put(palm('#20483c', 3 + int(s)), x, 0, -s, s)
    for x, s in ((-X + 0.42, 16.3), (X - 0.42, 9.1), (-X + 0.42, 9.1), (X - 0.42, 16.3)): r.put(bench('#5e1a18', '#4a2a18', BRASS), x, 0, -s, math.pi / 2)
    return r


@piece
def rosette(g, c):
    """A plaster flower hanging a little from the ceiling at y = 0."""
    g.paint(c, 0.05, 0, PLASTER)
    for n, R, d in ((8, 0.42, 0.05), (6, 0.2, 0.08)):
        V, F = [(0, -d * 0.4, 0)], []                                       # petals: a dish that rises and falls as it goes round
        for i in range(2 * n): a = TAU * (i + (n == 6) * 0.5) / (2 * n); V += [((R * (0.62 if i % 2 else 0.55)) * math.sin(a), -d * (0.25 if i % 2 else 1), (R * (0.62 if i % 2 else 0.55)) * math.cos(a)), ((R * (0.8 if i % 2 else 1)) * math.sin(a), 0, (R * (0.8 if i % 2 else 1)) * math.cos(a))]
        for i in range(2 * n): j = (i + 1) % (2 * n); a, b = 1 + 2 * i, 1 + 2 * j; F += [(0, b, a), (a, b, b + 1, a + 1)]
        g.add(V, F, 60)
    g.lathe([(0, -0.095), (0.05, -0.08), (0.06, -0.05)], 8); g.lathe([(0.47, 0), (0.46, -0.03), (0.43, 0)][::-1], 20)


@piece
def mantel_clock(g):
    g.paint('#14110f', 0.8, 0, MARBLE).box(0, 0, 0, 0.42, 0.06, 0.2, 0.01).box(0, 0.06, 0, 0.32, 0.26, 0.16, 0.01).box(0, 0.32, 0, 0.38, 0.035, 0.19, 0.01); g.paint(BRASS, 0.85, 1)
    with g.at(0, 0.2, 0.08, pitch=math.pi / 2): g.lathe([(0.1, 0), (0.1, 0.012), (0.088, 0.016), (0.085, 0.006)], 24); g.paint('#efe6cf', 0.4).lathe([(0.086, 0.008), (0, 0.008)], 24)
    with g.at(0, 0.355, 0): g.paint(BRASS, 0.85, 1).lathe([(0.05, 0), (0.06, 0.02), (0.03, 0.05), (0.045, 0.09), (0.03, 0.12), (0, 0.14)], 14)
    for s in (-1, 1):
        with g.at(s * 0.75, 0, 0): g.paint(BRASS, 0.85, 1).lathe([(0.07, 0), (0.07, 0.01), (0.02, 0.03), (0.014, 0.05), (0.02, 0.1), (0.012, 0.14), (0.03, 0.17), (0.03, 0.18), (0.014, 0.18)], 14); g.paint('#f3ead2', 0.3).lathe([(0.013, 0.18), (0.013, 0.36), (0.004, 0.37), (0, 0.375)], 10)


# ---------- 1902 to 1914: a winter garden, white iron and glass ----------
def vault(x, half, spring, rise): return spring + rise * math.sqrt(max(0, 1 - (x / half) ** 2))


@piece
def iron_rib(g, half, rise, white):
    """One arch of the glass roof, its feet at y = 0: two curved bars with rings between them that shrink towards the top."""
    g.paint(white, 0.45); n = 28; arc = lambda k, d: [((half - d) * math.cos(a), (rise - d) * math.sin(a), 0) for a in [math.pi * i / k for i in range(k + 1)]]
    g.sweep([(-0.035, -0.045), (0.0, -0.045), (0.0, 0.045), (-0.035, 0.045)][::-1], arc(n, 0)[::-1], up=(0, 0, 1), closed=False, angle=30, caps=False); g.tube(arc(n, 0.42), 0.028, 5)
    for i in range(1, 26):
        a = math.pi * i / 26; m = ((half - 0.22) * math.cos(a), (rise - 0.22) * math.sin(a)); r = 0.155
        g.tube([(m[0] + r * math.cos(b), m[1] + r * math.sin(b), 0) for b in [TAU * j / 10 for j in range(10)]], 0.014, 4, closed=True)


@piece
def swag(g, w, c):
    """A plaster garland w wide, hung from two bows on a wall at z = 0."""
    g.paint(c, 0.1, 0, PLASTER); pts = [(w / 2 * math.sin(t), -0.3 * math.cos(t * 0.98) ** 1.2 + 0.0, 0.035) for t in [lerp(-1.5, 1.5, i / 12) for i in range(13)]]; g.tube(pts, [lerp(0.025, 0.068, math.sin(math.pi * i / 12)) for i in range(13)], 6)
    for i in range(1, 12): g.ball(pts[i][0], pts[i][1] + (0.03 if i % 2 else -0.02), 0.085, 0.034, 6, 4)
    for q in (-1, 1): g.tube([(q * w / 2, 0.0, 0.03), (q * w / 2 + 0.03, -0.18, 0.04), (q * w / 2 - 0.01, -0.36, 0.03)], [0.028, 0.02, 0.006], 5); g.ball(q * w / 2, 0.0, 0.05, (0.06, 0.045, 0.04), 8, 5)


@piece
def pilaster(g, w, h, c, kind=PLASTER, flutes=5, gloss=0.2):
    """A flat fluted column on a wall at z = 0, with a base and a leafy cap."""
    g.paint(c, gloss, 0, kind).box(0, 0, 0.05, w + 0.14, 0.26, 0.22, 0.015).box(0, 0.26, 0.05, w + 0.06, 0.08, 0.18, 0.03); top = h - 0.42; pts = [(-w / 2, 0)]; pts += [(-w / 2, 0.1)]
    for i in range(flutes): a, b = -w / 2 + w * (i + 0.2) / flutes, -w / 2 + w * (i + 0.8) / flutes; pts += [(a, 0.1), (a + 0.006, 0.085), ((a + b) / 2, 0.078), (b - 0.006, 0.085), (b, 0.1)]
    pts += [(w / 2, 0.1), (w / 2, 0)]; n = len(pts); V = [(x, y, z) for y in [lerp(0.34, top, i / 6) for i in range(7)] for x, z in pts]; g.add(V, [(j * n + i, j * n + i + 1, (j + 1) * n + i + 1, (j + 1) * n + i) for j in range(6) for i in range(n - 1)], 25)
    g.box(0, top, 0.05, w + 0.05, 0.05, 0.17, 0.02); g.add(*bell(w, top + 0.05, 0.27), 40); g.box(0, h - 0.1, 0.07, w + 0.2, 0.1, 0.24, 0.015)
    for r, k, y in ((5, 0.8, 0.0), (4, 1.0, 0.1)):
        for i in range(r): x = (i - (r - 1) / 2) * w / r; g.tube([(x, top + 0.05 + y, 0.105), (x * 1.05, top + 0.14 + y, 0.125), (x * 1.15, top + 0.19 + y, 0.17), (x * 1.2, top + 0.165 + y, 0.2)], [0.032 * k, 0.036 * k, 0.026 * k, 0.012], 5)


def bell(w, y, h):
    V = [(q * (w / 2 + 0.07 * (t ** 2)), y + h * t, z) for t in (0, 0.4, 0.75, 1) for q, z in ((-1, 0), (-1, 0.1 + 0.07 * t * t), (1, 0.1 + 0.07 * t * t), (1, 0))]; return V, [(4 * j + i, 4 * j + i + 1, 4 * j + i + 5, 4 * j + i + 4) for j in range(3) for i in range(3)]


@piece
def urn(g, metal, base):
    """A trophy of our own design: a tall lidded cup with two wing handles and a ball on top, on a wooden foot."""
    g.paint(base, 0.6, 0, WOOD).lathe([(0.19, 0), (0.19, 0.05), (0.17, 0.065), (0.16, 0.12), (0.13, 0.135), (0, 0.135)], 28); g.paint(metal, 0.92, 1)
    g.lathe([(0.1, 0.135), (0.105, 0.15), (0.05, 0.18), (0.03, 0.22), (0.045, 0.25), (0.03, 0.28), (0.06, 0.31), (0.13, 0.37), (0.165, 0.46), (0.165, 0.55), (0.14, 0.63), (0.125, 0.67), (0.15, 0.7), (0.155, 0.715), (0.13, 0.725), (0.1, 0.77), (0.045, 0.81), (0.025, 0.83), (0.03, 0.85), (0, 0.855)], 32); g.ball(0, 0.9, 0, 0.05, 14, 10); g.tube([(0.051 * math.cos(a), 0.9 + 0.051 * math.sin(a), 0) for a in [TAU * i / 16 for i in range(16)]], 0.005, 4, closed=True)
    for q in (-1, 1): g.tube(curve([(q * 0.15, 0.42, 0), (q * 0.27, 0.47, 0), (q * 0.29, 0.62, 0), (q * 0.22, 0.72, 0), (q * 0.13, 0.67, 0)], 12), [0.012, 0.014, 0.016, 0.017, 0.018, 0.018, 0.018, 0.017, 0.016, 0.014, 0.013, 0.012, 0.011], 7); g.ball(q * 0.235, 0.745, 0, 0.02, 8, 6)
    for i in range(12): a = TAU * i / 12; g.tube([(0.166 * math.sin(a), 0.44, 0.166 * math.cos(a)), (0.168 * math.sin(a), 0.5, 0.168 * math.cos(a)), (0.158 * math.sin(a), 0.585, 0.158 * math.cos(a))], [0.004, 0.011, 0.004], 4)


def showcase(r, x, z, thing, stone, metal, h=1.0, w=0.62, tall=1.15, kind=MARBLE):
    """A marble stand with a glass case on it, and what is inside."""
    g = r.own; g.paint(stone, 0.6, 0, kind).box(x, 0, z, w + 0.2, 0.12, w + 0.2, 0.02).box(x, 0.12, z, w, h - 0.2, w, 0.015).box(x, h - 0.08, z, w + 0.12, 0.08, w + 0.12, 0.02); g.paint(metal, 0.85, 1)
    for a in (-1, 1):
        for b in (-1, 1): g.box(x + a * w / 2, h, z + b * w / 2, 0.018, tall, 0.018, 0.004)
        g.box(x + a * w / 2, h + tall, z, 0.018, 0.018, w, 0.004).box(x, h + tall, z + a * w / 2, w, 0.018, 0.018, 0.004).box(x + a * w / 2, h, z, 0.02, 0.02, w, 0.004).box(x, h, z + a * w / 2, w, 0.02, 0.02, 0.004)
    r.glass.paint('#ffffff').box(x, h + 0.02, z, w - 0.01, tall, w - 0.01, 0.002); r.put(thing, x, h, z, 0.5, 1.12); r.light('SPOT', (x, h + tall + 2.2, z + 0.9), (x, h + 0.4, z), 260, (1, 0.9, 0.75), 0.08, 0.5, 0.6)


def clouds(r, half, y, colours, e=1.0, nx=20, nz=44):
    """Sky above a glass roof: it shines, and lights nothing itself."""
    V, C = [], []; q = random.Random(4); w = [(q.uniform(0.15, 0.5), q.uniform(0.1, 0.35), q.uniform(0, 6)) for _ in range(6)]
    for j in range(nz + 1):
        for i in range(nx + 1): x, z = lerp(-half, half, i / nx), -r.long * j / nz; V.append((x, y, z)); k = sum(math.sin(a * x * 2.2 + b * z * 2.6 + c) for a, b, c in w) / 6; C.append(mix(colours[0], colours[1], smooth(0.5 + 1.6 * k)))
    F = [(j * (nx + 1) + i, (j + 1) * (nx + 1) + i, (j + 1) * (nx + 1) + i + 1, j * (nx + 1) + i + 1)[::-1] for j in range(nz) for i in range(nx)]; r.glow.paint('#ffffff', 0, 0, 0, e).add(V, F, 180, C)


def arched(r, half, spring, rise, z, to, c, n=24):
    """The end wall under a vault, above the papered part."""
    a = [math.pi * i / n for i in range(n + 1)]; V = [(0, spring, z)] + [(half * math.cos(t), spring + rise * math.sin(t), z) for t in a]; F = [(0, i + 1, i + 2) if to > 0 else (0, i + 2, i + 1) for i in range(n)]
    r.flat('arch', V, F, [((v[0] + half) / (2 * half), (v[1] - spring) / rise) for v in V], (2 * half, rise), c, 0.05, 0, PLASTER)


def skylight():
    """1902: cream plaster and red stripes under a glass roof in the sun."""
    cream, white = '#efe6d2', '#f6f1e4'; T = dict(wall='#7d2a30', low=cream, trim=white, trim_kind=PLASTER, trim_gloss=0.3, floor='#b9a48f', shine=0.7, metal='#c89b45', bronze='#6f7f6a', back='#f3ead6', sill='#e9e2d4')
    r = Room('1902', 14.4, 6.6, LONG); top = 5.75; shell(r, T, wall_top=top); g, X, L = r.own, r.w / 2, r.long; dado(r, T, c=cream, kind=PLASTER)
    g.paint(white, 0.3, 0, PLASTER); run(r, [(0, 0), (0.07, 0), (0.07, 0.17), (0.05, 0.2), (0.03, 0.23), (0, 0.23)]); run(r, [(0, 0), (0.05, 0.005), (0.065, 0.03), (0.11, 0.045), (0.12, 0.07), (0.05, 0.1), (0, 0.1)], 1.1)
    round_top(r, [(0, -0.12), (0.05, -0.1), (0.05, 0.02), (0.1, 0.06), (0.1, 0.13), (0.24, 0.17), (0.28, 0.25), (0.34, 0.28), (0.34, 0.36), (0, 0.4)], top)
    for i in range(70):                                                     # dentils under the cornice
        z = -0.2 - i * 0.4
        for q in (-1, 1): r.put(dentil(white), q * (X - 0.15), top + 0.055, z, 0)
    for i in range(14):
        for q in (-1, 1): r.put(swag(1.7, white), q * X, top - 0.14, -1 - 2 * i, -q * math.pi / 2)
    half, spring, rise = X - 0.3, top + 0.38, 2.35; N = 15
    for i in range(N): r.put(iron_rib(half, rise, white), 0, spring, -0.15 - i * (L - 0.3) / (N - 1))
    g.paint(white, 0.4)
    for a in [math.pi * k / 10 for k in range(1, 10)]: g.sweep([(-0.03, -0.03), (0.03, -0.03), (0.03, 0.03), (-0.03, 0.03), (-0.03, -0.03)], [(half * math.cos(a), spring + rise * math.sin(a), 0), (half * math.cos(a), spring + rise * math.sin(a), -L)], cut=2.0, caps=False)
    n, V, F = 20, [], []                                                    # the glass itself
    for z in (0, -L): V += [((half + 0.02) * math.cos(math.pi * i / n), spring + (rise + 0.02) * math.sin(math.pi * i / n), z) for i in range(n + 1)]
    r.glass.paint('#ffffff').add(V, [(i, i + 1, n + 2 + i, n + 1 + i) for i in range(n)], 180)
    for z, to in ((0, -1), (-L, 1)): arched(r, half, spring, rise, z, to, cream)
    for z, to in ((-L, 1), (0, -1)):                                        # a fan of plaster over each door
        with g.at(0, spring + 0.1, z, 0 if to > 0 else math.pi):
            g.paint(white, 0.3, 0, PLASTER)
            for k in range(13): a = math.pi * (k + 0.5) / 13; g.tube([(0.35 * math.cos(a), 0.35 * math.sin(a), 0.02), (1.55 * math.cos(a), 1.55 * math.sin(a), 0.04)], [0.015, 0.075], 6)
            for R in (0.33, 1.7): g.tube([(R * math.cos(a), R * math.sin(a), 0.03) for a in [math.pi * k / 24 for k in range(25)]], 0.045, 6)
    clouds(r, 11, 13, ('#7fb0e6', '#f4f7fb'), 1.15)
    for x in (-X + 1.0, -2.75, 2.75, X - 1.0):
        for z, yaw in ((-L, 0), (0, math.pi)): r.put(pilaster(0.42, top - 0.1, white), x, 0, z, yaw)
    r.sky = (0.62, 0.72, 0.95); r.light('SUN', (6, 14, 4), (0, 0, 0), 9, (1, 0.93, 0.8), 0.012); r.expo = 0.5; aims(r, 260, (1, 0.93, 0.82))
    for i in range(5): z = -3 - 5.5 * i; r.shafts.append(dict(p=[2.2 + (i % 2) * 0.5, spring + 1.5, z + 0.8], to=[-1.0 + (i % 2) * 0.5, 0, z - 1.0], w=1.5, c=[0.075, 0.07, 0.055])); r.lamp((1.5, 7.6, z), (0.95, 0.94, 0.88), 3.6)
    stands(r, '1902', '#8a2f36'); showcase(r, -4.9, -25.6, urn('#e2b04a', '#3a1c10'), white, '#c89b45')
    for x, z, k in ((-6.4, 0.95, 1.0), (6.4, 0.95, 1.0), (-6.4, 27.1, 1.1), (6.4, 27.1, 1.0), (6.35, 22.4, 0.9)): r.put(palm('#e8e0cf', int(z) + (x > 0), tall=1.15), x, 0, -z, z, k)
    for x, z in ((-X + 0.42, 16.3), (X - 0.42, 9.1), (-X + 0.42, 9.1), (X - 0.42, 16.3)): r.put(bench('#7b2a30', '#f1ebdc', '#c89b45'), x, 0, -z, math.pi / 2)
    return r


@piece
def dentil(g, c): g.paint(c, 0.3, 0, PLASTER).box(0, 0, 0, 0.12, 0.09, 0.2, 0.01)


# ---------- 1920 to 1939: black lacquer and gold ----------
@piece
def tiers(g, gold):
    """A stepped chandelier hanging from y = 0; its light is separate."""
    g.paint(gold, 0.88, 1); g.lathe([(0.3, -0.05), (0.32, -0.03), (0.32, 0)], 24)
    for i in range(3): a = TAU * i / 3; g.tube([(0.2 * math.sin(a), 0, 0.2 * math.cos(a)), (0.2 * math.sin(a), -0.5, 0.2 * math.cos(a))], 0.012, 6)
    for r, y in ((0.98, -0.5), (0.66, -0.82), (0.36, -1.12)): g.lathe([(r - 0.05, y - 0.05), (r + 0.015, y - 0.05), (r + 0.03, y - 0.02), (r + 0.03, y + 0.02), (r + 0.01, y + 0.04), (r - 0.05, y + 0.04)], 40)
    g.lathe([(0, -1.52), (0.03, -1.48), (0.06, -1.42), (0.03, -1.38), (0.2, -1.36), (0.21, -1.34), (0, -1.33)], 16)


def rods(r, x, y, z):
    """The glass rods of a chandelier, shining."""
    for R, y1, h, n in ((0.95, -0.55, 0.36, 44), (0.63, -0.87, 0.34, 32), (0.33, -1.17, 0.3, 18)):
        V, F, C = [], [], []
        for i in range(n):
            for k, (q, w) in enumerate(((-0.42, 0), (0, 0.028), (0.42, 0))):
                a = TAU * (i + q) / n
                for t in (0, 1): V.append((x + (R + w) * math.sin(a), y + y1 - h * t, z + (R + w) * math.cos(a))); C.append(mix('#ffd793', '#fff3d8', k == 1))
            b = 6 * i; F += [(b + 1, b + 3, b + 2, b), (b + 3, b + 5, b + 4, b + 2)]
        r.glow.paint('#ffffff', 0, 0, 0, 1.5).add(V, F, 20, C)


@piece
def deco_column(g, h, black, gold):
    """Half a fluted column on a wall, black with gold in the flutes, stepping back at the top."""
    g.paint(black, 0.92, 0, MARBLE).box(0, 0, 0.14, 0.84, 0.3, 0.42, 0.01); g.paint(gold, 0.85, 1).box(0, 0.3, 0.13, 0.78, 0.035, 0.38, 0.006); g.paint(black, 0.92, 0, MARBLE)
    n = 9; y1 = h - 0.75; g.lathe([(0.3, 0.33), (0.3, y1)], n * 4, 25, -math.pi / 2, math.pi / 2, flute=lambda a: 1 - 0.09 * (1 - abs(math.cos((a + math.pi / 2) * n)) ** 0.6))
    g.paint(gold, 0.85, 1)
    for i in range(n): a = -math.pi / 2 + math.pi * (i + 0.5) / n; g.tube([(0.283 * math.sin(a), 0.34, 0.283 * math.cos(a)), (0.283 * math.sin(a), y1, 0.283 * math.cos(a))], 0.011, 4)
    for k in range(4): g.paint(gold if k % 2 == 0 else black, 0.85, k % 2 == 0).box(0, y1 + k * 0.1, 0.12 + 0.02 * k, 0.66 + 0.07 * k, 0.1, 0.34 + 0.05 * k, 0.008)
    g.paint(gold, 0.85, 1)
    for i in range(7): a = math.pi * (i + 0.5) / 7; q = 0.38 - 0.05 * abs(i - 3); g.tube([(0.05 * math.cos(a), y1 + 0.42, 0.24), (q * math.cos(a), y1 + 0.42 + q * 0.86 * math.sin(a), 0.2)], [0.012, 0.034], 5)


def sunburst(r, z, y, gold, dark, R=2.5, n=17):
    """Rays over the way out, standing off the wall."""
    g = r.own
    with g.at(0, y, z):
        for i in range(n):
            a = math.pi * (i + 0.5) / n; q = R * (1 if i % 2 == 0 else 0.76); w = 0.075; d = (math.cos(a), math.sin(a)); p = (-d[1], d[0])
            g.paint(gold if i % 2 == 0 else dark, 0.85, 1 if i % 2 == 0 else 0); g.add([(d[0] * 0.5 - p[0] * 0.02, d[1] * 0.5 - p[1] * 0.02, 0.02), (d[0] * q - p[0] * w, d[1] * q - p[1] * w, 0.02), (d[0] * (q + 0.1), d[1] * (q + 0.1), 0.02), (d[0] * q + p[0] * w, d[1] * q + p[1] * w, 0.02), (d[0] * 0.5 + p[0] * 0.02, d[1] * 0.5 + p[1] * 0.02, 0.02), (d[0] * 0.5, d[1] * 0.5, 0.05), (d[0] * q, d[1] * q, 0.1)], [(0, 1, 6, 5), (1, 2, 6), (2, 3, 6), (3, 4, 5, 6)], 15)
        g.paint(gold, 0.88, 1).tube([(0.48 * math.cos(a), 0.48 * math.sin(a), 0.05) for a in [math.pi * k / 20 for k in range(21)]], 0.03, 6).tube([(0.4 * math.cos(a), 0.4 * math.sin(a), 0.05) for a in [math.pi * k / 20 for k in range(21)]], 0.018, 6)


@piece
def wireless(g):
    """A cathedral-topped wireless with a round fretted speaker, 1.5 m tall, on a low stand."""
    wood = '#6b3517'; o = [(-0.55, 0), (0.55, 0), (0.55, 0.85), *[(0.55 * math.cos(a), 0.85 + 0.62 * math.sin(a) ** 0.85) for a in [math.pi * i / 18 for i in range(1, 18)]], (-0.55, 0.85)]
    with g.at(0, 0.3, 0): g.paint(wood, 0.75, 0, WOOD).plate(o, 0.62, r=0.025, angle=40); g.paint('#c98d3a', 0.8, 1)
    with g.at(0, 0.3, 0.32): g.sweep([(0, 0), (0, 0.02), (0.02, 0.03), (0.045, 0.02), (0.045, 0)], [(x * 0.93, 0.05 + y * 0.93, 0) for x, y in o], up=(0, 0, 1), closed=True)
    with g.at(0, 1.18, 0.318, pitch=math.pi / 2): g.paint('#3b2a18', 0.1, 0, CLOTH).lathe([(0.33, 0.004), (0, 0.004)], 28); g.paint(wood, 0.75, 0, WOOD).lathe([(0.37, 0), (0.37, 0.03), (0.35, 0.04), (0.33, 0.03), (0.33, 0.0)], 28)
    with g.at(0, 1.18, 0.335): 
        for i in range(-3, 4): h = math.sqrt(0.34 ** 2 - (i * 0.09) ** 2); g.box(i * 0.09, -h, 0, 0.028, 2 * h, 0.022, 0.006)
        for q in (-0.13, 0.13): h = math.sqrt(0.34 ** 2 - q * q); g.box(0, q - 0.014, 0.0, 2 * h, 0.028, 0.02, 0.006)
    g.paint('#2a160b', 0.6, 0, WOOD).box(0, 0, 0, 1.3, 0.1, 0.76, 0.015).box(0, 0.1, 0, 1.18, 0.2, 0.68, 0.02); g.paint('#c98d3a', 0.8, 1)
    for x in (-0.36, -0.13, 0.13, 0.36):
        with g.at(x, 0.52, 0.325, pitch=math.pi / 2): g.lathe([(0.05, 0), (0.05, 0.015), (0.038, 0.02), (0.034, 0.055), (0, 0.06)], 14)
    g.box(0, 0.63, 0.315, 0.66, 0.17, 0.02, 0.006)


@piece
def club_chair(g, c, trim):
    """A round-backed leather armchair."""
    g.paint(c, 0.5, 0, LEATHER); back = [(0.46 * math.sin(a), 0, -0.44 * math.cos(a)) for a in [lerp(-1.95, 1.95, i / 14) for i in range(15)]]
    for y, r, k in ((0.22, 0.13, 1.0), (0.42, 0.13, 1.0), (0.62, 0.12, 1.0)): g.tube([(x * k, y + (0.13 * smooth((-z + 0.1) / 0.5) * (y > 0.5)), z * k) for x, _, z in back], r, 8)
    g.box(0, 0.12, 0.06, 0.72, 0.24, 0.78, 0.06); g.box(0, 0.34, 0.1, 0.66, 0.16, 0.74, 0.07); g.paint(trim, 0.85, 1).lathe([(0.42, 0), (0.42, 0.07), (0, 0.07)], 24)


def deco():
    """1920: black lacquer, gold and stepped light."""
    black, gold = '#17120f', '#e0ab4c'; T = dict(wall='#17555c', low=black, trim=gold, trim_metal=1, trim_gloss=0.82, floor='#8a806c', shine=0.95, metal=gold, bronze='#d9a441', back='#12100d', sill=black)
    r = Room('1920', 16, 7.2, LONG); top = 5.95; shell(r, T, wall_top=top); g, X, L, h = r.own, r.w / 2, r.long, r.h
    for s in (-1, 1): g.paint(black, 0.9, 0, MARBLE); g.sheet((s * (X - 0.02), 0, 0 if s < 0 else -L), (0, 0, -L if s < 0 else L), (0, UP, 0), 56, 4)
    a = DOOR['w'] / 2 + 0.36
    for z, to in ((0, -1), (-L, 1)):
        for s in (-1, 1): g.sheet((min(s * a, s * X), 0, z + to * 0.02) if to > 0 else (max(s * a, s * X), 0, z + to * 0.02), ((X - a) * to, 0, 0), (0, UP, 0), 12, 4)
    g.paint(gold, 0.82, 1)
    for y, d, t in ((0.0, 0.05, 0.1), (0.16, 0.03, 0.02), (0.22, 0.03, 0.02), (0.6, 0.028, 0.03), (1.12, 0.06, 0.05)): run(r, [(0, y), (d, y), (d, y + t), (0, y + t)])
    for i in range(-1, 26):                                                 # a stepped gold mark at every year
        for s in (-1, 1): r.put(step_mark(gold), s * (X - 0.02), 0, -1.5 - i, -s * math.pi / 2)
    steps, y = [(X, top, 0.0), (X - 1.5, top + 0.42, 0.0), (X - 3.1, top + 0.84, 0.0), (X - 4.7, h + 0.06, 0.0)], top; glowc = (1, 0.74, 0.38)
    for i, (x, y, _) in enumerate(steps):                                   # the ceiling climbs in steps, each lit from behind
        if i + 1 < len(steps):
            x2, y2, _ = steps[i + 1]
            for s in (-1, 1):
                q = [(s * x, y, -L), (s * x2, y, -L), (s * x2, y, 0), (s * x, y, 0)]; r.flat(f'step{i}{s}', q, [(0, 1, 2, 3) if s < 0 else (3, 2, 1, 0)], [(0, 0), (1, 0), (1, 1), (0, 1)], (x - x2, L), '#4a3a28', 0.55, dense=0.5)
                w = [(s * x2, y, 0), (s * x2, y, -L), (s * x2, y2, -L), (s * x2, y2, 0)]; r.flat(f'rise{i}{s}', w, [(0, 1, 2, 3) if s < 0 else (3, 2, 1, 0)], [(0, 0), (1, 0), (1, 1), (0, 1)], (L, y2 - y), '#6b5433', 0.4, dense=0.6)
                g.paint(gold, 0.85, 1); lip = [(0, -0.05), (0.09, -0.05), (0.11, -0.02), (0.11, 0.06), (0.09, 0.09), (0.07, 0.09), (0.07, 0)]; g.sweep(lip if s < 0 else [(u, v) for u, v in lip], [(s * x2, y, 0), (s * x2, y, -L)] if s < 0 else [(s * x2, y, -L), (s * x2, y, 0)], cut=1.0)
                r.glow.paint(glowc, 0, 0, 0, 2.2).box(s * (x2 - 0.03), y + 0.035, -L / 2, 0.03, 0.03, L - 0.1, 0.002); r.light('AREA', (s * (x2 - 0.05), y + 0.1, -L / 2), (s * (x2 - 0.6), y + 0.5, -L / 2), 420, (1, 0.78, 0.48), 0.05, size_y=L - 0.4)
        else: r.flat('crown', [(-x, y, -L), (x, y, -L), (x, y, 0), (-x, y, 0)], [(0, 1, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], (2 * x, L), '#6b5433', 0.4, dense=0.6)
    for z, to in ((0, -1), (-L, 1)):                                        # the wall above the paper, inside the steps
        g.paint(black, 0.7); V = [(-X, top), (X, top)]; prof = [(X, top), *[p for i in range(3) for p in ((steps[i + 1][0], steps[i][1]), (steps[i + 1][0], steps[i + 1][1]))]]; ring = prof + [(-x, y) for x, y in prof[::-1]]
        with g.at(0, 0, z - to * 0.03): g.plate(ring[::-1] if to < 0 else ring[::-1], 0.06)
        for s in (-1, 1):
            for q in (2.55, X - 0.62): r.put(deco_column(top, black, gold), s * q, 0, z, 0 if to > 0 else math.pi)
    sunburst(r, -L + 0.02, 6.12, gold, '#1d5a5e', 1.05, 13)
    for z in (-3.5, -10.5, -17.5, -24.5): r.put(tiers(gold), 0, h, z); rods(r, 0, h, z); r.light('POINT', (0, h - 1.75, z), (0, 0, z), 900, (1, 0.84, 0.6), 0.35); r.lamp((0, h - 1.0, z), (1.35, 1.02, 0.6), 3, 2.6)
    r.sky = (0.03, 0.03, 0.03); r.expo = 2.2; aims(r, 1500, (1, 0.88, 0.68)); stands(r, '1920', '#0f4a50')
    r.put(wireless(), -4.9, 0, -27.0, 0.0, 1.15); r.glow.paint((1, 0.7, 0.3), 0, 0, 0, 1.8).box(-4.9, 0.66 * 1.15, -27.0 + 0.329 * 1.15, 0.66, 0.13, 0.01, 0.001); r.lamp((-4.9, 0.85, -26.4), (0.5, 0.32, 0.12), 1.2, 0.8)
    for x, z, yaw in ((-6.3, -25.3, 0.9 + math.pi / 2), (-3.4, -24.9, -0.6 + math.pi)): r.put(club_chair('#5a1f1a', gold), x, 0, z, yaw)
    for x, z in ((-X + 0.42, 16.3), (X - 0.42, 9.1), (-X + 0.42, 9.1), (X - 0.42, 16.3)): r.put(bench('#123f44', black, gold), x, 0, -z, math.pi / 2)
    return r


@piece
def step_mark(g, gold):
    g.paint(gold, 0.85, 1)
    for w, y0, y1 in ((0.16, 0.24, 0.42), (0.1, 0.24, 0.5), (0.04, 0.24, 0.58)): g.box(0, y0, 0.012 + 0.2 * (0.16 - w) * 0.6, w, y1 - y0, 0.024, 0.003)


# ---------- 1946 to 1970: pale timber and round skylights ----------
@piece
def sputnik(g, brass, n=22):
    """A burst of brass rods on a stem, hanging from y = 0; bulbs() lights the ends."""
    g.paint(brass, 0.85, 1).tube([(0, 0, 0), (0, -0.85, 0)], 0.014, 6); g.lathe([(0.09, -0.03), (0.09, 0)], 14); g.ball(0, -0.95, 0, 0.115, 14, 9)
    for x, y, z in bulbs(n): g.tube([(x * 0.1, -0.95 + y * 0.1, z * 0.1), (x * 0.56, -0.95 + y * 0.56, z * 0.56)], 0.0075, 4)


def bulbs(n): return [(math.sqrt(1 - y * y) * math.sin(i * 2.39996), y, math.sqrt(1 - y * y) * math.cos(i * 2.39996)) for i in range(n) for y in [1 - 2 * (i + 0.5) / n]]


@piece
def shell_chair(g, c, leg):
    """A moulded seat on four splayed legs."""
    V, F, nu, nv = [], [], 10, 12
    for d in (0, 0.02):
        for j in range(nv + 1):
            t = j / nv; y, z = (0.42 - 0.05 * math.sin(math.pi * t * 2), 0.32 - 0.62 * t * 2) if t < 0.5 else (0.42 + 0.95 * (t - 0.5), -0.3 - 0.36 * (t - 0.5)); y += 0.03 * smooth((0.5 - abs(t - 0.5)) * 2) * -1; w = 0.33 + 0.05 * math.sin(math.pi * t) - 0.1 * max(0, t - 0.8) * 3
            for i in range(nu + 1): u = i / nu * 2 - 1; V.append((u * w, y + 0.13 * abs(u) ** 2.6 * (1.4 if 0.35 < t < 0.75 else 0.7) - d, z + 0.12 * abs(u) ** 2.4 * (t > 0.5)))
    m = (nu + 1) * (nv + 1)
    for q in (0, m):
        for j in range(nv):
            for i in range(nu): b = q + j * (nu + 1) + i; f = (b, b + nu + 1, b + nu + 2, b + 1); F.append(f[::-1] if q == 0 else f)
    edge = [i for i in range(nu + 1)] + [j * (nu + 1) + nu for j in range(1, nv + 1)] + [nv * (nu + 1) + i for i in range(nu - 1, -1, -1)] + [j * (nu + 1) for j in range(nv - 1, 0, -1)]; F += [(edge[i], edge[(i + 1) % len(edge)], m + edge[(i + 1) % len(edge)], m + edge[i])[::-1] for i in range(len(edge))]
    g.paint(c, 0.6).add(V, F, 60); g.paint(leg, 0.35, 0, WOOD)
    for x in (-1, 1):
        for z in (-1, 1): g.tube([(x * 0.17, 0.37, z * 0.15 - 0.02), (x * 0.29, 0, z * 0.27 - 0.02)], [0.02, 0.012], 7)


@piece
def low_table(g, wood):
    a = [TAU * i / 28 for i in range(28)]; o = [(0.62 * math.cos(t) + 0.13 * math.cos(2 * t), 0.36 * math.sin(t) - 0.09 * math.cos(t) ** 2) for t in a]
    with g.at(0, 0.4, 0, pitch=-math.pi / 2): g.paint(wood, 0.6, 0, PLANK).plate(o, 0.035, r=0.008)
    for x, z in ((-0.36, 0.05), (0.42, 0.16), (0.42, -0.12)): g.tube([(x, 0.39, z), (x * 1.2, 0, z * 1.4)], [0.02, 0.012], 7)


@piece
def plates_rack(g, wood, black):
    """A scorer's rack: tin number plates on hooks, 0 to 9, some at the back and some leaning."""
    g.paint(wood, 0.35, 0, WOOD)
    for x in (-1.12, 1.12): g.box(x, 0, 0, 0.09, 2.25, 0.09, 0.01); g.box(x, 0, 0.12, 0.09, 0.07, 0.6, 0.01)
    for y in (1.18, 2.14): g.box(0, y, 0, 2.2, 0.09, 0.06, 0.01)
    for i in range(10):
        x, y = -0.86 + 0.43 * (i % 5), (1.38 if i < 5 else 0.42); tin(g, str((i + 1) % 10), x, y, 0.075, black)
    for k, (x, a) in enumerate(((-0.55, 0.0), (-0.18, 0.1), (0.62, -0.06))):
        with g.at(x, 0.02, 0.42 + 0.03 * k, a, pitch=-0.24): tin(g, '748'[k], 0, 0, 0, black)


def tin(g, word, x, y, z, black):
    w, h = 0.37, 0.66; g.paint(black, 0.35).box(x, y, z, w, h, 0.012, 0.004); g.paint('#f4f1e6', 0.3)
    with g.at(x, y, z + 0.006): g.words(word, 0.62, 0.004, 0, h / 2 - 0.0)
    g.paint('#b98a44', 0.8, 1)
    for q in (-0.12, 0.12): g.tube([(x + q, y + h - 0.03, z + 0.01), (x + q, y + h + 0.07, z + 0.01), (x + q, y + h + 0.075, z - 0.04)], 0.005, 4)


@piece
def rubber_plant(g, pot, wood, seed=1):
    """Big glossy leaves in a cone-shaped pot on legs."""
    q = random.Random(seed); g.paint(pot, 0.6).lathe([(0.14, 0.24), (0.27, 0.62), (0.26, 0.63), (0.235, 0.58), (0, 0.58)], 24); g.paint(wood, 0.35, 0, WOOD)
    for i in range(3): a = TAU * i / 3; g.tube([(0.13 * math.sin(a), 0.36, 0.13 * math.cos(a)), (0.2 * math.sin(a), 0, 0.2 * math.cos(a))], [0.018, 0.01], 6)
    for k in range(3):
        b = TAU * k / 3 + 0.4; stem = curve([(0.05 * math.sin(b), 0.58, 0.05 * math.cos(b)), (0.1 * math.sin(b), 1.0, 0.1 * math.cos(b)), (0.2 * math.sin(b), 1.45 + 0.25 * k, 0.2 * math.cos(b))], 8); g.paint('#5b4a2a', 0.2).tube(stem, 0.012, 5)
        for i in range(2, 9):
            for j in range(2):
                a = i * 2.4 + j * 2.7 + k; l = q.uniform(0.24, 0.36); p = Vector(stem[i]); d = Vector((math.sin(a), 0.42 - 0.06 * (8 - i), math.cos(a))).normalized(); s = d.cross(Vector((0, 1, 0))).normalized(); c = mix('#1f4a2a', '#3d7a3c', q.random()); n = s.cross(d); V = [p + d * 0.03]
                for t, w, y in ((0.3, 0.075, 0.01), (0.6, 0.085, -0.005), (0.85, 0.05, -0.04)): V += [p + d * (0.03 + l * t) - s * w + n * (y + 0.018), p + d * (0.03 + l * t) + n * y, p + d * (0.03 + l * t) + s * w + n * (y + 0.018)]
                V.append(p + d * (0.05 + l) - Vector((0, 0.05, 0))); F = [(0, 1, 2), (0, 2, 3), *[(3 * r + a, 3 * r + a + 3, 3 * r + a + 4, 3 * r + a + 1) for r in range(2) for a in (1, 2)], (7, 10, 8), (8, 10, 9)]
                P2 = V + [v - n * 0.003 for v in V]; m = len(V); nrm = (V[2] - V[1]).cross(V[0] - V[1]); g.s = (0.65, 0, 0, 0); g.add(P2, [tuple(f) if nrm.dot(n) > 0 else tuple(f)[::-1] for f in F] + [tuple(m + i for i in (f[::-1] if nrm.dot(n) > 0 else f)) for f in F], 60, [c] * m + [mix(c, '#6f8a4a', 0.35)] * m)


def ring_light(r, x, y, z, R, c, e, rim='#ffffff'):
    """A round well of daylight in the ceiling."""
    with r.own.at(x, y, z): r.own.paint(rim, 0.2, 0, PLASTER).lathe([(R + 0.07, 0.0), (R + 0.07, -0.05), (R + 0.03, -0.07), (R, -0.05), (R, 0.0)][::-1], 40)
    with r.glow.at(x, y - 0.008, z): r.glow.paint(c, 0, 0, 0, e).lathe([(R, 0), (0, 0)], 40)


def midcentury():
    """1946: pale walls, slatted timber, round skylights and plywood."""
    oak, white = '#c08c55', '#f6f3ea'; T = dict(wall='#d9e2d6', low='#b98650', trim=oak, trim_kind=PLANK, floor='#d5d0c2', shine=0.55, metal='#b98a44', bronze='#5d6b64', back='#f3f0e6', sill='#d8d2c4')
    r = Room('1946', 16.4, 5.8, LONG); shell(r, T); g, X, L, h = r.own, r.w / 2, r.long, r.h
    r.flat('ceiling', [(-X, h, -L), (X, h, -L), (X, h, 0), (-X, h, 0)], [(0, 1, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], (r.w, L), white, 0.05, 0, PLASTER, dense=0.8)
    for s in (-1, 1): g.paint(T['low'], 0.35, 0, WOOD); g.sheet((s * (X - 0.02), 0, 0 if s < 0 else -L), (0, 0, -L if s < 0 else L), (0, UP, 0), 56, 4)
    a = DOOR['w'] / 2 + 0.36
    for z, to in ((0, -1), (-L, 1)):
        for s in (-1, 1):
            g.sheet((min(s * a, s * X), 0, z + to * 0.02) if to > 0 else (max(s * a, s * X), 0, z + to * 0.02), ((X - a) * to, 0, 0), (0, UP, 0), 12, 4)
            for i in range(19): r.put(lath(T['low']), s * (a + 0.15 + i * (X - a) / 19), 0, z + to * 0.02, 0 if to > 0 else math.pi)
    for i in range(84):
        for s in (-1, 1): r.put(lath(T['low']), s * (X - 0.02), 0, -0.17 - i / 3, -s * math.pi / 2)
    g.paint(oak, 0.4, 0, PLANK); run(r, [(0, 0), (0.05, 0), (0.05, 0.1), (0, 0.1)]); run(r, [(0, 1.09), (0.09, 1.1), (0.1, 1.12), (0.1, 1.15), (0.08, 1.165), (0, 1.165)])
    for i in range(62):                                                     # slats that curl down from the ceiling to the wall
        for s in (-1, 1): r.put(slat(oak), s * X, h, -0.25 - i * (L - 0.5) / 61, 0 if s < 0 else math.pi)
    for i, z in enumerate((-3.2, -7.2, -11.2, -15.2, -19.2, -23.4)):
        x = 1.35 if i % 2 else -1.35; ring_light(r, x, h, z, 1.12, (0.9, 0.96, 1), 1.5); r.light('AREA', (x, h - 0.12, z), (x, 0, z), 190, (0.93, 0.97, 1), 1.9); r.lamp((x, h - 0.4, z), (0.8, 0.82, 0.75), 3.6)
        r.shafts.append(dict(p=[x, h, z], to=[x + 0.4, 0, z - 0.5], w=2.0, c=[0.05, 0.053, 0.052]))
    for z in (-5.2, -13.2, -21.3):
        for x in (-4.2, 4.2):
            r.put(sputnik(T['metal']), x, h, z); r.light('POINT', (x, h - 0.95, z), (x, 0, z), 55, (1, 0.82, 0.56), 0.4); r.lamp((x, h - 0.95, z), (0.6, 0.5, 0.34), 1.9, 1.0)
            for a0, b0, c0 in bulbs(22):
                with r.glow.at(x + a0 * 0.58, h - 0.95 + b0 * 0.58, z + c0 * 0.58, k=0.028): r.glow.paint((1, 0.86, 0.6), 0, 0, 0, 2.6).lathe([(0, -1), (0.85, -0.5), (0.85, 0.5), (0, 1)], 6, 180)
    r.sky = (0.05, 0.05, 0.05); r.expo = 0.85; aims(r, 200, (1, 0.95, 0.86)); stands(r, '1946', '#d9713b')
    r.put(plates_rack('#a8743f', '#16211c'), -4.6, 0, -27.2, 0.06); r.put(shell_chair('#d9713b', oak), -6.6, 0, -25.4, 1.25); r.put(shell_chair('#3f7f78', oak), -3.0, 0, -25.0, -0.9 + math.pi * 0); r.put(low_table(oak), -5.0, 0, -25.0, 0.4)
    for x, z in ((-7.4, 0.9), (7.4, 0.9), (7.4, 27.1), (7.2, 22.6)): r.put(rubber_plant('#f4f1e6' if x < 0 else '#d9713b', oak, int(z)), x, 0, -z, z)
    for x, z in ((-X + 0.45, 16.3), (X - 0.45, 9.1), (-X + 0.45, 9.1), (X - 0.45, 16.3)): r.put(slat_bench(oak, '#26302c'), x, 0, -z, math.pi / 2)
    burst_clock(r, 4.9, 3.6, -L + 0.03, T['metal'], oak); return r


@piece
def lath(g, c): g.paint(c, 0.35, 0, WOOD).box(0, 0.1, 0.012, 0.255, 1.0, 0.036, 0.012)


@piece
def slat(g, c):
    """One curl of timber: out along the ceiling and down the wall. Its corner is at the origin and it runs towards +x."""
    o = curve([(0.11, -0.64, 0), (0.18, -0.48, 0), (0.36, -0.32, 0), (0.72, -0.22, 0), (1.4, -0.18, 0), (2.5, -0.16, 0)], 12); i = curve([(2.5, -0.045, 0), (1.4, -0.05, 0), (0.6, -0.07, 0), (0.24, -0.16, 0), (0.05, -0.36, 0), (0.0, -0.62, 0)], 12)
    g.paint(c, 0.35, 0, PLANK).plate([(q[0], q[1]) for q in o + i], 0.075, r=0.0, angle=40)


@piece
def slat_bench(g, c, leg):
    g.paint(c, 0.4, 0, WOOD)
    for i in range(7): g.box(-0.24 + i * 0.08, 0.4, 0, 0.055, 0.045, 1.0, 0.008)
    for z in (-0.32, 0.32): g.paint(leg, 0.5, 0.5).box(0, 0.36, z, 0.5, 0.035, 0.03, 0.004); [g.tube([(x * 0.22, 0.37, z), (x * 0.26, 0, z * 1.15)], 0.011, 6) for x in (-1, 1)]


def burst_clock(r, x, y, z, brass, oak):
    with r.own.at(x, y, z):
        g = r.own
        for i in range(24): a = TAU * i / 24; q = 0.62 if i % 2 else 0.8; g.paint(oak if i % 2 else brass, 0.6, 0 if i % 2 else 1).tube([(0.2 * math.sin(a), 0.2 * math.cos(a), 0.03), (q * math.sin(a), q * math.cos(a), 0.03)], [0.012, 0.022 if i % 2 else 0.008], 5)
        with g.at(pitch=math.pi / 2): g.paint(brass, 0.85, 1).lathe([(0.27, 0), (0.27, 0.05), (0.24, 0.06), (0.235, 0.05)], 32); g.paint('#f7f4ea', 0.4).lathe([(0.24, 0.05), (0, 0.05)], 32)
        for a, l, w in ((-0.55, 0.12, 0.014), (0.0, 0.19, 0.009)): g.paint('#1c1c1c', 0.3).tube([(0, 0, 0.065), (l * math.sin(a), l * math.cos(a), 0.065)], w * 0.6, 5)


# ---------- 1971 to 1995: neon, brown and orange ----------
@piece
def television(g, body, seed):
    """An old set with a curved screen, two knobs and an aerial. The picture is separate: its middle is (-0.08, 0.31, 0.2)."""
    g.paint(body, 0.55, 0, PLANK if seed % 2 else PLAIN).box(0, 0.05, 0, 0.78, 0.52, 0.44, 0.03); g.box(0, 0.12, -0.25, 0.56, 0.38, 0.14, 0.04); g.paint('#1a1816', 0.5).box(0, 0.075, 0.21, 0.73, 0.47, 0.03, 0.012); g.paint('#c9c2b4', 0.7, 0.7)
    for y in (0.4, 0.29):
        with g.at(0.29, y, 0.225, pitch=math.pi / 2): g.lathe([(0.036, 0), (0.034, 0.02), (0.022, 0.03), (0, 0.032)], 10)
    for i in range(5): g.box(0.29, 0.12 + i * 0.022, 0.226, 0.09, 0.009, 0.006, 0.001)
    for x in (-0.28, 0.28): g.paint('#1a1816', 0.4).tube([(x, 0.06, 0.12), (x * 1.1, 0, 0.14)], 0.013, 5).tube([(x, 0.06, -0.12), (x * 1.1, 0, -0.14)], 0.013, 5)
    if seed % 3 == 0: [g.paint('#c9c2b4', 0.8, 1).tube([(0, 0.57, -0.05), (q * 0.27, 1.0, -0.12)], 0.0045, 4) for q in (-1, 1)]


BARS = ('#f2f0e4', '#f2c230', '#35b6b0', '#4aa84a', '#c2478a', '#d2402c', '#2b4aa8')


def screen(glow, e, seed):
    """A bulging screen with bars, rings or a sunset on it, all our own."""
    V, C, F, nx, ny = [], [], [], 28, 20
    for j in range(ny + 1):
        for i in range(nx + 1):
            u, v = i / nx * 2 - 1, j / ny * 2 - 1; k = 1 - 0.06 * (u * u + v * v); V.append((-0.08 + 0.265 * u * (1 - 0.05 * v * v), 0.31 + 0.195 * v * (1 - 0.05 * u * u), 0.226 + 0.03 * k * (1 - u ** 4) * (1 - v ** 4)))
            if seed % 3 == 0: c = ink(BARS[min(6, int((u + 1) * 3.5))]) if v > -0.35 else ink(BARS[6 - min(6, int((u + 1) * 3.5))], 0.5) if v > -0.6 else ink('#1b1b22')
            elif seed % 3 == 1: d = math.hypot(u * 1.3, v); c = ink(('#f6e3b4', '#d2402c', '#f2c230', '#2b6a8a', '#1b1b22')[min(4, int(d * 3.4))])
            else: d = math.hypot(u * 1.3, v + 0.35); c = ink('#ffd98a') if d < 0.5 and v > -0.35 else mix('#ff8a3a', '#6a2a6a', (v + 0.35) / 1.35) if v > -0.35 else mix('#2a1440', '#ff8a3a', 0.45 if int((v + 1) * 14) % 2 else 0.1)
            C.append(c)
    F = [(j * (nx + 1) + i, j * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i + 1, (j + 1) * (nx + 1) + i) for j in range(ny) for i in range(nx)]; glow.paint('#ffffff', 0, 0, 0, e).add(V, F, 180, C)


@piece
def lava(g, metal):
    g.paint(metal, 0.85, 1).lathe([(0.12, 0), (0.12, 0.02), (0.06, 0.13), (0.085, 0.2), (0.085, 0.215), (0, 0.215)], 20).lathe([(0.05, 0.62), (0.05, 0.64), (0.035, 0.72), (0, 0.725)], 20)


@piece
def pouffe(g, c, dark):
    """One round-cornered block of a modular sofa."""
    g.paint(dark, 0.3).box(0, 0, 0, 0.62, 0.08, 0.62, 0.02); g.paint(c, 0.1, 0, CLOTH)
    for y, r in ((0.17, 0.10), (0.33, 0.115)): V, F = blockish(0.36, r, y); g.add(V, F, 80)


def blockish(a, r, y, n=20, m=6):
    V, F = [], []
    for j in range(m + 1):
        q = math.pi * j / m - math.pi / 2; w = a - r * 0.6 + r * math.cos(q) * 0.6
        for i in range(n): t = TAU * i / n; k = (abs(math.sin(t)) ** 5 + abs(math.cos(t)) ** 5) ** (-1 / 5); V.append((w * k * math.sin(t), y + r * math.sin(q), w * k * math.cos(t)))
    F = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(m) for i in range(n)] + [tuple(range(n))[::-1], tuple(range(m * n, (m + 1) * n))]; return V, F


@piece
def mirror_ball(g):
    g.paint('#e9edf2', 0.95, 1); n, m = 26, 14; q = random.Random(2)
    for j in range(m):
        a0, a1 = math.pi * j / m, math.pi * (j + 0.94) / m; k = max(5, int(n * math.sin((a0 + a1) / 2)))
        for i in range(k):
            b0, b1 = TAU * i / k, TAU * (i + 0.94) / k; V = [(0.42 * math.sin(a) * math.sin(b), 0.42 * math.cos(a), 0.42 * math.sin(a) * math.cos(b)) for a, b in ((a0, b0), (a1, b0), (a1, b1), (a0, b1))]; g.add(V, [(0, 1, 2, 3)], 10)
    g.paint('#26140d', 0.4).ball(0, 0, 0, 0.415, 20, 12); g.paint('#c9c2b4', 0.8, 1).tube([(0, 0.4, 0), (0, 1.0, 0)], 0.012, 6)


def neon():
    """1971: brown and orange, tubes of light, televisions and arches of colour."""
    brown, dark = '#4a2415', '#2a1510'; T = dict(wall='#b9703f', low=brown, trim='#5a2c18', trim_kind=PLANK, floor='#a56a48', shine=0.12, metal='#d8963c', bronze='#c9c2b6', back='#2a120b', sill='#3a1c12')
    r = Room('1971', 16, 6, LONG); shell(r, T); g, X, L, h = r.own, r.w / 2, r.long, r.h
    r.flat('ceiling', [(-X, h, -L), (X, h, -L), (X, h, 0), (-X, h, 0)], [(0, 1, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], (r.w, L), '#7a4630', 0.35, dense=0.7)
    for s in (-1, 1): g.paint(brown, 0.45, 0, WOOD); g.sheet((s * (X - 0.02), 0, 0 if s < 0 else -L), (0, 0, -L if s < 0 else L), (0, UP, 0), 56, 4)
    a = DOOR['w'] / 2 + 0.36
    for z, to in ((0, -1), (-L, 1)):
        for s in (-1, 1): g.sheet((min(s * a, s * X), 0, z + to * 0.02) if to > 0 else (max(s * a, s * X), 0, z + to * 0.02), ((X - a) * to, 0, 0), (0, UP, 0), 12, 4)
    chrome = [(0, 0), (0.05, 0), (0.05, 0.02), (0.02, 0.03), (0.02, 0.05), (0.05, 0.06), (0.05, 0.08), (0, 0.08)]; g.paint('#d8c9b0', 0.85, 1); run(r, chrome, 1.08); run(r, [(0, 0), (0.03, 0), (0.03, 0.12), (0, 0.12)])
    for i, (c, x) in enumerate((('#ffc03a', 0.95), ('#ff8a2a', 1.4), ('#ff4a30', 1.85), ('#e0317a', 2.3))):     # four loops of neon round the ceiling
        n = 14; path = [(x * math.cos(t), h - 0.2 - 0.02 * i, -L + 2.6 + 0.0 - (x * math.sin(t))) for t in [math.pi * k / n for k in range(n + 1)]] + [(-x * math.cos(t), h - 0.2 - 0.02 * i, -2.6 + x * math.sin(t)) for t in [math.pi * k / n for k in range(n + 1)]]
        V = []
        for p, q in zip(path, path[1:] + path[:1]): k = max(1, int((Vector(q) - Vector(p)).length / 3)); V += [tuple(Vector(p).lerp(Vector(q), j / k)) for j in range(k)]
        r.glow.paint(ink(c), 0, 0, 0, 3.4).tube(V, 0.032, 6, closed=True); g.paint('#1a0d08', 0.5).tube([(x1, h - 0.06, z1) for x1, _, z1 in V], 0.06, 5, closed=True)
        for s in (-1, 1): r.light('AREA', (s * x, h - 0.3, -L / 2), (s * x, 0, -L / 2), 170, mix(c, '#fff0dc', 0.5), 0.1, size_y=L - 6)
    for i in range(13):                                                     # deep boxes over the sides
        for s in (-1, 1): g.paint(dark, 0.25, 0, PLANK).box(s * (X / 2 + 1.55), h - 0.42, -1.1 - i * 2.15, X - 3.2, 0.42, 0.14, 0.01)
    for z in (-3.5, -9.5, -15.5, -21.5):
        for x in (-5.4, 5.4):
            y = h - 1.25; g.paint(T['metal'], 0.85, 1).tube([(x, h, z), (x, y + 0.24, z)], 0.012, 6)
            with g.at(x, y, z): g.lathe([(0.1, 0.2), (0.11, 0.24), (0.03, 0.3), (0, 0.3)], 14)
            r.glow.paint((1, 0.84, 0.58), 0, 0, 0, 1.7).ball(x, y, z, 0.24, 16, 10); r.light('POINT', (x, y, z), (x, 0, z), 210, (1, 0.88, 0.7), 0.26); r.lamp((x, y, z), (1.25, 0.82, 0.5), 3, 1.5)
    for z, to in ((-L, 1), (0, -1)):                                        # arches of colour round the doors, each standing further off the wall
        for i, c in enumerate(('#7a2a18', '#d2402c', '#f28a2a', '#f6c23c', '#f6e3b4')):
            R1, R0 = 4.62 - i * 0.34, 4.62 - i * 0.34 - 0.36; d = 0.05 + 0.035 * i; n = 28; y1 = min(h - 0.05, 9); o = []
            for q in (-1, 1):
                pts = [(q * R1, 0.0), (q * R1, 1.6)]; arc1 = [(q * R1 * math.cos(t), 1.6 + 4.2 * R1 / 4.62 * math.sin(t)) for t in [math.pi / 2 * k / n for k in range(1, n + 1)]]; arc0 = [(q * R0 * math.cos(t), 1.6 + 4.2 * R0 / 4.62 * math.sin(t)) for t in [math.pi / 2 * k / n for k in range(n, 0, -1)]]
                ring = pts + arc1 + arc0 + [(q * R0, 1.6), (q * R0, 0.0)]; ring = ring if q > 0 else ring[::-1]
                with g.at(0, 0, z + to * d / 2, 0 if to > 0 else math.pi): g.paint(c, 0.45); g.plate(ring, d, angle=30)
    r.put(mirror_ball(), 0, h - 1.05, -12.6); r.light('POINT', (0, h - 1.7, -12.6), (0, 0, -12.6), 60, (1, 0.7, 0.5), 0.5)
    r.sky = (0.03, 0.02, 0.02); r.expo = 1.5; aims(r, 640, (1, 0.92, 0.8)); stands(r, '1971', '#d2402c')
    k = 0                                                                   # a wall of televisions, and a sofa to watch them from
    for row, (n, y) in enumerate(((4, 0), (3, 0.6), (2, 1.2))):
        for i in range(n):
            x, z, yaw = -5.6 + (i - (n - 1) / 2) * 0.86, -27.35, 0.1 * math.sin(i * 7 + row * 3); r.put(television(('#6b3a1e', '#e8dcc2', '#d2602c')[(i + row) % 3], k), x, y, z, yaw)
            with r.glow.at(x, y, z, yaw): screen(r.glow, 1.35, k)
            k += 1
    r.light('AREA', (-5.6, 1.0, -27.0), (-5.6, 0.6, -20), 60, (0.75, 0.85, 1), 2.6, size_y=1.6); r.lamp((-5.6, 1.1, -26.9), (0.5, 0.6, 0.75), 1.8, 1.8)
    for i in range(3): r.put(pouffe('#d2602c' if i != 1 else '#e39a2c', dark), -6.35 + i * 0.74, 0, -25.2)
    for x, z, c in ((-7.5, 26.9, (1, 0.35, 0.12)), (7.45, 0.8, (1, 0.35, 0.12)), (-7.45, 0.8, (1, 0.3, 0.5)), (7.4, 22.6, (1, 0.6, 0.15))):
        g.paint(dark, 0.4, 0, WOOD).box(x, 0, -z, 0.4, 0.55, 0.4, 0.02); r.put(lava('#c9c2b4'), x, 0.55, -z, 0, 1.5); r.glass.paint('#ffffff')
        with r.glow.at(x, 0.55, -z, k=1.5):
            for y, q, dx in ((0.27, 0.055, 0), (0.36, 0.036, 0.02), (0.46, 0.042, -0.015), (0.55, 0.026, 0.01)): r.glow.paint(c, 0, 0, 0, 1.6).ball(dx, y, 0, (q, q * 1.2, q), 10, 8)
        with r.glass.at(x, 0.55, -z, k=1.5): r.glass.lathe([(0.08, 0.215), (0.086, 0.3), (0.05, 0.62)], 18)
        r.light('POINT', (x, 1.25, -z), (x, 0, -z), 16, c, 0.12); r.lamp((x, 1.25, -z), tuple(v * 0.7 for v in c), 1.2, 0.8)
    for x, z in ((-X + 0.5, 16.3), (X - 0.5, 9.1), (-X + 0.5, 9.1), (X - 0.5, 16.3)):
        for i in (-1, 1): r.put(pouffe('#7a2a18' if i < 0 else '#d2602c', dark), x, 0, -z + i * 0.37)
    return r


# ---------- 1996 to 2020: white ribs and daylight ----------
@piece
def wing(g, half, slot, rise, c):
    """One rib of the roof, from the wall at (half, 0) up to the slot of sky at (slot, rise): deep where it leaves the wall, a blade at the top."""
    n = 16; at = lambda t: (slot + (half - slot) * math.cos(t), rise * math.sin(t)); o, i = [], []
    for k in range(n + 1): t = math.pi / 2 * k / n; x, y = at(t); d = lerp(0.62, 0.16, smooth(k / n)); m = Vector((-math.cos(t) * rise, -math.sin(t) * (half - slot), 0)).normalized(); o.append((x, y)); i.append((x + m.x * d, y + m.y * d))
    g.paint(c, 0.35, 0, PLAIN).plate(o + [(slot - 0.16, rise), (slot - 0.16, rise - 0.12)] + i[::-1], 0.075, angle=30)


BALL = '#8f1a1c'


@piece
def cut_ball(g, seed=1):
    """Half a cricket ball, 1 m from its middle to its skin, with the cut face up at y = 0: cork in the middle, then wool and cork in turn, then leather."""
    n = 56; g.paint(BALL, 0.5, 0, LEATHER).lathe([(math.sin(a), -math.cos(a)) for a in [math.pi / 2 * i / 16 for i in range(17)]] + [(0.985, 0.012), (0.955, 0.014), (0.935, 0.0)], n, 50)
    g.paint('#c9a06a', 0.05, 0, STONE).lathe([(0.34, 0.012), (0.325, 0.03), (0.2, 0.034), (0, 0.036)], 32); q = random.Random(seed)
    for k, (a, b) in enumerate(((0.34, 0.45), (0.45, 0.53), (0.53, 0.66), (0.66, 0.74), (0.74, 0.88), (0.88, 0.935))):
        if k % 2: g.paint('#a67c4c' if k < 5 else '#7a5a38', 0.05, 0, STONE).lathe([(b, 0.0), (b - 0.01, 0.012), (a + 0.01, 0.012), (a, 0.0)], n, 40)
        else:                                                               # wool wound round and round
            m = round((b - a) / 0.0215); p = []
            for i in range(m)[::-1]: r0 = a + (b - a) * i / m; w = (b - a) / m; p += [(r0 + w, 0.0), (r0 + w * 0.75, 0.014), (r0 + w * 0.25, 0.014)]
            g.paint('#e8dcc0' if k != 2 else '#d8c39a', 0.05, 0, CLOTH).lathe(p + [(a, 0.0)], n, 80)
    for j, x in enumerate((-0.13, -0.08, -0.028, 0.028, 0.08, 0.13)):       # the seam: a raised band and six rows of stitches
        rr = math.sqrt(1 - x * x) + 0.012
        for i in range(30): a = math.pi * (i + 0.5 * (j % 2) + 0.3) / 31 - math.pi / 2; b = a + 0.055; s = 0.012 * (1 if x > 0 else -1); g.paint('#f1e8d6', 0.2, 0, CLOTH).tube([(x - s, -rr * math.cos(a), rr * math.sin(a)), (x, -(rr + 0.014) * math.cos((a + b) / 2), (rr + 0.014) * math.sin((a + b) / 2)), (x + s, -rr * math.cos(b), rr * math.sin(b))], 0.0095, 4, caps=False)
    band = [(-0.16, 0.985), (-0.15, 1.0), (-0.05, 1.012), (0, 1.0), (0.05, 1.012), (0.15, 1.0), (0.16, 0.985)]; m = 30; V = [(x, -r * math.cos(t), r * math.sin(t)) for t in [math.pi * i / m - math.pi / 2 for i in range(m + 1)] for x, r in band]; w = len(band)
    g.paint(BALL, 0.45, 0, LEATHER).add(V, [(i * w + j, i * w + j + 1, (i + 1) * w + j + 1, (i + 1) * w + j)[::-1] for i in range(m) for j in range(w - 1)], 50)


@piece
def red_ball(g):
    """A whole ball, 1 m from its middle to its skin."""
    g.paint(BALL, 0.75, 0, LEATHER).ball(0, 0, 0, 1, 14, 9)
    for x in (-0.1, 0, 0.1): r = math.sqrt(1 - x * x) + 0.004; g.paint('#f1e8d6', 0.2).tube([(x, r * math.cos(a), r * math.sin(a)) for a in [TAU * i / 18 for i in range(18)]], 0.022, 3, closed=True)


@piece
def ribbon_bench(g, c):
    """A white bench made of one folded sheet."""
    o = [(-0.95, 0.0), (-1.02, 0.36), (-0.93, 0.45), (0.93, 0.45), (1.02, 0.36), (0.95, 0.0)]; i = [(0.89, 0.0), (0.95, 0.34), (0.9, 0.39), (-0.9, 0.39), (-0.95, 0.34), (-0.89, 0.0)]; g.paint(c, 0.6).plate(o + i, 0.42, angle=25)


@piece
def small_tree(g, pot, seed=1):
    """A young olive tree in a tall pot."""
    q = random.Random(seed); g.paint(pot, 0.5).lathe([(0.2, 0), (0.27, 0.5), (0.275, 0.52), (0.245, 0.52), (0.24, 0.47)], 28); g.paint('#2a2019', 0.05).lathe([(0.24, 0.47), (0, 0.48)], 16); tips = []
    trunk = curve([(0, 0.45, 0), (0.03, 0.8, 0.02), (-0.03, 1.15, 0.0), (0.02, 1.45, 0.03)], 10); g.paint('#6d6252', 0.1, 0, WOOD).tube(trunk, [lerp(0.032, 0.02, i / 10) for i in range(11)], 7)
    for i in range(9):
        a = i * 2.4; l = q.uniform(0.35, 0.6); b = Vector(trunk[7 + i % 4]); e = b + Vector((math.sin(a) * l * 0.75, l * q.uniform(0.7, 1.2), math.cos(a) * l * 0.75)); m = (b + e) / 2 + Vector((math.sin(a), 0.2, math.cos(a))) * 0.06; g.tube([tuple(b), tuple(m), tuple(e)], [0.012, 0.008, 0.004], 4); tips += [(m, 0.2), (e, 0.26), ((m + e) / 2, 0.22)]
    V, F, C = [], [], []
    for p, r in tips:
        for _ in range(17):
            d = Vector((q.gauss(0, 1), q.gauss(0, 1), q.gauss(0, 1))).normalized(); o = p + d * r * q.uniform(0.35, 1); u = d.cross(Vector((q.uniform(-1, 1), 1, q.uniform(-1, 1)))).normalized() * 0.016; t = (d + Vector((0, q.uniform(-0.4, 0.6), 0))).normalized() * 0.075; b = len(V); V += [o, o + t * 0.5 + u, o + t, o + t * 0.5 - u]; F += [(b, b + 1, b + 2, b + 3)]; c = mix('#5d7048', '#9aa883', q.random()); C += [c] * 4
    n = len(V); g.s = (0.3, 0, 0, 0); g.add(V + [v - (v - Vector((0, 1.7, 0))).normalized() * 0.002 for v in V], F + [tuple(n + i for i in f[::-1]) for f in F], 180, C + C)


def daylight():
    """1996: white ribs that open to a slot of sky, a polished floor, and a ball stopped again and again in its flight."""
    white = '#f4f6f8'; T = dict(wall='#eef1f4', low='#e3e8ed', trim='#c9d1d9', trim_gloss=0.55, floor='#b4babf', shine=0.85, metal='#9fb0c0', bronze='#5b7590', back='#dfe5ea', sill='#c3c9cf')
    r = Room('1996', 16.8, 7, LONG); top = 5.62; shell(r, T, wall_top=top); g, X, L = r.own, r.w / 2, r.long; slot, rise = 1.15, 2.9; n = 12
    arc = [(slot + (X - slot) * math.cos(math.pi / 2 * i / n), top + rise * math.sin(math.pi / 2 * i / n)) for i in range(n + 1)]; far = [0]
    for a, b in zip(arc, arc[1:]): far.append(far[-1] + math.dist(a, b))
    for s in (-1, 1):                                                       # the skin over the ribs
        V = [(s * x, y, z) for z in (0, -L) for x, y in arc]; F = [(i, i + 1, n + 2 + i, n + 1 + i) for i in range(n)]
        r.flat(f'wing{s}', V, F if s < 0 else [f[::-1] for f in F], [(j, d / far[-1]) for j in (0, 1) for d in far], (L, far[-1]), white, 0.1, 0, PLASTER, dense=0.7, angle=180)
        for i in range(41): r.put(wing(X, slot, rise, white), 0, top, -0.02 - 0.699 * i + (-0.03 if i == 0 else 0.03 if i == 40 else 0), 0 if s > 0 else math.pi)
        g.paint(white, 0.4); q = [(s * (X - 0.0), top - 0.1, 0), (s * (X - 0.0), top - 0.1, -L)]; g.sweep([(0, 0), (0.16, 0.0), (0.2, 0.05), (0.2, 0.12), (0.17, 0.12), (0.17, 0.06), (0, 0.06)], q if s < 0 else q[::-1], cut=1.0)
        r.glow.paint((0.75, 0.9, 1), 0, 0, 0, 1.6).box(s * (X - 0.1), top - 0.03, -L / 2, 0.05, 0.02, L - 0.1, 0.002); r.light('AREA', (s * (X - 0.12), top + 0.05, -L / 2), (s * (X - 1.6), top + 2, -L / 2), 120, (0.7, 0.86, 1), 0.08, size_y=L - 0.4)
        g.paint(white, 0.4).box(s * slot, top + rise - 0.22, -L / 2, 0.14, 0.62, L, 0.02, cut={'z': 1.4})
    for z, to in ((0, -1), (-L, 1)):                                        # the end walls, up to the ribs
        ring = arc + [(-x, y) for x, y in arc[::-1]]; V = [(0, top, z)] + [(x, y, z) for x, y in ring]; m = len(ring); r.flat('gable', V, [(0, i + 1, i + 2) if to > 0 else (0, i + 2, i + 1) for i in range(m - 1)], [((x + X) / (2 * X), (y - top) / rise) for x, y, _ in V], (2 * X, rise), T['wall'], 0.05, 0, PLASTER)
        g.paint(white, 0.45)
        for s in (-1, 1):
            for i in range(5): g.box(s * (X - 0.16 - 0.27 * i), 0, z + to * 0.1, 0.05, top + 0.9 - i * 0.03, 0.34 - 0.055 * i, 0.012, cut={'y': 0.8})
    clouds(r, 3.2, top + rise + 2.2, ('#9cc4ee', '#f7fafc'), 1.25, 8, 44); r.light('AREA', (0, top + rise + 0.3, -L / 2), (0, 0, -L / 2), 750, (0.9, 0.96, 1), 2.1, size_y=L - 0.4)
    for i in range(29): g.paint(white, 0.4).box(0, top + rise + 0.2, -0.05 - i * (L - 0.1) / 28, 2 * slot, 0.16, 0.05, 0.008)
    dash = T['metal']; g.paint(dash, 0.8, 1); run(r, [(0, 0), (0.02, 0), (0.02, 0.09), (0, 0.09)]); run(r, [(0, 0), (0.035, 0.0), (0.035, 0.025), (0, 0.025)], 1.13); g.paint(T['low'], 0.4)
    for s in (-1, 1): g.sheet((s * (X - 0.012), 0, 0 if s < 0 else -L), (0, 0, -L if s < 0 else L), (0, UP, 0), 56, 4)
    a = DOOR['w'] / 2 + 0.36
    for z, to in ((0, -1), (-L, 1)):
        for s in (-1, 1): g.sheet((min(s * a, s * X), 0, z + to * 0.012) if to > 0 else (max(s * a, s * X), 0, z + to * 0.012), ((X - a) * to, 0, 0), (0, UP, 0), 12, 4)
    m = 34; g.paint('#c9d1d9', 0.6, 1)                                      # one ball, stopped 34 times: down, a bounce, and up a little
    for i in range(m):
        t = i / (m - 1); z = lerp(-1.6, -L + 1.6, t); b = 0.7; y = lerp(6.55, 4.55, (t / b) ** 1.7) if t < b else 4.55 + 1.15 * (t - b) / (1 - b) * (1.55 - 0.55 * (t - b) / (1 - b)); x = 0.16 * math.sin(t * 2.6) if t < b else 0.16 * math.sin(b * 2.6) - 0.9 * (t - b)
        r.put(red_ball(), x, y, z, 0.35, 0.115); g.tube([(x, y + 0.11, z), (x, top + rise + 0.2, z)], 0.0028, 3, caps=False)
    r.sky = (0.2, 0.24, 0.3); r.light('SUN', (3.2, 10, 1.6), (0, 0, 0), 7, (1, 0.95, 0.86), 0.01); r.expo = 0.85; aims(r, 170, (1, 0.98, 0.95), y=6.2, page=False); stands(r, '1996', '#7a1f28')
    for z in (-3.5, -10.5, -17.5, -24.5): r.lamp((0, top + rise, z), (0.95, 1.0, 1.05), 3.8)
    for i in range(4): z = -4 - 6.2 * i; r.shafts.append(dict(p=[0.3, top + rise + 0.3, z], to=[-1.2, 0, z - 0.8], w=1.6, c=[0.045, 0.05, 0.055]))
    g.paint('#ffffff', 0.5)                                                 # the halved ball, on a low round stand
    with g.at(-5.0, 0, -25.0): g.lathe([(1.5, 0), (1.5, 0.05), (1.62, 0.07), (1.62, 0.24), (1.6, 0.26), (0, 0.26)], 56)
    c1, c2 = (-5.45, 1.13, -25.3), (-4.15, 0.27, -24.55)
    with g.at(*c1, yaw=0.75, pitch=1.32, k=0.86): g.join(cut_ball())
    with g.at(c2[0] - 0.05, 0.27 + 0.02, c2[2], yaw=0.9, pitch=math.pi, k=0.62): g.join(cut_ball(2))
    beam(r, (-2.6, 6.2, -22.6), (-5.0, 0.9, -25.0), 200, (1, 0.98, 0.95), 0.75, page=False)
    for x, z, k in ((-7.5, 0.95, 1), (7.5, 0.95, 1.1), (7.45, 27.1, 1.05), (7.4, 22.4, 0.95)): r.put(small_tree(white, int(z) + (x > 0)), x, 0, -z, z, k)
    for x, z in ((-X + 0.5, 16.3), (X - 0.5, 9.1), (-X + 0.5, 9.1), (X - 0.5, 16.3)): r.put(ribbon_bench(white), x, 0, -z, math.pi / 2)
    return r


# ---------- 2021 to now: a ground at night ----------
@piece
def seat(g, c):
    """A tip-up seat, its back to +z, on a step at y = 0."""
    g.paint(c, 0.45).add([(-0.21, 0.36, -0.16), (0.21, 0.36, -0.16), (0.21, 0.33, 0.16), (-0.21, 0.33, 0.16), (-0.2, 0.42, 0.2), (0.2, 0.42, 0.2), (0.19, 0.8, 0.28), (-0.19, 0.8, 0.28)], [(3, 2, 1, 0), (7, 6, 5, 4)], 20)


@piece
def floodlight(g, steel, tall):
    """A mast with a leaning frame of lamps, which face -z before it is turned."""
    g.paint(steel, 0.5, 0.6)
    for x in (-1, 1): g.tube([(x * 0.75, 0, 0.5), (x * 0.4, tall, 0)], [0.13, 0.08], 6); g.tube([(x * 0.75, 0, -0.5), (x * 0.4, tall, 0)], [0.1, 0.06], 6)
    n = 9
    for i in range(n): a, b = i / n, (i + 1) / n; q = lambda t: lerp(0.75, 0.4, t); s = 1 if i % 2 else -1; g.tube([(s * q(a), a * tall, 0.5 * (1 - a)), (-s * q(b), b * tall, 0.5 * (1 - b))], 0.035, 4); g.tube([(-q(a), a * tall, 0.5 * (1 - a)), (q(a), a * tall, 0.5 * (1 - a))], 0.035, 4)
    with g.at(0, tall, 0, pitch=-0.42):
        for y in (0, 0.7, 1.4, 2.1, 2.8): g.box(0, y, 0.12, 4.4, 0.07, 0.07, 0.01)
        for x in (-2.1, -0.7, 0.7, 2.1): g.box(x, -0.1, 0.14, 0.07, 3.1, 0.07, 0.01)
        for y in (0.3, 1.0, 1.7, 2.4):
            for x in range(6):
                with g.at((x - 2.5) * 0.72, y + 0.05, 0.05, pitch=-math.pi / 2): g.lathe([(0.12, -0.16), (0.27, 0.06), (0.25, 0.06), (0.1, -0.05)], 10, 40)


@piece
def roller(g, green, iron):
    """A heavy roller: two iron drums, a frame, a box of weights and a long handle."""
    with g.at(0, 0.56, 0, roll=math.pi / 2):
        for s in (-1, 1):
            with g.at(0, s * 0.33, 0): g.paint(iron, 0.7, 0.8).lathe([(0.1, -0.3), (0.5, -0.3), (0.5, -0.315), (0.545, -0.315), (0.56, -0.3), (0.56, 0.3), (0.545, 0.315), (0.5, 0.315), (0.5, 0.3), (0.1, 0.3)], 44, 30); g.paint(iron, 0.35, 0.6); [g.tube([(0.1 * math.sin(a), q * 0.31, 0.1 * math.cos(a)), (0.5 * math.sin(a), q * 0.31, 0.5 * math.cos(a))], 0.028, 5) for q in (-1, 1) for a in [TAU * i / 6 for i in range(6)]]
        g.paint('#8a8f92', 0.7, 1).tube([(0, -0.82, 0), (0, 0.82, 0)], 0.045, 12)
    g.paint(green, 0.45)
    for s in (-1, 1): g.tube([(s * 0.76, 0.56, 0), (s * 0.76, 0.74, 0.55), (s * 0.7, 0.8, 0.78), (s * 0.22, 0.86, 0.98), (s * 0.16, 1.0, 1.9)], 0.034, 8); g.tube([(s * 0.76, 0.56, 0), (s * 0.76, 0.86, -0.5), (s * 0.76, 0.88, -0.66)], 0.034, 8); g.ball(s * 0.79, 0.56, 0, 0.075, 12, 8)
    g.tube([(-0.76, 0.88, -0.66), (0.76, 0.88, -0.66)], 0.034, 8).tube([(-0.7, 0.8, 0.78), (0.7, 0.8, 0.78)], 0.03, 8).tube([(-0.62, 1.0, 1.9), (0.62, 1.0, 1.9)], 0.03, 10); g.box(0, 1.16, -0.06, 1.1, 0.2, 0.62, 0.03); [g.tube([(s * 0.76, 0.72, z), (s * 0.5, 1.18, z)], 0.026, 6) for s in (-1, 1) for z in (-0.3, 0.3)]
    g.paint('#1a1a1a', 0.2); [g.tube([(s * 0.62, 1.0, 1.9), (s * 0.4, 1.0, 1.9)], 0.037, 10) for s in (-1, 1)]


def floodlit():
    """2021: a ground at night. The roof has gone: banks of seats climb behind the walls, under white steel and floodlights."""
    steel, white = '#aebccb', '#e8edf2'; T = dict(wall='#1c2937', low='#111a24', trim='#3a4d61', trim_gloss=0.5, floor='#3f6b3f', shine=0.06, metal='#8fa6ba', bronze='#dbe4ec', back='#0b1118', sill='#27323d')
    r = Room('2021', 17, 9, LONG); top = 5.62; shell(r, T, wall_top=top); g, X, L = r.own, r.w / 2, r.long; cool = (0.9, 0.95, 1); q = random.Random(11)
    g.paint(T['trim'], 0.5); round_top(r, [(0, -0.05), (0.06, -0.05), (0.08, 0), (0.08, 0.06), (-0.3, 0.06), (-0.3, -0.05)], top)
    for s in (-1, 1):                                                       # hoardings round the foot of the walls, with a line of light on them
        g.paint(T['low'], 0.4); g.sheet((s * (X - 0.02), 0, 0 if s < 0 else -L), (0, 0, -L if s < 0 else L), (0, UP, 0), 56, 4)
        r.glow.paint((0.25, 0.75, 1), 0, 0, 0, 1.5).box(s * (X - 0.05), UP - 0.02, -L / 2, 0.02, 0.035, L - 0.1, 0.002).box(s * (X + 0.06), top + 0.16, -L / 2, 0.05, 0.16, L - 0.2, 0.01); r.light('AREA', (s * (X - 0.1), UP, -L / 2), (s * (X - 1.5), 0, -L / 2), 26, (0.3, 0.75, 1), 0.06, size_y=L - 0.4)
    a = DOOR['w'] / 2 + 0.36
    for z, to in ((0, -1), (-L, 1)):
        for s in (-1, 1): g.paint(T['low'], 0.4).sheet((min(s * a, s * X), 0, z + to * 0.02) if to > 0 else (max(s * a, s * X), 0, z + to * 0.02), ((X - a) * to, 0, 0), (0, UP, 0), 12, 4)
    g.paint(T['trim'], 0.6, 0.6); run(r, [(0, 0), (0.04, 0), (0.04, 0.04), (0, 0.04)], UP); g.paint(white, 0.3, 0, CLOTH); run(r, [(0.5, 0.0), (0.72, 0.0), (0.61, 0.16), (0.5, 0.0)][::-1], gap=0.9)         # the boundary rope
    rows, d, up = 11, 0.82, 0.62; hues = ('#25456e', '#2d5488', '#1d3860', '#d8dfe6')
    for s in (-1, 1):
        yaw = s * math.pi / 2
        for i in range(rows):
            x, y = X + 0.75 + i * d, top - 0.1 + i * up; g.paint('#55606b', 0.1, 0, STONE); u, v = (0, 0, -(L - 0.6) * (1 if s < 0 else -1)), (0, up, 0); p = (s * (x - 0.36), y - up, -0.3 if s < 0 else -L + 0.3); g.sheet(p, u, v, 14, 1); p = (s * (x - 0.36), y, p[2]); g.sheet(p, u, (s * d, 0, 0), 14, 1)
            for j in range(44):
                if j in (10, 11, 32, 33): continue                          # the ways up
                r.put(seat(hues[0 if (k := q.random()) < 0.5 else 1 if k < 0.8 else 2 if k < 0.965 else 3]), s * x, y, -0.7 - j * 0.618, yaw)
        back = X + 0.75 + rows * d; g.paint('#2a3440', 0.2).sheet((s * back, top - 0.2 + (rows - 1) * up, -0.3 if s < 0 else -L + 0.3), (0, 0, -(L - 0.6) * (1 if s < 0 else -1)), (0, 2.1, 0), 14, 2)
        yb = top + rows * up + 1.9                                          # white arms that hold the roof over the seats
        for i in range(8): z = -4.2 - i * 2.8; g.paint(white, 0.4).tube(curve([(s * (back + 0.4), yb - 2.4, z), (s * (back + 0.3), yb + 0.2, z), (s * (back - 1.2), yb + 1.3, z), (s * (back - 4), yb + 1.75, z), (s * (back - 6.8), yb + 1.6, z)], 10), [0.17, 0.17, 0.16, 0.15, 0.14, 0.13, 0.12, 0.1, 0.09, 0.07, 0.05], 6)
        g.paint(white, 0.2); w = curve([(s * (back + 0.2), yb + 0.42, 0), (s * (back - 1.2), yb + 1.5, 0), (s * (back - 4), yb + 1.95, 0), (s * (back - 6.9), yb + 1.75, 0)], 8); V = [(x, y, z) for z in (-3.6, -9.2, -14, -18.8, -24.4) for x, y, _ in w]; k = len(w); F = [(j * k + i, j * k + i + 1, (j + 1) * k + i + 1, (j + 1) * k + i) for j in range(4) for i in range(k - 1)]; g.add(V, F if s > 0 else [f[::-1] for f in F], 60)
        r.glow.paint((0.92, 0.97, 1), 0, 0, 0, 4.0)
        for i in range(13): r.glow.box(s * (back - 6.7), yb + 1.5, -4.4 - i * 1.6, 0.12, 0.1, 0.9, 0.01)
        r.light('AREA', (s * (back - 6.6), yb + 1.4, -L / 2), (s * 2, 0, -L / 2), 1500, cool, 0.3, size_y=20); r.light('AREA', (s * (back - 3), yb + 1.0, -L / 2), (s * (back - 3), 0, -L / 2), 500, cool, 2, size_y=20)
        for z, turn in ((1.5, 1), (-L - 1.5, -1)):                          # a floodlight at each corner
            tx, tall = s * (X + 6.5), 17.0; dx, dz = -tx, (-L / 2 - z); yaw = math.atan2(-dx, -dz); r.put(floodlight(steel, tall), tx, 0, z, yaw)
            for i in range(4):
                for j in range(6):
                    with r.glow.at(tx, tall, z, yaw):
                        with r.glow.at(0, 0, 0, pitch=-0.42), r.glow.at((j - 2.5) * 0.72, 0.35 + 0.7 * i, -0.02): r.glow.paint((0.93, 0.97, 1), 0, 0, 0, 7).ball(0, 0, 0, (0.23, 0.23, 0.06), 8, 5)
            m = (tx + math.sin(yaw) * -0.6, tall + 1.3, z - math.cos(yaw) * 0.6); r.light('SPOT', m, (0, 0, -L / 2 + (z + L / 2) * 0.25), 60000, cool, 0.7, 1.3, 0.5); r.lamp(m, (1.35, 1.45, 1.6), 5, 6.5)
    z0, z1 = -(L - 20.12) / 2, -(L + 20.12) / 2                             # a pitch at its true size: 22 yards by 10 feet
    r.flat('pitch', [(-1.525, 0.012, z0 + 1.22), (1.525, 0.012, z0 + 1.22), (1.525, 0.012, z1 - 1.22), (-1.525, 0.012, z1 - 1.22)], [(0, 1, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], (3.05, 22.56), '#b79f72', 0.08, 0, STONE); g.paint('#f3f3ee', 0.1)
    for z, to in ((z0, -1), (z1, 1)): g.box(0, 0.0125, z, 2.64, 0.003, 0.05, 0.001).box(0, 0.0125, z + to * 1.22, 3.6, 0.003, 0.05, 0.001); [g.box(x, 0.0125, z - to * 0.0, 0.05, 0.003, 2.44, 0.001) for x in (-1.32, 1.32)]
    r.sky = (0.03, 0.045, 0.08); r.expo = 0.62; aims(r, 300, cool, y=8.2, page=False); stands(r, '2021', '#2a5fa0'); r.put(roller('#2c5a3a', '#4a4f55'), -5.2, 0, -25.4, 0.7)
    for x, z in ((-X + 0.45, 16.3), (X - 0.45, 9.1), (-X + 0.45, 9.1), (X - 0.45, 16.3)): r.put(slat_bench('#c9d2da', '#2c3947'), x, 0, -z, math.pi / 2)
    return r


ROOMS = {'1877': gaslight, '1902': skylight, '1920': deco, '1946': midcentury, '1971': neon, '1996': daylight, '2021': floodlit}


def show(names):
    """Pieces on a grey table, to look at: show=batter(),plinth(0.6,0.3,'1902')"""
    r = Room('show', 20, 8, 20); r.flat('floor', [(-10, 0, 0), (10, 0, 0), (10, 0, -20), (-10, 0, -20)], [(0, 1, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], (20, 20), '#8a8a88', 0.3); x = 0
    for n in names.split('/'):
        q = eval(n); P = q.arrays()[0]; w = P[:, 0].max() - P[:, 0].min(); x += w / 2 + 0.15; r.put(q, x - (P[:, 0].max() + P[:, 0].min()) / 2, max(0, -P[:, 1].min()), -5, 0, 1, '#b98a4a' if n in ('batter()', 'bowler()') else (1, 1, 1)); x += w / 2 + 0.15; print(n, q.n, 'corners')
    r.puts = [(p, (v[0] - x / 2, *v[1:]), t) for p, v, t in r.puts]; r.sky = (0.25, 0.27, 0.3); r.light('AREA', (-4, 5, -1), (0, 1, -5), 500, (1, 0.92, 0.8), 1.5); r.light('AREA', (5, 3, -3), (0, 1, -5), 160, (0.7, 0.8, 1), 1.5); return r


# ---------- run ----------
def extra(out, name):
    """What the page puts in the room itself, from museum_plan.mjs: it casts shadows and colours the light, and is not kept."""
    path = os.path.join(out, f'extra-{name}.json')
    if not os.path.exists(path): return None
    d = json.load(open(path)); a = lambda k, n: np.array(d[k], float).reshape(-1, n); S = a('S', 3); return a('P', 3), np.array(d['T'], int).reshape(-1, 3), a('C', 3), np.c_[S[:, :2], np.zeros(len(S)), S[:, 2]]


def save(r, st, out, q):
    """Bakes the room and writes raw-ROOM.npz. q: 1 for good, less for a quick look."""
    t0 = time.time(); arr = st['solid']; say = lambda *a: print(*a, f'{time.time() - t0:.0f} s', flush=True); d = {}
    d['light'] = feel(corners(arr), arr[1], max(8, int(160 * q))); say('corners')
    d['map'] = lightmap(st['flats'], 22 * min(1, 0.5 + q / 2), max(8, int(256 * q))); say('picture', d['map'].shape)
    eye = [0, 2.3, -r.long / 2]; shoot(eye, 0, 0, 0, 512, 256, max(8, int(64 * q)), os.path.join(out, f'env-{r.id}.exr'), sphere=True); d['env'] = np.load(os.path.join(out, f'env-{r.id}.npy'))[::-1].astype(np.float32); say('surroundings')
    if 'o_extra' in st: st['o_extra'].hide_render = True                    # light in the air, for what the page adds: six ways at each point of a grid
    lo, hi, n = [-r.w / 2 + 0.15, 0.08, -r.long + 0.15], [r.w / 2 - 0.15, r.h - 0.25, -0.15], [10, 6, 19]; ax = [np.linspace(lo[k], hi[k], n[k]) for k in range(3)]; G = np.stack(np.meshgrid(*ax, indexing='ij'), -1).reshape(-1, 3); W = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float)
    v = feel(np.repeat(G, 6, 0), np.tile(W, (len(G), 1)), max(8, int(256 * q))).reshape(*n, 6, 3); m = v.mean((3, 4)); dead = m < 0.12 * np.median(m)
    for _ in range(4):                                                      # a point inside something solid takes its neighbours' light
        if not dead.any(): break
        for i, j, k in np.argwhere(dead):
            near = [(a, b, c) for a in range(max(0, i - 1), min(n[0], i + 2)) for b in range(max(0, j - 1), min(n[1], j + 2)) for c in range(max(0, k - 1), min(n[2], k + 2)) if not dead[a, b, c]]
            if near: v[i, j, k] = np.mean([v[q] for q in near], 0)
        m = v.mean((3, 4)); dead = m < 0.12 * np.median(m)
    d['probe'] = v; say('air')
    seen = {}
    for piece, *_ in r.puts: seen[piece.name] = piece
    seen['own'] = r.own
    for k, g in seen.items():
        for q, A in zip('PNCST', g.arrays()): d[f'{q}/{k}'] = A
    for k, g in (('glow', r.glow), ('glass', r.glass)):
        if g.P:
            for q, A in zip('PNCST', g.arrays()): d[f'{q}-{k}'] = A
    flats = []
    for i, f in enumerate(st['flats']): d[f'uv{i}'], d[f'fp{i}'], d[f'fn{i}'], d[f'ft{i}'], d[f'at{i}'] = f['uv'], f['P'], f['N'], f['T'], f['at']; flats.append(dict(role=f['role'], c=f['c'], s=f['s'], rect=f['rect']))
    info = dict(plan=dict(w=r.w, h=r.h, long=r.long, door=DOOR, places=PLACES), eye=eye, flats=flats, puts=[(p.name, v, t) for p, v, t in r.puts] + [('own', (0, 0, 0, 0, 1, 1, 1), (1, 1, 1))], lamps=r.lamps, halos=r.halos, shafts=r.shafts, sky=r.sky, expo=getattr(r, 'expo', 1.0), probe=dict(n=n, lo=lo, hi=hi))
    np.savez(os.path.join(out, f'raw-{r.id}.npz'), info=json.dumps(info), **d); say('saved')


def main():
    out, names = sys.argv[sys.argv.index('--') + 1:][:2]; opt = dict(a.split('=', 1) for a in sys.argv[sys.argv.index('--') + 3:]); os.makedirs(out, exist_ok=True)
    for name in names.split(','): one(out, name, opt)


def one(out, name, opt):
    t0 = time.time(); bpy.ops.wm.read_factory_settings(use_empty=True)
    if name == 'pieces':
        d = {f'{q}/{g.name}': A for g in (batter(), bowler()) for q, A in zip('PNCST', g.arrays())}; np.savez(os.path.join(out, 'raw-pieces.npz'), **d); print({k[2:]: len(v) for k, v in d.items() if k[0] == 'P'}); return
    r = show(opt['show']) if name == 'show' else ROOMS[name](); st = stage(r, extra(out, name)); P, N, C, S, T = st['solid']; print(f'{name}: {len(P)} corners, {len(T)} triangles, {len(r.puts)} pieces, {time.time() - t0:.1f} s', flush=True); engine(8, int(opt.get('threads', 8)))
    if 'cost' in opt:
        cost = {}
        for q, *_ in r.puts: k = cost.setdefault(q.name, [0, q.n, sum(len(t) for t in q.T)]); k[0] += 1
        for k, (a, b, c) in sorted(cost.items(), key=lambda v: -v[1][0] * v[1][1])[:int(opt['cost'])]: print(f'  {a * b:7} corners: {a} x {k} of {b}, {c} triangles')
        print(f"  {len(r.own.arrays()[0]):7} corners: the room's own; {r.glow.n} glow, {r.glass.n} glass")
    w, h = map(int, opt.get('size', '640x360').split('x'))
    for i, v in enumerate(filter(None, opt.get('look', '').split(';'))): x, y, z, yaw, pitch, *f = map(float, v.split(',')); shoot((x, y, z), yaw, pitch, f[0] if f else 56, w, h, int(opt.get('samples', 24)), os.path.join(out, f'look-{name}-{i}.exr')); print('look', i, f'{time.time() - t0:.1f} s', flush=True)
    if float(opt.get('bake', 0)): save(r, st, out, float(opt['bake']))


main()
