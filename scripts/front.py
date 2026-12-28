"""The front door: every page in one list, with the one question it answers. build.py makes the menu and the home page from it, so a new
page is one row here, and the results at the top of the home page are read from the data files each time the site is built."""
import datetime, html, json, math, re
from pathlib import Path
import packed

ROOT = Path(__file__).resolve().parents[1]

GROUPS = {'Players': ('Players', 'How good he was, how he plays, and whether he was picked.'),
          'Next': ('What’s next', 'Forecasts, each with its range, and how past ones turned out.'),
          'Matches': ('Matches and tactics', 'Why sides win, and what they should do about it.'),
          'History': ('History', 'Every Test since 1877, and the sides that ruled their time.'),
          'Games': ('Games to play', 'Real players and real records, with you in charge.')}
# folder: (group, name, question, one line, picture, its description, the entry in facts() that dates the page)
PAGES = {
    'ask': ('Players', 'Ask Cricket', 'Got a question about cricket?', 'Type it in plain English. It’s counted from every ball on record, with the range and how it was read.',
            'data/home/ask.svg', 'A question typed in a box, the choices it was read as, and a short list with a range on each man', 'ask'),
    'wins': ('Players', 'Match Winners', 'Who won the most matches for his side?', 'How many more his side won because it had him and not a stand-in. Tests, ODIs and T20Is.',
             'data/home/wins.svg', 'The nine players who won their sides the most matches, with a range on each', 'wins'),
    'paper': ('Next', 'The Monday Paper', 'What happened in cricket this week?', 'The match of the week, the upsets, our forecasts marked and a newcomer to watch. A new issue every week.',
              'data/home/paper.svg', 'A newspaper’s front page, with a line of a match’s chances across it', 'paper'),
    'careers': ('Next', 'Career Forecasts', 'Will Root pass Tendulkar?', 'Every active player’s career played forward 4,000 times, and which run records may fall.',
                'data/home/careers.svg', 'Joe Root’s Test runs so far, and a fan of where they may end, against Tendulkar’s record', 'careers'),
    'tests': ('Players', 'Test cricket', 'Who was the best in Tests, era for era?', 'Averages adjusted for the time a man played in, for everybody since 1877. Look anyone up.',
              'data/home/tests.svg', 'Dots for every Test batter by adjusted average, with Bradman far ahead', 'tests'),
    'greatest': ('Players', 'The Greatest, Your Way', 'Who is the greatest, by what you value?', 'Move the sliders and the list reorders. Then see who comes first in 12,150 other mixes, and what you’d have to believe.',
                 'data/home/greatest.svg', 'The eight men who are in the ten best under the most mixes of values, and how often each comes first', 'greatest_way'),
    'white-ball': ('Players', 'IPL, T20Is and ODIs', 'Who is worth the most in white-ball cricket?', 'What every ball was worth in runs, added up for each batter and bowler. Look anyone up.',
                   'data/home/white-ball.svg', 'Dots for every IPL batter by balls faced and Runs Added', 'white_ball'),
    'twins': ('Players', 'Cricket Twins', 'Who does he play like?', 'Every man’s way of playing against his own time, and his nearest twins in any era.',
              'data/home/twins.svg', 'Two lines of dots that nearly match: how Rahul Dravid and his nearest twin played', 'twins'),
    'scout': ('Next', 'The Scout', 'Which newcomers will last?', 'Every new Test and ODI player’s chance of a long career, and what the same forecast said years ago.',
              'data/home/scout.svg', 'The young newcomers of January 2015 by their forecast chance of lasting: filled dots for the men who did', 'scout'),
    'one-cricket': ('Players', 'One Cricket', 'How would he bowl in a format he’s never played?', 'One model of every ball, from Tests to 11 T20 leagues, says how he’d be scored off in all of them.',
                    'data/home/one-cricket.svg', 'Dots for every Test bowler: the forecast from his other cricket against what he really cost', 'one_cricket'),
    'getting-in': ('Players', 'Getting In', 'Which T20 batters are hard to shift?', 'How likely each is to be out next ball, and who your best bowler should aim at.',
                   'data/home/settle.svg', 'The danger of getting out climbs over a T20 batter’s first ten balls and stays up', 'all'),
    'selectors': ('Players', 'The Selectors', 'Did they pick the right men?', 'Every side since 1990 beside the men left out, and what the numbers expected of each.',
                  'data/home/selectors.svg', 'Kuldeep Yadav’s T20 internationals as dots: filled where he was picked, hollow where he was left out', 'selectors'),
    'world-cup': ('Next', 'World Cup 2027', 'Who will win the 2027 World Cup?', 'Every side’s chances, with ranges. Play the tournament, or change a side and see what moves.',
                  'data/home/world-cup.svg', 'Each side’s chance of winning the 2027 World Cup, with a wide range on each', 'world_cup'),
    'wtc': ('Next', 'The Road to the Final', 'Who will play for the Test Championship?', 'Every side’s chance of the 2027 final, the Tests that decide it, and what if you set the results.',
            'data/home/wtc.svg', 'Each side’s chance of the final, month by month', 'wtc'),
    'ledger': ('Next', 'The Ledger', 'Are our forecasts any good?', 'Every forecast we’ve frozen, marked as the cricket happens, with the biggest misses first.',
               'data/home/ledger.svg', 'Dots along a diagonal: how often things happened against the chance given, in practice', 'ledger'),
    'collapse': ('Matches', 'The Collapse', 'Does one wicket bring another?', 'Real collapses ball by ball, beside a hundred copies made by luck alone.',
                 'data/home/collapse.svg', 'The number of Test collapses luck gives, as a hump of bars, with the real count in the middle', 'collapse'),
    'long-game': ('Matches', 'The Long Game', 'When did that Test turn?', 'The odds after every over of a Test, the greatest escapes, and odds for any position.',
                  'data/home/long-game.svg', 'The odds through Headingley 2019: Australia nearly certain to win, until the last hour', 'long_game'),
    'arms-race': ('Next', 'The Arms Race', 'How fast is T20 changing?', 'Every season of twelve competitions, what made them faster, who came early, and the next three years.',
                  'data/home/arms-race.svg', 'Sixes in the middle overs climbing season by season in every T20 competition, the IPL’s highest', 'arms'),
    'captains-call': ('Matches', 'The Captain’s Call', 'Declare now, or bat on?', 'Every third-innings declaration since 2001 and what it was worth. Make the call yourself first.',
                      'data/home/captains-call.svg', 'Dots for every declaration by overs left and lead, climbing together; a few were costly', 'captains'),
    'greatest-matches': ('History', 'The Greatest Matches', 'Which match had the most drama?', 'Both sides’ chances after every ball of 9,000 matches, and the ball that decided each.',
                         'data/home/greatest-matches.svg', 'The chances through the 2019 World Cup final, swinging to the last ball and ending level', 'greatest_matches'),
    'echoes': ('History', 'Echoes', 'When has this happened before?', 'Type any T20 or ODI score, and see the 50 real matches that looked most like it and how they ended.',
               'data/home/echoes.svg', 'Fifty chases from the same score, over by over: the few that were won stand out among the many that weren’t', 'echoes'),
    'rain': ('Matches', 'The Rain Rule', 'What is a fair target when it rains?', 'A calculator that keeps the chase as likely as it was, and the real targets that were most unfair.',
             'data/home/rain.svg', 'Curves for the share of a T20 innings left, by overs left and wickets down', 'all'),
    'grounds': ('Matches', 'The Ground Report', 'How does this ground really play?', 'Every ground with the players taken out: which are quick, which are slow, and how they’ve changed.',
                'data/home/grounds.svg', 'What an ordinary T20 side makes batting first at nine grounds, with a range on each', 'grounds'),
    'myths': ('Matches', 'Myth Lab', 'Is what the commentators say true?', '115 old sayings put on trial. Guess first, then see the verdict.',
              'data/home/myths.svg', 'A wall of tiles, one for each trial, coloured by its verdict', 'myths'),
    'stat-machine': ('Matches', 'The Stat Machine', 'Which cricket stats mean anything?', 'A program made up 50,000 and tried them all. Most were luck.',
                     'data/home/stat-machine.svg', 'Twenty thousand specks, one for each batting stat tried; a few hundred are lit, and none in the bands about getting out', 'stat_machine'),
    'leagues': ('Matches', 'T20 Leagues', 'How strong is each T20 league?', 'The IPL and ten others on one scale, with the best players in each.',
                'data/home/leagues.svg', 'Eleven T20 leagues ranked by strength, with the IPL first', 'leagues'),
    'rivalry': ('Games', 'The Rivalry Engine', 'Could Bradman have handled Warne?', 'Any batter against any bowler, from any era, with a range. And are bunnies real?',
                'data/home/rivalry.svg', 'Two men’s names facing each other over a bar with a range, and two bars: before, 2.6 times as often as expected, and after, just as expected', 'rivalry'),
    'turning': ('History', 'The Turning Points', 'Which ball changed cricket most?', 'The balls that moved a title most. Give any of them another ending and see who wins instead.',
                'data/home/turning.svg', 'England’s chance of the 2019 World Cup, ball by ball through the last over of the final', 'turning'),
    'sides': ('History', 'Greatest Sides', 'Which side was the greatest?', 'Every ODI and T20 league side, rated against its own time. Set any two against each other.',
              'data/home/sides.svg', 'Three lines from 1975 to now: West Indies far above their rivals in the 1980s, then Australia, then India', 'sides'),
    'records': ('Next', 'The Record Book', 'Which records are freaks, and which fall next?', 'Cricket’s history replayed 2,000 times, and the chance each great record falls.',
                'data/home/records.svg', 'The highest Test score since 1877, a staircase from 165 up to 400', 'records'),
    'lost-years': ('History', 'The Lost Years', 'What did the war cost Bradman?', 'The Test runs wars, shut-outs, bans and long absences took, filled in with a range.',
                   'data/home/lost-years.svg', 'Bradman’s Test runs as they were, and a fan of where they might have gone without the war', 'lost_years'),
    'museum': ('History', 'The Long Room', 'What do 150 years of Tests look like?', 'Walk through a 3D museum with a room for each era.', 'assets/pics/museum.webp', '', 'tests'),
    'galaxy': ('History', 'The Galaxy', 'Where does he stand among them all?', 'Every Test player is a star, placed by batting, bowling and time.', 'assets/pics/galaxy.webp', '', 'tests'),
    'globe': ('History', 'Test Grounds', 'Where are Test runs hard to get?', 'Every men’s Test ground since 1877, on a globe.', 'assets/pics/globe.webp', '', 'tests'),
    'skyline': ('History', 'Skyline', 'What did that IPL match look like?', 'Any full match since 2008 as a city at night, one building for every ball.', 'assets/pics/skyline.webp', '', 'IPL'),
    'beat': ('Games', 'Beat the Model', 'Can you beat our forecasts?', 'Call real matches, past and coming, and find out how good your hunches are.',
             'data/home/beat.svg', 'A slider set at 70%, between a side’s name and a question mark', 'beat'),
    'last-over': ('Games', 'The Last Over', 'Six balls left. Can you finish it?', 'Bat or bowl the end of a real IPL chase.', 'assets/pics/last-over.webp', '', 'IPL'),
    'draft': ('Games', 'The Draft', 'Can you build a better side?', 'Pick from the world’s T20 players, then play the match, a season or a whole career.', 'assets/pics/draft.webp', '', 'leagues'),
    'selection': ('Games', 'The Selection Room', 'Who would you pick?', 'Name an IPL or Syed Mushtaq Ali side, and see how much each man really moves its chance.',
                  'data/home/selection.svg', 'What each man in ten IPL sides adds over the next man: most dots sit close to nothing', 'selection'),
    'mystery': ('Games', 'Mystery Cricketer', 'Who is today’s cricketer?', '', None, '', 'tests'),
    'timeless': ('Games', 'The Timeless Test', 'Could the Invincibles beat Viv’s West Indies?', 'Any two Test elevens since 1877, played until somebody wins.', 'assets/pics/timeless.webp', '', 'tests'),
    'replay': ('Games', 'Change One Ball', 'What if that ball had gone for six?', 'Open any IPL match, change one ball, and see how the rest might have gone.', 'assets/pics/replay.webp', '', 'IPL'),
}
UNDER = {'echoes': 'greatest-matches', 'greatest': 'wins'}          # on the home page but not in the menu, which is full at eight a group: the page it hangs from links to it
FILE = ('player', 'Player File')          # the page the menu starts with, before the groups
FACTS = {'nerds': 'all', 'player': 'player', **{k: p[6] for k, p in PAGES.items()}}
esc = html.escape
read = lambda f: packed.loads((ROOT / f'data/{f}.json').read_text(encoding='utf-8'))


def menu(which, root='../'):
    """The Player File, five short menus and For Nerds. `which` is the page's folder, or '' for the home page."""
    assert which in FACTS or not which, which
    here = PAGES[which][0] if which in PAGES else None
    out = [f'<nav class="site-nav" aria-label="Main">\n  <a class="brand" href="{root}">Cricket, adjusted</a>',
           f'  <a class="nav nav-file" href="{root}{FILE[0]}/"{" aria-current=" + chr(34) + "page" + chr(34) if which == FILE[0] else ""}>{FILE[1]}</a>']
    for g in GROUPS:
        links = ''.join(f'      <a href="{root}{k}/"{" aria-current=" + chr(34) + "page" + chr(34) if k == which else ""}>{esc(p[1])} <small>{esc(p[2])}</small></a>\n' for k, p in PAGES.items() if p[0] == g and k not in UNDER)
        out.append(f'  <details class="nav-more" name="menu"{" data-on" if g == here else ""}>\n    <summary>{g}</summary>\n    <div>\n{links}    </div>\n  </details>')
    out.append(f'  <a class="nav nav-nerds" href="{root}nerds/"{" aria-current=" + chr(34) + "page" + chr(34) if which == "nerds" else ""}>For Nerds</a>\n</nav>')
    return '\n'.join(out) + '\n' + MENU_JS


# One menu open at a time; Escape or a click elsewhere shuts it; the up and down keys walk through it.
MENU_JS = ("<script>(function () { var all = document.querySelectorAll('.nav-more'), shut = function (but) { all.forEach(function (m) { if (m !== but) m.open = false; }); };"
           " all.forEach(function (m) { m.addEventListener('toggle', function () { if (m.open) shut(m); });"
           " m.addEventListener('keydown', function (e) { var k = [].slice.call(m.querySelectorAll('summary, a')), i = k.indexOf(document.activeElement);"
           " if (e.key === 'Escape' && m.open) { m.open = false; k[0].focus(); }"
           " if (m.open && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) { e.preventDefault(); k[(i + (e.key === 'ArrowDown' ? 1 : k.length - 1)) % k.length].focus(); } }); });"
           " document.addEventListener('click', function (e) { if (!e.target.closest('.nav-more')) shut(); }); }());</script>")


NEXT = {   # the two pages that answer what a reader is likely to ask next
    'rivalry': ('ask', 'myths'),
    'beat': ('ledger', 'greatest-matches'),
    'paper': ('ledger', 'greatest-matches'), 'echoes': ('greatest-matches', 'getting-in'),
    'turning': ('greatest-matches', 'last-over'), 'greatest': ('wins', 'timeless'),
    'ask': ('wins', 'myths'), 'collapse': ('myths', 'getting-in'), 'arms-race': ('ledger', 'getting-in'), 'wtc': ('ledger', 'long-game'), 'ledger': ('world-cup', 'arms-race'), 'records': ('careers', 'sides'), 'scout': ('careers', 'selectors'),
    'wins': ('careers', 'selectors'), 'careers': ('scout', 'wins'), 'tests': ('wins', 'timeless'), 'white-ball': ('getting-in', 'leagues'), 'one-cricket': ('leagues', 'getting-in'),
    'getting-in': ('one-cricket', 'last-over'), 'selectors': ('scout', 'sides'), 'long-game': ('captains-call', 'greatest-matches'), 'greatest-matches': ('last-over', 'myths'), 'rain': ('long-game', 'last-over'), 'captains-call': ('long-game', 'selectors'), 'myths': ('stat-machine', 'long-game'),
    'stat-machine': ('myths', 'wins'), 'leagues': ('one-cricket', 'draft'), 'lost-years': ('careers', 'sides'), 'sides': ('timeless', 'selectors'), 'museum': ('lost-years', 'galaxy'), 'galaxy': ('twins', 'wins'), 'globe': ('grounds', 'tests'), 'grounds': ('globe', 'leagues'), 'world-cup': ('wtc', 'careers'),
    'twins': ('wins', 'galaxy'), 'skyline': ('replay', 'last-over'), 'last-over': ('replay', 'getting-in'), 'draft': ('leagues', 'selection'), 'selection': ('selectors', 'draft'), 'mystery': ('galaxy', 'twins'), 'timeless': ('sides', 'long-game'), 'replay': ('skyline', 'long-game'), 'player': ('wins', 'twins')}
MEN = 'wins careers tests white-ball one-cricket getting-in selectors twins lost-years scout'.split()          # pages about one player: assets/more-on-him.js links them


links_file = lambda page: f'data/page/links-{page}.json' if page in packed.LINKS else 'data/players/links.json'


def finish(page, ver):
    """The last thing on a page: the next question, and on a page about one player the script that links to him elsewhere."""
    path = f'{page}/index.html'
    text = open(path, encoding='utf-8').read()
    links = ''.join(f'<a href="../{k}/"><b>{esc(PAGES[k][2])}</b> <small>{esc(PAGES[k][1])}</small></a>' for k in NEXT[page])
    assert text.count('<footer class="site-foot"') == 1 and 'class="next-q"' not in text, path
    text = text.replace('<footer class="site-foot"', f'<nav class="next-q" aria-label="The next question"><span>Next question</span>{links}</nav>\n<footer class="site-foot"')
    if page in MEN:
        i = text.rindex('</body>')
        text = f'{text[:i]}<script src="../assets/more-on-him.js?v={ver("assets/more-on-him.js")}" data-page="{page}" data-links="../{links_file(page)}?v={ver(links_file(page))}"></script>\n{text[i:]}'
    open(path, 'w', encoding='utf-8', newline='\n').write(text)


def arms_words(c, r, frozen):
    """What The Arms Race says in words, from its own files (check.json, race.json)."""
    w, f, i = c['why'], c['forecast'], c['impact']
    p, h, n = w['parts'], c['where'], lambda x, k=1: f'{abs(x):.{k}f}'
    assert w['passed'] and p['same risk']['passed'] and not p['risk']['passed'] and not i['passed'] and not f['rr']['passed'] and not f['par']['passed']          # the words below say so
    good, (y, many, a, b, top, mean) = [k for k, v in f.items() if v['passed']], r['big'][-1]
    word = lambda k: sum(t['word'] == k for t in r['ideas'])
    three = r['big'][-3:]
    end = [q for q in frozen['rows'] if q[2] == 2029]
    level = sum(q[3] <= q[6] <= q[5] for q in end)
    assert level > .75 * len(end)
    return dict(
        lead=f"A T20 innings from 2024 to 2026 brought {20 * p['all']['size']:.0f} more runs than one from 2015 to 2017. Nearly all of it came from the same men scoring faster, for no more wickets.",
        level=f"Does it level off? It may. In {level} of our {len(end)} forecasts for 2029, the figure for 2026 lies inside the range, so neither a further climb nor a halt can be ruled out.",
        why=f"The rise was {20 * p['all']['size']:.0f} runs an innings ({20 * p['all']['low']:.0f} to {20 * p['all']['high']:.0f}). The same men at the same grounds account for about {20 * p['same risk']['size']:.0f}; everything else nearly cancels out. We can’t find that they took more risk to do it, or that new bowlers slowed them down.",
        early=f"A batter’s first ten balls gave {h['faced']['His first 10 balls']:.0f} of the extra runs, counting every batter in the innings. One man used to score {sum(h['before'][:10]):.1f} off his first ten, and now scores {sum(h['after'][:10]):.1f}.",
        sixes=f"Sixes brought {h['kind']['Sixes']:.0f} more runs an innings and fours {h['kind']['Fours']:.0f} more. Runs between the wickets fell by {n(h['kind']['Run'], 0)}.",
        impact=f"IPL scoring jumped {n(i['jump'])} runs an over more than other leagues’ from 2023, when a twelfth man was allowed. Leagues have jumped by as much as {n(i['high'] - i['jump'])} with no change of rule, so we can’t pin it on the rule.",
        ideas=f"We followed {len(r['ideas'])} habits. {word('spread')} spread, {word('went away')} {'is' if word('went away') == 1 else 'are'} fading and {word('no clear change')} show no clear change. {'None died out.' if not word('died out') else str(word('died out')) + ' died out.'}",
        big=f"We can’t put a date on it. Our forecast of first-innings totals was closer than both simple guesses, but not surely enough to pass. Since {three[0][0]} there has been {'one' if sum(t[4] for t in three) == 1 else sum(t[4] for t in three)} total of 300 in {sum(t[1] for t in three):,} full first innings between full members and in the leagues. The average is {mean:.0f}. If totals stay as spread out as they are now, it would have to reach about {r['need']['300']} for 300 to come once in 20 innings, and {r['need']['250']} for 250.",
        trust=f"We forecast {len(f)} measures and {len(good)} passed: sixes in each part of the innings, and runs in the middle overs. Overall scoring, totals and wickets didn’t, so we show their past and stop there.",
        price=f"{w['price']:.0f}", men=len(r['ahead']['all']))


def selection_words(c, r, m, e, y):
    """What The Selection Room says in words, from its own files (check.json, rating.json, men.json) and data/even/ (suspects.json, ipl.json), and the line under each competition's chance."""
    a, t, ipl, sma = c['LEAGUES'], c['T20I'], r['comps']['IPL'], r['comps']['SMA']
    g, h, b, n = m['comps']['IPL']['gaps'], m['comps']['SMA']['gaps'], a['by']['IPL'], lambda x: f'{x:.1f}'
    assert a['odds'] and a['change'] and not t['odds'] and not t['change'] and b['loss'] > .6931 and b['slope'][1] < 0 and g['toss'] > g['men'] / 2          # the words below say so
    v = e['level']['IPL']
    assert y['bold'] < .5
    pts = lambda x: f"{n(x)} point{'' if n(x) == '1.0' else 's'}"
    day = datetime.date.fromisoformat(r['upto'])
    return dict(
        lead=f"Most names hardly matter: of the {g['men']} places in our best IPL sides, {g['toss']} are toss-ups with the next man.",
        toss=f"We found the best side for each of the ten IPL clubs. Of its {g['men']} men, {g['toss']} can’t be told apart from the man who’d replace them. The middle gap is worth {pts(g['middle'])} of chance and the biggest {n(g['most'])}. In the Syed Mushtaq Ali Trophy, where squads are thinner, {h['toss']} of {h['men']} are toss-ups and the biggest gap is {n(h['most'])}.",
        changes=f"Real changes are small too. Since 2021, when an IPL side changed two men or more, its chance moved by {pts(ipl['changes']['typical'])} as a rule, and by more than {n(ipl['changes']['big'])} only once in 20 times.",
        odds=f"On {a['matches']:,} matches from 2021 to 2026 in 11 leagues, using only what was known before, our odds were closer than those of a rating from past results alone. On the {a['with_ledger']:,} where <a href=\"../ledger/\">The Ledger</a> had odds, they were closer than those too: The Ledger doesn’t know who’s playing. The winner was the side we favoured {100 * a['right']:.0f}% of the time.",
        moves=f"In {a['changes']['matches']:,} of those matches a side changed two men or more. When the new men raised our chance, results got better, by {a['changes']['slope'][0]:.2f} for every 1 we said. The range is {a['changes']['slope'][1]:.2f} to {a['changes']['slope'][2]:.2f}, so it’s only just clear of 0, which would mean no effect.",
        ipl=f"On its {b['n']} matches our odds did a little worse than calling every one 50–50. Our best explanation is that the clubs are so level. We think the better one wins about {100 * v['better_side_wins'][0]:.0f}% of IPL matches ({100 * v['better_side_wins'][1]:.0f} to {100 * v['better_side_wins'][2]:.0f}%). Our odds look too bold for clubs that close. For 2027 we’ve made them less than half as bold and <a href=\"../ledger/#ipl-2027\">frozen them in The Ledger</a>, so they differ a little from the ones above. One season won’t show whether they’re any good.",
        t20i=f"In {t['matches']} T20Is between full members the odds beat past results, but not clearly The Ledger’s, and the changes test missed. So there are no countries to pick here.",
        upto=f"{day.day} {day:%B %Y}"), dict(
        IPL="Don’t lean on it: IPL clubs are so level that these odds have done no better than 50–50 since 2021, and they’re probably too bold.",
        SMA=f"In this trophy the odds have clearly beaten past results. Whether changes help is only shown over all 11 leagues.")


def captain_words(d, c):
    """What The Captain's Call says in words, from its own files (calls.json, check.json)."""
    n = lambda x: f'{abs(x):.1f}'.replace('.0', '') if abs(x) >= 10 else f'{abs(x):.1f}'
    third, caution, y = c['right']['third'], c['caution']['third'], c['years']
    late, early, (net, lo, hi) = caution['late'][0], caution['early'][0], caution['net']
    f, k, t = c['follow'], c['captains'], c['toss']
    signed = lambda x: ('−' if x < 0 else '') + n(x)
    rows = [dict(zip(d['keys'], r)) for r in d['rows']]
    cost = [r['early'] + r['late'] for r in rows if r['like'] >= d['least']]
    return dict(
        close=f"On the odds, {100 * sum(x < 2 for x in cost) / len(cost):.0f}% gave up less than 2 points, where a win is worth 100.",
        n=len(d['rows']), ahead=d['ahead'], phantom=c['first_run']['phantoms'],
        caution=f"On the {third['n']} declarations from {y[0]} to {y[1]} that we could price, waiting too long cost {n(late)} points on average and closing too soon {n(early)}. "
                f"The difference is too small to call: {signed(net)}, with a range of {signed(lo)} to {signed(hi)}. A small mistake about the time left would tip it either way.",
        differ=f"We compared the odd and even declarations of the {k['captains']} captains with at least six each. How much a man gave up in one half said next to nothing about the other. So there’s no table of captains here.",
        follow=f"The leading side could have asked for it {f['n']} times from {y[0]} to {y[1]} with a lead of 200 or more, and did {f['asked']} times. Batting again looked worth {n(f['gap'][0])} points more. But that gap could be anything from "
               f"{n(f['gap'][1])} points in favour of batting again to {n(f['gap'][2])} in favour of the follow-on.",
        toss=f"In {t['n']} Tests since 2009, captains who chose what had worked on that country’s grounds did no better than those who went against it: a gap of {n(t['gain'][0])} points, give or take about {round((t['gain'][2] - t['gain'][1]) / 2)}.",
        right=f"The rule was written before we looked. On declarations from {y[0]} to {y[1]}, each read from earlier years only, the odds gave the declaring side {third['said'][0]:.0f}% wins, {third['said'][1]:.0f}% draws and {third['said'][2]:.0f}% defeats. "
              f"What happened was {third['was'][0]:.0f}%, {third['was'][1]:.0f}% and {third['was'][2]:.0f}%. That passes, but {third['n']} Tests can’t rule out a miss of several points.",
        second=f"The verdicts didn’t change." if c['first_run']['same'] else 'Some verdicts changed; both runs are in check.json.')


# ---------- what the numbers say ----------
def day(iso, full=True):
    d = datetime.date.fromisoformat(iso)
    month = 'January February March April May June July August September October November December'.split()[d.month - 1]
    return f'{d.day} {month} {d.year}' if full else f'{month} {d.year}'


def wilson(k, n, z=1.645):
    """The nine-in-ten range for a share counted as k of n."""
    p, w = k / n, z * z / n
    mid, half = (p + w / 2) / (1 + w), z * math.sqrt(p * (1 - p) / n + w / (4 * n)) / (1 + w)
    return mid - half, mid + half


def results():
    """The strongest results, each with its number, its range and the page it comes from."""
    pc = lambda v: f'{100 * v:.0f}%'
    # Root and Tendulkar
    world = next(r for r in read('careers/records')['records'] if r[:2] == ['test', 'World'])
    name, odds, now = world[6][0]
    end = next(m for m in read('careers/test')['men'] if m[0] == name)[6][-1]
    near = lambda v: f'{round(v, -2):,}'
    bold = next(r[4] for r in read('careers/tests/records')['test']['records']['rows'] if r[:2] == [2010, 'all'])
    out = [dict(page='careers', q=f'Will {name.split()[-1]} pass {world[2].split()[-1]}?', big=pc(odds), what=f'chance that {name} passes {world[3]:,} Test runs',
                range=f'Likely finish {near(end[2])}. Four times in five it’s {near(end[0])} to {near(end[4])}.', line=f'He has {now:,}. Be wary: in 2010 the same model gave somebody {pc(bold)}, and nobody has done it.')]
    # Match Winners
    w = read('wins/players'); c = {k: i for i, k in enumerate(w['cols'])}
    men = sorted(((sum(f[c['bat']] + f[c['bowl']] for f in p[3].values()), sum(f[c['half']] ** 2 for f in p[3].values()) ** .5, p[1]) for p in w['players']), reverse=True)
    (a, h, who), (a2, h2, next_man) = men[:2]
    out.append(dict(page='wins', q='Who won the most matches for his side?', big=f'{a:.0f} wins', what=f'that {who}’s sides owe to having him and not a stand-in',
                    range=f'Nine times in ten it’s {a - h:.0f} to {a + h:.0f}.', line=f'Tests, ODIs and T20Is together. {next_man} is next with {a2:.0f}' + (', too close to be sure of the order.' if a - a2 < math.hypot(h, h2) else '.')))
    # Greatest Sides
    s = read('sides/odi'); t, top = max(s['peak'].items(), key=lambda x: x[1]['v'])
    chance = lambda v: 1 / (1 + math.exp(-s['c'] * v))
    out.append(dict(page='sides', q='Which ODI side was the greatest?', big=t, what=f'in {day(top["d"], False)}: it would beat an average top-eight side of its day {pc(chance(top["v"]))} of the time',
                    range=f'Nine times in ten it’s {pc(chance(top["v"] - 1.645 * top["e"]))} to {pc(chance(top["v"] + 1.645 * top["e"]))}.', line='Each side is measured against its own time, so eras can’t be played against each other.'))
    # The Rain Rule
    r = max((m for m in read('rain/rain')['matches'] if m['kind'] != 'stopped'), key=lambda m: abs(m['chance'] - m['before']))
    out.append(dict(page='rain', q='How unfair can a rain target be?', big=f'{r["target"]}, not {r["ours"]}', what=f'was the target set for {r["second"]} against {r["first"]} on {day(r["date"])}',
                    range=f'Their chance went from {pc(r["before"])} to {pc(r["chance"])} while nobody was playing.', line='A target that kept the chase as likely as it was is the second number. It’s one model’s reckoning, so read it as “about”.'))
    # The Long Game
    g = read('long-game/index'); check = read('long-game/check')['final']; fell, rose = g['fell']
    lo, hi = wilson(rose, fell)
    m = next(x for x in g['tests'] if x[0] == g['back'][0][0])
    out.append(dict(page='long-game', q='How often is a lost Test won?', big=f'1 in {round(fell / rose)}', what=f'sides whose chance fell to 5% or lower came back to win: {rose} of {fell} since {check["years"][0] if "years" in check else 2017}',
                    range=f'That’s {pc(rose / fell)}. Luck alone could make it anything from {pc(lo)} to {pc(hi)}.', line=f'The least likely of all: {m[5].split(" won")[0]} at {m[4]} in {m[1][:4]}.'))
    # The Stat Machine
    k = read('stat-machine/page')['total']
    out.append(dict(page='stat-machine', q='How many cricket stats mean something?', big=f'{k["confirmed"]} of {k["tried"]:,}', what='made-up stats were left once each had to repeat itself and tell us more than the ones before it',
                    range=f'It’s a count, so it has no range. Of {k["coins"]["n"]:,} fakes made by tossing coins, {k["coins"]["t3"] or "none"} got as far.', line='Most of the others didn’t repeat, and many that did were strike rate or average again.'))
    return out


def home_week():
    """This week, from the newest issue of The Monday Paper: its lead and the next three headlines."""
    d = read('paper/' + read('paper/index')['issues'][0]['id'])
    rows = ''.join(f'<li><small>{esc(s["label"])}</small> {esc(s["head"])}{" <small>odds worked out afterwards</small>" if s.get("after") else ""}</li>' for s in d['stories'][:4])
    return (f'  <section class="week" aria-labelledby="h-week">\n  <h2 class="home-h" id="h-week">This week</h2>\n  <a class="card week-card" href="paper/">\n    <p class="week-top"><b>The Monday Paper</b> {esc(d["title"])}</p>\n'
            f'    <ul>{rows}</ul>\n    <span class="result-go">Read the paper</span>\n  </a>\n  </section>')


def home_results():
    return '\n'.join(f'    <a class="card result" href="{r["page"]}/">\n      <h2>{esc(r["q"])}</h2>\n      <p class="result-big"><b>{esc(r["big"])}</b> {esc(r["what"])}</p>\n      <p class="result-range">{esc(r["range"])}</p>\n      <p>{esc(r["line"])}</p>\n'
                     f'      <span class="result-go">{esc(PAGES[r["page"]][1])}</span>\n    </a>' for r in results())


def tried(repo):
    """What we tried that didn't work, from data/tried.json: first the ideas that failed whole, then the parts missing from pages that passed."""
    d, out = read('tried'), []
    slug = lambda h: re.sub(r'[^\w\- ]', '', h.lower()).replace(' ', '-')          # as GitHub names a heading's link
    for key, title in (('ideas', 'Ideas with no page'), ('parts', 'Parts left off a page')):
        rows = ''.join(f'      <tr><th scope="row"><a href="https://github.com/{repo}#{slug(r["readme"])}">{esc(r["name"])}</a></th><td>{esc(r["asked"])}</td><td>{esc(r["found"])}</td></tr>\n' for r in d[key])
        out.append(f'  <h3 class="n-tried">{title}</h3>\n  <div class="n-table-wrap"><table class="n-table is-wordy">\n    <thead><tr><th scope="col">What</th><th scope="col">The question</th><th scope="col">What happened</th></tr></thead>\n    <tbody>\n{rows}    </tbody>\n  </table></div>')
    return '\n'.join(out)


def home_groups(games):
    """The groups of cards. `games` is the block for the daily games and the famous last balls, which goes inside Games."""
    out = []
    for g, (title, about) in GROUPS.items():
        cards = [(f'{k}/', *p[1:6]) for k, p in PAGES.items() if p[0] == g and p[4]]
        if g == 'Games':
            cards.insert(2, ('draft/#auction', 'The Auction Room', 'Could you win the auction?', 'Raise your paddle against seven rivals, then play the season with whoever you bought.', 'assets/pics/auction.webp', ''))
        out.append(f'  <section class="group" id="{g.lower()}" aria-labelledby="h-{g.lower()}">\n  <h2 class="home-h" id="h-{g.lower()}">{esc(title)}</h2>\n  <p class="home-about">{esc(about)}</p>\n' + (games if g == 'Games' else '') + '  <div class="cards group-cards">\n' + ''.join(
            f'    <a class="card card-row" href="{href}">\n      <img src="{pic}" width="960" height="540" alt="{esc(alt)}" loading="lazy">\n      <span class="card-text"><small>{esc(name)}</small> <b>{esc(q)}</b> <span>{esc(line)}</span></span>\n    </a>\n' for href, name, q, line, pic, alt in cards) + '  </div>\n  </section>\n')
    return '\n'.join(out)
