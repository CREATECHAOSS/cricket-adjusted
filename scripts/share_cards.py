"""The preview pictures shown when a link to the site is shared: assets/cards/<page>.png, 1200 x 630.

    python scripts/share_cards.py [--fonts C:/Windows/Fonts]

Run by hand after changing CARDS and commit the pictures: they need Pillow, Georgia, Segoe UI and assets/pics, which the weekly refresh
doesn't have. build.py puts the same words in each page's tags and refuses a page without a picture.
"""
import argparse
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / 'assets' / 'cards'
# page: (folder, headline, line under it, the over drawn along the bottom)
CARDS = {
    'home': ('', 'Cricket, adjusted', 'Players compared fairly across eras, pitches and match situations.', '1 4 • 6 W 2'),
    'tests': ('tests/', 'Who are the best Test players ever?', 'Every Test batter and bowler since 1877, measured against their own time.', '• • 4 • 1 W'),
    'white-ball': ('white-ball/', 'Who are the best one-day and T20 players?', 'Every ball of the IPL, T20Is and ODIs, with the situation evened out.', '4 1 6 • 2 4'),
    'leagues': ('leagues/', 'How strong is each T20 league?', 'Eleven leagues and their players on one scale.', '6 1 4 W 1 6'),
    'wins': ('wins/', 'How many matches did he win?', 'Every Test, ODI and T20I player, counted in the matches he won for his side.', '4 W 1 6 W 4'),
    'ask': ('ask/', 'Ask a cricket question', 'In plain English, counted from every ball on record.', '4 • 1 6 W 2'),
    'player': ('player/', 'Look anyone up', 'Everything we know about any cricketer since 1877, in one place.', '6 1 W 4 • 2'),
    'scout': ('scout/', 'Which newcomers will last?', 'Every new Test and ODI player’s chance of a long career, with a range.', '1 • 1 4 • 6'),
    'twins': ('twins/', 'Who does he play like?', 'Every Test and ODI cricketer beside his nearest twins in any era.', '4 • 1 4 • 1'),
    'grounds': ('grounds/', 'How does the ground really play?', 'Every ground with the players taken out, and its myths on trial.', '4 • 1 6 W •'),
    'world-cup': ('world-cup/', 'Who will win the 2027 World Cup?', 'Every side’s chances, and how unsure they are.', '4 1 W • 6 2'),
    'collapse': ('collapse/', 'Does one wicket bring another?', 'Every Test collapse since 1877, against what luck alone would make.', 'W • W W • W'),
    'pairs': ('pairs/', 'Who batted best together?', 'Any two men, every stand they shared, and the great rescues.', '1 2 4 • 1 1'),
    'unlucky': ('unlucky/', 'Who was the right man in the wrong team?', 'Men who gave most and won least, and the best never to be champions.', '6 4 • • W •'),
    'your-age': ('your-age/', 'What had they done at your age?', 'Type your birthday. See who had finished, and who hadn’t started.', '1 4 • 3 5 •'),
    'greatest': ('greatest/', 'Who is the greatest, by what you value?', 'Move the sliders, and see who comes first in 12,150 other mixes.', '1 • 4 • 6 W'),
    'today': ('today/', 'What happened on your birthday?', 'The best that cricket has from every date of the year, back to 1877.', '1 4 W • 6 1'),
    '150': ('150/', '150 years of Test cricket', 'What changed most, decade by decade, with one match, one man and one number from each.', '1 8 7 7 • W'),
    'reach': ('reach/', 'Who’s about to reach what?', 'The milestones, places and records cricketers are closest to, new every week.', '• 1 4 • 1 6'),
    'race': ('race/', 'Who got there first?', 'Watch careers climb side by side, and see who led the world on any day since 1877.', '1 4 • 6 4 1'),
    'belt': ('belt/', 'Who holds cricket’s belt?', 'Like boxing: beat the holder and it’s yours. Every reign since 1877.', 'W 4 • 6 W 1'),
    'unfinished': ('unfinished/', 'Who would have won the drawn Tests?', 'Every drawn Test since 1877, played on until somebody wins.', '• • • W • •'),
    'away': ('away/', 'How will he do on his next tour?', 'Pick a player and a country. And where is it hardest to go?', 'W • 4 1 • W'),
    'against-all-odds': ('against-all-odds/', 'What’s the least likely thing anyone has done?', 'The freak innings and spells, and any player’s own most unlikely day.', '• • • • 1 •'),
    'turning': ('turning/', 'Which ball changed cricket most?', 'The balls that moved a title most, and what if they’d gone another way.', 'W 6 • 6 W W'),
    'wtc': ('wtc/', 'Who will play for the Test Championship?', 'Every side’s chance of the 2027 final. Set the results and see it change.', '• 4 • W 1 •'),
    'paper': ('paper/', 'The week in cricket, by the numbers', 'The match of the week, the upsets, and our forecasts marked right or wrong.', '1 • 4 W 6 •'),
    'ledger': ('ledger/', 'Are our forecasts any good?', 'Every one frozen before the matches, and marked as they’re played.', '1 • 4 W 6 1'),
    'eternal': ('eternal/', 'Who wins a World Cup of every era?', 'The 32 greatest one-day sides in one knockout. Play it.', '4 6 • W 1 4'),
    'watch': ('watch/', 'Watching a match?', 'Tap each ball and see who is ahead, what could swing it, and the old match it looks like.', '1 • W 4 • 6'),
    'echoes': ('echoes/', 'This has happened before', 'Type any score and see the 50 real matches that looked most like it.', '1 • W 4 • 6'),
    'greatest-matches': ('greatest-matches/', 'Which match had the most drama?', 'Both sides’ chances after every ball of 9,000 matches.', '6 W • 4 1 W'),
    'lost-years': ('lost-years/', 'What did the war cost Bradman?', 'The Test runs wars, shut-outs and bans took, with a range.', '4 4 1 • • •'),
    'rivalry': ('rivalry/', 'Could Bradman have handled Warne?', 'Any batter against any bowler, from any era.', '4 • W 1 4 •'),
    'fortress': ('fortress/', 'Where does nobody win?', 'The longest runs in men’s cricket at home, away and at every ground, and who ended them.', 'W W W • W W'),
    'sides': ('sides/', 'Which side was the greatest?', 'Every ODI and T20 league side, rated match by match against its own time.', '4 6 W 1 4 W'),
    'draft': ('draft/', 'You pick, they pick, then you play', 'Draft a T20 side from real players and play it ball by ball.', '1 6 • 4 W 6'),
    'last-over': ('last-over/', 'Six balls left. Can you finish it?', 'Bat through the last over of a real IPL chase, in 3D.', '1 6 • 4 6 6'),
    'replay': ('replay/', 'What if that ball had gone for six?', 'Open any full IPL match, change one ball and replay the rest.', '1 • 4 2 1 W>6'),
    'timeless': ('timeless/', 'Could the Invincibles beat Viv’s West Indies?', 'Any two Test sides since 1877, played to a finish.', '• 4 • W 1 •'),
    'beat': ('beat/', 'Can you beat our forecasts?', 'Call real matches and find out how good your hunches are.', '1 • W 6 • 4'),
    'mystery': ('mystery/', 'Who is today’s Test cricketer?', 'Eight guesses, six clues, someone new every day.', '• W • 4 • 6'),
    'name-match': ('name-match/', 'Can you name the match from its line?', 'How the chances rose and fell in one famous match. A new one each day.', '1 • W 4 • 6'),
    'grid': ('grid/', 'Nine squares, nine guesses. Who fits?', 'Name a man for every row and column. The same grid for everyone, new each day.', '6 4 • W 6 1'),
    'degrees': ('degrees/', 'Who played with who played with Bradman?', 'Any two international cricketers, joined by the men they shared a side with.', '1 2 3 4 5 6'),
    'higher': ('higher/', 'Which is higher?', 'Two cricket facts, ten questions a day. One miss ends the run.', '• 4 6 1 6 W'),
    'skyline': ('skyline/', 'Every ball is a building', 'Pick any full IPL match and watch it rise as a 3D city at night.', '1 4 6 W 6 2'),
    'galaxy': ('galaxy/', 'Every star is a Test cricketer', 'Fly through 150 years of batting and bowling in 3D.', ''),      # drawn by galaxy_card.py
    'globe': ('globe/', 'Where are Test runs hard to get?', "Every men's Test ground since 1877, on a globe.", '1 • W 4 • 6'),
    'museum': ('museum/', 'Walk through Test cricket since 1877', 'A 3D museum with a room for every era.', '• 1 4 W 6 •'),
    'myths': ('myths/', 'Is anything they say about cricket true?', 'More than a hundred old sayings, tried on every ball on file.', '4 W • 6 • W'),
    'careers': ('careers/', 'How many runs has he got left?', 'Every active player’s career, played forward 4,000 times.', '1 4 2 • 6 4'),
    'one-cricket': ('one-cricket/', 'How would he go where he’s never bowled?', 'One model of every ball, from Tests to eleven T20 leagues.', '• 1 • 4 • 2'),
    'selectors': ('selectors/', 'Would the numbers pick a better side?', 'Every international side since 1990 beside the men left out.', '• 1 W • 2 1'),
    'stat-machine': ('stat-machine/', 'Which cricket stats are real?', '50,000 made up by a program, every one tested on 4.5 million balls.', '• • 1 • 4 •'),
    'records': ('records/', 'Bound to happen, or a freak?', 'Cricket’s history replayed 2,000 times, and the records likely to fall next.', '4 • 6 W 1 4'),
    'long-game': ('long-game/', 'How every Test was won, lost or saved', 'The odds after every over, the great turnarounds and the men who made them.', '• • W 1 4 •'),
    'arms-race': ('arms-race/', 'How fast is T20 changing?', 'What made it faster, who came early, and the next three years.', '1 4 • 6 6 6'),
    'selection': ('selection/', 'Who would you pick?', 'Name the side, and see how little most choices move it.', '1 • 2 4 • 1'),
    'captains-call': ('captains-call/', 'Declare now, or bat on?', 'Every third-innings declaration since 2001, and what it was worth.', '1 • 4 6 • W'),
    'rain': ('rain/', 'Rain shouldn’t change who’s winning', 'A fairer T20 target when overs are lost, compared with DLS.', '1 4 • W 2 6'),
    'getting-in': ('getting-in/', 'In a T20, staying in doesn’t make you safer', 'How hard each batter is to shift, and what his wicket is worth.', '• 1 • 4 6 W'),
    'nerds': ('nerds/', 'How the numbers are made', 'The data, models, checks and limits behind Cricket, adjusted.', '• 1 2 • 4 1'),
}
PAPER, INK, MUTED, LINE, ACCENT, WHITE = '#F7F4EC', '#2B2A27', '#6B6963', '#D9D3C4', '#B5432A', '#FFFFFF'


def wrap(draw, text, font, width):
    lines = ['']
    for word in text.split():
        longer = (lines[-1] + ' ' + word).strip()
        if lines[-1] and draw.textlength(longer, font=font) > width:
            lines.append(word)
        else:
            lines[-1] = longer
    return lines


def draw_card(headline, under, over, fonts):
    from PIL import Image, ImageDraw, ImageFont
    font = lambda name, size: ImageFont.truetype(str(fonts / name), size * 2)
    im = Image.new('RGB', (2400, 1260), PAPER)               # drawn at twice the size, then halved, for smooth edges
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 2400, 24), fill=ACCENT)
    d.text((160, 130), 'CRICKET, ADJUSTED' if headline != 'Cricket, adjusted' else 'NERDY CRICKET NUMBERS', font=font('segoeuib.ttf', 25), fill=ACCENT)
    y, big = 210, font('georgiab.ttf', 78)
    for line in wrap(d, headline, big, 2080):
        d.text((155, y), line, font=big, fill=INK)
        y += 180
    y += 24
    small = font('segoeui.ttf', 34)
    for line in wrap(d, under, small, 2080):
        d.text((160, y), line, font=small, fill=MUTED)
        y += 92
    x, r, mark = 160, 62, font('segoeuib.ttf', 32)
    for ball in over.split():
        for i, b in enumerate(ball.split('>')):
            if i:
                d.line((x + 8, 1050, x + 78, 1050), fill=ACCENT, width=8)
                d.polygon(((x + 74, 1030), (x + 106, 1050), (x + 74, 1070)), fill=ACCENT)
                x += 130
            fill, edge, ink = {'6': (ACCENT, ACCENT, WHITE), 'W': (INK, INK, WHITE), '4': ('#F1DDD3', ACCENT, ACCENT)}.get(b, (WHITE, LINE, INK))
            d.ellipse((x, 1050 - r, x + 2 * r, 1050 + r), fill=fill, outline=edge, width=5)
            if b == '•':
                d.ellipse((x + r - 9, 1041, x + r + 9, 1059), fill=ink)
            else:
                d.text((x + r, 1050), b, font=mark, fill=ink, anchor='mm')
            x += 2 * r + 26
    return im.resize((1200, 630), Image.LANCZOS)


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


PICTURES = {'home': 'ground', 'last-over': 'last-over', 'draft': 'draft', 'replay': 'replay', 'timeless': 'timeless', 'globe': 'globe', 'skyline': 'skyline', 'museum': 'museum'}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--fonts', type=Path, default=Path('C:/Windows/Fonts'))
    fonts = ap.parse_args().fonts
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (_, headline, under, over) in CARDS.items():
        path = OUT / f'{name}.png'
        if name == 'galaxy':
            from galaxy_card import draw_galaxy
            draw_galaxy(headline, under, fonts).save(path, optimize=True)
        elif name in PICTURES:
            draw_picture_card(PICTURES[name], headline, under, fonts).quantize(256).save(path, optimize=True)
        else:
            draw_card(headline, under, over, fonts).quantize(64).save(path, optimize=True)
        print(f'{path.name}: {path.stat().st_size / 1024:.0f} KB')


if __name__ == '__main__':
    main()
