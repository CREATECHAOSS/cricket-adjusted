"""Deserved: what each match should have ended as, with the luck taken out. Cricket's try at football's expected goals.

    python scripts/heavy.py --need 1.5 scripts/deserved_data.py      # first: a row a match
    python scripts/heavy.py --need 1 scripts/deserved.py dev         # earlier seasons only
    ... deserved.py final                                            # later seasons. Looked at ONCE

THE RULES, written on 28 December 2026 before any deserved measure existed. Only the three rivals had been run, on the earlier seasons, to see how noisy results are.

What it is. Every ball has a worth: its runs, and what it did to the runs still to come (deserved_data.py). A match's deserved margin adds the balls up by kind
(dots, ones, fours, sixes, each kind of wicket, extras, the tail's runs, and timing: the same balls falling at a better or worse moment), each kind counted by how
well it repeats in later matches. How a side did on the balls that repeat is what it deserved; the rest is luck, as far as the records can show.
Not recorded, so never claimed: dropped catches, edges, ball speed, line and length, field settings.

Formats, each on its own: Tests, ODIs, T20Is, the IPL, and the ten other T20 leagues together. Earlier seasons are for building; the verdict is on matches
from 2014 (Tests, ODIs), 2017 (T20Is, IPL) and 2019 (leagues) on. A verdict season is forecast from the seasons before it and the matches so far in it.

The test football's expected goals passes: a side's deserved record so far must say more about its next match than what really happened to it. The three rivals:
(a) its record of wins and defeats, (b) its run margins, a chase played out at the usual rate, (c) Elo, which also weighs the opponents.
All go through the same frame (deserved_lib.py): how fast a rating moves and how much it keeps between seasons is picked for each on the earlier seasons,
and all know whose ground it is. Only what is fed in differs. Matches with a winner count; ties and no results are left out.

A format passes if, on its verdict seasons:
1. Who wins next: its log-loss is lower than that of each rival.
2. By how much: its typical squared miss on the next margin is smaller than that of each rival.
3. Against each rival, the 97.5% range of the lead is above nothing on 1 or on 2 (two tries, so a stricter range than 95%).
4. Its forecasts are honest: the 99% range of the calibration slope includes 1.
5. The replays are honest. A replay draws a match's luck again and leaves what repeats. A side given a chance p of the match it played must have won it
   about that often: the 99% range of the slope includes 1, no band of chances with 50 matches or more misses by over 8 points, and the 80% range
   of the replayed margin holds the real one 72% to 88% of the time.
Only formats that pass go on a page: matches, tournaments, sides and players of the others are not shown, and the page names them as failures.
If none passes there is no page and this is written up as a failure.
Changes after this line go in CHANGES.
"""
CHANGES = []
