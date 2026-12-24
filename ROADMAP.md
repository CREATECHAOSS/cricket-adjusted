# Roadmap: 2027

Written 24 December 2026. The site rates the past; this plan adds a match simulator, forecasts and a public record of how good they were.

**Every model here ships only if it beats a simple baseline on matches it never saw.** An experiment that fails is written up and not published as a rating.

## In order

| # | Work | Done when | Needs |
|---|---|---|---|
| 0 | **Frozen T20 forecasts for 2027** (`scripts/t20_forecast_freeze.py`) | Committed before 1 January 2027; the scorer reproduces the audit on 2026 | – |
| 1 | **The Draft and its T20 ball engine** (`draft/`, built 24 December 2026): pick XIs in turn, then play the match | Done: held-out totals have the right mean and spread. Still open: match odds barely beat a coin toss | – |
| 1b | **Season mode** (built 24 December 2026): draft a squad of 15, play a league of eight and play-offs, with one swap half-way | Done: whole seasons play through the page's code in a simulated browser (jsdom). Still open: a look in a real browser, on a phone too | 1 |
| 1c | **Career mode**: keep a squad from one season to the next, with trades between teams and an auction | Three seasons in a row play through, and no team runs away with every title | 1b |
| 2 | **Era Ladder experiment**: treat decades as leagues, linked by players whose careers overlap, and estimate how strong Test cricket was in each | It recovers planted era gaps on simulated careers with ageing, or we publish that it can't be told | Birth dates |
| 3 | **Change One Ball** (`replay/`, built 24 December 2026): open an IPL match, change one delivery, replay the rest in the browser | Done: its win odds differ from the WPA model by 7 points on average and fit results as well. Still open: a look in a real browser | 1 |
| 4 | **Links and share cards**: every player and match has its own address and preview image | A pasted link opens that player or match and shows a card | – |
| 5 | **Living Talent**: ageing curves and ratings that move through a career | Beats the fixed ratings a season ahead | Birth dates |
| 6 | **The Oracle**: dated forecasts for tournaments, with a scorecard of hits and misses | IPL 2027 forecasts are published before its first ball | 1 |
| 7 | **Women's cricket**: the same pipeline for women's internationals, WBBL and WPL | Own ratings, own page, in the weekly refresh | Bowling styles |
| 8 | **Test engine** (`assets/test-engine.js`, tried 24 December 2026): declarations, draws, wearing pitches | **Not passed, not published.** On 120 held-out Tests (2024–2026) innings, the share of draws and the odds of a win passed, but its odds of a draw were uncalibrated and Elo gave better result odds (README, Test engine). Next try: match odds that start from Elo, judged on Tests from 2027 on | 1 |
| 9 | **ODI World Cup**, 2 October to 21 November 2027 | Odds published before the first match and scored after the last | 1, 6 |

Later, if 1 and 2 hold up: **The Impossible XI** (players from any era in one match), **The Captain's Court** (each bowling change against the alternatives) and **Auction War Room** (1c's auction as a game of its own, with a purse and rival bidders).

## Not doing

- Live scores: the data arrives weekly.
- Betting tips.
- Full fielding ratings: Cricsheet doesn't record dropped catches.
- More leaderboards for their own sake.

## Rules for the work

- One branch per item, merged by a person.
- Heavy runs go one at a time and leave 1 GB of memory free.
- The site stays static: anything interactive runs in the reader's browser.
