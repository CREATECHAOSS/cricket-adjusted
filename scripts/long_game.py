"""The Long Game: the chance of a win, a draw and a defeat after every over of a Test.

    python scripts/heavy.py scripts/long_game.py states         # one row per over of every Test on file -> .refresh/long/
    python scripts/heavy.py scripts/long_game.py dev            # 2009-2016, each year from earlier Tests only: for building
    python scripts/heavy.py scripts/long_game.py final          # 2017-2026, the same way, looked at once

What it may know at a moment: the innings, runs, wickets, overs bowled so far, whether sides declared, the ground's country, home
side, the date, both sides' results and players' records BEFORE the match, and what has happened in the match so far.
What the files don't say, so it can't know: overs lost to rain and light, the day of the match, the forecast.
The number of days in a file's date list is known only afterwards, so it is never used.

THE TEST, written on 28 December 2026 before any model was fitted or any lookup scored.
Building uses Tests up to 2016 only. The verdict is 2017-2026 (about 390 Tests), every year forecast from earlier years alone, with
the design frozen and committed first. It is looked at once. A second look would need Tests from 2027.
Every match counts the same, however long it lasted: a match's score is the mean over its overs (log-loss of win, draw, loss for the
side batting first). Ranges come from drawing whole matches again, 2,000 times. Ties and the forfeited Test of 2006 are left out.

Rivals, each with its bands and smoothing picked on 2009-2016, so that they are as good as they can be:
  lookup      how often a side in this position went on to win, draw or lose: innings, day (90 overs bowled is a day), lead, wickets
  frequency   the same knowing only the innings and the day
  ratings     the odds before the match from past results (Elo), which never move

It PASSES if all of these hold on 2017-2026:
  1. log-loss beats `lookup`, `frequency` and `ratings`, each with a 95% range above zero.
  2. it is ahead of `lookup` both early (the first 180 overs) and late (after them).
  3. on draws alone (draw or not), it beats `lookup` with a 95% range above zero, and is ahead both early and late.
  4. calibration. States at 45, 135, 225, 315 and 405 overs, those in progress. For each of draw, first side wins, second side wins,
     early (45, 135) and late (225 on): the slope's 95% range contains 1, and the 95% range of (share that happened - mean chance
     given) contains 0. The width of each range is published, so that a pass from too few matches shows as one.
All of it, or there is no page and the result is written up as a failure. Changes after this line are logged in CHANGES.
"""
CHANGES = []
