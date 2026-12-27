"""Draws assets/pics/*.webp, the home page's pictures, from the 3D scenes. Run by hand after changing a scene.

The stadium comes from scripts/stadium_pictures.mjs, the galaxy and the globe from galaxy_card.py and globe_card.py.
Needs Node, numpy and Pillow: python scripts/stadium_pictures.py [name ...]
"""

from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
SIX, FOUR = dict(kind='run', bat=6, runs=6), dict(kind='run', bat=4, runs=4)
SHOTS = {                                                                   # name: (width, height, shot)
    'ground': (1920, 860, dict(t=1, cam=[-52, 30, -84], look=[14, 15, 40], fov=62)),
    'ground-tall': (900, 1000, dict(t=1, cam=[-40, 30, -88], look=[6, 24, 30], fov=66)),
    'draft': (960, 540, dict(e=SIX, c=0.3, cam=[7, 2.1, -3], look=[-2.2, 5.2, 20], fov=48)),
    'timeless': (960, 540, dict(t=1, cam=[0, 9, -58], look=[0, 7, 10], fov=50)),
    'replay': (960, 540, dict(e=FOUR, t=0.1, cam=[4.6, 2.5, -14.5], look=[-0.4, 2.3, -6], fov=52)),
    'last-over': (960, 540, dict(face=dict(d=dict(line=0.05, length='good', bounce=2.8, arrive=1.15)), t=0.95, cam=[2.2, 1.5, 14.6], look=[-0.7, 1.9, 0], fov=50)),
}


def then_and_now(im):
    """The Timeless Test's picture: one ground, 1948 on the left and now on the right."""
    w, h = im.size
    old = ImageOps.colorize(ImageOps.autocontrast(im.convert('L'), cutoff=1), '#1d140c', '#f3e3c3', mid='#8d7350')
    grain = Image.effect_noise((w, h), 26).convert('RGB')
    old, mask = Image.blend(old, grain, .09), Image.new('L', (w * 2, h * 2), 0)
    ImageDraw.Draw(mask).polygon([(0, 0), (w * 1.12, 0), (w * .88, h * 2), (0, h * 2)], fill=255)
    out = Image.composite(old, im, mask.resize((w, h), Image.LANCZOS))
    ImageDraw.Draw(out).line([(w * .56, 0), (w * .44, h)], fill='#fff7e6', width=max(3, w // 240))
    return out


def auction(w, h):
    """The auction room's picture: a spotlight, the price and eight paddles, one of them up."""
    import numpy as np
    k = 2
    y, x = np.mgrid[0:h * k, 0:w * k]
    d = np.clip(np.hypot((x / (w * k) - .5) / .55, y / (h * k) / .95), 0, 1)[..., None]
    im = Image.fromarray((np.array([64, 80, 134]) * (1 - d) ** 1.3 + np.array([12, 17, 34])).clip(0, 255).astype('uint8'))
    draw, serif, sans = ImageDraw.Draw(im), 'C:/Windows/Fonts/georgiab.ttf', 'C:/Windows/Fonts/segoeuib.ttf'
    font = lambda f, size: ImageFont.truetype(f, size * k)
    draw.text((w * k / 2, 168 * k), '$2.6m', font=font(serif, 150), fill='#ffffff', anchor='mm')
    draw.text((w * k / 2, 292 * k), 'Going twice…', font=font(serif, 36), fill='#ffb27a', anchor='mm')
    for i in range(8):
        up = i == 5
        cx, cy, r = (120 + i * (w - 240) / 7) * k, (386 if up else 432) * k, 37 * k
        col = '#ffb27a' if up else '#46527c'
        if up:
            glow = Image.new('L', im.size, 0)
            ImageDraw.Draw(glow).ellipse([cx - 2 * r, cy - 2 * r, cx + 2 * r, cy + 2 * r], fill=120)
            im.paste('#ffb27a', (0, 0, *im.size), glow.filter(ImageFilter.GaussianBlur(26 * k)))
            draw = ImageDraw.Draw(im)
        draw.rounded_rectangle([cx - 6 * k, cy, cx + 6 * k, cy + r + 34 * k], 5 * k, fill=col)
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
        draw.text((cx, cy), str(i + 1), font=font(sans, 34), fill='#1b1220' if up else '#ffffff', anchor='mm')
    return im.resize((w, h), Image.LANCZOS)


def main():
    out = ROOT / 'assets' / 'pics'
    out.mkdir(exist_ok=True)
    only = sys.argv[1:]
    with tempfile.TemporaryDirectory() as tmp:
        sheet = Path(tmp) / 'crowd.rgba'                                    # the crowd's picture, as plain bytes for the script to read
        sheet.write_bytes(Image.open(ROOT / 'assets' / 'arena-crowd.webp').convert('RGBA').tobytes())
        for name, (w, h, shot) in SHOTS.items():
            if only and name not in only:
                continue
            png = Path(tmp) / f'{name}.png'
            env = dict(os.environ, PW=str(w), PH=str(h), SS='2', COLS='1', SHEET=str(sheet))
            subprocess.run(['node', str(ROOT / 'scripts' / 'stadium_pictures.mjs'), ROOT.as_posix(), str(png), json.dumps([shot])], check=True, env=env)
            Image.open(png).save(out / f'{name}.webp', quality=80, method=6)
            print(name, (out / f'{name}.webp').stat().st_size // 1024, 'KB')
            if name == 'timeless':
                then_and_now(Image.open(png).convert('RGB')).save(out / 'timeless.webp', quality=82, method=6)
    if only:
        return
    auction(960, 540).save(out / 'auction.webp', quality=86, method=6)
    from galaxy_card import sky
    from globe_card import globe
    for name, picture in (('galaxy', sky(1920, 1080)[0]), ('globe', globe(1920, 1080))):
        Image.fromarray((picture * 255).astype('uint8')).resize((960, 540), Image.LANCZOS).save(out / f'{name}.webp', quality=84, method=6)
        print(name, (out / f'{name}.webp').stat().st_size // 1024, 'KB')


if __name__ == '__main__':
    main()
