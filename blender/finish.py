"""Puts the night behind a picture from studio.shoot(): the stands and their lights as discs, then a glow and a darker edge.

    python blender/finish.py picture.png picture.json out.png        needs numpy and OpenCV
"""
import json, sys
import cv2, numpy as np

SKY, LOW, STAND, GRASS = ([v / 255 for v in c] for c in ((7, 20, 44), (13, 38, 78), (6, 9, 20), (26, 78, 46)))


def disc(im, x, y, r, col, k):
    """One far light out of focus: an even disc with a brighter rim, cut to a lemon near the edge of the picture as a real lens does."""
    h, w = im.shape[:2]; x0, x1, y0, y1 = int(max(0, x - r - 2)), int(min(w, x + r + 3)), int(max(0, y - r - 2)), int(min(h, y + r + 3))
    if x0 >= x1 or y0 >= y1: return
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32); d = np.hypot(xx - x, yy - y)
    cx, cy = (x - w / 2) / w, (y - h / 2) / w; e = np.hypot(xx - x + cx * r * 0.9, yy - y + cy * r * 0.9)
    a = np.clip(r + 0.5 - d, 0, 1) * np.clip(r * 1.12 + 0.5 - e, 0, 1) * (0.80 + 0.26 * np.clip(d / r, 0, 1) ** 5)
    a = a[..., None] * k; part = im[y0:y1, x0:x1]; part[:] = 1 - (1 - part) * (1 - np.clip(a * np.float32(col), 0, 1))       # light adds, and never burns past white


def night(w, h, info):
    y = np.arange(h, dtype=np.float32)[:, None, None]; stand, grass, soft = info['stand'], info['grass'], max(info['radius'], 2)
    step = lambda at: np.clip((y - at) / (2 * soft) + 0.5, 0, 1) ** 2 * (3 - 2 * np.clip((y - at) / (2 * soft) + 0.5, 0, 1))
    t = np.clip(y / max(stand, 1), 0, 1); im = np.float32(SKY) * (1 - t) + np.float32(LOW) * t
    im = im * (1 - step(stand)) + np.float32(STAND) * step(stand); lit = np.float32(GRASS) * (0.35 + 0.65 * np.exp(-np.clip(y - grass, 0, None) / (h * 0.10)))      # brightest far off, under the lamps
    im = im * (1 - step(grass)) + lit * step(grass)
    im = np.repeat(im, w, 1).astype(np.float32); haze = np.zeros_like(im)
    for x, yy, r, *col, k in info['lights']:
        disc(im, x, yy, r, col, k)
        if k > 0.7: cv2.circle(haze, (int(x), int(yy)), int(r * 1.2), [c * 0.5 for c in col], -1)
    q = cv2.resize(haze, (max(w // 8, 8), max(h // 8, 8)), interpolation=cv2.INTER_AREA); s = w / 8
    q = 0.55 * cv2.GaussianBlur(q, (0, 0), s * 0.035) + 0.8 * cv2.GaussianBlur(q, (0, 0), s * 0.11)        # the air lit up round the towers
    return 1 - (1 - im) * (1 - np.clip(cv2.resize(q, (w, h), interpolation=cv2.INTER_CUBIC), 0, 1) * np.float32((0.55, 0.75, 1)))


def finish(png, info, glow=0.75, edge=0.28, back=None):
    f = cv2.imread(str(png), cv2.IMREAD_UNCHANGED).astype(np.float32); f = f / (65535 if f.max() > 255 else 255); a = f[..., 3:]; f = f[..., 2::-1]
    h, w = f.shape[:2]; info = json.load(open(info)) if not isinstance(info, dict) else info
    o = f * a + (night(w, h, info) if back is None else back) * (1 - a)
    hot = o * np.clip((o.max(2, keepdims=True) - 0.62) / 0.38, 0, 1)
    g = sum(k * cv2.GaussianBlur(hot, (0, 0), w * r) for r, k in ((0.005, 0.3), (0.016, 0.32), (0.045, 0.35)))
    o = 1 - (1 - o) * (1 - np.clip(g, 0, 1) * glow)
    y, x = np.mgrid[-1:1:h * 1j, -1:1:w * 1j]; o *= (1 - edge * np.clip((x * x + y * y) / 2, 0, 1))[..., None]
    return np.clip(o, 0, 1).astype(np.float32)


def save(im, path): cv2.imwrite(str(path), (im[..., ::-1] * 255 + np.random.default_rng(1).random(im.shape[:2])[..., None] - 0.5).clip(0, 255).round().astype(np.uint8))       # a little grain, so the sky has no bands


if __name__ == '__main__': save(finish(sys.argv[1], sys.argv[2]), sys.argv[3])
