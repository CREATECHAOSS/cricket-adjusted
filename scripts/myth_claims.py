"""Myth Lab: what is on trial, how each thing is measured, and the rule that turns a number into a verdict.

This file was committed before any result was looked at (see the git history). Anything changed later is listed in CHANGES at
the bottom, with the reason, and is shown on the page.

HOW A TRIAL WORKS
  Every match is put in one of two parts by a hash of its id: `look` and `confirm`. The look part was used to check that the code
  does what this file says. The verdict comes from the confirm part alone, which was run once.
  A trial is one claim in one format. `say` is the belief. An estimate above zero always means the belief points the right way.

EXPECTED
  Models are fitted inside each part on its own (every_ball.expected: a ball is priced by a model that never saw its match).
    full  who is batting and bowling, the over, wickets down, balls faced, innings, year, competition
    who   who is batting and bowling, year, competition (for claims about the over or the innings)
    sit   who is batting and bowling, the over, wickets down, innings, year, competition (for claims about how set a batter is)
    any   who is batting, the over, wickets down, balls faced, innings, year, competition (for claims about kinds of bowler)
  For match results: win 1, draw or tie half, loss 0, less what the sides' earlier results (Elo) and home advantage say.
  `value` is runs less the price of the wickets: runs - xr - c * (wickets - p), with c the runs a wicket costs in that format.

COMPARISONS
  Expected runs and wickets are scaled by how the day has gone: the innings so far, and the other innings of the match. Only balls before
  the one in question count, so a bad pitch does not look like pressure, and nothing leaks back from how the innings ended. (Whole innings
  or places compared with each other are left unscaled: there the day is the point.) All intervals treat a match as one piece.
  scripts/test_myths.py runs the ball-by-ball trials on made-up matches where nothing is going on, and they find nothing.

VERDICTS (on the confirm part; `tiny` is the smallest effect worth having, fixed here in advance)
  1. A trial is `clear` when it survives a Benjamini-Hochberg correction at 5% across every trial, and the look part agrees on the sign.
  2. true              clear, belief's way, at least `tiny`
     true but tiny     clear, belief's way, smaller than `tiny`
     backwards         clear, the other way, at least `tiny`
     false             not clear the belief's way, and the 95% range rules out an effect of `tiny` or more in its favour
     can't tell        everything else. Shown with the effect we would have missed: 2.8 standard errors (80% power)
  3. A claim that a rough test had already looked at (`seen`) can only be settled by fresh matches: scorecards from before the
     ball-by-ball years, or internationals involving associate sides, which no other page here uses. With none, it stays "can't tell".

SIZE
  Every estimate is also turned into runs a match and points of win chance a match (100 points = a certain win), using how often the
  situation comes up and how many matches are decided by a run. The costliest false beliefs are the ones that come out backwards and
  that sides act on (`act`), ranked by win chance given away a match.
"""

SECTIONS = {
    'toss': 'The toss and the ground', 'ball': 'With the ball', 'bat': 'With the bat', 'momentum': 'Momentum',
    'people': 'Some players are different', 'pairs': 'In pairs', 'plan': 'Plans and selection', 'who': 'Teams and big games',
}
T, O, W = 'TEST', 'ODI', 'T20'
TINY = {'wkt': 5, 'r100': 3, 'win': 2, 'avg': 5, 'repeat': 10, 'pts': 5, 'pair': 5}      # wkt: % more likely to be out. r100: runs per 100 balls.
CLAIMS = []                                                                 # win, pts: points. avg: %. repeat: % of a gap that comes back. pair: % the top tenth gain


def claim(id, section, say, test, how, unit, tiny=None, seen=None, act=None, **par):
    """par: the exact thresholds for each format on trial. test: the function in scripts/myths.py that does it."""
    CLAIMS.append(dict(id=id, section=section, say=say, test=test, how=how, unit=unit, tiny=tiny or TINY[unit], seen=seen or {}, act=act,
                       par={dict(T=T, O=O, W=W)[k]: v for k, v in par.items()}))


# ------------------------------------------------------------------------------------------------------------ the toss and the ground
claim('toss', 'toss', 'Win the toss, win the match', 'side', 'Results of the side that won the toss, against what the two sides’ strength says. The toss is a coin, so this is as clean as tests get.',
      'win', T=dict(a='toss'), O=dict(a='toss'), W=dict(a='toss'))
claim('bat-first', 'toss', 'Win the toss and bat', 'toss_choice', 'Captains who won the toss and batted, against captains who won it and bowled: results beyond the sides’ strength.',
      'win', T=dict(right='bat'), O=dict(right='bat'), act='bat first after winning the toss')
claim('bowl-first', 'toss', 'Win the toss and chase', 'toss_choice', 'Captains who won the toss and bowled, against captains who won it and batted: results beyond the sides’ strength.',
      'win', W=dict(right='field'), act='bowl first after winning the toss')
claim('final-bat', 'toss', 'In a final, put runs on the board', 'side', 'How sides batting first do in knockout games, less how they do in the other games.',
      'win', tiny=3, O=dict(a='first', only='ko', less='not ko'), W=dict(a='first', only='ko', less='not ko'), act='bat first in knockouts')
claim('bowl-england', 'toss', 'In England, win the toss and have a bowl', 'toss_choice', 'Tests in England only: captains who won the toss and bowled, against those who won it and batted.',
      'win', tiny=3, T=dict(right='field', country='England'), act='bowl first in England')
claim('toss-asia', 'toss', 'In Asia the toss decides the Test', 'side', 'The toss winner’s edge in Tests in India, Pakistan, Sri Lanka, Bangladesh and the UAE, less the edge elsewhere.',
      'win', tiny=3, T=dict(a='toss', only='asia', less='not asia'))
claim('first-morning', 'toss', 'The first morning belongs to the bowlers', 'balls', 'Wickets in the first 15 overs of the match, against the first 15 overs of the second innings.',
      'wkt', T=dict(on='over < 15 and inn == 0', off='over < 15 and inn == 1', model='who', plain=True))
claim('bat-last', 'toss', 'Batting last is the hardest job in Test cricket', 'balls', 'Wickets per ball in the fourth innings against the first, given who is batting and bowling.',
      'wkt', T=dict(on='inn == 3', off='inn == 0', model='who', plain=True))
claim('chase-200', 'toss', 'Anything over 200 is a nightmare in the fourth innings', 'chase_range', 'Sides set 200 to 249 to win a Test: how far below an even game they finish, given their strength.',
      'win', tiny=5, T=dict(lo=200, hi=249))
claim('rain', 'toss', 'Rain helps the side batting second', 'side', 'Sides batting second in matches settled by Duckworth-Lewis, less sides batting second in the rest.',
      'win', tiny=3, O=dict(a='second', only='dls', less='not dls'), W=dict(a='second', only='dls', less='not dls'))
claim('home', 'toss', 'There’s no place like home', 'side', 'Results of the home side beyond the two sides’ strength.', 'win', T=dict(a='home'), O=dict(a='home'), W=dict(a='home'))
claim('home-shrinks', 'toss', 'Home advantage is dying out', 'home_trend', 'How many points of win chance the home side’s edge has lost per ten years since 1980 (T20: since 2005).',
      'win', tiny=1, T=dict(since=1980), O=dict(since=1980), W=dict(since=2005))
claim('undercooked', 'toss', 'Touring sides are undercooked for the first match', 'side', 'The home side’s edge in the first match of a series, less its edge in the later ones.',
      'win', T=dict(a='home', only='first_match', less='later_match'), O=dict(a='home', only='first_match', less='later_match'))
claim('home-umpires', 'toss', 'Home umpires look after the home side', 'lbw_umpires', 'How much more often visitors were out lbw than home batters (per dismissal) before 1992, when both umpires were local, against 2002 to 2019, when neither was.',
      'wkt', T=dict(local=(1877, 1991), neutral=(2002, 2019)))
claim('spin-asia', 'toss', 'Spinners win matches in Asia', 'pace_spin', 'How much cheaper a spinner’s wicket is than a seamer’s in Asia, against the average ball in the same situation.',
      'avg', T=dict(better='Spin', where='asia'), O=dict(better='Spin', where='asia'), W=dict(better='Spin', where='asia'))
claim('seam-england', 'toss', 'Seamers win matches in England', 'pace_spin', 'How much cheaper a seamer’s wicket is than a spinner’s in England, against the average ball in the same situation.',
      'avg', T=dict(better='Pace', where='England'), O=dict(better='Pace', where='England'), W=dict(better='Pace', where='England'))
claim('spin-late', 'toss', 'Spinners come into their own late in a Test', 'four', 'Spinners’ wickets in the third and fourth innings against the first two, less the same change for seamers.',
      'wkt', T=dict(a='spin', b='inn >= 2', model='full'))

# ------------------------------------------------------------------------------------------------------------------- with the ball
claim('new-ball', 'ball', 'The new ball is when you take wickets', 'balls', 'Wickets with the new ball (first 10 overs; T20: first 3) against the middle of the innings, given who is batting and bowling.',
      'wkt', T=dict(on='over < 10', off='20 <= over < 80', model='who'), O=dict(on='over < 10', off='15 <= over < 40', model='who'),
      W=dict(on='over < 3', off='6 <= over < 15', model='who'))
claim('second-new-ball', 'ball', 'Take the second new ball the moment it’s due', 'balls', 'Wickets in overs 81 to 90 of an innings, against overs 66 to 80, given who is batting and bowling.',
      'wkt', T=dict(on='80 <= over < 90', off='65 <= over < 80', model='who'), act='take the second new ball at once')
claim('old-ball', 'ball', 'Cash in when the ball is old', 'balls', 'Value to the batting side in overs 41 to 80, against overs 16 to 40.',
      'r100', T=dict(on='40 <= over < 80', off='15 <= over < 40', model='who', what='value'))
claim('short-spells', 'ball', 'Five overs, then give the quick a rest', 'spell', 'What a seamer’s sixth and later overs in a spell cost, against overs two to five of the same spell.',
      'r100', T=dict(tired=6, style='Pace'), act='rest a quick after five overs')
claim('change', 'ball', 'A bowling change brings a wicket', 'change', 'Wickets in the first over of a bowler’s new spell, against the later overs of his spells that day. Opening spells are left out.',
      'wkt', T=dict(), O=dict(), W=dict())
claim('part-timer', 'ball', 'If a stand won’t break, throw it to the part-timer', 'part_timer', 'With a stand past 100 balls (60 in ODIs), the runs and wickets of bowlers who usually bowl little, against the regulars in the same innings.',
      'r100', T=dict(stand=100, usual=48), O=dict(stand=60, usual=24), act='bowl part-timers to break a stand')
claim('pairs', 'ball', 'Bowlers hunt in pairs', 'pairs', 'A bowler’s wickets when a top-third bowler has the other end, against when a bottom-third one has.', 'wkt', T=dict(), O=dict())
claim('maiden', 'ball', 'A maiden buys a wicket at the other end', 'maiden', 'Wickets in the over after a wicketless maiden (T20: an over for three or fewer), against the over after any other wicketless over.',
      'wkt', T=dict(most=0), O=dict(most=0), W=dict(most=3))
claim('dots', 'ball', 'Dot balls build pressure, and pressure brings wickets', 'dots', 'Wickets in the six balls after six dots in a row (T20: four), against the rest of the innings.',
      'wkt', T=dict(run=6), O=dict(run=6), W=dict(run=4), seen={T: '', O: 'associates'})
claim('hot-bowler', 'ball', 'He’s just struck: keep him on', 'hot_bowler', 'A bowler’s wickets in the 12 balls after he takes one, against the rest of his day.',
      'wkt', T=dict(n=12), O=dict(n=12), W=dict(n=12), seen={O: 'associates', W: 'associates'}, act='keep a bowler on because he has just struck')
claim('hat-trick', 'ball', 'The hat-trick ball is special', 'hat_trick', 'Wickets on a hat-trick ball, against every other first ball a batter faces.', 'wkt', tiny=15, T=dict(), O=dict(), W=dict())
claim('six-then-out', 'ball', 'Hit him for six and he’ll get you next ball', 'after_six', 'Wickets on the next ball the same batter faces from the same bowler after a six, against the rest of that batter’s innings.',
      'wkt', T=dict(), O=dict(), W=dict())
claim('bad-first-over', 'ball', 'One bad over: take him off', 'bad_over', 'Runs a ball for the rest of the day off bowlers whose first over went for 12 or more (ODI: 9), against those whose first cost five or fewer.',
      'r100', O=dict(bad=9, good=5), W=dict(bad=12, good=5), act='take a bowler off after one bad over')
claim('best-at-death', 'ball', 'Keep your best bowler for the death', 'best_death', 'How much more a top-quarter bowler saves over a below-average one at the death than in the powerplay.',
      'r100', O=dict(pp=10, death=40), W=dict(pp=6, death=16), act='hold the best bowler back')
claim('nineteenth', 'ball', 'The 19th over matters more than the 20th', 'nineteenth', 'Sides defending 12 to 36 off the last two overs: those who gave the 19th to the best bowler with overs left, against those who held him back.',
      'win', tiny=3, W=dict(lo=12, hi=36), act='bowl the best man in the 19th')
claim('spin-new-ball', 'ball', 'Don’t bowl spin in the powerplay', 'balls', 'What spin costs in the powerplay beyond what those bowlers and batters lead you to expect, against pace in the same overs.',
      'r100', O=dict(on='over < 10 and spin', off='over < 10 and pace', model='full', what='value'),
      W=dict(on='over < 6 and spin', off='over < 6 and pace', model='full', what='value'), act='keep spinners out of the powerplay')
claim('spin-death', 'ball', 'Never bowl spin at the death', 'balls', 'What spin costs in the last four overs (ODI: ten) beyond what those bowlers and batters lead you to expect, against pace in the same overs.',
      'r100', O=dict(on='over >= 40 and spin', off='over >= 40 and pace', model='full', what='value'),
      W=dict(on='over >= 16 and spin', off='over >= 16 and pace', model='full', what='value'), act='keep spinners away from the death')
claim('wrist-spin', 'ball', 'Wrist spin wins the middle overs', 'balls', 'What wrist spinners save against finger spinners in the same innings (white ball: the middle overs only).',
      'r100', T=dict(on='wrist', off='finger', model='any', what='saved'), O=dict(on='10 <= over < 40 and wrist', off='10 <= over < 40 and finger', model='any', what='saved'),
      W=dict(on='6 <= over < 16 and wrist', off='6 <= over < 16 and finger', model='any', what='saved'))
claim('turn-away', 'ball', 'Always turn it away from the bat', 'balls', 'What a spinner saves when his stock ball leaves the bat, against when it comes in, beyond what that bowler and batter lead you to expect.',
      'r100', **{k: dict(on='away', off='into', model='full', what='saved') for k in 'TOW'}, act='pick the bowler by which hand the batter uses')
claim('left-arm-quick', 'ball', 'Left-arm quicks trouble right-handers', 'four', 'What left-arm seamers save against right-handers rather than left-handers, less the same gap for right-arm seamers.',
      'r100', **{k: dict(a='left_pace', b='right_hand', model='full', what='saved', among='pace') for k in 'TOW'})
claim('reviews', 'ball', 'Bowlers review with the heart, batters with the head', 'reviews', 'How often a batter’s review gets the decision overturned, less how often the fielding side’s does.', 'pts', T=dict(), O=dict(), W=dict())
claim('free-hit', 'ball', 'A free hit is a gift', 'free_hit', 'Runs off the bat from the ball after a no-ball, beyond expected (T20 and ODIs since October 2007; every kind of no-ball since July 2015).', 'r100', O=dict(), W=dict())

# -------------------------------------------------------------------------------------------------------------------- with the bat
claim('get-him-early', 'bat', 'Get him early: a batter is weakest before he’s in', 'balls', 'Wickets in a batter’s first 10 balls, against balls 31 on (T20: 21 on), given who he is and who is bowling.',
      'wkt', T=dict(on='bf < 10', off='bf >= 30', model='sit'), O=dict(on='bf < 10', off='bf >= 30', model='sit'), W=dict(on='bf < 10', off='bf >= 20', model='sit'))
claim('first-ball', 'bat', 'The first ball is the most dangerous', 'balls', 'Wickets on a batter’s first ball, against his next nine.', 'wkt', **{k: dict(on='bf == 0', off='1 <= bf < 10', model='sit') for k in 'TOW'})
claim('nineties', 'bat', 'The nervous nineties', 'balls', 'Wickets between 90 and 99, against 75 to 89 and 105 to 119. Tests and ODIs: only scorecards from before the ball-by-ball years count.',
      'wkt', T=dict(score=(90, 99)), O=dict(score=(90, 99)), W=dict(on='90 <= score < 100', off='75 <= score < 90 or 105 <= score < 120', model='full'), seen={T: 'scorecards', O: 'scorecards'})
claim('crawl-to-fifty', 'bat', 'Batters crawl to a fifty', 'balls', 'Runs a ball from 44 to 49, against 34 to 43 and 52 to 60 in the same innings (lower is the belief’s way).',
      'r100', **{k: dict(on='44 <= score < 50', off='34 <= score < 44 or 52 <= score < 61', model='full', what='slower') for k in 'TOW'})
claim('after-hundred', 'bat', 'He gets his hundred and throws it away', 'balls', 'Wickets from 100 to 109, against 75 to 89.', 'wkt', **{k: dict(on='100 <= score < 110', off='75 <= score < 90', model='full') for k in 'TO'})
claim('after-fifty', 'bat', 'Fifty up, and the mind wanders', 'balls', 'Wickets from 50 to 57, against 36 to 47.', 'wkt', **{k: dict(on='50 <= score < 58', off='36 <= score < 48', model='full') for k in 'TOW'})
claim('nelson', 'bat', 'Nelson: 111 is unlucky', 'balls', 'Wickets with the total on 111, 222, 333 or 444, against totals within 15 runs either side.', 'wkt',
      **{k: dict(on='nelson == 0', off='nelson != 0 and abs(nelson) <= 15', model='full') for k in 'TOW'})
claim('eighty-seven', 'bat', 'Eighty-seven is the devil’s number for Australians', 'eighty_seven', 'Australian batters out on 87, against the scores from 80 to 94 around it, on every scorecard since 1877 (ODIs: 1971).', 'wkt', tiny=15, T=dict(), O=dict())
claim('catch-up', 'bat', 'Take your time, you can catch up later', 'catch_up', 'Batters who lasted 30 balls (ODI: 60): how much faster the slowest third of starters scored after ball 15 (30) than the quickest third did, beyond expected.',
      'r100', O=dict(start=30, last=60), W=dict(start=15, last=30), act='let the top order start slowly')
claim('stuck-on-nought', 'bat', 'Get off the mark or you’ll get out', 'balls', 'Wickets for batters still on nought after 10 balls, against batters who have scored, between balls 11 and 25.',
      'wkt', T=dict(on='score == 0 and 10 <= bf < 25', off='score > 0 and 10 <= bf < 25', model='full'), O=dict(on='score == 0 and 10 <= bf < 25', off='score > 0 and 10 <= bf < 25', model='full'))
claim('starve', 'bat', 'Starve him of the strike and he’ll give it away', 'balls', 'Wickets on a batter’s first ball back after 8 or more at the other end, against after one to three.', 'wkt',
      **{k: dict(on='wait >= 8 and bf > 0', off='1 <= wait <= 3 and bf > 0', model='full') for k in 'TOW'})
claim('set-at-end', 'bat', 'You need a set batter at the end', 'balls', 'Value of balls faced by a set batter (20 balls; ODI: 40) at the death, against one new to the crease (8 or fewer), given who they are.',
      'r100', O=dict(on='over >= 40 and bf >= 40', off='over >= 40 and bf < 8', model='sit', what='value'), W=dict(on='over >= 16 and bf >= 20', off='over >= 16 and bf < 8', model='sit', what='value'),
      act='hold a set batter back for the last overs')
claim('set-wicket', 'bat', 'A set batter’s wicket is worth two', 'set_wicket', 'Runs the side adds after losing a set top-six batter, against losing a new one at the same over, score and wickets down (lower is the belief’s way).',
      'runs', tiny={T: 10, O: 5, W: 3}, T=dict(set=60, new=10), O=dict(set=40, new=10), W=dict(set=20, new=6))
claim('left-right', 'bat', 'A left and a right together put bowlers off', 'balls', 'Value to the batting side with one left-hander and one right-hander in, against two of the same hand.', 'r100',
      **{k: dict(on='mixed', off='same_hand', model='full', what='value') for k in 'TOW'}, act='send in a left-hander to keep the mix')
claim('opening', 'bat', 'Opening is the hardest job', 'balls', 'Wickets in the first 20 balls of batters who came in during the first five overs, against those who came in during overs 21 to 60 (ODI: 11 to 35).',
      'wkt', T=dict(on='bf < 20 and came_in < 5', off='bf < 20 and 20 <= came_in < 60', model='who'), O=dict(on='bf < 20 and came_in < 5', off='bf < 20 and 10 <= came_in < 35', model='who'))
claim('best-at-top', 'bat', 'Your best batter should face the most balls', 'best_top', 'Side’s total beyond its strength when a top-tenth batter comes in at 1 to 3, against the same batter coming in at 4 to 6.',
      'runs', tiny={O: 5, W: 3}, O=dict(), W=dict(), act='hide the best batter in the middle order')
claim('pinch-hitter', 'bat', 'Send in a pinch-hitter', 'promoted', 'Runs the side adds after a usual number 7 or lower comes in at the fall of the first four wickets, against a regular batter in the same spot.',
      'runs', tiny={O: 5, W: 3}, O=dict(usual=7, first=4), W=dict(usual=7, first=4), act='send a hitter up the order')
claim('nightwatchman', 'bat', 'Send in the nightwatchman', 'promoted', 'Runs the side adds after a usual number 8 or lower comes in at the fall of the first four wickets, against a regular batter in the same spot.',
      'runs', tiny=10, T=dict(usual=8, first=4), act='send in a nightwatchman')
claim('farm', 'bat', 'Farm the strike with the tail in', 'farm', 'When a proper batter is in with a tail-ender: runs the stand adds after its first 12 balls when he took more than half of them, against when he didn’t.',
      'runs', tiny={T: 3, O: 3}, T=dict(), O=dict(), act='turn down singles to protect the tail')
claim('captaincy', 'bat', 'The captaincy ruined his batting', 'captaincy', 'Batting average as captain against the same player’s other matches in the three years either side, measured against the matches he played in (lower is the belief’s way).', 'avg', T=dict(), O=dict())
claim('debut', 'bat', 'Debut nerves', 'debut', 'Batting average on debut against the same players’ next nine matches, for players who got that far (lower is the belief’s way).', 'avg', T=dict(), O=dict())
claim('second-season', 'bat', 'Second-season syndrome', 'second_year', 'Batting average in a player’s second calendar year against his first and third (lower is the belief’s way).', 'avg', T=dict(least=6), O=dict(least=8), W=dict(least=8))
claim('thirty-five', 'bat', 'At 35 the eyes go', 'old', 'Batting average from 35 on against the same player from 28 to 32 (lower is the belief’s way). Those who faded fastest were dropped first, so this flatters age.', 'avg', T=dict(), O=dict())
claim('form', 'bat', 'Pick the man in form', 'form', 'Next innings of batters whose last five were in the best fifth for them, against the worst fifth, each measured against his other innings.',
      'runs', tiny={T: 3, O: 3, W: 2}, T=dict(role='bat'), O=dict(role='bat'), W=dict(role='bat'), act='pick on the last five innings')
claim('bowling-form', 'ball', 'A bowler in form keeps taking wickets', 'form', 'Next match of bowlers whose last five were in the best fifth for them, against the worst fifth, each measured against his other matches. Runs saved a match.',
      'runs', tiny={T: 3, O: 3, W: 2}, T=dict(role='bowl'), O=dict(role='bowl'), W=dict(role='bowl'), act='pick on the last five matches')
claim('duck-first', 'bat', 'A duck in the first innings plays on the mind', 'after_duck', 'Second-innings average after a first-innings duck, against the same player’s other second innings (lower is the belief’s way).', 'avg', T=dict())
claim('tired-openers', 'bat', 'Keep them in the field and the openers will go', 'tired', 'Wickets in the first 10 overs of an innings after 120 or more overs in the field, against after 80 or fewer.', 'wkt', T=dict(long=120, short=80))
claim('allrounder-load', 'bat', 'Bowl him into the ground and he can’t bat', 'load', 'Batting of top-seven players who had just bowled 20 or more overs, against the same players after fewer than 10. Runs per 100 balls faced, wickets priced in.', 'r100', T=dict(heavy=120, light=60))

# ---------------------------------------------------------------------------------------------------------------------- momentum
claim('one-brings-two', 'momentum', 'One brings two', 'after_wicket', 'Wickets in the 12 balls after a wicket, against the rest of the balls, given who is batting and bowling. The new batter’s nerves count as part of it.',
      'wkt', T=dict(who='both', model='sit', n=12), O=dict(who='both', model='sit', n=12), W=dict(who='both', model='sit', n=12))
claim('partner-follows', 'momentum', 'Lose your partner and you’re next', 'after_wicket', 'Wickets of a set batter (30 balls; T20: 15) in the 12 balls after his partner goes, against the rest of his innings.',
      'wkt', T=dict(who='set', set=30, model='full', n=12), O=dict(who='set', set=30, model='full', n=12), W=dict(who='set', set=15, model='full', n=12), seen={T: '', O: 'associates', W: 'associates'})
claim('big-stand', 'momentum', 'Break a big stand and two go', 'big_stand', 'Runs added for the next wicket after a stand of 100 or more, against after a stand of 20 to 60 for the same wicket, set against the rest of the innings (lower is the belief’s way).', 'avg', T=dict(), O=dict())
claim('run-out', 'momentum', 'A run-out hurts twice', 'run_out', 'Wickets of the batter left behind in the 12 balls after a run-out, against after any other wicket.', 'wkt', tiny=10, T=dict(n=12), O=dict(n=12), W=dict(n=12))
claim('last-wicket', 'momentum', 'A last-wicket stand breaks the openers’ hearts', 'last_wicket', 'Wickets in the first 10 overs of an innings after a last-wicket stand of 40 or more, against after one of 10 or fewer.', 'wkt', tiny=10, T=dict(big=40, small=10))
claim('finish-strong', 'momentum', 'Finish strongly and take the momentum into the break', 'finish', 'Two sides make the same total. How much more often does the one that made 20 more of it in the last five overs (ODI: ten) win?',
      'win', O=dict(last=10), W=dict(last=5))
claim('winning-habit', 'momentum', 'Winning is a habit', 'habit', 'How often the winner of one match wins the next one in the series or season, against the same results put in a random order.', 'win', T=dict(), O=dict(), W=dict())
claim('first-test', 'momentum', 'Win the first match, win the series', 'first_match', 'How often the winner of the first match does well in the matches from the third on, less the same for the winner of the second.', 'win', tiny=3, T=dict(), O=dict())
claim('dead-rubber', 'momentum', 'The series is won, so the last one’s lost', 'dead', 'Results of the side that has already won the series, beyond its strength, in the matches left over (lower is the belief’s way).', 'win', tiny=3, T=dict(), O=dict(), W=dict())
claim('thrashing', 'momentum', 'A thrashing leaves scars', 'thrashing', 'Results in the next match of the series after a heavy defeat (an innings or 200 runs; ODI: 100 runs or 8 wickets), against after a narrower one, beyond the sides’ strength (lower is the belief’s way).',
      'win', tiny=3, T=dict(), O=dict())
claim('time-out', 'momentum', 'The time-out breaks the partnership', 'time_out', 'Wickets in the IPL overs when time-outs are taken (7 to 9 and 14 to 16) against the overs around them, less the same gap in leagues and internationals without time-outs there. The data doesn’t say exactly when each one was.',
      'wkt', W=dict())

# ----------------------------------------------------------------------------------------------------------- some players are different
HOW = 'Named on the look half of the matches, tested on the other half: how much of a player’s edge there comes back. '
claim('bunnies', 'people', 'He’s his bunny', 'repeat', HOW + 'The edge is how often one bowler gets one batter out, beyond both men’s records.', 'repeat', **{k: dict(by=['striker_id', 'bowler_id'], what='wkt', least=30) for k in 'TOW'},
      act='pick bowlers on their head-to-head record')
claim('grounds', 'people', 'He owns this ground', 'repeat', HOW + 'The edge is a batter’s value at one ground against his value everywhere.', 'repeat', **{k: dict(by=['striker_id', 'ground'], what='value', least=v) for k, v in dict(T=150, O=80, W=60).items()},
      act='pick on the record at the ground')
claim('chasers', 'people', 'Some men are born to chase', 'repeat', HOW + 'The edge is a batter’s value when chasing less his value batting first.', 'repeat', O=dict(by=['striker_id'], gap='inn == 1', what='value', least=300), W=dict(by=['striker_id'], gap='inn == 1', what='value', least=150))
claim('big-match', 'people', 'He’s a big-match player', 'repeat', HOW + 'The edge is a batter’s value in knockout games (Tests: the last match of a series still alive) less his value in the rest.', 'repeat',
      T=dict(by=['striker_id'], gap='big', what='value', least=150), O=dict(by=['striker_id'], gap='big', what='value', least=60), W=dict(by=['striker_id'], gap='big', what='value', least=40), act='pick for the big occasion')
claim('flat-track', 'people', 'He’s a flat-track bully', 'repeat', HOW + 'The edge is a batter’s value against below-average bowlers less his value against above-average ones.', 'repeat', **{k: dict(by=['striker_id'], gap='weak_bowler', what='value', least=v) for k, v in dict(T=300, O=300, W=150).items()})
claim('spin-players', 'people', 'He can’t play spin', 'repeat', HOW + 'The edge is a batter’s value against spin less his value against pace.', 'repeat', **{k: dict(by=['striker_id'], gap='spin', among='spin or pace', what='value', least=v) for k, v in dict(T=300, O=300, W=150).items()},
      act='bowl spin at batters who struggle with it')
claim('finishers', 'people', 'Finishers are a breed apart', 'repeat', HOW + 'The edge is a batter’s value at the death less his value before it.', 'repeat', O=dict(by=['striker_id'], gap='over >= 40', what='value', least=80), W=dict(by=['striker_id'], gap='over >= 16', what='value', least=80), act='pay for a finisher')
claim('death-bowlers', 'people', 'Death bowling is a separate skill', 'repeat', HOW + 'The edge is what a bowler saves at the death less what he saves before it.', 'repeat', O=dict(by=['bowler_id'], gap='over >= 40', what='saved', least=100), W=dict(by=['bowler_id'], gap='over >= 16', what='saved', least=80), act='pay for a death bowler')
claim('fourth-innings-men', 'people', 'Some men are made for the fourth innings', 'repeat', HOW + 'The edge is a batter’s value in the fourth innings less his value in the first three.', 'repeat', T=dict(by=['striker_id'], gap='inn == 3', what='value', least=150))
claim('slow-starters', 'people', 'Some batters are always vulnerable early', 'repeat', HOW + 'The edge is how often a batter is out in his first 20 balls (T20: 10), beyond what his later balls lead you to expect.', 'repeat',
      T=dict(by=['striker_id'], gap='bf < 20', what='wkt', least=200), O=dict(by=['striker_id'], gap='bf < 20', what='wkt', least=200), W=dict(by=['striker_id'], gap='bf < 10', what='wkt', least=150))
claim('lucky-captains', 'people', 'Some captains are lucky with the toss', 'lucky', HOW + 'The edge is how often a captain wins the toss.', 'repeat', T=dict(least=10), O=dict(least=15))

# ------------------------------------------------------------------------------------------------------------- plans and selection
claim('double-at-30', 'plan', 'Double your score at 30 overs', 'double', 'The final total as a share of twice the score after 30 overs, for sides batting first who had lost three or fewer. The belief is that it comes out at 100%.', 'avg', O=dict(over=30, most=3))
claim('wickets-in-hand', 'plan', 'Wickets in hand beat runs on the board', 'in_hand', 'Sides batting first, after 30 overs (T20: 10): how much an extra wicket in hand helps them win compared with an extra dose of runs, both in typical-sized steps.',
      'win', O=dict(over=30), W=dict(over=10), act='go slowly to save wickets')
claim('powerplay', 'plan', 'Win the powerplay, win the match', 'phases', 'How often the side that has the better powerplay wins, less how often the side with the better last five overs (ODI: ten) does. Innings cut short at the end are priced per ball.',
      'win', O=dict(pp=10, death=40), W=dict(pp=6, death=15))
claim('early-wickets', 'plan', 'You can’t win without early wickets', 'early', 'What a wicket in the powerplay adds to the bowling side’s chance of winning, less what one in the middle overs adds. First innings only.', 'win', O=dict(pp=10, mid=40), W=dict(pp=6, mid=16))
claim('strike-rotation', 'plan', 'Rotating the strike beats hitting boundaries', 'rotation', 'How often the side with the smaller share of dot balls wins, less how often the side with the bigger share of boundaries does.', 'win', O=dict(), W=dict(), act='coach singles over boundaries')
claim('follow-on', 'plan', 'Never enforce the follow-on', 'follow_on', 'Sides leading by enough to enforce the follow-on: results of those who batted again, against those who enforced it, at the same lead and strength.', 'win', tiny=3, T=dict(lead=200), act='bat again instead of enforcing')
claim('declare', 'plan', 'Never declare until you can’t lose', 'declare', 'Third-innings declarations: how the result changes with 10 more overs of batting (and the runs they bring), given the overs left.', 'win', tiny=1, T=dict(overs=10), act='bat on before declaring')
claim('fifth-bowler', 'plan', 'Play five bowlers', 'bowlers', 'Results beyond strength of sides picking five or more men who regularly bowl a full share (white ball: six or more), against sides with fewer.', 'win', T=dict(need=5, share=60), O=dict(need=6, share=30), W=dict(need=6, share=12), act='leave out the extra bowler')
claim('bowlers-win', 'plan', 'Batters win you matches, bowlers win you trophies', 'bat_bowl', 'How much a typical-sized edge in the eleven’s bowling records is worth, less the same for batting records.', 'win', **{k: dict() for k in 'TOW'})
claim('strike-rate', 'plan', 'In white-ball cricket, strike rate beats average', 'sr_avg', 'How much a typical-sized edge in the eleven’s scoring speed is worth, less the same for how rarely they get out.', 'win', O=dict(), W=dict())
claim('experience', 'plan', 'You can’t buy experience', 'experience', 'What a typical-sized edge in earlier caps is worth once the two sides’ results are allowed for.', 'win', **{k: dict() for k in 'TOW'}, act='pick the older hand')
claim('same-team', 'plan', 'Never change a winning team', 'same_team', 'After a win: results beyond strength of sides that kept the same eleven, against those that changed two or more.', 'win', **{k: dict() for k in 'TOW'}, act='keep a winning side together')
claim('quick-turnaround', 'plan', 'Quicks can’t play back-to-back Tests', 'rest', 'What seamers cost with four or fewer days since their last match ended, against eight to thirty days (ODI: two or fewer since the last, against five to thirty).', 'r100', T=dict(short=4, long=8), O=dict(short=2, long=5), act='rest quicks between back-to-back matches')
claim('bowling-captain', 'plan', 'Bowlers make bad captains: they don’t bowl themselves enough', 'bowling_captain', 'A bowler’s share of the overs as captain, against his share in the three years either side when he wasn’t (lower is the belief’s way).', 'avg', T=dict(), O=dict())
claim('new-captain', 'plan', 'A new captain lifts a side', 'new_captain', 'Results beyond strength in a captain’s first five matches, less his next ten.', 'win', tiny=3, T=dict(), O=dict())

# --------------------------------------------------------------------------------------------------------------- teams and big games
claim('chokers', 'who', 'South Africa choke', 'side', 'South Africa’s results beyond strength in knockout games, less their results in the rest (lower is the belief’s way).', 'win', tiny=5, O=dict(a='South Africa', only='ko', less='not ko', flip=True), W=dict(a='South Africa', only='ko', less='not ko', flip=True, comp='T20I'))
claim('unpredictable', 'who', 'Pakistan are the most unpredictable side', 'unpredictable', 'How far Pakistan’s results land from what their strength says, less the same for the other leading sides. Points of surprise a match.', 'pts', tiny=2, T=dict(), O=dict(), W=dict(comp='T20I'))
claim('knockouts-level', 'who', 'Form goes out of the window in a knockout', 'favourites', 'How often the stronger side wins in the group games less how often in knockouts, given the size of the gap.', 'win', tiny=3, O=dict(), W=dict())
claim('lottery', 'who', 'T20 is a lottery', 'lottery', 'How much less often the stronger side wins in T20 internationals than in ODIs, over the same pairs of sides and years.', 'win', W=dict())
claim('sena', 'who', 'Asian batters can’t bat in Australia, England, New Zealand or South Africa', 'sena', 'What Asian sides’ top sevens lose there compared with other visiting sides’ top sevens, beyond what their records say (Tests: per 100 balls, wickets priced in).', 'r100', T=dict(), O=dict())

# ------------------------------------------------------------------------------------------------------------------------- in pairs
# Added on 28 December 2026. Their charge sheet, with the measures and thresholds, is scripts/pairs.py, committed before any of their results.
APART = 'What a pair did beyond both men’s records, in one match and again in another, after taking off what each man shows with other partners. '
claim('chemistry', 'pairs', 'Some pairs just click', 'pairs', APART + 'Runs, with wickets priced in. The size is what one pair in ten would gain.', 'pair', **{k: {} for k in 'TOW'}, act='keep a pair together')
claim('tandem', 'pairs', 'Those two are twice the bowlers in tandem', 'pairs', APART + 'Runs saved, with wickets priced in, by two men bowling at opposite ends. The size is what one pair in ten would gain.', 'pair', **{k: {} for k in 'TOW'}, act='bowl two men together')
claim('good-runner', 'pairs', 'A good runner makes his partner better', 'pairs', 'Ones, twos and threes a batter runs beyond his record with one man at the other end, and what different batters run with the same man in other matches. The size is what one partner in ten gives.', 'pair', **{k: {} for k in 'TOW'})
claim('practice', 'pairs', 'They know each other’s game', 'pairs', 'The same batter, in the same year, at the same stage of the innings: with a partner he had already shared 300 balls with, against one he had shared under 50 with.', 'r100', tiny=dict(TEST=1, ODI=1.6, T20=2.5), **{k: {} for k in 'TOW'}, act='keep a pair together')
claim('opposites', 'pairs', 'You want one to attack and one to drop anchor', 'pairs', 'A quick scorer with a slow one, against two of a kind, each man’s own pace allowed for.', 'r100', tiny=dict(TEST=1, ODI=1.6, T20=2.5), **{k: {} for k in 'TOW'}, act='pair a hitter with an anchor')
claim('mixture', 'pairs', 'Pace at one end, spin at the other', 'pairs', 'What a pace bowler and a spinner save when they bowl together, against two of a kind, each man’s record allowed for.', 'r100', tiny=dict(TEST=1, ODI=1.6, T20=2.5), **{k: {} for k in 'TOW'}, act='mix pace and spin')

# ----------------------------------------------------------------------------------------------------- what can't be tested here, and why
UNTESTABLE = [
    ('Catches win matches', 'A dropped catch is not recorded, only the ones that stick. A side with more catches simply bowled the other out.'),
    ('He was never the same after being dropped', 'Same again: nobody wrote down the drops.'),
    ('It swings under cloud', 'No weather, no movement and no ball speed in the data.'),
    ('Pace wins: 150 clicks beats 135', 'Ball speed isn’t recorded.'),
    ('The yorker is the best ball at the death', 'Neither length nor line is recorded, so a yorker looks like a half-volley.'),
    ('A bouncer first up unsettles a new batter', 'Length isn’t recorded.'),
    ('Dew makes chasing easier at night', 'The files don’t say which games were at night, or how wet the grass was. The toss trial shows the sum of everything that helps a chaser.'),
    ('Reverse swing wins Tests on dry grounds', 'Movement isn’t recorded.'),
    ('Batters fall just before lunch and just after tea', 'The time of day and the breaks aren’t recorded, only the overs.'),
    ('A big crowd lifts the home side', 'Attendance isn’t recorded.'),
    ('Sledging works', 'Nor is what was said.'),
    ('Attacking fields take wickets', 'Where the fielders stood isn’t recorded.'),
    ('A great keeper is worth 20 runs', 'Byes are recorded, but misses, half-chances and who kept wicket are not.'),
    ('Go round the wicket to left-handers', 'The side of the wicket isn’t recorded.'),
]

# ----------------------------------------------------------------------------------------- anything changed after the first commit, and why
CHANGES = [
    'Before any result: every expected chance is recalibrated. The shared ball model put wickets 5% too high in Tests and ODIs on matches it had not seen, and 15% too high for batters past 80 balls.',
    'Before any result: claims about how set a batter is now allow for the over and the wickets down as well as the players. A practice run on associate matches showed late-innings hitting being mistaken for carelessness.',
    'Before any result: “starve him of the strike” counts a wait of 8 balls, not 12. Waits of 12 come up about once a match, too rarely to test.',
    'Before any result: the 19th-over trial compares the best bowler with overs left, not the better of the last two used. When a chase ends in the 19th over nobody knows who would have bowled the 20th.',
    'After the look part, before the confirm part: balls are no longer compared inside the same innings. An innings, or a batter’s stay, stops at the wicket, so what happened decides what gets compared. On the look part that alone made the second new ball look worth 69% more wickets (21% without the flaw) and a set batter twice as likely to follow his partner. Each ball is now set against the day as it stood before it.',
    'After the confirm part: two trials still compared inside a match, the flaw above, and both had come out true. “A set batter’s wicket is worth two” (15 runs in ODIs) counted the set batter’s own stand as runs added after the earlier wicket. “You can catch up later” (T20) judged a slow starter against a match average his own slow start had pulled down. Their drawings didn’t match their headlines, and on made-up matches with nothing going on the first still found an effect. Both were put right and run again. The other trials of this kind passed the same check.',
    'After the confirm part: “South Africa choke” first came out true in T20s, on three knockout matches, all lost. Three results that agree look like no luck at all, which made the range far too narrow. Groups of under 30 matches now borrow the spread of the rest if it is wider. No other trial has a group that small.',
    '28 December 2026: six sayings about pairs were added. Their tests and thresholds were written down and saved to the public record before any of their results, like the rest, and all the trials were then judged together again.',
    '28 December 2026, after the confirm part: “They know each other’s game” first set old pairs against both men’s records, and came out backwards in T20s. Its drawing showed nothing of the kind. Pairs stay together because they did well, which flatters the records they were judged by. It now compares one man’s stands with old and new partners in the same year, and nothing is left of it.',
]

if __name__ == '__main__':
    print(len(CLAIMS), 'claims,', sum(len(c['par']) for c in CLAIMS), 'trials')
    assert len({c['id'] for c in CLAIMS}) == len(CLAIMS)
