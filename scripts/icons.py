"""The site's icon, a cricket ball: assets/icons/ball.svg, and PNGs for phone home screens (needs Pillow).

    python scripts/icons.py        # only when the drawing changes; build.py adds the links
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / 'assets/icons'
RED, SEAM, NIGHT = '#B5432A', '#FBF3E6', '#0D1A2B'
TILT = math.radians(-32)


def seams():
    """Line segments in a unit circle: two curved rows of stitches either side of the seam, and the seam itself."""
    turn = lambda x, y: (x * math.cos(TILT) - y * math.sin(TILT), x * math.sin(TILT) + y * math.cos(TILT))
    curve = lambda off, t: (off + .10 * (1 - t * t), t)
    line = [[turn(*curve(-.05, t / 20)) for t in range(-19, 20)]]
    stitches = [[turn(*curve(-.05 + side * .13, t)), turn(*curve(-.05 + side * .29, t + .05))] for side in (-1, 1) for t in (-.72, -.48, -.24, 0, .24, .48, .72)]
    return line, stitches


def svg():
    at = lambda p: f'{32 + 29 * p[0]:.1f} {32 + 29 * p[1]:.1f}'
    line, stitches = seams()
    d = lambda paths: ''.join('M' + 'L'.join(map(at, p)) for p in paths)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><circle cx="32" cy="32" r="30" fill="{RED}"/>'
            f'<g fill="none" stroke="{SEAM}" stroke-linecap="round"><path stroke-width="3.4" d="{d(line)}"/><path stroke-width="3" d="{d(stitches)}"/></g></svg>\n')


def png(size):
    big = size * 4
    im = Image.new('RGB', (big, big), NIGHT)
    g, r, c = ImageDraw.Draw(im), big * .36, big / 2
    g.ellipse((c - r, c - r, c + r, c + r), fill=RED)
    at = lambda p: (c + r * .97 * p[0], c + r * .97 * p[1])
    line, stitches = seams()
    for paths, wide in ((line, .055), (stitches, .048)):
        for p in paths:
            g.line([at(q) for q in p], fill=SEAM, width=round(big * wide * .72), joint='curve')
            for q in (p[0], p[-1]):
                x, y = at(q)
                w = big * wide * .36
                g.ellipse((x - w, y - w, x + w, y + w), fill=SEAM)
    return im.resize((size, size), Image.LANCZOS)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / 'ball.svg').write_text(svg(), encoding='utf-8', newline='\n')
    for size in (180, 192, 512):
        png(size).save(OUT / f'ball-{size}.png', optimize=True)


if __name__ == '__main__':
    main()
