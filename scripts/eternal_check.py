"""May the Eternal Cup show scorecards? The rule, committed before the engine had seen a single match of the test.

    python scripts/eternal_check.py            # marks the engine on the build years only
    python scripts/eternal_check.py --final    # the one look; writes data/eternal/check.json

The engine is built from ODIs between full members from July 2015 (when today's fielding limits came in) to the end of 2020. The test is every
ODI between full members from 2021 on that Greatest Sides gave odds for. Before each match the engine is told what Greatest Sides knew (one side's
lead over the other from earlier matches only, home edge included) and the two elevens with their records up to then. For A it isn't told who
bats first; for B to E it is. It is never told the pitch or the weather.
Matches cut short by rain count for the winner and nowhere else.

A. The winner. Greatest Sides' own odds passed their test (sides_check.py), so they are the mark to match: over the same matches the engine's
   log loss may be at most .002 higher, and its odds must need stretching by between .8 and 1.25.
B. The first innings. Mean total within 10 runs of the real mean; 74% to 86% of real totals inside the engine's 80% range; and the whole forecast
   (CRPS) no worse than simply handing out the totals of the build years.
C. The wickets. Mean wickets lost in the first innings within .4; the share of sides bowled out within 6 points.
D. The margins. Mean win by runs within 10 runs; mean wickets in hand in wins batting second within .5; mean balls left within 8; the share won
   by the side batting second within 6 points.
E. The cards. Mean highest score of an innings within 5 runs; the share of innings with a hundred within 5 points; mean wickets of an innings'
   best bowler within .25.

If A to E all pass, the cup is played ball by ball. If A passes and anything in B to E fails, it is played from Greatest Sides' odds alone and
no scorecard is shown. If A fails, it is played from those odds too. One look: nothing is changed and tried again on these matches.
The tolerances are about two and a half standard errors with some 330 full-length matches.
"""
FROM, BUILT, BUILT_FROM = 2021, 2020, '2015-07-05'
RULE = dict(A=dict(loss=.002, stretch=(.8, 1.25)), B=dict(mean=10, inside=(.74, .86), crps=0), C=dict(mean=.4, out=.06),
            D=dict(runs=10, wickets=.5, balls=8, second=.06), E=dict(top=5, hundred=.05, best=.25))


def judge(r):
    """r: the figures of both, real and engine -> which parts pass."""
    d = lambda k: abs(r['engine'][k] - r['real'][k])
    R = RULE
    return dict(A=r['loss']['engine'] - r['loss']['sides'] <= R['A']['loss'] and R['A']['stretch'][0] <= r['stretch'] <= R['A']['stretch'][1],
                B=d('total') <= R['B']['mean'] and R['B']['inside'][0] <= r['inside'] <= R['B']['inside'][1] and r['crps']['engine'] <= r['crps']['build'],
                C=d('wickets') <= R['C']['mean'] and d('all_out') <= R['C']['out'],
                D=d('by_runs') <= R['D']['runs'] and d('by_wickets') <= R['D']['wickets'] and d('balls_left') <= R['D']['balls'] and d('second') <= R['D']['second'],
                E=d('top') <= R['E']['top'] and d('hundred') <= R['E']['hundred'] and d('best') <= R['E']['best'])
