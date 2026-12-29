"""The front door: every page in one list, with the one question it answers, and the doors of the menu they are behind. build.py makes the menu, the tabs, the
search box and the home page from it, so a new page is a row in PAGES, a place in DOORS and its words in TOPICS, and the results at the top of the home page are read from the data files each time the site is built."""
import datetime, hashlib, html, json, math, re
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
    'pairs': ('Players', 'The Pairs', 'Who batted best together?', 'Pick any two men and see every stand they shared, the best pair for each wicket, and the great rescues.',
              'data/home/pairs.svg', 'The biggest Test stand for each wicket as bars, from the first wicket to the tenth', 'pairs'),
    'unlucky': ('Players', 'The Unluckiest Cricketers', 'Who was the right man in the wrong team?', 'Men who gave most and won least, the luckiest, and the best who were never world champions.',
                'data/home/unlucky.svg', 'Every Test regular as a dot, by what he gave and how often he won, with the three unluckiest named', 'unlucky'),
    'your-age': ('Players', 'At Your Age', 'What had they done at your age?', 'Type your birthday and see who had finished, who hadn’t started, and how much time you still have.',
                 'data/home/your-age.svg', 'How many cricketers had started and how many had finished at each age, from 14 to 53', 'your_age'),
    'long-game': ('Matches', 'The Long Game', 'When did that Test turn?', 'The odds after every over of a Test, the greatest escapes, and odds for any position.',
                  'data/home/long-game.svg', 'The odds through Headingley 2019: Australia nearly certain to win, until the last hour', 'long_game'),
    'arms-race': ('Next', 'The Arms Race', 'How fast is T20 changing?', 'Every season of twelve competitions, what made them faster, who came early, and the next three years.',
                  'data/home/arms-race.svg', 'Sixes in the middle overs climbing season by season in every T20 competition, the IPL’s highest', 'arms'),
    'captains-call': ('Matches', 'The Captain’s Call', 'Declare now, or bat on?', 'Every third-innings declaration since 2001 and what it was worth. Make the call yourself first.',
                      'data/home/captains-call.svg', 'Dots for every declaration by overs left and lead, climbing together; a few were costly', 'captains'),
    'greatest-matches': ('Matches', 'The Greatest Matches', 'Which match had the most drama?', 'Both sides’ chances after every ball of 9,000 matches, and the ball that decided each.',
                         'data/home/greatest-matches.svg', 'The chances through the 2019 World Cup final, swinging to the last ball and ending level', 'greatest_matches'),
    'watch': ('Matches', 'The Second Screen', 'Who is ahead in the match you’re watching?', 'Type in the score, then tap each ball. See who is ahead, what could swing it, and the old match it looks like.',
              'data/home/watch.svg', 'Runs ahead or behind through the 2024 World Cup final chase: South Africa climb well clear, then fall away at the end', 'watch'),
    'echoes': ('Matches', 'Echoes', 'When has this happened before?', 'Type any T20 or ODI score, and see the 50 real matches that looked most like it and how they ended.',
               'data/home/echoes.svg', 'Fifty chases from the same score, over by over: the few that were won stand out among the many that weren’t', 'echoes'),
    'rain': ('Matches', 'The Rain Rule', 'What is a fair target when it rains?', 'A calculator that keeps the chase as likely as it was, and the real targets that were most unfair.',
             'data/home/rain.svg', 'Curves for the share of a T20 innings left, by overs left and wickets down', 'all'),
    'grounds': ('Matches', 'The Ground Report', 'How does this ground really play?', 'Every ground with the players taken out: which are quick, which are slow, and how they’ve changed.',
                'data/home/grounds.svg', 'What an ordinary T20 side makes batting first at nine grounds, with a range on each', 'grounds'),
    'myths': ('Matches', 'Myth Lab', 'Is what the commentators say true?', '115 old sayings put on trial. Guess first, then see the verdict.',
              'data/home/myths.svg', 'A wall of tiles, one for each trial, coloured by its verdict', 'myths'),
    'stat-machine': ('Matches', 'The Stat Machine', 'Which cricket stats mean anything?', 'A program made up 50,000 and tried them all. Most were luck.',
                     'data/home/stat-machine.svg', 'Twenty thousand specks, one for each batting stat tried; a few hundred are lit, and none in the bands about getting out', 'stat_machine'),
    'leagues': ('Players', 'T20 Leagues', 'How strong is each T20 league?', 'The IPL and ten others on one scale, with the best players in each.',
                'data/home/leagues.svg', 'Eleven T20 leagues ranked by strength, with the IPL first', 'leagues'),
    'rivalry': ('Players', 'The Rivalry Engine', 'Could Bradman have handled Warne?', 'Any batter against any bowler, from any era, with a range. And are bunnies real?',
                'data/home/rivalry.svg', 'Two men’s names facing each other over a bar with a range, and two bars: before, 2.6 times as often as expected, and after, just as expected', 'rivalry'),
    'unfinished': ('Matches', 'Unfinished Business', 'Who would have won the drawn Tests?', 'Every drawn Test since 1877, played on until somebody wins.',
                   'data/home/unfinished.svg', 'All the drawn Tests, a dot each by decade: a third were as good as won', 'unfinished'),
    'turning': ('Matches', 'The Turning Points', 'Which ball changed cricket most?', 'The balls that moved a title most. Give any of them another ending and see who wins instead.',
                'data/home/turning.svg', 'England’s chance of the 2019 World Cup, ball by ball through the last over of the final', 'turning'),
    'against-all-odds': ('History', 'Against All Odds', 'What’s the least likely thing anyone has done?', 'The least likely innings, spells and matches, and any player’s own most unlikely day.',
                         'data/home/against-all-odds.svg', 'A thousand dots, and one of them lit: a 1 in 1,000 day', 'odds'),
    'away': ('Players', 'Away From Home', 'How will he do on his next tour?', 'Pick a player and a country and see what to expect. And where is it hardest to go?',
             'data/home/away.svg', 'Ten countries as bars from the hardest for a visiting Test batter to the easiest: South Africa and Australia lit', 'away'),
    'reach': ('Next', 'Within Reach', 'Who’s about to reach what?', 'The round numbers, places and records that men now playing are closest to, new every week.',
              'data/home/reach.svg', 'Five batters’ career runs as bars, each almost touching the line of his next thousand', 'reach'),
    'race': ('Next', 'The Race', 'Who got there first?', 'Pick up to six men and watch their careers climb side by side. And see who led the world on any day since 1877.',
             'data/home/race.svg', 'Every leading batter’s Test runs climbing by date, with the line of the man in front lit', 'race'),
    'belt': ('History', 'The Belt', 'Who holds cricket’s belt?', 'Like boxing: beat the holder and it’s yours. Follow it through every Test, ODI and T20I since 1877.',
             'data/home/belt.svg', 'A strip of time for each format, cut at every change of hands, with the longest reign lit: South Africa’s 25 years', 'belt'),
    'fortress': ('History', 'The Fortress', 'Where does nobody win?', '', None, '', 'fortress'),
    'sides': ('History', 'Greatest Sides', 'Which side was the greatest?', 'Every ODI and T20 league side, rated against its own time. Set any two against each other.',
              'data/home/sides.svg', 'Three lines from 1975 to now: West Indies far above their rivals in the 1980s, then Australia, then India', 'sides'),
    'today': ('History', 'On This Day', 'What happened in cricket on your birthday?', 'The best that cricket has from every date of the year, back to 1877.',
              'data/home/today.svg', 'A year as a wall of small squares, one for each date, brighter where there is more to tell', 'today'),
    'records': ('History', 'The Record Book', 'Which records are freaks, and which fall next?', 'Cricket’s history replayed 2,000 times, and the chance each great record falls.',
                'data/home/records.svg', 'The highest Test score since 1877, a staircase from 165 up to 400', 'records'),
    'lost-years': ('History', 'The Lost Years', 'What did the war cost Bradman?', 'The Test runs wars, shut-outs, bans and long absences took, filled in with a range.',
                   'data/home/lost-years.svg', 'Bradman’s Test runs as they were, and a fan of where they might have gone without the war', 'lost_years'),
    '150': ('History', 'One Hundred and Fifty', 'How has Test cricket changed in 150 years?', 'One scroll through every decade since 1877: what changed most, and one match, one man and one number.',
            'data/home/150.svg', 'Of every 100 wickets, how many were bowled: a line falling decade by decade', 'one_fifty'),
    'museum': ('History', 'The Long Room', 'What do 150 years of Tests look like?', 'Walk through a 3D museum with a room for each era.', 'assets/pics/museum.webp', '', 'tests'),
    'galaxy': ('History', 'The Galaxy', 'Where does he stand among them all?', 'Every Test player is a star, placed by batting, bowling and time.', 'assets/pics/galaxy.webp', '', 'tests'),
    'globe': ('Matches', 'Test Grounds', 'Where are Test runs hard to get?', 'Every men’s Test ground since 1877, on a globe.', 'assets/pics/globe.webp', '', 'tests'),
    'skyline': ('History', 'Skyline', 'What did that IPL match look like?', 'Any full match since 2008 as a city at night, one building for every ball.', 'assets/pics/skyline.webp', '', 'IPL'),
    'beat': ('Next', 'Beat the Model', 'Can you beat our forecasts?', 'Call real matches, past and coming, and find out how good your hunches are.',
             'data/home/beat.svg', 'A slider set at 70%, between a side’s name and a question mark', 'beat'),
    'last-over': ('Games', 'The Last Over', 'Six balls left. Can you finish it?', 'Bat or bowl the end of a real IPL chase.', 'assets/pics/last-over.webp', '', 'IPL'),
    'draft': ('Games', 'The Draft', 'Can you build a better side?', 'Pick from the world’s T20 players, then play the match, a season or a whole career.', 'assets/pics/draft.webp', '', 'leagues'),
    'selection': ('Players', 'The Selection Room', 'Who would you pick?', 'Name an IPL or Syed Mushtaq Ali side, and see how much each man really moves its chance.',
                  'data/home/selection.svg', 'What each man in ten IPL sides adds over the next man: most dots sit close to nothing', 'selection'),
    'mystery': ('Games', 'Mystery Cricketer', 'Who is today’s cricketer?', '', None, '', 'tests'),
    'higher': ('Games', 'Higher or Lower', 'Which is higher?', '', None, '', 'higher'),
    'grid': ('Games', 'The Grid', 'Nine squares, nine guesses. Who fits?', '', None, '', 'grid'),
    'name-match': ('Games', 'Name That Match', 'Can you name the match from its line?', '', None, '', 'name_match'),
    'degrees': ('Games', 'Six Degrees of Bradman', 'Who played with who played with Bradman?', '', None, '', 'degrees'),
    'eternal': ('Games', 'The Eternal Cup', 'Who wins a World Cup of every era?', 'The 32 greatest one-day sides in one knockout. Follow a side or predict every match, then play it.',
                'data/home/eternal.svg', 'A knockout of 32 sides narrowing to one winner', 'eternal'),
    'timeless': ('Games', 'The Timeless Test', 'Could the Invincibles beat Viv’s West Indies?', 'Any two Test elevens since 1877, played until somebody wins.', 'assets/pics/timeless.webp', '', 'tests'),
    'replay': ('Games', 'Change One Ball', 'What if that ball had gone for six?', 'Open any IPL match, change one ball, and see how the rest might have gone.', 'assets/pics/replay.webp', '', 'IPL'),
}
# The menu's doors: (group, name, the question under it, its pages in order). A page is behind one door; pages that share one are joined by a row of tabs at the
# top of each (their second word here). A new page goes behind a door that is there already if it answers the same kind of question: docs/front-door.md has the rule.
DOORS = [
    ('Players', 'The Player File', 'What do we know about any man?', (('player', 'Player File'), ('your-age', 'At your age'),)),
    ('Players', 'Ask Cricket', 'Got a question about cricket?', (('ask', 'Ask Cricket'),)),
    ('Players', 'Player ratings', 'Who is the best, era for era?', (('tests', 'Tests'), ('white-ball', 'IPL, T20Is and ODIs'), ('leagues', 'T20 leagues'))),
    ('Players', 'Match Winners', 'Who won the most matches for his side?', (('wins', 'Match Winners'), ('greatest', 'Your way'), ('unlucky', 'The unluckiest'))),
    ('Players', 'How he plays', 'Who does he play like, and what would he do elsewhere?', (('twins', 'Cricket Twins'), ('one-cricket', 'In other formats'), ('getting-in', 'Getting in'), ('away', 'Away from home'))),
    ('Players', 'Rivals and pairs', 'Could Bradman have handled Warne? Who batted best together?', (('rivalry', 'The Rivalry Engine'), ('pairs', 'The Pairs'))),
    ('Players', 'Picking the side', 'Did they pick the right men? Would you?', (('selectors', 'The Selectors'), ('selection', 'Pick a side'))),
    ('Next', 'The Monday Paper', 'What happened in cricket this week?', (('paper', 'The Monday Paper'),)),
    ('Next', 'Careers', 'Will Root pass Tendulkar? Who will last?', (('careers', 'Career Forecasts'), ('reach', 'Within Reach'), ('race', 'The Race'), ('scout', 'Newcomers'))),
    ('Next', 'Who will win?', 'The 2027 World Cup and the Test Championship', (('world-cup', 'World Cup 2027'), ('wtc', 'Test Championship'))),
    ('Next', 'The Arms Race', 'How fast is T20 changing?', (('arms-race', 'The Arms Race'),)),
    ('Next', 'Our forecasts, marked', 'Are they any good? Can you beat them?', (('ledger', 'The Ledger'), ('beat', 'Beat the Model'))),
    ('Matches', 'Great matches', 'Which had the most drama, and what turned them?', (('greatest-matches', 'Greatest Matches'), ('long-game', 'Tests, over by over'), ('turning', 'Turning points'), ('echoes', 'Echoes'))),
    ('Matches', 'While you watch', 'Who’s ahead? Should they declare? What if it rains?', (('watch', 'The Second Screen'), ('captains-call', 'Declarations'), ('unfinished', 'Drawn Tests'), ('rain', 'Rain targets'))),
    ('Matches', 'Grounds', 'How does this ground really play?', (('grounds', 'The Ground Report'), ('globe', 'Test grounds, in 3D'))),
    ('Matches', 'Myths and luck', 'Is what the commentators say true?', (('myths', 'Myth Lab'), ('collapse', 'Collapses'), ('stat-machine', 'The Stat Machine'))),
    ('History', 'Greatest Sides', 'Which side was the greatest?', (('sides', 'Greatest Sides'), ('belt', 'The Belt'), ('fortress', 'The Fortress'))),
    ('History', 'Records and dates', 'Which records are freaks? What happened on your birthday?', (('records', 'The Record Book'), ('today', 'On This Day'), ('150', '150 years of Tests'), ('against-all-odds', 'Against All Odds'))),
    ('History', 'The Lost Years', 'What did the war cost Bradman?', (('lost-years', 'The Lost Years'),)),
    ('History', 'Walk through it in 3D', 'A museum, a sky of players and a city of runs', (('museum', 'The Long Room'), ('galaxy', 'The Galaxy'), ('skyline', 'Skyline'))),
    ('Games', 'New every day', 'Five quick puzzles, new at midnight', (('grid', 'The Grid'), ('name-match', 'Name That Match'), ('mystery', 'Mystery Cricketer'), ('higher', 'Higher or Lower'), ('degrees', 'Six Degrees'))),
    ('Games', 'IPL matches, replayed', 'Six balls left. Can you finish it?', (('last-over', 'The Last Over'), ('replay', 'Change One Ball'))),
    ('Games', 'The Draft', 'Can you build a better side?', (('draft', 'The Draft'),)),
    ('Games', 'The Timeless Test', 'Could the Invincibles beat Viv’s West Indies?', (('timeless', 'The Timeless Test'), ('eternal', 'The Eternal Cup'))),
]
DOOR = {k: d for d in DOORS for k, _ in d[3]}
# what a reader might type for a page in the search box, beside its name and its question
TOPICS = {
    'name-match': 'name that match, guess the match, famous matches, daily puzzle, quiz, clues, win chance line, worm',
    'grid': 'the grid, cricket grid, immaculate grid, nine squares, daily puzzle, trivia, quiz, played for both, rows and columns',
    'away': 'away from home, tour, tours, touring, overseas, abroad, away average, in australia, in england, in india, home and away',
    'reach': 'within reach, milestones, milestone, closing in, next record, upcoming records, nearly there, 100th test, career landmarks',
    'race': 'race, compare careers, most runs, most wickets, most hundreds, leading run scorer, leading wicket taker, world record holder, who led, overtook',
    'fortress': 'fortress, streaks, winning streak, unbeaten run, winning run, in a row, consecutive wins, gabba, karachi, home record, away record, hardest place to win, ground records',
    'belt': 'belt, title, champions, holders, unofficial champions, boxing, reigns, crown, number one side',
    'eternal': 'eternal cup, world cup of all time, knockout, bracket, all-time world cup, great sides, game, games',
    'pairs': 'pairs, pair, partnership, partnerships, stand, stands, opening pair, partners, batted together, biggest partnership, rescue, rescues, tenth wicket, last wicket',
    'unlucky': 'unlucky, unluckiest, luckiest, luck, right man wrong team, best never to win a world cup, best performances in defeat, losing side',
    'your-age': 'age, birthday, date of birth, how old, youngest, oldest, my age, born',
    'greatest': 'greatest ever, goat, best cricketer, best ever, sliders, peak or career',
    'player': 'player file, compare players, profile', 'ask': 'ask, question, stats, statistics', 'tests': 'test ratings, test averages, best test batters, best test bowlers, era, true talent, batsman, rankings, player rankings, player ratings', 'white-ball': 'ipl ratings, ipl, t20 internationals, odis, white ball, runs added, true talent, rankings, salary, salaries, prices',
    'leagues': 'leagues, bbl, big bash, psl, cpl, sa20, blast, league strength', 'wins': 'match winners, wins, most valuable, all-rounders, allrounder, all rounder', 'twins': 'twins, similar players, plays like, style',
    'one-cricket': 'one cricket, translate, other formats', 'getting-in': 'getting in, set batters, new batters, start of an innings', 'rivalry': 'rivalry, bunnies, bunny, head to head, match-ups, batter against bowler, matchup, matchups',
    'selectors': 'selectors, selection, dropped, left out, squads', 'selection': 'selection room, pick a side, best eleven, best xi, playing xi, impact player', 'paper': 'monday paper, news, this week, latest, newspaper', 'careers': 'career forecasts, retirement, how many more runs, root, tendulkar record',
    'scout': 'scout, newcomers, young players, debut, prospects', 'world-cup': 'world cup, world cup 2027, 2027', 'wtc': 'test championship, wtc, wtc final, world test championship', 'arms-race': 'arms race, sixes, scoring rate, 300, run rates, impact player rule',
    'ledger': 'ledger, forecasts, predictions, accuracy', 'beat': 'beat the model, prediction game, guess the winner', 'greatest-matches': 'greatest matches, best matches, closest matches, comebacks, super overs, 2019 final',
    'watch': 'second screen, live, live score, score, scorer, win chance, who is winning, projected score, run chase, watch along', 'long-game': 'long game, test odds, draws, declarations, escapes, fourth innings, tests over by over, over by over, test match odds, win probability', 'unfinished': 'unfinished business, draws, drawn tests, draw, escapes, last pair, old trafford 2005, cardiff 2009, timeless', 'turning': 'turning points, big moments, finals, misbah, stokes, world cup finals', 'echoes': 'echoes, similar matches, chases, what usually happens, required rate',
    'captains-call': 'captain’s call, declarations, declare, follow-on, toss, captains, draws', 'rain': 'rain, rain rule, duckworth lewis, dls, revised target, weather, rain targets, target', 'grounds': 'grounds, pitches, stadiums, home advantage, venues', 'globe': 'globe, test grounds, map',
    'myths': 'myths, myth lab, sayings, commentators, clichés, toss, momentum', 'collapse': 'collapses, momentum, luck, panic', 'stat-machine': 'stat machine, luck, new stats', 'sides': 'greatest sides, best teams, best sides, great teams, invincibles, west indies 1980s',
    'against-all-odds': 'against all odds, unlikely, least likely, freak days, tail-enders, best bowling figures, laker, agar, all-rounders, one in a million',
    '150': '150 years, anniversary, history of test cricket, decades, 1877, first test, eras, how cricket changed',
    'today': 'on this day, today in cricket, birthday, anniversary, this day, the day i was born', 'records': 'records, record book, highest score, most hundreds, 400, century, centuries, hundreds', 'lost-years': 'lost years, war, bans, isolation, bradman war', 'museum': 'museum, long room, 3d', 'galaxy': 'galaxy, stars, 3d', 'skyline': 'skyline, city, 3d', 'mystery': 'mystery, quiz, daily game, guess the player, game, games, puzzle', 'degrees': 'six degrees, bradman number, teammates, played with, connection, chain, daily game, 6 degrees, games, puzzle', 'higher': 'higher or lower, quiz, daily game, trivia, which is higher, game, games',
    'last-over': 'last over, over of the day, batting game, 3d, games, play', 'replay': 'replay, change one ball, what if, game', 'draft': 'draft, auction, auction room, manager, career mode, game, games, play, fantasy', 'timeless': 'timeless test, simulate, play a test, game, simulator, simulation, games', 'nerds': 'nerds, method, methods, how it works, code, data, tried, failed, umpires, batting order',
}
FACTS = {'nerds': 'all', 'player': 'player', **{k: p[6] for k, p in PAGES.items()}}
esc = html.escape
read = lambda f: packed.loads((ROOT / f'data/{f}.json').read_text(encoding='utf-8'))
_ver = lambda path: hashlib.md5((ROOT / path).read_bytes().replace(b'\r\n', b'\n')).hexdigest()[:8]
now = lambda on: ' aria-current="page"' if on else ''


def search_index():
    """data/page/search.json: every page with what to find it by, and for the men of data/player/index.json, in its order, whether The Rivalry Engine rates him (1 as a batter, 2 as a bowler)."""
    names = {'player': ('The Player File', 'Everything about any man since 1877'), 'nerds': ('For Nerds', 'How it all works, and what we tried that failed'), **{k: p[1:3] for k, p in PAGES.items()}}
    assert set(TOPICS) == set(names)
    rated = {}
    for f in ('TEST', 'ODI', 'T20'):
        for m in read(f'rivalry/{f}')['men']:
            rated[m[1]] = rated.get(m[1], 0) | (1 if m[7] else 0) | (2 if m[8] else 0)
    out = dict(pages=[[k, *names[k], TOPICS[k]] for k in names], rated=''.join(str(rated.get(r[1], 0)) for r in read('player/index')))
    (ROOT / 'data/page/search.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')


def search_box(root, big=False):
    """The one search box: in the bar at the top of a page, or large on the home page. assets/site-search.js; nothing is loaded until it is used."""
    i = 'site-q'
    files = ' '.join(f'data-{k}="{root}{f}?v={_ver(f)}"' for k, f in (('finder', 'assets/find-man.js'), ('men', 'data/player/index.json'), ('pages', 'data/page/search.json')))
    label = '<label for="site-q">Look anything up</label>' if big else '<label for="site-q">Search the site</label>'
    return (f'<form class="{"home-find" if big else "site-find"} find-man" action="{root}ask/" role="search" data-root="{root}" {files}>{label}'
            f'<input id="{i}" name="q" type="search" role="combobox" aria-expanded="false" aria-controls="site-hits" aria-autocomplete="list" placeholder="{"A player, a topic or a question" if big else "Search"}" autocomplete="off" spellcheck="false">'
            f'<ul id="site-hits" role="listbox" aria-label="What we found" hidden></ul></form>')


def menu(which, root='../'):
    """The search box, five short menus of doors and For Nerds, and under them the tabs of the door this page is behind. `which` is the page's folder, or '' for the home page, which has its own larger box."""
    assert which in FACTS or not which, which
    here = DOOR.get(which)
    behind = lambda d: '      <p class="nav-sub">' + ' '.join(f'<a href="{root}{k}/"{now(k == which)}>{esc(n)}</a>' for k, n in d[3]) + '</p>\n' if len(d[3]) > 1 else ''      # so every page is two taps away
    out = [f'<nav class="site-nav" aria-label="Main">\n  <a class="brand" href="{root}">Cricket, adjusted</a>'] + ([f'  {search_box(root)}'] if which else [])
    for g in GROUPS:
        links = ''.join(f'      <a href="{root}{d[3][0][0]}/"{now(d[3][0][0] == which) or (" data-in" if d is here else "")}>{esc(d[1])} <small>{esc(d[2])}</small></a>\n{behind(d)}' for d in DOORS if d[0] == g)
        out.append(f'  <details class="nav-more" name="menu"{" data-on" if here and here[0] == g else ""}>\n    <summary>{g}</summary>\n    <div>\n{links}    </div>\n  </details>')
    out.append(f'  <a class="nav nav-nerds" href="{root}nerds/"{now(which == "nerds")}>For Nerds</a>\n</nav>')
    if here and len(here[3]) > 1:
        out.append(f'<nav class="sisters" aria-label="{esc(here[1])}">' + ''.join(f'<a href="{root}{k}/"{now(k == which)}>{esc(name)}</a>' for k, name in here[3]) + '</nav>')
    return '\n'.join(out) + '\n' + MENU_JS + f'\n<script src="{root}assets/site-search.js?v={_ver("assets/site-search.js")}" defer></script>'


# One menu open at a time; Escape or a click elsewhere shuts it; the up and down keys walk through it.
MENU_JS = ("<script>(function () { var tab = document.querySelector('.sisters [aria-current]'); if (tab) tab.parentNode.scrollLeft = tab.offsetLeft - 60;"
           " var all = document.querySelectorAll('.nav-more'), shut = function (but) { all.forEach(function (m) { if (m !== but) m.open = false; }); };"
           " all.forEach(function (m) { m.addEventListener('toggle', function () { if (m.open) shut(m); });"
           " m.addEventListener('keydown', function (e) { var k = [].slice.call(m.querySelectorAll('summary, a')), i = k.indexOf(document.activeElement);"
           " if (e.key === 'Escape' && m.open) { m.open = false; k[0].focus(); }"
           " if (m.open && (e.key === 'ArrowDown' || e.key === 'ArrowUp')) { e.preventDefault(); k[(i + (e.key === 'ArrowDown' ? 1 : k.length - 1)) % k.length].focus(); } }); });"
           " document.addEventListener('click', function (e) { if (!e.target.closest('.nav-more')) shut(); }); }());</script>")


NEXT = {   # the two pages that answer what a reader is likely to ask next
    'today': ('greatest-matches', 'records'),
    'rivalry': ('ask', 'myths'),
    'beat': ('ledger', 'greatest-matches'),
    'away': ('grounds', 'one-cricket'), 'belt': ('sides', 'wtc'), 'fortress': ('grounds', 'belt'), 'race': ('records', 'careers'), 'reach': ('careers', 'race'), 'eternal': ('sides', 'timeless'), 'paper': ('ledger', 'greatest-matches'), 'watch': ('echoes', 'long-game'), 'echoes': ('watch', 'greatest-matches'),
    '150': ('timeless', 'unfinished'), 'unfinished': ('long-game', 'timeless'), 'turning': ('greatest-matches', 'last-over'), 'greatest': ('wins', 'timeless'), 'your-age': ('today', 'careers'), 'unlucky': ('wins', 'lost-years'), 'pairs': ('collapse', 'myths'),
    'ask': ('wins', 'myths'), 'collapse': ('myths', 'getting-in'), 'arms-race': ('ledger', 'getting-in'), 'wtc': ('ledger', 'long-game'), 'ledger': ('world-cup', 'arms-race'), 'against-all-odds': ('records', 'greatest'), 'records': ('careers', 'sides'), 'scout': ('careers', 'selectors'),
    'wins': ('careers', 'selectors'), 'careers': ('scout', 'wins'), 'tests': ('wins', 'timeless'), 'white-ball': ('getting-in', 'leagues'), 'one-cricket': ('leagues', 'getting-in'),
    'getting-in': ('one-cricket', 'last-over'), 'selectors': ('scout', 'sides'), 'long-game': ('captains-call', 'greatest-matches'), 'greatest-matches': ('last-over', 'myths'), 'rain': ('long-game', 'last-over'), 'captains-call': ('long-game', 'selectors'), 'myths': ('stat-machine', 'long-game'),
    'stat-machine': ('myths', 'wins'), 'leagues': ('one-cricket', 'draft'), 'lost-years': ('careers', 'sides'), 'sides': ('eternal', 'timeless'), 'museum': ('lost-years', 'galaxy'), 'galaxy': ('twins', 'wins'), 'globe': ('grounds', 'tests'), 'grounds': ('globe', 'leagues'), 'world-cup': ('wtc', 'careers'),
    'twins': ('wins', 'galaxy'), 'skyline': ('replay', 'last-over'), 'last-over': ('replay', 'getting-in'), 'draft': ('leagues', 'selection'), 'selection': ('selectors', 'draft'), 'mystery': ('higher', 'grid'), 'grid': ('mystery', 'name-match'), 'name-match': ('greatest-matches', 'grid'), 'degrees': ('grid', 'galaxy'), 'higher': ('mystery', 'myths'), 'timeless': ('eternal', 'sides'), 'replay': ('skyline', 'long-game'), 'player': ('wins', 'twins')}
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
    third, caution, was, y = c['now']['right'], c['now']['caution'], c['caution']['third'], c['years']      # now: the odds as they are since One Clock
    late, early, (net, lo, hi) = caution['late'][0], caution['early'][0], caution['net']
    f, k, t = c['follow'], c['now']['captains'], c['toss']
    signed = lambda x: ('−' if x < 0 else '') + n(x)
    rows = [dict(zip(d['keys'], r)) for r in d['rows']]
    cost = [r['early'] + r['late'] for r in rows if r['like'] >= d['least']]
    return dict(
        close=f"By our odds, {100 * sum(x < 2 for x in cost) / len(cost):.0f}% of captains’ declarations cost next to nothing: less than 2 points, where a win is worth 100.",
        n=len(d['rows']), ahead=d['ahead'], phantom=c['first_run']['phantoms'],
        caution=f"On the {caution['n']} declarations from {y[0]} to {y[1]} that we could price, waiting too long cost {n(late)} points on average and closing too soon {n(early)}. "
                f"That’s {signed(net)} towards too cautious, with a range of {signed(lo)} to {signed(hi)}. But the odds we first tested gave {signed(was['net'][0])}, and a small mistake about the time left would tip it too. So we don’t call it.",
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
    """The home page's findings: a plain sentence with its number, how sure we are, and the page it comes from. The sentences that say yes or no stop the build if the figures no longer do."""
    pc = lambda v: f'{100 * v:.0f}%'
    out = []
    c = read('collapse/page')
    lo, hi = c['range']
    assert lo <= c['real'] <= hi
    out.append(dict(page='collapse', say='One wicket doesn’t bring two.', big=f'{c["real"]:,}', what=f'collapses in Tests from {c["first"]} to {c["last"][:4]}. Luck alone would make about {round(c["luck"], -1):,.0f}.', sure=f'Luck gives anything from {lo:,} to {hi:,}. A very small effect can’t be ruled out.'))
    t, b = read('turning/page'), read('turning/balls')
    f = t['famous'][2]
    top = b['rows'][f['i']]
    assert f['rank'] == 1 and 'Misbah' in f['t']
    out.append(dict(page='turning', say='Misbah’s scoop moved a World Cup more than any other ball.', big=f'{top[14]:.0f} points', what='of title chance went with one shot, in the last over of the 2007 T20 final.', sure=f'Of the World Cup and Champions Trophy matches since 2003 we could read ball by ball. It’s our model’s reckoning, so read it as “about”.'))
    g = read('selection/men')['comps']['IPL']['gaps']
    assert g['toss'] > g['men'] / 2
    out.append(dict(page='selection', say='Most places in an IPL side are a toss-up.', big=f'{g["toss"]} of {g["men"]}', what='men in our best sides can’t be told apart from the next man in the squad.', sure=f'The middle gap is worth {g["middle"]:.1f} points of the chance of winning, and the biggest {g["most"]:.1f}.'))
    r, k = read('rivalry/found')['TEST']['next']['wickets'], read('rivalry/check')
    assert r['low'] <= 1 <= r['high'] and not any(x['passed']['pair'] for x in k.values())
    out.append(dict(page='rivalry', say='We found no sign that bunnies are real.', big=f'{r["before"]:.1f} times to {r["after"]:.1f}', what='as often as expected: Test bowlers against their favourite victims, before and in the year after.', sure=f'For the year after, 19 times in 20 it’s {r["low"]:.2f} to {r["high"]:.2f} times.'))
    # Root and Tendulkar
    world = next(x for x in read('careers/records')['records'] if x[:2] == ['test', 'World'])
    name, odds, runs = world[6][0]
    end = next(m for m in read('careers/test')['men'] if m[0] == name)[6][-1]
    near = lambda v: f'{round(v, -2):,}'
    verb = 'probably won’t' if odds < .4 else 'may well' if odds > .6 else 'might just'
    out.append(dict(page='careers', say=f'{name} {verb} pass {world[2]}.', big=pc(odds), what=f'is his chance of going past {world[3]:,} Test runs. He has {runs:,}.', sure=f'Four times in five he finishes on {near(end[0])} to {near(end[4])}.'))
    # The Rain Rule
    r = max((m for m in read('rain/rain')['matches'] if m['kind'] != 'stopped'), key=lambda m: abs(m['chance'] - m['before']))
    out.append(dict(page='rain', say='A rain target can shift a match while nobody is playing.', big=f'{100 * abs(r["chance"] - r["before"]):.0f} points', what=f'in 100 is how far {r["second"]}’s chance {"fell" if r["chance"] < r["before"] else "rose"} against {r["first"]} on {day(r["date"])}, when the target was reset.', sure=f'They were set {r["target"]}. By our model, about {r["ours"]} would have been fair.'))
    first = ['careers', 'turning', 'rain', 'rivalry', 'selection', 'collapse']      # a name everybody knows goes first: on a phone it's the one that shows without scrolling
    return sorted(out, key=lambda r: first.index(r['page']))


def home_week():
    """This week, from the newest issue of The Monday Paper: its lead and the next three headlines."""
    d = read('paper/' + read('paper/index')['issues'][0]['id'])
    rows = ''.join(f'<li><small>{esc(s["label"])}</small> {esc(s["head"])}{" <small>odds worked out afterwards</small>" if s.get("after") else ""}</li>' for s in d['stories'][:4])
    return (f'  <section class="week" aria-labelledby="h-week">\n  <h2 class="home-h" id="h-week">This week</h2>\n  <a class="card week-card" href="paper/">\n    <p class="week-top"><b>The Monday Paper</b> {esc(d["title"])}</p>\n'
            f'    <ul>{rows}</ul>\n    <span class="result-go">Read the paper</span>\n  </a>\n  </section>')


def home_results():
    return '\n'.join(f'    <a class="card result" href="{r["page"]}/">\n      <h3>{esc(r["say"])}</h3>\n      <p class="result-big"><b>{esc(r["big"])}</b> {esc(r["what"])}</p>\n      <p class="result-range">{esc(r["sure"])}</p>\n'
                     f'      <span class="result-go">{esc(PAGES[r["page"]][1])}</span>\n    </a>' for r in results())


def tried():
    """What we tried that didn't work, from data/tried.json: first the ideas that failed whole, then the parts missing from pages that passed."""
    d, out = read('tried'), []
    for key, title in (('ideas', 'Ideas with no page'), ('parts', 'Parts left off a page')):
        rows = ''.join(f'      <tr><th scope="row">{f"""<a href="../{r['page']}/">{esc(r['name'])}</a>""" if r.get("page") else esc(r["name"])}</th><td>{esc(r["asked"])}</td><td>{esc(r["found"])}</td></tr>\n' for r in d[key])
        out.append(f'  <h3 class="n-tried">{title}</h3>\n  <div class="n-table-wrap"><table class="n-table is-wordy">\n    <thead><tr><th scope="col">What</th><th scope="col">The question</th><th scope="col">What happened</th></tr></thead>\n    <tbody>\n{rows}    </tbody>\n  </table></div>')
    return '\n'.join(out)


def home_doors():
    """Every page in one short list, by group and door, as the menu has them."""
    out = []
    for g, (title, about) in GROUPS.items():
        rows = ''.join(f'<li><a href="{d[3][0][0]}/"><b>{esc(d[1])}</b></a> <span>{esc(d[2])}</span>' + (f'<small>{" ".join(f"""<a href="{k}/">{esc(n)}</a>""" for k, n in d[3])}</small>' if len(d[3]) > 1 else '') + '</li>' for d in DOORS if d[0] == g)
        out.append(f'  <section id="{g.lower()}" aria-labelledby="h-{g.lower()}">\n    <h3 id="h-{g.lower()}">{esc(title)}</h3>\n    <ul>{rows}</ul>\n  </section>')
    return '\n'.join(out)
