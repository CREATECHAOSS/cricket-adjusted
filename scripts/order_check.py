"""Does the batting order matter in a T20, as much as a ball model says? The rule, committed before there was a model.

    python scripts/order_check.py            # the practice years, 2019 to 2021
    python scripts/order_check.py --final    # the one look, 2022 to 2026; writes data/order/check.json

THE TRAP. Men who bat at three are better than men at seven, and face different balls, so averages by position prove nothing. The question is put
at one moment instead: a wicket has just fallen in a first innings, the same men are waiting, and one of them is sent in.

THE MODEL (order_fit.py, order-core.js) has the form of the Draft's engine: a ball ends in 0, 1, 2, 3, 4, 6 or a wicket by the over, wickets down, how long the
batter has been in, the league, the ground, the bowling side and the batter, whose record counts by phase and is pulled to what is usual for men who
bat where he does. Every year is read by a model of earlier years only. From it the runs still to come are worked out exactly for any order.

THE TEST. Every fall of a wicket in full-length first innings of T20Is between full members and the 11 leagues, 2022 to 2026, with at least two men waiting. Three forecasts of the
runs still to come, each from the same men, score, over and model, each set level by a straight line fitted on the three years before (a level for each number of wickets down, one slope):
  blind   every waiting man is as likely as another to come next; the rest follow in their usual order
  usual   the man who usually bats highest comes next
  told    the man who did come next, comes next; the rest follow in their usual order
A. Order is real. "told" has a smaller mean squared error than "blind", with 95 of 100 resamples of matches (the middle 95%) above nothing; and the
   difference between the two is the right size: added to "blind" it needs a slope between .5 and 1.5.
B. Changing it pays as told. Where the man sent in wasn't the usual next, the runs beyond "usual" follow told minus usual: slope between .5 and 1.5, and
   the middle 90% of resamples of matches above nothing.
A page where a reader drags the order needs both, because a drag is a change from the usual. Naming men who bat in the wrong place needs both too.
Anything less is a write-up, with the sizes, and no man is named. One look: nothing is changed and tried again on these years.

What it can't rule out: a captain sends a hitter up when he has seen something we can't, such as a flat pitch. That would flatter B, not hide it.
"""
TEST, PRACTICE, LEVEL_YEARS = (2022, 2026), (2019, 2021), 3
SLOPE = (.5, 1.5)


def judge(r):
    ok = lambda s: SLOPE[0] <= s <= SLOPE[1]
    return dict(A=r['gain']['lo'] > 0 and ok(r['size']['est']), B=ok(r['change']['est']) and r['change']['lo'] > 0)
