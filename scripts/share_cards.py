"""The preview pictures shown when a link to the site is shared: assets/cards/<page>.jpg, 1200 x 630.

    python blender/artwork.py --card          # the pictures without words, into .refresh/art (a few minutes, once)
    python scripts/share_cards.py [name ...] [--fonts C:/Windows/Fonts]

Run by hand after changing CARDS and commit the pictures: they need Pillow, Georgia, Segoe UI and assets/pics, which the weekly refresh
doesn't have. A page with artwork keeps the card it has if .refresh/art is empty. build.py puts the same words in each page's tags and refuses a page without a picture.
"""
import argparse
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / 'assets' / 'cards'
# page: (folder, headline, line under it)
CARDS = {
    'home': ('', 'Cricket, adjusted', 'Players compared fairly across eras, pitches and match situations.'),
    'tests': ('tests/', 'Test cricket, adjusted', 'Every Test batter and bowler since 1877, measured against their own time.'),
    'white-ball': ('white-ball/', 'White-ball cricket, adjusted', 'What every ball was worth in the IPL, T20Is and ODIs.'),
    'leagues': ('leagues/', 'How strong is each T20 league?', 'Eleven leagues and their players on one scale.'),
    'draft': ('draft/', 'You pick, they pick, then you play', 'Draft a T20 side from real players and play it ball by ball.'),
    'last-over': ('last-over/', 'Six balls left. Can you finish it?', 'Bat through the last over of a real IPL chase, in 3D.'),
    'replay': ('replay/', 'What if that ball had gone for six?', 'Open any full IPL match, change one ball and replay the rest.'),
    'timeless': ('timeless/', 'Could the Invincibles beat Viv’s West Indies?', 'Any two Test sides since 1877, played to a finish.'),
    'mystery': ('mystery/', 'Who is today’s Test cricketer?', 'Eight guesses, six clues, someone new every day.'),
    'skyline': ('skyline/', 'Every ball is a building', 'Pick any full IPL match and watch it rise as a 3D city at night.'),
    'galaxy': ('galaxy/', 'Every star is a Test cricketer', 'Fly through 150 years of batting and bowling in 3D.'),      # drawn by galaxy_card.py
    'globe': ('globe/', 'Where are Test runs hard to get?', "Every men's Test ground since 1877, on a globe."),
    'museum': ('museum/', 'Walk through Test cricket since 1877', 'A 3D museum with a room for every era.'),
    'nerds': ('nerds/', 'How the numbers are made', 'The data, models, checks and limits behind Cricket, adjusted.'),
}


def wrap(draw, text, font, width):
    lines = ['']
    for word in text.split():
        longer = (lines[-1] + ' ' + word).strip()
        if lines[-1] and draw.textlength(longer, font=font) > width:
            lines.append(word)
        else:
            lines[-1] = longer
    return lines


def draw_picture_card(picture, headline, under, fonts):
    """The words over one of the 3D pictures (assets/pics, scripts/stadium_pictures.py)."""
    from PIL import Image, ImageDraw, ImageFont, ImageOps
    font = lambda name, size: ImageFont.truetype(str(fonts / name), size * 2)
    im = ImageOps.fit(Image.open(OUT.parent / 'pics' / f'{picture}.webp').convert('RGB'), (2400, 1260), Image.LANCZOS, centering=(.5, .35))
    shade = Image.linear_gradient('L').resize((2400, 1260)).point(lambda v: int(max(0, v - 70) / 185 * 235))
    im.paste('#070C22', (0, 0, 2400, 1260), shade)
    d, big = ImageDraw.Draw(im), font('georgiab.ttf', 68)
    lines = wrap(d, headline, big, 2160)
    y = 1070 - 160 * len(lines)
    d.text((122, 74), 'CRICKET, ADJUSTED', font=font('segoeuib.ttf', 24), fill='#FFFFFF', stroke_width=6, stroke_fill='#070C22')
    for line in lines:
        d.text((116, y), line, font=big, fill='#FFFFFF')
        y += 160
    d.text((122, y + 26), under, font=font('segoeui.ttf', 31), fill='#DDE4F5')
    return im.resize((1200, 630), Image.LANCZOS)


def draw_art_card(picture, headline, under, fonts):
    """The words to the left of a picture made for them (blender/artwork.py --card)."""
    from PIL import Image, ImageDraw, ImageFont
    font = lambda name, size: ImageFont.truetype(str(fonts / name), size * 2)
    im = Image.open(picture).convert('RGB').resize((2400, 1260), Image.LANCZOS)
    shade = Image.linear_gradient('L').rotate(90).resize((2400, 1260)).point(lambda v: int(min(1, max(0, 175 - v) / 110) * 205))
    im.paste('#070C22', (0, 0, 2400, 1260), shade)
    d, big, small = ImageDraw.Draw(im), font('georgiab.ttf', 66), font('segoeui.ttf', 30)
    d.text((122, 100), 'CRICKET, ADJUSTED' if headline != 'Cricket, adjusted' else 'NERDY CRICKET NUMBERS', font=font('segoeuib.ttf', 24), fill='#FFB27A')
    top, rest = wrap(d, headline, big, 1230), wrap(d, under, small, 1080)
    y = 1130 - 156 * len(top) - 84 * len(rest)
    for line in top:
        d.text((116, y), line, font=big, fill='#FFFFFF')
        y += 156
    for line in rest:
        d.text((122, y + 24), line, font=small, fill='#DDE4F5')
        y += 84
    return im.resize((1200, 630), Image.LANCZOS)


ART = OUT.parent.parent / '.refresh' / 'art'
PICTURES = {'globe': 'globe', 'skyline': 'skyline', 'museum': 'museum'}         # these pictures show the page's own data, so they stay


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('names', nargs='*')
    ap.add_argument('--fonts', type=Path, default=Path('C:/Windows/Fonts'))
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    for name in a.names or CARDS:
        (_, headline, under), path, art = CARDS[name], OUT / f'{name}.jpg', ART / f'{name}-card.png'
        if name == 'galaxy':
            from galaxy_card import draw_galaxy
            im = draw_galaxy(headline, under, a.fonts)
        elif name in PICTURES:
            im = draw_picture_card(PICTURES[name], headline, under, a.fonts)
        elif art.exists():
            im = draw_art_card(art, headline, under, a.fonts)
        else:
            print(f'{path.name}: kept, no {art.name}')
            continue
        im.convert('RGB').save(path, quality=88, subsampling=0, optimize=True, progressive=True)
        print(f'{path.name}: {path.stat().st_size / 1024:.0f} KB')


if __name__ == '__main__':
    main()
