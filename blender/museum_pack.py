"""Turns what museum_models.py wrote for a room into the site's files.   python blender/museum_pack.py OUT [ROOM ...]

assets/museum/ROOM.json     shapes, where each one stands, and the light on every corner of them
assets/museum/ROOM.webp     the light on the floor, the walls and the ceiling
assets/museum/ROOM-env.webp the room seen from its middle, for reflections
assets/museum/shared.json   shapes used in more than one room, from OUT/pieces.npz
Numbers are little-endian in base64: positions 16-bit (32767 = size metres), normals 8-bit, colours the square root in 8 bits.
"""
import base64, glob, hashlib, json, os, pathlib, sys
import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent / 'assets' / 'museum'
b64 = lambda a: base64.b64encode(np.ascontiguousarray(a).tobytes()).decode()
root = lambda a, top=1.0: np.round(np.sqrt(np.clip(np.asarray(a, float) / top, 0, 1)) * 255).astype(np.uint8)
num = lambda a, n=3: [round(float(v), n) for v in np.ravel(a)]


def shape(P, N, C, S, T):
    """One shape. The finish is gloss, metal, and what it is made of times 16."""
    size = float(np.abs(P).max()) or 1.0; assert len(P) < 65536, 'a shape has too many corners'
    return dict(size=round(size, 5), p=b64(np.round(P / size * 32767).astype('<i2')), n=b64(np.round(N * 127).astype(np.int8)), c=b64(root(C)), s=b64(np.c_[np.round(S[:, 0] * 255), np.round(S[:, 1] * 255), S[:, 2] * 16].astype(np.uint8)), i=b64(T.astype('<u2')))


def write(name, d):
    ROOT.mkdir(exist_ok=True); path = ROOT / name; path.write_text(json.dumps(d, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n'); print(f'  {name}: {path.stat().st_size // 1024} KB')


def picture(name, A, top, quality):
    """Light as a picture: the square root of light over top. Row 0 of A is the bottom."""
    Image.fromarray(root(A, top)[::-1]).save(ROOT / name, 'WEBP', quality=quality, method=6); print(f'  {name}: {os.path.getsize(ROOT / name) // 1024} KB, {A.shape[1]} x {A.shape[0]}, top {top:.2f}')


def calm(A, reach=3, soft=0.16):
    """Takes the speckle out of a picture of light but keeps its edges: each dot becomes the mean of the dots near it that are about as bright. Black is no surface at all."""
    real = A.sum(2) > 0; g = np.log(np.maximum(A.mean(2), 1e-4)); k = np.pad(g, 1, 'edge'); g = sum(k[1 + y:k.shape[0] - 1 + y, 1 + x:k.shape[1] - 1 + x] for y in (-1, 0, 1) for x in (-1, 0, 1)) / 9
    total, weight = np.zeros_like(A), np.zeros(g.shape)
    for y in range(-reach, reach + 1):
        for x in range(-reach, reach + 1):
            G, R, B = (np.roll(v, (y, x), (0, 1)) for v in (g, real, A)); w = R * np.exp(-(x * x + y * y) / (reach * 1.2) ** 2 - ((G - g) / soft) ** 2); total += B * w[:, :, None]; weight += w
    return np.where(real[:, :, None], total / np.maximum(weight, 1e-9)[:, :, None], 0)


def heal(L, d, puts):
    """A corner whose sensor sat inside something solid came out black: it takes the light of the corners round it that face much the same way."""
    L, at = L.copy(), 0
    for name, *_ in puts:
        P, N, T = (d[f'{k}/{name}'] for k in 'PNT'); n = len(P); l = L[at:at + n]; _, spot = np.unique(np.round(P, 4), axis=0, return_inverse=True); spot = spot.ravel(); first = np.unique(spot, return_index=True)[1][spot]
        a = np.concatenate([T[:, 0], T[:, 1], T[:, 2], np.arange(n), first]); b = np.concatenate([T[:, 1], T[:, 2], T[:, 0], first, np.arange(n)]); a, b = np.r_[a, b], np.r_[b, a]; like = np.maximum(0, (N[a] * N[b]).sum(1)) ** 2 + 1e-3
        for _ in range(8):
            dark = l.max(1) < 0.002; use = dark[a] & ~dark[b]
            if not use.any(): break
            total, weight = np.zeros_like(l), np.zeros(n); np.add.at(total, a[use], l[b[use]] * like[use, None]); np.add.at(weight, a[use], like[use]); got = weight > 0; l[got] = total[got] / weight[got, None]
        at += n
    return L


def pieces(d): write('shared.json', {k[2:]: shape(d['P/' + k[2:]], d['N/' + k[2:]], d['C/' + k[2:]], d['S/' + k[2:]], d['T/' + k[2:]]) for k in d.files if k.startswith('P/')})


def room(id, d):
    info = json.loads(str(d['info'])); ROOT.mkdir(exist_ok=True); expo = info['expo']; L = heal(d['light'].astype(float), d, info['puts']) * expo; top = min(6.0, float(np.percentile(L, 99.7)) * 1.05)
    get = lambda n: shape(*(d[f'{k}/{n}'] for k in 'PNCST')); names = [k[2:] for k in d.files if k.startswith('P/')]
    shared = json.loads((ROOT / 'shared.json').read_text(encoding='utf-8')) if (ROOT / 'shared.json').exists() else {}
    mine = {n: get(n) for n in names}; uses = {n: hashlib.sha1((mine[n]['p'] + mine[n]['i']).encode()).hexdigest()[:10] for n in names if n in shared}
    for n in uses: assert shared[n]['p'] == mine[n]['p'] and shared[n]['i'] == mine[n]['i'], f'{n} has changed: write the pieces again, then bake every room'
    A = calm(d['map'][:, :, :3].astype(float) * expo); mtop = min(5.0, float(np.percentile(A[A.sum(2) > 0], 99.8)) * 1.02); picture(f'{id}.webp', A, mtop, 90); env = d['env'] * expo; etop = 6.0; picture(f'{id}-env.webp', env, etop, 82)
    flats = []
    for i, f in enumerate(info['flats']): uv = d[f'uv{i}'] * [f['rect'][2], f['rect'][3]] + [f['rect'][0], f['rect'][1]]; flats.append(dict(role=f['role'], c=num(f['c'], 4), s=f['s'][:3], rect=num(f['rect'], 6), p=num(d[f'fp{i}'], 3), n=num(d[f'fn{i}'], 2), i=[int(v) for v in d[f'ft{i}'].ravel()], at=num(d[f'at{i}'], 3), uv=num(uv, 5)))
    out = dict(plan=info['plan'], shapes={n: s for n, s in mine.items() if n not in uses}, uses=uses, puts=[[n, *num(v, 4), *num(t, 4)] for n, v, t in info['puts']], light=b64(root(L, top)), top=round(top, 4), map=round(mtop, 4), env=etop, eye=info['eye'], flats=flats,
               probe=dict(n=info['probe']['n'], lo=info['probe']['lo'], hi=info['probe']['hi'], top=round(float(d['probe'].max() * expo), 4), v=b64(root(d['probe'] * expo, float(d['probe'].max() * expo)))), lamps=[num(l) for l in info['lamps']], halos=[num(l) for l in info['halos']], shafts=info['shafts'], sky=num(np.array(info['sky']) * expo), haze=info.get('haze'))
    for k in ('glow', 'glass'):
        if f'P-{k}' in d.files: P, N, C, S, T = (d[f'{q}-{k}'] for q in 'PNCST'); out[k] = dict(shape(P, N, C, S, T), e=b64(np.round(np.clip(S[:, 3] / 8, 0, 1) * 255).astype(np.uint8)))
    write(f'{id}.json', out); n = len(L); print(f'  {n} corners, {sum(len(d["T/" + p[0]]) for p in info["puts"])} triangles, light up to {top:.2f}')


if __name__ == '__main__':
    out, only = sys.argv[1], sys.argv[2:]
    for f in sorted(glob.glob(out + '/raw-*.npz'), key=lambda f: 'pieces' not in f):
        id = os.path.basename(f)[4:-4]
        if only and id not in only: continue
        print(id); d = np.load(f); pieces(d) if id == 'pieces' else room(id, d)
