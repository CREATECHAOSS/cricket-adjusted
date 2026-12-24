"""Draws assets/pics/*.webp, the home page's pictures, from the 3D scenes. Run by hand after changing a scene.

The stadium comes from scripts/stadium_pictures.mjs, the galaxy and the globe from galaxy_card.py and globe_card.py.
Needs Node, numpy and Pillow: python scripts/stadium_pictures.py
"""

from pathlib import Path
import json
import os
import subprocess
import tempfile

from PIL import Image, ImageDraw, ImageOps

ROOT = Path(__file__).resolve().parent.parent
SIX, FOUR = dict(kind='run', bat=6, runs=6), dict(kind='run', bat=4, runs=4)
SHOTS = {                                                                   # name: (width, height, shot)
    'ground': (1920, 860, dict(t=1, crowd=14000, cam=[-52, 30, -84], look=[14, 15, 40], fov=62)),
    'ground-tall': (900, 1000, dict(t=1, crowd=14000, cam=[-40, 30, -88], look=[6, 24, 30], fov=66)),
    'draft': (960, 540, dict(e=SIX, c=0.3, crowd=14000, cam=[7, 2.1, -3], look=[-2.2, 5.2, 20], fov=48)),
    'timeless': (960, 540, dict(t=1, crowd=14000, cam=[0, 9, -58], look=[0, 7, 10], fov=50)),
    'replay': (960, 540, dict(e=FOUR, t=0.1, crowd=14000, cam=[4.6, 2.5, -14.5], look=[-0.4, 2.3, -6], fov=52)),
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


def main():
    out = ROOT / 'assets' / 'pics'
    out.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for name, (w, h, shot) in SHOTS.items():
            png = Path(tmp) / f'{name}.png'
            env = dict(os.environ, PW=str(w), PH=str(h), SS='2', COLS='1', GLOW='1')
            subprocess.run(['node', str(ROOT / 'scripts' / 'stadium_pictures.mjs'), ROOT.as_posix(), str(png), json.dumps([shot])], check=True, env=env)
            Image.open(png).save(out / f'{name}.webp', quality=80, method=6)
            print(name, (out / f'{name}.webp').stat().st_size // 1024, 'KB')
            if name == 'timeless':
                then_and_now(Image.open(png).convert('RGB')).save(out / 'timeless.webp', quality=82, method=6)
    from galaxy_card import sky
    from globe_card import globe
    for name, picture in (('galaxy', sky(1920, 1080)[0]), ('globe', globe(1920, 1080))):
        Image.fromarray((picture * 255).astype('uint8')).resize((960, 540), Image.LANCZOS).save(out / f'{name}.webp', quality=84, method=6)
        print(name, (out / f'{name}.webp').stat().st_size // 1024, 'KB')


if __name__ == '__main__':
    main()
