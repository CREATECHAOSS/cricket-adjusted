"""Without Him: cricket's results with one man taken out and an ordinary man of his time, country and role in his place.

    python scripts/heavy.py scripts/without.py practice      # odd years, where it was built
    python scripts/heavy.py scripts/without.py final         # even years, once
    python scripts/heavy.py scripts/without.py write         # data/without/, by hand

No new rating of players: a man's worth in a match is Match Winners' (wins.py), and the ordinary man is its stand-in, held at the level of his own side's
stand-ins of the time (wins.own_next).

THE RULE, written on 29 December 2026 before any forecast here was scored.
THE QUESTION. When a regular really was missing, was his side's chance lower by what we say he was worth?
  A regular played at least 7 of his side's last 10 matches in the format and came back within its next 10 (as in wins_check.missing). That he came back is
    known only later; it keeps out men who had been dropped for good, and is used to choose matches, never to forecast.
  His worth: his wins a match over a stand-in, in the matches he had ALREADY played, pulled in towards none. His side's stand-ins: its earlier matches only.
  The prediction: the chance of the match without the news that he's missing, moved by the worth of the men missing on both sides.
  Matches: full members only. Every match where the two sides' missing men differ in worth.
AGAINST: 1. "no change": the very same chance, not moved. It has Elo, home and, in Tests, the usual share of draws, with weights learnt on odd years.
         2. "plain Elo": the textbook sum (K 24, home worth 50), draws at the usual share.
YEARS. Choices are made on ODD years. EVEN years are opened once, when the design is committed: Tests from 1900, ODIs from 1976, T20Is from 2008. Match Winners'
  own check of missing men has seen all these years, but compared sides with themselves and scored no forecast; so they are new for forecasts, not untouched.
A FORMAT PASSES if on its even years, ranges from drawing whole series again (a year and two sides):
  a. its log loss is lower than both rivals', with the 90% range of the gain over "no change" above none;
  b. the drop is honest: for each win promised the real drop's 90% range is above 0 and takes in 1.
A format that fails is not on the page. If all fail there is no page. T20 leagues aren't tried: Match Winners failed its own test there.
WHAT PASSING MEANS. That men like him are worth about what we say to a side's chance. Not that any one match would have gone the other way.
"""
