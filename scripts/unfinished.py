"""Unfinished Business: every drawn men's Test since 1877 played to a finish. Who would have won with one more day, or with all the time in the world?

THE RULE, written on 29 December 2026 before any forecast was made.
WHAT CAN BE CHECKED. Nobody knows how a drawn Test would have ended, so no forecast for one can be marked. What can be marked: Tests that DID finish,
stopped at moments like those where draws end, and the winner forecast from there.
  Stops. In a finished Test, every fall of a wicket and every start of an innings.
  Weights. Draws end late, with few wickets down or many, and rarely in the first innings; stops don't. So each stop is weighted until the stops look like
    the ends of draws by innings (four), wickets down (0-2, 3-5, 6-9) and the lead of the side batting (cut at -300, -150, 0 and 150). No stop counts for more
    than ten times the average. How many draws end where no finished Test has a stop is reported.
  Two groups, judged apart. A: Tests known only from their scorecards, up to the ball data (about 2001). B: Tests with ball data.
  Years. Everything is chosen and learnt on ODD years. EVEN years are opened once, when the design is committed. (The long-game model behind group B was
    built and judged on all of 2009-2026 for a different question, so B's even years are not wholly unseen; its reading of a year never uses that year.)
  A tie, and the forfeited Test of 2006, are left out.
WITH UNLIMITED TIME, a group is published if on its even years, with the weights above and ranges from drawing whole Tests again:
  1. the log-loss of the winner is lower than each of these, with the 95% range of the gain above none:
     a. 50-50;  b. whoever leads on first innings (before that is known, whoever is ahead), given the share such sides win in odd years;
     c. strength before the Test: the plain Elo and the Greatest Sides rating, whichever does better there, its odds learnt on odd years.
  2. it is well calibrated: the slope's 95% range takes in 1, and in each fifth of the forecasts what happened has a 99% range that takes in what was said.
WITH ONE MORE DAY (90 overs) there can be a draw again, so it is judged on real Tests, draws too, at the first over where the plain clock expects 90 overs or
fewer to be left, weighted to look like the ends of draws as above. Only group B can be judged: scorecards don't say when anything happened.
  3. its log-loss of win, draw and defeat is lower than the odd years' plain shares and than strength alone, with 95% ranges above none, and the slopes for "a
     result" and for "who wins" take in 1.
What fails is not on the page and is written up in the README. Whatever passes says so: these are the chances from where play stopped, not what would have happened.
"""
