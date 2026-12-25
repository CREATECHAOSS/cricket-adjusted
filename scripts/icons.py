"""The site's icon, a cricket ball: assets/icons/ball.svg for the browser tab, and PNGs for phone home screens.

    python blender/artwork.py icon --out .refresh/art      # the ball itself, once
    python scripts/icons.py                                # only when the drawing changes; build.py adds the links

The tab's icon is drawn for 16 pixels: one broad band for the seam, because separate stitches turn to mush at that size.
"""
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'assets/icons'
TILT = math.radians(-32)


def svg():
    def at(x, y):
        return f'{32 + 29 * (x * math.cos(TILT) - y * math.sin(TILT)):.1f} {32 + 29 * (x * math.sin(TILT) + y * math.cos(TILT)):.1f}'
    curve = lambda off, t: at(off + .24 * (1 - t * t), t)
    band = 'M' + 'L'.join(curve(-.1, t / 10) for t in range(-12, 13))
    gaps = ''.join(f'M{curve(-.19, t + .05)}L{curve(-.01, t - .05)}' for t in (-.8, -.48, -.16, .16, .48, .8))
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><defs><radialGradient id="a" cx=".34" cy=".28" r=".75"><stop stop-color="#E8523E"/><stop offset="1" stop-color="#8E1C18"/></radialGradient>'
            '<clipPath id="b"><circle cx="32" cy="32" r="30.5"/></clipPath></defs><g clip-path="url(#b)" fill="none" stroke-linecap="round"><path fill="url(#a)" d="M0 0h64v64H0z"/>'
            f'<path stroke="#FFF4DF" stroke-width="10" d="{band}"/><path stroke="#B02A20" stroke-width="2.6" d="{gaps}"/></g></svg>\n')


def main():
    from PIL import Image
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'ball.svg').write_text(svg(), encoding='utf-8', newline='\n')
    big = Image.open(ROOT / '.refresh' / 'art' / 'icon.png').convert('RGB')
    for size in (180, 192, 512):
        big.resize((size, size), Image.LANCZOS).quantize(256).save(OUT / f'ball-{size}.png', optimize=True)


if __name__ == '__main__':
    main()
