"""One set of Test odds for every page: The Long Game's, knowing what a captain's declaration says about the time left, and starting from The Ledger's.

    python scripts/heavy.py --need 1.5 scripts/one_clock.py raw 2005 2026     # .refresh/clock/raw_<year>.parquet, once
    python scripts/heavy.py --need 1.5 scripts/one_clock.py practice          # 2009-2016, where it was built
    python scripts/heavy.py --need 1.5 scripts/one_clock.py final             # 2017-2026, once -> data/long-game/clock.json

WHY. At one moment of one Test the site gave two answers: up to 73 points apart at a declaration (The Captain's Call learns how much time was left from
the declaration itself, The Long Game doesn't) and 7 apart at the start (The Ledger's odds, which Beat the Model uses, against The Long Game's).

THE MODEL, on top of long_model.py's:
  1. the start. Before the first ball the odds ARE The Ledger's, fixed on the first day of the quarter. What they say beyond The Long Game's own
     fades as overs are bowled, at a rate learnt from earlier years (one for the winner, one for the draw).
  2. the time. After a third innings is declared, the overs left are read as The Captain's Call reads them (captain_model.Seen): from the lead, the
     plain clock and earlier declarations. In every later over the overs bowled since come off, and that play goes on is taken into account.
  3. such chases. Defeat and draw after a declaration are put right by earlier years, as captain_judge.chase does, fading with the overs bowled.
  4. the end of a chase is the race of long_chase.py, untouched.
The pitch so far, the men left and the state of the match are The Long Game's. Every year is read from earlier years only.
At a moment before a declaration nobody watching knows it is coming, so the odds then use the plain clock. The Captain's Call prices closing at that
moment knowing when he did close; that is a different question, and the two meet at the first ball after it.

THE RULE, written on 29 December 2026 before any of this was scored.
WHAT HAS BEEN SEEN. No Tests are untouched. 2009-2016 built both old models. 2017-2026 were opened for The Long Game (twice, with the race), for The
Captain's Call (twice, after a mistake) and, from 2021, for The Ledger. So 2017-2026 is not a fresh look at the parts, only at the parts put together:
nobody has scored that. Choices are made on 2009-2016, the design is committed, and then 2017-2026 is opened once. Only Tests from 2027 can be new.
Ranges are from drawing whole Tests again. Log-loss of win, draw, defeat. It PASSES if on 2017-2026:
  1. The Long Game's job: over by over, each Test counting once, it is no worse than The Long Game's published odds on the average, and it
     passes all four of long_game.py's own rules.
  2. The Captain's Call's job: at third-innings declarations it is no worse than The Captain's Call's published odds on the average, and it passes
     that page's rule 1 for them (a to d in captain_test.py).
  3. Clearly better than the worse one where both speak: at those declarations it beats whichever old model did worse, with a 95% range above none.
  4. Draws. At overs 45, 135, 225, 315 and 405 (days 1 to 5), and at the middle over of each of the four innings, the share drawn less the mean chance given
     has a 99% range that includes none. Where there are 200 Tests or more the gap is also 5 points or less.
  5. At the first ball it is The Ledger's, to a tenth of a point, wherever The Ledger has odds.
If any fails, the pages keep their odds and today's notes, and this is written up in the README.
"""
