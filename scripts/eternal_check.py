"""May the Eternal Cup show scorecards? The rule, committed before the engine had seen a single match of the test.

    python scripts/eternal_check.py            # marks the engine on the build years only
    python scripts/eternal_check.py --tune     # sets the day-to-day luck, on the build years; about ten minutes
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
import json
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import minimize_scalar

ROOT = Path(__file__).resolve().parent.parent
WORK, ENGINE = ROOT / '.refresh' / 'eternal', ROOT / 'data' / 'eternal' / 'engine.json'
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


def play(name, times, day=None):
    import subprocess
    r = subprocess.run(['node', str(ROOT / 'scripts' / 'eternal_play.js'), str(WORK / f'{name}.json'), str(ENGINE), str(times)], input=json.dumps({'day': day or {}}),
                       capture_output=True, text=True, check=True)
    return json.loads((WORK / f'{name}.json').read_text(encoding='utf-8')), json.loads(r.stdout)


def crps(sample, y):
    """How far a sorted sample of forecasts was from what happened, in runs."""
    s = np.asarray(sample, float)
    n = len(s)
    return np.abs(s - y).mean() - ((2 * np.arange(1, n + 1) - n - 1) * s).sum() / n ** 2


def compare(G, S, times, handed_out):
    """The figures of both, real and engine."""
    loss = lambda p, y: float(-np.log(np.where(y == 1, p, 1 - p)).mean())
    y, p, q = (np.array(v, float) for v in ([g['res'] for g in G], [1 / (1 + np.exp(-g['lead'])) for g in G], [s['win'] / times for s in S]))
    q = np.clip(q, .5 / times, 1 - .5 / times)
    x = np.log(q / (1 - q))
    stretch = minimize_scalar(lambda c: loss(1 / (1 + np.exp(-c * x)), y), bounds=(.2, 3), method='bounded').x
    F = [(g, s) for g, s in zip(G, S) if g['full']]
    g1, s1 = zip(*F)
    t, n = np.array([g['t'] for g in g1]), len(F)
    runs, wkts = t[:, 0] > t[:, 1], t[:, 1] > t[:, 0]
    w = np.array([g['w'] for g in g1])
    left = np.array([g['left'] for g in g1])
    card = np.array([g['card'] for g in g1])
    add = lambda k, j=None: sum(s[k] if j is None else s[k][j] for s in s1)
    r3 = lambda v: round(float(v), 4)
    lo, hi = np.array([np.quantile(s['t'], [.1, .9]) for s in s1]).T
    N = n * times
    real = dict(total=t[:, 0].mean(), wickets=w[:, 0].mean(), all_out=(w[:, 0] == 10).mean(), by_runs=(t[:, 0] - t[:, 1])[runs].mean(), by_wickets=(10 - w[:, 1])[wkts].mean(),
                balls_left=left[wkts].mean(), second=wkts.sum() / (wkts | runs).sum(), top=card[:, :, 0].mean(), hundred=(card[:, :, 0] >= 100).mean(), best=card[:, :, 1].mean())
    eng = dict(total=sum(np.mean(s['t']) for s in s1) / n, wickets=add('w') / N, all_out=add('out') / N, by_runs=add('runs', 1) / add('runs', 0), by_wickets=add('wkts', 1) / add('wkts', 0),
               balls_left=add('wkts', 2) / add('wkts', 0), second=add('second') / (N - add('twos')), top=add('top') / N, hundred=add('hundred') / N, best=add('best') / N)
    sd = dict(real=r3(t[:, 0].std()), engine=r3(np.sqrt(np.mean([np.var(s['t']) for s in s1]) + np.var([np.mean(s['t']) for s in s1]))))
    return dict(matches=len(G), full=n, times=times, loss=dict(sides=r3(loss(p, y)), engine=r3(loss(q, y)), equal=r3(np.log(2))), stretch=r3(stretch),
                inside=r3(((t[:, 0] >= lo) & (t[:, 0] <= hi)).mean()), sd=sd, ratio=r3((x * [g['lead'] for g in G]).sum() / np.square([g['lead'] for g in G]).sum()),
                crps=dict(engine=r3(np.mean([crps(s['t'], v) for s, v in zip(s1, t[:, 0])])), build=r3(np.mean([crps(handed_out, v) for v in t[:, 0]]))),
                real={k: r3(v) for k, v in real.items()}, engine={k: r3(v) for k, v in eng.items()})


def show(r):
    print({k: v for k, v in r.items() if k not in ('real', 'engine')})
    for k in r['real']:
        print(f"  {k:<11}{r['real'][k]:>9.3f}{r['engine'][k]:>9.3f}")
    print('  passed:', judge(r))


def tune(totals, rounds=45):
    """How much days differ (the pitch, a side's day, a man's day) and how far the rating must be stretched so that the engine's odds are Greatest Sides' own.
    Fitted to the look of the build years' scorecards, not to who won them."""
    T = json.loads(ENGINE.read_text(encoding='utf-8'))
    keys, x, step, rng = ['pitch', 'innings', 'stretch', 'bat', 'ball'], np.array([.6, .6, 1.05, 1.5, 1.]), np.array([.3, .3, .06, .6, .5]), np.random.default_rng(5)

    def cost(v):
        G, S = play('build', 120, dict(zip(keys, map(float, v))))
        r = compare(G, S, 120, totals)
        tol = dict(total=10, wickets=.4, all_out=.06, by_runs=10, by_wickets=.5, balls_left=8, second=.06, top=5, hundred=.05, best=.25)
        return sum(((r['engine'][k] - r['real'][k]) / t) ** 2 for k, t in tol.items()) + ((r['sd']['real'] - r['sd']['engine']) / 5) ** 2 + ((r['ratio'] - 1) / .03) ** 2

    best = cost(x)
    for i in range(rounds):
        v = np.maximum(x + step * rng.normal(size=5) * (1 if i < 20 else .5), 0)
        c = cost(v)
        if c < best:
            best, x = c, v
            print(i, round(c, 3), dict(zip(keys, v.round(3))), flush=True)
    T['day'] = {k: round(float(v), 3) for k, v in zip(keys, x)}
    ENGINE.write_text(json.dumps(T, separators=(',', ':')) + '\n', encoding='utf-8', newline='\n')


def main():
    final = '--final' in sys.argv
    name, times = ('test', 1000) if final else ('build', 1000)
    out = ROOT / 'data' / 'eternal' / 'check.json'
    if final and out.exists():
        sys.exit('The one look has been taken: data/eternal/check.json')
    totals = sorted(g['t'][0] for g in json.loads((WORK / 'build.json').read_text(encoding='utf-8')) if g['full'])
    if '--tune' in sys.argv:
        return tune(totals)
    day = json.loads(sys.argv[sys.argv.index('--day') + 1]) if '--day' in sys.argv else None
    G, S = play(name, times, day)
    r = compare(G, S, times, totals)
    show(r)
    if final:
        r['passed'] = {k: bool(v) for k, v in judge(r).items()}
        out.write_text(json.dumps(r, indent=1) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
