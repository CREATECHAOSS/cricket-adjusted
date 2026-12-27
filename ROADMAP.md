# Roadmap: 2027

Written 24 December 2026. The site rates the past; this plan adds a match simulator, forecasts and a public record of how good they were.

**Every model here ships only if it beats a simple baseline on matches it never saw.** An experiment that fails is written up and not published as a rating.

## In order

| # | Work | Done when | Needs |
|---|---|---|---|
| 0 | **Frozen T20 forecasts for 2027** (`scripts/t20_forecast_freeze.py`) | Committed before 1 January 2027; the scorer reproduces the audit on 2026 | – |
| 1 | **The Draft and its T20 ball engine** (`draft/`, built 24 December 2026): pick XIs in turn, then play the match | Done: held-out totals have the right mean and spread. Still open: match odds barely beat a coin toss | – |
| 1b | **Season mode** (built 24 December 2026): draft a squad of 15, play a league of eight and play-offs, with one swap half-way | Done: whole seasons play through the page's code in a simulated browser (jsdom). Opened in a real browser, on a computer and a phone, on every pull request (`scripts/look.py`) | 1 |
| 1c | **Career mode** (built 24 December 2026): keep up to five players from one season to the next, with an auction, trades and club records | Done: three seasons in a row play through the page's code in jsdom. Over 1,120 simulated seasons the champion repeated 16.2% of the time (12.5% by chance), and no club won more than six titles in ten. Opened in a real browser, on a computer and a phone, on every pull request (`scripts/look.py`) | 1b |
| 1d | **A friend on another device** (built 24 December 2026): one match over a link, each on their own screen | Done: two copies of the page played a whole match in a real browser through PeerJS, with one side leaving and coming back. Still open: two devices on different networks | – |
| 1e | **The Auction Room** (built 25 December 2026): a first season that starts at a live auction, $10.0m a club | Done: from-scratch auctions leave legal squads within 30 runs a match of each other on average, and the screen plays through in jsdom and in a real browser | 1c |
| 1f | **The owner** (built 25 December 2026): a target every season, trust that rises and falls, the sack, and a job at another club | Done: careful managers are sacked in 2 careers of 28, careless ones in 14; a sacking and a move play through the page in jsdom | – |
| 1g | **Talking points** (built 25 December 2026): up to three headlines after each league round | Done: written only from matches the engine played, and tested | – |
| 1h | **The race** (built 25 December 2026): every club’s place after each round, yours picked out | Done: tested against the league table; photographed on a phone and a computer on every pull request | – |
| 1i | **The cup** (built 25 December 2026): when you win the title your team lifts a cup modelled in Blender, with the club, the season and the best player engraved on it and a plate for every title | Done: built and tested in Node, photographed in a real browser on every pull request | – |
| 1j | **Super Over** (tried 25 December 2026, not built): choose three batters, then how hard to go at each ball | Dropped: the data gives no decision to make. Batters who need 5 and 16 an over in the last over do about equally well (10 runs either way), and batting as they do in the middle overs is worse even when 1 is needed from 2 balls (78% against 92%). It would be three picks and then luck. The over itself is used: a tied play-off in the Draft's season is now settled by one | – |
| 1k | **A real IPL club** (built 25 December 2026): run one of the ten clubs, with its actual squad for 2027, through 14 matches and the play-offs | Done: 241 of the 249 men have a rating (the other eight have no T20 on record); a season plays through the page in jsdom and in a real browser on every pull request. Still open: signings and injuries after the auction, and the real fixtures once they are out | – |
| 1l | **New Blood** (built 25 December 2026): in a long career players age, some retire and made-up youngsters arrive, to be scouted before the auction | Done: a 20-season career plays through the page in jsdom. Over 56 such careers no club won more than eight titles in 20, the squads stayed within 4 runs a match of where they began, and scouting added 0.3. How players age is a game rule: no ageing curve passed its test (5) | 1c |
| 2 | **Era Ladder experiment** (`scripts/era_ladder.py`, 24 December 2026): how strong was Test cricket in each decade? | Done: it can't be told from scorecards, even with birth dates, because ageing and a rising standard look the same. Written up in the README; no rating published | – |
| 3 | **Change One Ball** (`replay/`, built 24 December 2026): open an IPL match, change one delivery, replay the rest in the browser | Done: its win odds differ from the WPA model by 7 points on average and fit results as well. Opened in a real browser on every pull request (`scripts/look.py`) | 1 |
| 3b | **The 3D stadium** (`assets/stadium.mjs`, built 25 December 2026): Draft matches and changed IPL balls played out on a floodlit ground | Done: whole matches play through both pages in jsdom, and every shader compiles in an offline checker. Opened in a real browser, on a computer and a phone, on every pull request (`scripts/look.py`) | 1, 3 |
| 3c | **Skyline, The Galaxy, Test Grounds** (built 25 December 2026): an IPL match as a city, Test players as stars, Test grounds on a globe | Done: every page opens on a computer and a phone in a real browser on each pull request (`scripts/look.py`). Speed on real devices not measured. | 3b |
| 3d | **The Timeless Test** (built 25 December 2026, was “The Impossible XI”): any two Test elevens since 1877, no clock, the reader sets how much the standard rose | Done: on 1,817 decided Tests, with ratings fitted without each one, the favourite won 69%. Slightly cautious: sides given 70–80% won 80%. | 8 |
| 3e | **Mystery Cricketer** (`mystery/`, built 25 December 2026): a Test player to guess every day | Done: every one of the 445 answers can be found within eight guesses from the clues, and no two answers look alike | – |
| 3f | **On this day** (home page, built 25 December 2026): a great performance from a Test that began on today's date | Done: rebuilt from the scorecards with every weekly refresh, and checked against them | – |
| 3g | **The Last Over** (`last-over/`, built 25 December 2026): bat through the last over of a real IPL chase, in 3D or flat | Done: over the 380 chases perfect timing wins 92%, random tapping 4%; whole overs play through the page in jsdom and in a real browser on every pull request. Still open: how hard it is for people, not computers | 3, 3b |
| 3h | **Over of the day** (built 25 December 2026): one last over for everybody, new at midnight, with a run of wins and a result to share that gives nothing away | Done: the same date gives the same chase, fields and balls on any device. By simulation an average player wins 76% of Mondays and 17% of Sundays, falling every day between | 3g |
| 3i | **The Long Room** (`museum/`, built 25 December 2026, was “The Hundred Years”): walk through Test history as a 3D museum, a room for each era | Done: every label is worked out again from the scorecards by a test, every room is photographed on a computer and a phone on every pull request, and the whole museum is also a page to read. Speed on real devices not measured | 3c |
| 3j | **Defend it** (`last-over/?bowl`, built 25 December 2026): you are the bowler. Pick the ball and the field, then let go at the right moment, against the real batters | Done: over the 380 chases an average player defends 54% by mixing the balls and 29–39% with six of the same; a better bowler has more room. Whole overs play through the page in jsdom and in a real browser on every pull request. Still open: how hard it is for people, not computers | 3g |
| 3k | **Modelled in Blender** (built 25 December 2026): a real bat, ball and stumps, and players with helmets, pads, gloves and caps, in the 3D stadium. The arena, the museum, a Draft clubhouse and a film for the home page follow | Done for the players and their kit: every kind of ball is acted out with the models in Node, and they are photographed in a real browser on a computer and a phone | 3b |
| 3m | **The arena** (built 25 December 2026): the 3D ground's stands, roof, pavilion, floodlights and a full crowd, modelled and lit in Blender | Done: fewer triangles than the plain ground it replaced, no camera has its view blocked (tested), photographed in a real browser on a computer and a phone on every pull request. Speed on real devices not measured | 3b, 3k |
| 3n | **Myth Lab** (`myths/`, built 28 December 2026): 115 things cricket people say, on trial in Tests, ODIs and T20s | Done: 257 trials, written down before any result and judged on matches kept back. 47 hold up, 56 come to nothing, 19 are backwards and 135 can't be told. Every verdict is worked out again from its numbers by a test. Still open: the 135, a few of which another ten years of cricket would settle | – |
| 3o | **Better Together** (`scripts/pairs.py`, tried 28 December 2026): which pairs do more than the two of them apart? | **None that lasts, so no page.** Of 24 tests over three formats none passed, and 23 of 24 famous partnerships are within what luck explains. Written up in the README, and six new verdicts in Myth Lab | 3n |
| 4 | **Links and share cards** (24 December 2026) | Done: every page has a preview card. Players on the Tests and White-Ball pages, Draft teams and changed balls have their own links. A picture for each player would need a page file each, so all links to a page share its card | – |
| 5 | **Living Talent** (`scripts/living.py`, tried 25 December 2026): ageing curves and ratings that move through a career | **Not passed, not published.** On Tests since 1990 moving ratings predict a batter's next Test no better than his career record, and an age curve makes them worse; for bowlers the gain can't be told from none (README, Living Talent) | – |
| 6 | **The Oracle** (`scripts/oracle.py`, tried 25 December 2026): IPL odds before the first ball, from squads alone | **Not passed, not published.** Over the 13 seasons 2014–2026 its match odds were no better than a coin's, and its edge at naming the top four could be luck (README, The Oracle) | 1 |
| 8 | **Test engine** (`assets/test-engine.js`, tried 24 December 2026): declarations, draws, wearing pitches | **Not passed, not published.** On 384 held-out Tests (2012–2017 and 2024–2026) innings, the share of draws and the odds of a win passed (its result odds are level with Elo's), but it can't tell which Tests will be drawn (README, Test engine). Next try: draw odds, perhaps from a rain forecast, judged on Tests from 2027 on | 1 |
| 14 | **Match Winners** (`wins/`, built 28 December 2026): how many matches each man won for his side, against a stand-in, in Tests, ODIs and T20Is | Done for all three: players add up to their sides, forecast results better than last year's results or averages, and are missed when absent. Tests needed a second look, planned before it was run. **T20 leagues failed and are not published** (README, Match Winners). Still open: joining the weekly refresh | – |
| 10 | **One Cricket** (`one-cricket/`, built 28 December 2026): one model of every ball that says how a bowler would go in a format he has never played | **Partly passed.** On first appearances of 2021–2026 it knew how bowlers are scored off better than the average newcomer and than one rating carried over; that half is published. Wickets and batting failed and are not (README, One Cricket). Next try: judged on debuts from 2027 on | – |
| 17 | **Perfect Innings** (`scripts/perfect_test.py`, tried 27 December 2026): how hard a side should attack on every ball, and what it lost by not doing so | **Not passed, not published.** One per cent more risk buys 0.39% more runs in T20s, half what the simple way says, and that held on later seasons. The plan built on it passed all but one part of its first test, then failed on associates' T20Is (README, Perfect Innings). Next try: the frozen T20 numbers, judged once when 1,500 chases from 2027 on are in | – |
| 18 | **The Rain Rule** (`rain/`, built 28 December 2026): a fairer target when a T20 loses overs | Done for T20s: beat run rate, the published D/L table and our rebuild of DLS on 2,737 later chases. **ODIs not passed**: ahead of D/L, but not clearly, on 342 chases | – |
| 25 | **Getting In** (`getting-in/`, built 28 December 2026): how likely a batter is to be out on each ball as he settles, and what his wicket is worth | **T20s passed**: beat a constant chance for each man and one curve for all, on 47,587 later innings. **ODIs and Tests not passed**: ahead of a constant chance, but not clearly. That batters settle in their own ways could not be shown in any format (README, Getting In). Next try: ODIs and Tests, judged on innings from 2027 on | – |
| 9 | **ODI World Cup**, 2 October to 21 November 2027 | Odds published before the first match and scored after the last | A method that passes: the Oracle’s did not |

## Next

In this order, one branch each. Every idea here can be tested before it goes up.

| # | Work | Done when | Needs |
|---|---|---|---|
| 13 | **Last over against a friend**: one bats, one bowls, each on their own phone | Two copies of the page finish an over in a real browser over PeerJS, and agree about every ball | 3j, 1d |
| 12 | **Finish it yourself**: when a Draft match reaches its last over, take the bat (or the ball) and play it | The scorecard still adds up, seasons still finish, and an average player wins about as often as the engine would | 3g, 1b, 1l |
| 15 | **Draws in Tests**: odds of a draw from the match state, tried again | Beats the share of draws at that ground on Tests from 2027 on, which nobody has seen yet | 8 |
| 16 | **IPL 2027 as it happens**: the real fixtures and changed squads in a real IPL club's season | A season plays with the published fixtures; nothing is claimed about who will win | The fixtures, once they are out |

## Not doing

- Live scores: the data arrives weekly.
- Betting tips.
- Full fielding ratings: Cricsheet doesn't record dropped catches.
- More leaderboards for their own sake.
- Women's cricket, for now.
- The Captain's Court (who should have bowled this over?): in 700 random IPL overs the captain's choice cost a median of 0.08 runs against the engine's best, and over 2 runs in only 1 over in 100. Almost every verdict would be noise.

## Rules for the work

- One branch per item, merged by a person.
- Heavy runs go one at a time and leave 1 GB of memory free.
- The site stays static: anything interactive runs in the reader's browser.
