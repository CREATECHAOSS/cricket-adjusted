"""Draws assets/pics/*.webp, the home page's pictures, from the 3D scenes. Run by hand after changing a scene.

The stadium comes from scripts/stadium_pictures.mjs, the galaxy and the globe from galaxy_card.py and globe_card.py.
Needs Node, numpy and Pillow: python scripts/stadium_pictures.py
"""

from pathlib import Path
import json
import os
import subprocess
import tempfile

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SIX, FOUR = dict(kind='run', bat=6, runs=6), dict(kind='run', bat=4, runs=4)
SHOTS = {                                                                   # name: (width, height, shot)
    'ground': (1920, 860, dict(t=1, crowd=14000, cam=[-52, 30, -84], look=[14, 15, 40], fov=62)),
    'ground-tall': (900, 1000, dict(t=1, crowd=14000, cam=[-40, 30, -88], look=[6, 24, 30], fov=66)),
    'draft': (960, 540, dict(e=SIX, c=0.3, crowd=14000, cam=[7, 2.1, -3], look=[-2.2, 5.2, 20], fov=48)),
    'replay': (960, 540, dict(e=FOUR, t=0.1, crowd=14000, cam=[4.6, 2.5, -14.5], look=[-0.4, 2.3, -6], fov=52)),
}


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
    from galaxy_card import sky
    from globe_card import globe
    for name, picture in (('galaxy', sky(1920, 1080)[0]), ('globe', globe(1920, 1080))):
        Image.fromarray((picture * 255).astype('uint8')).resize((960, 540), Image.LANCZOS).save(out / f'{name}.webp', quality=84, method=6)
        print(name, (out / f'{name}.webp').stat().st_size // 1024, 'KB')


if __name__ == '__main__':
    main()
