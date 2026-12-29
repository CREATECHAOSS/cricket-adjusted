"""Does the batting order matter in a T20, as much as a ball model says? The rule, committed before there was a model.

    python scripts/order_check.py            # the practice years, 2019 to 2021
    python scripts/order_check.py --final    # the one look, 2022 to 2026; writes data/order/check.json
    python scripts/order_check.py --after    # sizes for the write-up, worked out after the look; writes data/order/after.json

THE TRAP. Men who bat at three are better than men at seven, and face different balls, so averages by position prove nothing. The question is put
at one moment instead: a wicket has just fallen in a first innings, the same men are waiting, and one of them is sent in.

THE MODEL (order_fit.py, order_core.js) has the form of the Draft's engine: a ball ends in 0, 1, 2, 3, 4, 6 or a wicket by the over, wickets down, how long the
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

import json  # noqa: E402
from pathlib import Path  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402

import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
WORK, OUT = ROOT / '.refresh' / 'order', ROOT / 'data' / 'order'


def values(y):
    f, v = WORK / f'{y}.json', WORK / f'{y}.val.json'
    if not v.exists() or v.stat().st_mtime < f.stat().st_mtime:
        subprocess.run(['node', str(ROOT / 'scripts' / 'order_value.js'), str(f), str(v)], check=True)
    return json.loads(v.read_text(encoding='utf-8'))


def table(years):
    rows = [(y, r) for y in years for r in values(y)]
    v = [r['v'] for _, r in rows]
    came = np.array([r['came'] for _, r in rows])
    T = dict(year=np.array([y for y, _ in rows]), g=np.unique([r['c'] + r['g'] for _, r in rows], return_inverse=True)[1], down=np.array([r['down'] for _, r in rows]), balls=np.array([r['balls'] for _, r in rows]),
             came=came, y=np.array([r['actual'] for _, r in rows], float), told=np.array([a[c] for a, c in zip(v, came)]), blind=np.array([np.mean(a) for a in v]), usual=np.array([a[0] for a in v]), best=np.array([max(a) for a in v]))
    return T


def level(T, name, years):
    """The forecast set level, each year by the three before it."""
    out = np.full(len(T['y']), np.nan)
    X = np.c_[(T['down'][:, None] == np.arange(1, 9)).astype(float), T[name]]
    for y in years:
        a = (T['year'] < y) & (T['year'] >= y - LEVEL_YEARS)
        c = np.linalg.lstsq(X[a], T['y'][a], rcond=None)[0]
        out[T['year'] == y] = X[T['year'] == y] @ c
    return out


def sizes(num, den, g, qs, times=4000, seed=1):
    """A ratio of sums, and its middle range over resamples of matches."""
    a, b = np.bincount(g, num), np.bincount(g, den)
    k = np.flatnonzero(np.bincount(g))
    a, b = a[k], b[k]
    w = np.random.default_rng(seed).poisson(1, (times, len(k)))
    q = np.quantile((w @ a) / (w @ b), qs)
    return dict(est=round(float(a.sum() / b.sum()), 4), lo=round(float(q[0]), 4), hi=round(float(q[1]), 4))


def mark(T, years):
    F = {k: level(T, k, years) for k in ('told', 'blind', 'usual')}
    on = np.isin(T['year'], years)
    y, g = T['y'][on], np.unique(T['g'][on], return_inverse=True)[1]
    t, b, u = (F[k][on] for k in ('told', 'blind', 'usual'))
    d1, d2, ch = (T['told'] - T['blind'])[on], (T['told'] - T['usual'])[on], T['came'][on] != 0
    r = dict(falls=int(on.sum()), innings=int(len(set(g))), changed=int(ch.sum()), years=[int(min(years)), int(max(years))],
             rmse={k: round(float(np.sqrt(np.mean((y - v) ** 2))), 4) for k, v in (('told', t), ('blind', b), ('usual', u))},
             gain=sizes((y - b) ** 2 - (y - t) ** 2, np.ones(len(y)), g, (.025, .975)), size=sizes(d1 * (y - b), d1 * d1, g, (.025, .975)),
             change=sizes((d2 * (y - u))[ch], (d2 * d2)[ch], g[ch], (.05, .95)),
             spread=dict(blind=round(float(d1.std()), 3), usual=round(float(d2[ch].std()), 3), changed_mean=round(float(d2[ch].mean()), 3), lost=round(float((T['best'] - T['told'])[on].mean()), 3)))
    r['passed'] = {k: bool(v) for k, v in judge(r).items()}
    return r


def after():
    """Not part of the test. Runs beyond the usual forecast when somebody else was sent in, and what the model thinks the choices were worth."""
    a, b = TEST
    T = table(range(a - LEVEL_YEARS, b + 1))
    u, on = level(T, 'usual', list(range(a, b + 1))), T['year'] >= a
    e, d = T['y'] - u, T['told'] - T['usual']
    mean = lambda k: {**sizes(e[k], np.ones(k.sum()), np.unique(T['g'][k], return_inverse=True)[1], (.025, .975)), 'falls': int(k.sum()), 'told': round(float(d[k].mean()), 3)}
    ch = on & (T['came'] != 0)
    q = lambda v, p: round(float(np.quantile(v, p)), 2)
    out = dict(usual_sent=mean(on & (T['came'] == 0)), other_sent=mean(ch), early=mean(ch & (T['balls'] < 90)), late=mean(ch & (T['balls'] >= 90)), better=mean(ch & (d > .5)), worse=mean(ch & (d < -.5)),
               best_minus_sent={k: q((T['best'] - T['told'])[on], p) for k, p in (('half', .5), ('nine_in_ten', .9), ('ninety_nine', .99))}, best_minus_usual=round(float((T['best'] - T['usual'])[on].mean()), 3))
    (OUT / 'after.json').write_text(json.dumps(out, indent=1) + '\n', encoding='utf-8', newline='\n')
    print(json.dumps(out, indent=1))


def main():
    if '--after' in sys.argv:
        return after()
    final = '--final' in sys.argv
    f = OUT / 'check.json'
    if final and f.exists():
        sys.exit('The one look has been taken: data/order/check.json')
    a, b = TEST if final else PRACTICE
    r = mark(table(range(a - LEVEL_YEARS, b + 1)), list(range(a, b + 1)))
    print(json.dumps(r, indent=1))
    if final:
        OUT.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(r, indent=1) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    main()
