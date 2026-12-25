"""The Long Room, modelled and lit in Blender: writes a raw file for each room, which museum_pack.py turns into the site's files.

    python blender/run.py blender/museum_models.py OUT ROOM [look=eye,yaw,pitch;...] [size=640x360] [samples=24] [bake=0|1] [quality=1]
    python blender/museum_pack.py OUT

ROOM is a room's id (1877 ... 2021), hall, gap or door, or `pieces` for the shapes that the page places itself. A look is x,y,z,yaw,pitch,fov in the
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
        g.lathe([(r * 1.14, 0), (r * 1.14, 0.075), (r * 1.12, 0.09), (r * 1.06, 0.1), (r * 1.05, 0.125), (r * 1.01, 0.15), (r, 0.17), (r, h - 0.13), (r * 1.015, h - 0.115), (r * 1.03, h - 0.09), (r * 1.075, h - 0.07), (r * 1.08, h - 0.025), (r * 1.065, h), (0, h)], 40, 30, flute=(lambda a: 1) if style != '1920' else None)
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
    g.paint(BRASS, 0.85, 1); g.lathe([(0, -1.72), (0.02, -1.7), (0.035, -1.66), (0.02, -1.62), (0.05, -1.58), (0.085, -1.5), (0.09, -1.45), (0.05, -1.38), (0.03, -1.34), (0.028, -1.1), (0.05, -1.07), (0.05, -1.03), (0.022, -1.0), (0.018, -0.1), (0.05, -0.08), (0.11, -0.03), (0.13, 0)], 12)
    for i in range(5):
        with g.at(yaw=TAU * i / 5):
            pts = [(0, -1.45 + 0.02, 0.07)]; pts = [(0, -1.44, 0.06), (0, -1.53, 0.16), (0, -1.56, 0.27), (0, -1.52, 0.38), (0, -1.44, 0.43), (0, -1.37, 0.43)]; g.tube(curve(pts, 9), 0.0125, 6)
            g.tube([(0, -1.4 + 0.05 * math.sin(a) * (1 - a / 14), 0.2 + 0.055 * math.cos(a) * (1 - a / 14)) for a in [i * 0.8 for i in range(13)]], [lerp(0.009, 0.004, i / 12) for i in range(13)], 4)
            with g.at(0, -1.37, 0.43): g.lathe([(0.012, 0), (0.045, 0.012), (0.05, 0.022), (0.02, 0.03), (0.014, 0.06), (0, 0.062)], 10)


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
def palm(g, pot, seed=3, leaves=12, tall=1.0):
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
    g.paint(c, 0.4, 0, WOOD).lathe([(0, -0.24), (0.03, -0.235), (0.05, -0.2), (0.035, -0.17), (0.05, -0.15), (0.12, -0.1), (0.15, -0.05), (0.13, -0.02), (0.18, 0)], 16, flute=lambda a: 1 + 0.06 * math.cos(8 * a)); g.paint(gold, 0.8, 1).ball(0, -0.25, 0, 0.022, 10, 8)


@piece
def corbel(g, c):
    """Carries a beam: 0.26 wide, out 0.55 from the wall at z = 0, its top at y = 0."""
    g.paint(c, 0.4, 0, WOOD)
    s = [(0, 0), (0.55, 0), (0.55, -0.07), (0.5, -0.09), (0.46, -0.15), (0.36, -0.2), (0.26, -0.21), (0.2, -0.26), (0.18, -0.36), (0.12, -0.46), (0.05, -0.52), (0, -0.53)]
    with g.at(yaw=-math.pi / 2): g.plate(s[::-1], 0.2, r=0.015)
    for x in (-0.055, 0.055): g.tube([(x, y, z + 0.004) for z, y in s[2:]], 0.014, 6)


def gaslight():
    """1877: dark oak, green damask, brass."""
    T = dict(wall='#2c4a3b', low='#4a2a18', trim='#6b4022', trim_kind=WOOD, floor='#5f3b22', shine=0.5, metal=BRASS, bronze='#a8733c', back='#24140b', sill='#3a2414', sill_kind=WOOD)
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
            r.light('POINT', (x, h - 1.2, z), (x, 0, z), 330, (1, 0.62, 0.3), 0.3); r.lamp((x, h - 1.22, z), (1.5, 0.86, 0.38), 2.7, 1.5)
    aims(r, 900, (1, 0.74, 0.46)); r.sky = (0.05, 0.036, 0.024); stands(r, '1877', '#6d1220'); r.put(fireplace(), -4.9, 0, -L + 0.02); r.put(longcase(), 3.1, 0, -L + 0.1); r.put(mantel_clock(), -4.9, 1.595, -L + 0.24)
    for i in range(9): flame(r.glow, -4.9 + 0.075 * (i - 4), 0.3 + 0.02 * (i % 2), -L + 0.3, 1.1 + 0.8 * ((i * 5) % 4) / 3, (1, 0.45, 0.12), 3)
    r.light('AREA', (-4.9, 0.45, -L + 0.45), (-4.9, 0.2, -L + 3), 90, (1, 0.42, 0.14), 0.7, size_y=0.4); r.lamp((-4.9, 0.4, -L + 0.4), (0.9, 0.4, 0.12), 1.5, 1.3)
    for x, s in ((-6.8, 0.85), (6.8, 0.85), (-6.85, 27.2), (6.75, 22.4)): r.put(palm('#20483c', 3 + int(s)), x, 0, -s, s)
    for x, s in ((-X + 0.42, 16.3), (X - 0.42, 9.1), (-X + 0.42, 9.1), (X - 0.42, 16.3)): r.put(bench('#5e1a18', '#4a2a18', BRASS), x, 0, -s, math.pi / 2)
    return r


@piece
def rosette(g, c):
    """A plaster flower hanging a little from the ceiling at y = 0."""
    g.paint(c, 0.05, 0, PLASTER)
    for n, R, d in ((8, 0.4, 0.045), (8, 0.22, 0.07)):
        for i in range(n):
            with g.at(yaw=TAU * (i + (R < 0.3) * 0.5) / n): g.ball(0, -d * 0.3, R * 0.62, (R * 0.27, d, R * 0.42), 6, 3)
    g.ball(0, -0.03, 0, (0.06, 0.05, 0.06), 10, 6); g.lathe([(0.4, 0), (0.4, -0.022), (0.43, -0.03), (0.46, -0.022), (0.46, 0)][::-1], 20)


@piece
def mantel_clock(g):
    g.paint('#14110f', 0.8, 0, MARBLE).box(0, 0, 0, 0.42, 0.06, 0.2, 0.01).box(0, 0.06, 0, 0.32, 0.26, 0.16, 0.01).box(0, 0.32, 0, 0.38, 0.035, 0.19, 0.01); g.paint(BRASS, 0.85, 1)
    with g.at(0, 0.2, 0.08, pitch=math.pi / 2): g.lathe([(0.1, 0), (0.1, 0.012), (0.088, 0.016), (0.085, 0.006)], 24); g.paint('#efe6cf', 0.4).lathe([(0.086, 0.008), (0, 0.008)], 24)
    with g.at(0, 0.355, 0): g.paint(BRASS, 0.85, 1).lathe([(0.05, 0), (0.06, 0.02), (0.03, 0.05), (0.045, 0.09), (0.03, 0.12), (0, 0.14)], 14)
    for s in (-1, 1):
        with g.at(s * 0.75, 0, 0): g.paint(BRASS, 0.85, 1).lathe([(0.07, 0), (0.07, 0.01), (0.02, 0.03), (0.014, 0.05), (0.02, 0.1), (0.012, 0.14), (0.03, 0.17), (0.03, 0.18), (0.014, 0.18)], 14); g.paint('#f3ead2', 0.3).lathe([(0.013, 0.18), (0.013, 0.36), (0.004, 0.37), (0, 0.375)], 10)


ROOMS = {'1877': gaslight}


def show(names):
    """Pieces on a grey table, to look at: show=batter(),plinth(0.6,0.3,'1902')"""
    r = Room('show', 20, 8, 20); r.flat('floor', [(-10, 0, 0), (10, 0, 0), (10, 0, -20), (-10, 0, -20)], [(0, 1, 2, 3)], [(0, 0), (1, 0), (1, 1), (0, 1)], (20, 20), '#8a8a88', 0.3); x = 0
    for n in names.split('/'):
        q = eval(n); P = q.arrays()[0]; w = P[:, 0].max() - P[:, 0].min(); x += w / 2 + 0.15; r.put(q, x - (P[:, 0].max() + P[:, 0].min()) / 2, max(0, -P[:, 1].min()), -5, 0, 1, '#b98a4a' if n in ('batter()', 'bowler()') else (1, 1, 1)); x += w / 2 + 0.15; print(n, q.n, 'corners')
    r.puts = [(p, (v[0] - x / 2, *v[1:]), t) for p, v, t in r.puts]; r.sky = (0.25, 0.27, 0.3); r.light('AREA', (-4, 5, -1), (0, 1, -5), 500, (1, 0.92, 0.8), 1.5); r.light('AREA', (5, 3, -3), (0, 1, -5), 160, (0.7, 0.8, 1), 1.5); return r


# ---------- run ----------
def main():
    out, name = sys.argv[sys.argv.index('--') + 1:][:2]; opt = dict(a.split('=', 1) for a in sys.argv[sys.argv.index('--') + 3:]); t0 = time.time(); bpy.ops.wm.read_factory_settings(use_empty=True); os.makedirs(out, exist_ok=True)
    r = show(opt['show']) if name == 'show' else ROOMS[name](); st = stage(r); P, N, C, S, T = st['solid']; print(f'{name}: {len(P)} corners, {len(T)} triangles, {len(r.puts)} pieces, {time.time() - t0:.1f} s', flush=True); engine(8, int(opt.get('threads', 8)))
    if 'cost' in opt:
        cost = {}
        for q, *_ in r.puts: k = cost.setdefault(q.name, [0, q.n, sum(len(t) for t in q.T)]); k[0] += 1
        for k, (a, b, c) in sorted(cost.items(), key=lambda v: -v[1][0] * v[1][1])[:int(opt['cost'])]: print(f'  {a * b:7} corners: {a} x {k} of {b}, {c} triangles')
        print(f"  {len(r.own.arrays()[0]):7} corners: the room's own; {r.glow.n} glow, {r.glass.n} glass")
    w, h = map(int, opt.get('size', '640x360').split('x'))
    for i, v in enumerate(filter(None, opt.get('look', '').split(';'))): x, y, z, yaw, pitch, *f = map(float, v.split(',')); shoot((x, y, z), yaw, pitch, f[0] if f else 56, w, h, int(opt.get('samples', 24)), os.path.join(out, f'look-{name}-{i}.exr')); print('look', i, f'{time.time() - t0:.1f} s', flush=True)


main()
